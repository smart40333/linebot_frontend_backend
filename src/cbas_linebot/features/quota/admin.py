"""Admin REST endpoints for quota dashboard.

Mounted at /api/quota in admin_app.
TODO: B-1-1 AI 輔助分類, B-1-1-1 業務 Approve/Not workflow.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from cbas_linebot.api.dashboard_state import broadcaster
from cbas_linebot.features.identity import repo as identity_repo
from cbas_linebot.features.order import repo as order_repo
from cbas_linebot.features.quota import inventory, repo
from cbas_linebot.integrations import line_client
from cbas_linebot.storage import db_as400
from cbas_linebot.storage.repos import message_log

router = APIRouter(prefix="/api/quota", tags=["quota"])


class QuotaAddReq(BaseModel):
    cusid: str = ""
    cusname: str = ""
    code: str = ""
    code_name: str = ""
    qty: int = 0
    chat: str = ""


class QuotaDeleteReq(BaseModel):
    cusid: str
    underlying: str
    date: str  # 'YYYY-MM-DD' prefix


class QuotaRespondReq(BaseModel):
    quota_asking_id: int | None = None
    cusid: str = ""
    security_code: str = ""
    security_name: str = ""
    provided_qty: int
    dry_run: bool = False


def _normalize_tcri_code(value) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    level = inventory._parse_tcri_level(raw)
    if level is not None:
        return str(level)
    # ASTCRI sometimes carries non-TCRI numeric values for guaranteed CBs
    # (e.g. 2895). Do not display those as a TCRI level.
    return raw if not raw.isdigit() else ""


def _tcri_display(info: dict | None) -> str:
    if not info:
        return ""
    level = _normalize_tcri_code(info.get("TcriCode"))
    guarantee_status = str(info.get("GuaranteeStatus") or "")
    guarantee_kind = inventory._guarantee_kind(info)
    if guarantee_kind == "special_bank_tcri5":
        bank = "板信" if "板信" in guarantee_status else ("陽信" if "陽信" in guarantee_status else "板信/陽信")
        return f"5({bank}有擔)"
    if guarantee_kind == "guaranteed":
        # If AS/400 TCRICD is a non-level numeric value (e.g. 5841), display the
        # policy bucket instead of leaking the raw code.
        return f"{level}(有擔)" if level else "1-4(有擔)"
    return level


def _enrich_rows_with_tcri(rows: list[dict]) -> list[dict]:
    codes = sorted({str(r.get("Underlying") or "").strip().upper() for r in rows if str(r.get("Underlying") or "").strip()})
    if not codes:
        return rows
    tcri_map: dict[str, str] = {}
    try:
        with db_as400.connect() as conn:
            cur = conn.cursor()
            for code in codes:
                info = inventory._fetch_security_tcri(cur, code)  # admin read-only display helper
                if info:
                    info["SecurityCode"] = code
                    inventory._merge_cmoney_guarantee([], info)
                    tcri_map[code] = _tcri_display(info)
    except Exception:
        tcri_map = {}
    for row in rows:
        code = str(row.get("Underlying") or "").strip().upper()
        row["TCRI"] = tcri_map.get(code, "")
    return rows


@router.get("/cb-lookup")
async def cb_lookup(code: str = Query(default="")):
    if not code:
        return {"name": ""}
    cb = await order_repo.find_by_code(code)
    return {"name": (cb or {}).get("name", "")}


@router.get("/today")
async def quota_today():
    rows = await repo.quota_today()
    return {"rows": await db_as400.run_blocking(_enrich_rows_with_tcri, rows)}


@router.get("/recent")
async def quota_recent(days: int = Query(default=14, ge=1, le=90)):
    rows = await repo.quota_recent(days=days)
    return {"rows": await db_as400.run_blocking(_enrich_rows_with_tcri, rows)}


@router.get("/summary")
async def quota_summary(days: int = Query(default=14, ge=1, le=90)):
    return {"rows": await repo.quota_summary(days=days)}


@router.post("/add")
async def quota_add(req: QuotaAddReq):
    cusid = req.cusid.strip()
    cusname = req.cusname.strip()
    code = req.code.strip()
    code_name = req.code_name.strip()

    if cusid and not cusname:
        row = await identity_repo.get_by_cusid(cusid)
        cusname = (row or {}).get("CUSNAME") or ""

    if not cusid and cusname:
        rows = await identity_repo.search(cusname=cusname)
        if rows:
            cusid = rows[0]["CUSID"]
            cusname = rows[0]["CUSNAME"]

    if code and not code_name:
        cb = await order_repo.find_by_code(code)
        code_name = (cb or {}).get("name") or ""

    if not cusid:
        raise HTTPException(400, "找不到客戶帳號")
    if not code:
        raise HTTPException(400, "找不到標的代號")

    quota_id = await repo.insert_quota_asking(
        cusid=cusid,
        name=cusname,
        underlying=code,
        how_many=req.qty,
        chat=req.chat or "後台新增",
        underlying_name=code_name or None,
    )
    await broadcaster.broadcast({"type": "quota"})
    await broadcaster.broadcast({
        "type": "feed", "ev": "QUOTA",
        "what": f"{cusid} {code} {req.qty}張",
    })
    return {"ok": True, "quota_asking_id": quota_id}


@router.post("/delete")
async def quota_delete(req: QuotaDeleteReq):
    rc = await repo.quota_delete(req.cusid, req.underlying, req.date)
    await broadcaster.broadcast({"type": "quota"})
    return {"ok": True, "rows_affected": rc}


@router.post("/respond")
async def quota_respond(req: QuotaRespondReq):
    cusid = req.cusid.strip().upper()
    code = req.security_code.strip().upper()
    name = req.security_name.strip()
    qty = int(req.provided_qty)
    if not cusid:
        raise HTTPException(400, "缺少 CUSID")
    if not code:
        raise HTTPException(400, "缺少標的代號")
    if qty < 0:
        raise HTTPException(400, "可給張數不可為負數")
    if not name:
        cb = await order_repo.find_by_code(code)
        name = (cb or {}).get("name") or code

    msg = f"此檔{name}（{code}）可以給您{qty}張額度。"
    customer = await identity_repo.get_by_cusid(cusid)
    line_id = (customer or {}).get("LineID") or ""
    cusname = (customer or {}).get("CUSNAME") or ""
    if not line_id and not req.dry_run:
        raise HTTPException(400, "此 CUSID 尚未綁定 LINE，無法推送。")

    if not req.dry_run:
        # Human/admin-approved quota confirmation is allowed to push. The
        # no-push rule only suppresses LLM automatic replies outside order/
        # identity flows.
        await line_client.push_text(line_id, msg)
        await message_log.insert(
            line_id=line_id,
            cusid=cusid,
            cusname=cusname,
            role="assistant",
            content=msg,
            tool_name="quota_admin_response",
            tool_args={
                "quota_asking_id": req.quota_asking_id,
                "security_code": code,
                "security_name": name,
                "provided_qty": qty,
            },
            tool_result={"pushed": True},
        )
        if req.quota_asking_id:
            await repo.mark_quota_replied(req.quota_asking_id, qty, msg)
        await broadcaster.broadcast({"type": "quota"})
        await broadcaster.broadcast({
            "type": "feed", "ev": "QUOTA-REPLY", "what": f"{cusid} {code} {qty}張"
        })
    return {"ok": True, "dry_run": req.dry_run, "line_id": line_id, "message": msg, "pushed": not req.dry_run}


# TODO B-1-1: GET /api/quota/{id}/triage  → AI 二次分類風險/緊急
# TODO B-1-1-1: POST /api/quota/{id}/approve  → 業務核准 + push LINE
# TODO B-1-1-1: POST /api/quota/{id}/reject   → 業務拒絕 + push LINE
