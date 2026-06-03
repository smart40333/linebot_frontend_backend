"""Admin REST endpoints for identity / binding.

Mounted at /api/identity in admin_app.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from cbas_linebot.api.dashboard_state import broadcaster, unbound_ring
from cbas_linebot.features.identity import repo, scheduler, sync
from cbas_linebot.features.identity.intake import (
    _clean_identity_name,
    _extract_identity_email,
    extract_complete_identity_attempt,
)
from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking

router = APIRouter(prefix="/api/identity", tags=["identity"])


class BindReq(BaseModel):
    line_uid: str = ""
    line_id: str = ""
    line_name: str = ""
    name: str = ""
    email: str = ""
    cusid: str = ""
    pending_id: int | str | None = None
    push: dict[str, Any] = Field(default_factory=dict)


class PushReq(BaseModel):
    cusid: str
    push: dict


class TouchReq(BaseModel):
    line_id: str
    display_name: str = ""


def _query(sql: str, params: tuple = ()) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return rows_as_dicts(cur)


def _sanitize_pending_rows(rows: list[dict]) -> list[dict]:
    out_rows: list[dict] = []
    for row in rows:
        out = dict(row)
        raw = str(out.get("OriginalText") or "")
        parsed = extract_complete_identity_attempt(raw)
        if parsed:
            name, email = parsed
            out["Name"] = name
            out["Email"] = email
            out["NameNeedsReview"] = False
        else:
            cleaned_name = _clean_identity_name(str(out.get("Name") or ""))
            out["Name"] = cleaned_name
            out["Email"] = _extract_identity_email(raw) or str(out.get("Email") or "").strip()
            out["NameNeedsReview"] = not bool(cleaned_name)
        out_rows.append(out)
    return out_rows


# ---------- unbound (in-memory ring) ------------------------------------
@router.get("/unbound")
async def list_unbound():
    users = unbound_ring.list()
    return {"users": users, "count": len(users)}


@router.post("/unbound/touch")
async def touch_unbound(req: TouchReq):
    """Bot calls this when it sees a message from an unbound LINE user."""
    unbound_ring.touch(req.line_id, req.display_name)
    await broadcaster.broadcast({"type": "unbound"})
    return {"ok": True, "count": len(unbound_ring)}


@router.delete("/unbound")
async def clear_unbound():
    unbound_ring.clear()
    await broadcaster.broadcast({"type": "unbound"})
    return {"ok": True}


@router.delete("/unbound/{line_id}")
async def drop_unbound(line_id: str):
    unbound_ring.remove(line_id)
    await broadcaster.broadcast({"type": "unbound"})
    return {"ok": True}


@router.get("/search")
async def search_customer(
    cusid: str = Query(default=""),
    name: str = Query(default=""),
    email: str = Query(default=""),
    cusname: str = Query(default=""),
):
    """Read-only customer search for the manual binding panel."""
    cusid = (cusid or "").strip()
    name = (name or cusname or "").strip()
    email = (email or "").strip()
    if not (cusid or name or email):
        return {"rows": [], "results": [], "count": 0}
    sql = """
        SELECT TOP 30 LineID, LineName, CUSID, CUSNAME, Email, Status,
               AuctionNofi, IPO_Info, ready_to_pay
        FROM dbo.LineID
        WHERE 1=1
    """
    params: list[Any] = []
    if cusid:
        sql += " AND CUSID = ?"
        params.append(cusid)
    if name:
        sql += " AND CUSNAME LIKE ?"
        params.append(f"%{name}%")
    if email:
        sql += " AND Email = ?"
        params.append(email)
    sql += " ORDER BY CUSID"
    rows = await run_blocking(_query, sql, tuple(params))
    return {"rows": rows, "results": rows, "count": len(rows), "source": "direct_admin"}


@router.post("/bind")
async def bind(req: BindReq):
    """Operator-approved DB binding.

    Direct Admin path: writes dbo.LineID.LineID and optional push preference
    columns only. It intentionally does not push LINE success messages.
    """
    line_uid = (req.line_uid or req.line_id or "").strip()
    cusid = (req.cusid or "").strip()
    if not line_uid or not cusid:
        raise HTTPException(400, "line_uid and cusid are required")
    before = await repo.get_by_cusid(cusid)
    if not before:
        raise HTTPException(404, "CUSID not found")
    existing_line = str(before.get("LineID") or "").strip()
    if existing_line and existing_line != line_uid:
        raise HTTPException(409, f"CUSID already bound to another LineID: {existing_line}")
    rc = 0 if existing_line == line_uid else await repo.bind_line_id_to_cusid(line_uid, cusid)
    prefs_saved = await repo.save_push_prefs(cusid, req.push) if req.push else 0
    deleted_by_line = await repo.pending_delete(line_uid)
    deleted_by_id = 0
    pending_id_value = str(req.pending_id or "").strip()
    try:
        pending_id = int(pending_id_value) if pending_id_value else 0
    except ValueError:
        pending_id = 0
    if pending_id:
        deleted_by_id = await repo.pending_delete_by_id(pending_id)
    unbound_ring.remove(line_uid)
    await broadcaster.broadcast({"type": "pending"})
    await broadcaster.broadcast({"type": "unbound"})
    await broadcaster.broadcast({"type": "feed", "ev": "BIND", "what": f"{cusid} ⇆ {line_uid[:16]}…"})
    after = await repo.get_by_cusid(cusid)
    return {
        "ok": True,
        "rows_affected": rc,
        "already_bound_same": existing_line == line_uid,
        "pending_deleted": deleted_by_line + deleted_by_id,
        "prefs_saved": prefs_saved,
        "customer": after,
        "source": "direct_admin_manual_bind",
    }


@router.delete("/unbind/{line_id}")
async def unbind(line_id: str):
    rc = await repo.unbind(line_id)
    await broadcaster.broadcast({"type": "feed", "ev": "UNBIND", "what": f"{line_id[:16]}…"})
    return {"ok": True, "rows_affected": rc}


@router.get("/pending")
async def list_pending():
    return {"rows": _sanitize_pending_rows(await repo.pending_list()), "source": "direct_admin"}


@router.post("/pending/match")
async def match_all_pending():
    matched = await repo.pending_match_all()
    for m in matched:
        unbound_ring.remove(m["line_id"])
    await broadcaster.broadcast({"type": "pending"})
    await broadcaster.broadcast({"type": "unbound"})
    if matched:
        await broadcaster.broadcast({"type": "feed", "ev": "MATCH", "what": f"{len(matched)} pending bound (auto)"})
    return {"ok": True, "matched": matched, "count": len(matched)}


@router.post("/pending/db-compare")
async def pending_db_compare():
    """Operator-triggered Pending_Identify reconciliation by exact name + email.

    For each pending row: find exactly one dbo.LineID row by CUSNAME+Email.
    - blank SQL LineID: write pending UID and remove that pending row.
    - same SQL LineID: remove that pending row because Admin already bound it.
    - different SQL LineID / multiple / no match: keep pending row and report.
    """
    pending_rows = _sanitize_pending_rows(await repo.pending_list())

    def _compare_and_write(rows: list[dict]) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        counts = {"bound": 0, "already_same": 0, "uid_exists": 0, "not_found": 0, "multiple": 0, "invalid": 0}
        with connect() as conn:
            cur = conn.cursor()
            for row in rows:
                pending_id = row.get("PendingID")
                line_uid = str(row.get("LineID") or "").strip()
                name = str(row.get("Name") or "").strip()
                email = str(row.get("Email") or "").strip()
                label = name or email or line_uid[:12] or str(pending_id or "")
                base = {"pending_id": pending_id, "name": name, "email": email, "line_uid": line_uid}
                if not (pending_id and line_uid and name and email):
                    counts["invalid"] += 1
                    results.append({**base, "status": "invalid", "summary": f"{label}資料不完整"})
                    continue
                cur.execute(
                    """
                    SELECT CUSID, CUSNAME, Email, LineID
                    FROM dbo.LineID
                    WHERE CUSNAME = ? AND Email = ?
                    ORDER BY CUSID
                    """,
                    (name, email),
                )
                matches = rows_as_dicts(cur)
                if not matches:
                    counts["not_found"] += 1
                    results.append({**base, "status": "not_found", "summary": f"{name}尚未比對到"})
                    continue
                if len(matches) > 1:
                    counts["multiple"] += 1
                    results.append({**base, "status": "multiple", "matches": matches, "summary": f"{name}比對到多筆，請人工處理"})
                    continue
                match = matches[0]
                cusid = str(match.get("CUSID") or "").strip()
                existing_uid = str(match.get("LineID") or "").strip()
                if not existing_uid:
                    cur.execute(
                        """
                        UPDATE dbo.LineID
                        SET LineID = ?
                        WHERE CUSID = ? AND (LineID IS NULL OR LineID = '')
                        """,
                        (line_uid, cusid),
                    )
                    cur.execute("DELETE FROM dbo.Pending_Identify WHERE PendingID = ?", (pending_id,))
                    counts["bound"] += 1
                    results.append({**base, "status": "bound", "cusid": cusid, "summary": f"{name}已綁定"})
                elif existing_uid == line_uid:
                    cur.execute("DELETE FROM dbo.Pending_Identify WHERE PendingID = ?", (pending_id,))
                    counts["already_same"] += 1
                    results.append({**base, "status": "already_same", "cusid": cusid, "summary": f"{name}UID已存在且相同，已移除待建檔"})
                else:
                    counts["uid_exists"] += 1
                    results.append({**base, "status": "uid_exists", "cusid": cusid, "existing_uid": existing_uid, "summary": f"{name}UID已存在但不同，請人工處理"})
            conn.commit()
        return {"results": results, "counts": counts}

    outcome = await run_blocking(_compare_and_write, pending_rows)
    for item in outcome["results"]:
        if item.get("status") in {"bound", "already_same"} and item.get("line_uid"):
            unbound_ring.remove(item["line_uid"])
    await broadcaster.broadcast({"type": "pending"})
    await broadcaster.broadcast({"type": "unbound"})
    await broadcaster.broadcast({"type": "feed", "ev": "DB-COMPARE", "what": f"pending db compare: {outcome['counts']}"})
    return {"ok": True, "processed": len(pending_rows), **outcome}


@router.delete("/pending/by-id/{pending_id}")
async def delete_pending_by_id(pending_id: int):
    rc = await repo.pending_delete_by_id(pending_id)
    await broadcaster.broadcast({"type": "pending"})
    return {"ok": True, "rows_affected": rc, "pending_id": pending_id}


@router.delete("/pending/{line_id}")
async def delete_pending(line_id: str):
    rc = await repo.pending_delete(line_id)
    await broadcaster.broadcast({"type": "pending"})
    return {"ok": True, "rows_affected": rc}


@router.post("/push-prefs")
async def save_push(req: PushReq):
    if not req.cusid:
        raise HTTPException(400, "cusid is required")
    rc = await repo.save_push_prefs(req.cusid, req.push)
    return {"ok": True, "rows_affected": rc}


# ---------- AS400 sync (manual + status) -------------------------------
@router.post("/sync-now")
async def sync_now():
    """Manually trigger AS400 → SQL sync + pending retry."""
    await broadcaster.broadcast({"type": "feed", "ev": "SYNC", "what": "manual sync starting…"})
    res = await sync.sync_from_as400(retry_pending=True, trigger="manual")
    msg = (
        f"AS400 sync ✓ pulled={res.pulled} ins={res.inserted} "
        f"upd={res.updated} pending→bound={res.matched_pending} "
        f"({res.elapsed_ms} ms)"
    )
    await broadcaster.broadcast({"type": "feed", "ev": "SYNC", "what": msg})
    await broadcaster.broadcast({"type": "pending"})
    await broadcaster.broadcast({"type": "unbound"})
    return {
        "ok": True,
        "pulled": res.pulled,
        "inserted": res.inserted,
        "updated": res.updated,
        "matched_pending": res.matched_pending,
        "elapsed_ms": res.elapsed_ms,
    }


@router.get("/sync-status")
async def sync_status():
    return {
        "scheduler_running": scheduler._scheduler is not None and scheduler._scheduler.running,
        "next_run": scheduler.next_run_time(),
        "schedule": "17:00 Asia/Taipei daily",
    }


@router.get("/sync-dry-run-status")
async def sync_dry_run_status():
    """Read-only AS400/LineID/Pending comparison for Dashboard operators."""
    return await asyncio.to_thread(sync.build_sync_dry_run_status)
