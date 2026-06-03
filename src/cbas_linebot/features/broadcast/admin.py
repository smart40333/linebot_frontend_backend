"""Admin REST endpoints for LINE broadcast notifications.

This is an operator-confirmed workflow:
1. preview target customers from AS/400 ASPROD open holdings,
2. join CBAS_LineBot.dbo.LineID for LINE UID,
3. push only selected rows with a UID,
4. record one compact batch log with content and recipients.
"""

from __future__ import annotations

from calendar import monthrange
import base64
from datetime import date, datetime
from email.message import EmailMessage
import io
import json
import os
import re
import smtplib
import time
import zipfile
from decimal import Decimal
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from cbas_linebot.core.config import settings
from cbas_linebot.features.quota.inventory import _resolve_requested_security_code
from cbas_linebot.integrations import line_client, openai_client
from cbas_linebot.integrations.llm_providers import copilot_studio
from cbas_linebot.storage import db_as400, db_linebot
from cbas_linebot.storage.repos import llm_run

router = APIRouter(prefix="/api/broadcast", tags=["broadcast"])

BROADCAST_LOG_PATH = Path(__file__).resolve().parents[4] / "logs" / "broadcast_notifications.jsonl"
EMAIL_BROADCAST_LOG_PATH = Path(__file__).resolve().parents[4] / "logs" / "email_broadcast_notifications.jsonl"
ALLOCATION_BROADCAST_LOG_PATH = Path(__file__).resolve().parents[4] / "logs" / "allocation_broadcast_notifications.jsonl"


class BroadcastPreviewReq(BaseModel):
    security: str


class BroadcastSendReq(BaseModel):
    security: str = ""
    message: str
    include_inventory_qty: bool = False
    recipients: list[str] = Field(default_factory=list, description="CUSIDs selected in the preview table")
    ai_filter_text: str = Field(default="", description="Optional natural-language AI filter used to rebuild the preview rows before sending")


class BroadcastEmailSendReq(BaseModel):
    security: str = ""
    subject: str
    body: str
    include_inventory_qty: bool = False
    recipients: list[str] = Field(default_factory=list, description="CUSIDs selected in the preview table")
    attachments: list[str] = Field(default_factory=list, description="Server/Windows file paths to attach")
    ai_filter_text: str = Field(default="", description="Optional natural-language AI filter used to rebuild the preview rows before sending")


class AllocationPreviewReq(BaseModel):
    target: str
    high_rate: str
    low_rate: str
    header: str = ""
    footer: str = ""
    wording: str = Field(default="", description="Deprecated; kept for backward compatibility as header")
    excel_b64: str = Field(description="Base64 encoded .xlsx content; column A=CUSID, column C=allocation quota")
    filename: str = ""


class AllocationSendReq(AllocationPreviewReq):
    recipients: list[str] = Field(default_factory=list, description="CUSIDs selected in the preview table")


class BroadcastAiFilterReq(BaseModel):
    text: str


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    return value


def _rows_as_dicts(cur) -> list[dict[str, Any]]:
    # IBM i ODBC often uppercases aliases in cursor.description even when the
    # SELECT uses mixed-case aliases (for example StorQty -> STORQTY).  The
    # preview builder reads the canonical mixed-case keys, so normalize AS/400
    # aliases here instead of letting row.get("StorQty") fall through to 0.
    alias = {
        "SECURITYCODE": "SecurityCode",
        "SECURITYNAME": "SecurityName",
        "STORQTY": "StorQty",
        "CONTRACTCOUNT": "ContractCount",
        "SOLDQTY": "SoldQty",
        "SELLDETAILCOUNT": "SellDetailCount",
        "FIRSTTRADEDATE": "FirstTradeDate",
        "LASTTRADEDATE": "LastTradeDate",
        "MATURITYDATE": "MaturityDate",
        "MATURINGSECURITYCOUNT": "MaturingSecurityCount",
    }
    cols = [alias.get(str(c[0]).strip().upper(), str(c[0]).strip()) for c in cur.description]
    return [{col: _clean(val) for col, val in zip(cols, row)} for row in cur.fetchall()]


def _resolve_security(security: str) -> dict[str, Any]:
    resolved = _resolve_requested_security_code(security)
    if not resolved.get("resolved"):
        return resolved
    code = str(resolved.get("code") or "").strip().upper()
    # If the operator typed a code, CB_Info may not have supplied the name.
    if code and not resolved.get("name"):
        with db_as400.connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT SUBSTR(BDE010, 1, 6) AS SecurityCode,
                       MAX(BDE015) AS SecurityName
                FROM FSPFLIB.ASBDEM
                WHERE SUBSTR(BDE010, 1, 6) = ?
                GROUP BY SUBSTR(BDE010, 1, 6)
                FETCH FIRST 1 ROW ONLY
                """,
                code,
            )
            rows = _rows_as_dicts(cur)
        if rows:
            resolved["name"] = str(rows[0].get("SecurityName") or "").strip()
    return resolved


def _fetch_as400_holders(security_code: str) -> list[dict[str, Any]]:
    sql = """
        SELECT
            a.CUSID AS CUSID,
            MAX(c.CUSNAME) AS CUSNAME,
            a.CBCODE AS SecurityCode,
            MAX(b.BDE015) AS SecurityName,
            SUM(a.STORQTY) AS StorQty,
            COUNT(*) AS ContractCount
        FROM FSPFLIB.ASPROD a
        LEFT JOIN FSPFLIB.ASBDEM b
            ON a.CBCODE = SUBSTR(b.BDE010, 1, 6)
        LEFT JOIN FSPFLIB.FSPCS0M c
            ON a.CUSID = c.CUSID
        WHERE a.CBCODE = ?
          AND a.TXTYPE = 'ASO'
          AND a.STORQTY <> 0
        GROUP BY a.CUSID, a.CBCODE
        ORDER BY a.CUSID
    """
    with db_as400.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, security_code)
        return _rows_as_dicts(cur)


def _fetch_as400_holders_all() -> list[dict[str, Any]]:
    sql = """
        SELECT
            a.CUSID AS CUSID,
            MAX(c.CUSNAME) AS CUSNAME,
            'ALL' AS SecurityCode,
            '全部標的' AS SecurityName,
            SUM(a.STORQTY) AS StorQty,
            COUNT(*) AS ContractCount
        FROM FSPFLIB.ASPROD a
        LEFT JOIN FSPFLIB.FSPCS0M c
            ON a.CUSID = c.CUSID
        WHERE a.TXTYPE = 'ASO'
          AND a.STORQTY <> 0
        GROUP BY a.CUSID
        ORDER BY a.CUSID
    """
    with db_as400.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        return _rows_as_dicts(cur)


def _fetch_as400_maturing_holders(security_code: str | None, start_date: str, end_date: str) -> list[dict[str, Any]]:
    where = ["a.TXTYPE = 'ASO'", "a.STORQTY <> 0", "a.OPTEXDT >= ?", "a.OPTEXDT <= ?"]
    params: list[Any] = [start_date, end_date]
    if security_code:
        where.insert(0, "a.CBCODE = ?")
        params.insert(0, security_code)
        security_select = "a.CBCODE AS SecurityCode, MAX(b.BDE015) AS SecurityName"
        security_group = ", a.CBCODE"
        join_asbdem = "LEFT JOIN FSPFLIB.ASBDEM b ON a.CBCODE = SUBSTR(b.BDE010, 1, 6)"
    else:
        security_select = "'ALL' AS SecurityCode, '全部標的' AS SecurityName"
        security_group = ""
        join_asbdem = ""
    sql = f"""
        SELECT
            a.CUSID AS CUSID,
            MAX(c.CUSNAME) AS CUSNAME,
            {security_select},
            SUM(a.STORQTY) AS StorQty,
            COUNT(*) AS ContractCount,
            COUNT(DISTINCT a.CBCODE) AS MaturingSecurityCount,
            MIN(a.OPTEXDT) AS MaturityDate
        FROM FSPFLIB.ASPROD a
        {join_asbdem}
        LEFT JOIN FSPFLIB.FSPCS0M c
            ON a.CUSID = c.CUSID
        WHERE {" AND ".join(where)}
        GROUP BY a.CUSID{security_group}
        ORDER BY a.CUSID
    """
    with db_as400.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, tuple(params))
        return _rows_as_dicts(cur)


def _to_as400_date(value: str) -> str:
    text = str(value or "").strip()
    return text.replace("-", "") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) else ""


def _has_sell_detail_filter(f: dict[str, Any]) -> bool:
    return any(
        f.get(key)
        for key in (
            "trade_date_before",
            "trade_date_after",
            "trade_date_from",
            "trade_date_to",
            "sold_qty",
            "min_sold_qty",
            "max_sold_qty",
        )
    )


def _has_any_filter_condition(f: dict[str, Any]) -> bool:
    return any(
        f.get(key)
        for key in (
            "min_inventory_qty",
            "max_inventory_qty",
            "sold_qty",
            "min_sold_qty",
            "max_sold_qty",
            "trade_date_before",
            "trade_date_after",
            "trade_date_from",
            "trade_date_to",
            "require_line_uid",
            "require_email",
            "name_contains",
            "cusid_contains",
        )
    )


def _is_top_inventory_query(text: str) -> bool:
    raw = text or ""
    return bool(
        re.search(r"(?:庫存|總庫存|持有|目前持有)", raw)
        and re.search(r"(?:最高|最多|最大|第一|排名|排行|前\s*\d+\s*(?:名|位)?)", raw)
        and not re.search(r"(?:賣出|售出|賣了|交易日期|有交易)", raw)
    )


def _parse_small_chinese_number(text: str) -> int | None:
    raw = (text or "").strip()
    if not raw:
        return None
    if raw.isdigit():
        return int(raw)
    digits = {"零": 0, "一": 1, "二": 2, "兩": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if raw in digits:
        return digits[raw]
    if raw == "十":
        return 10
    if raw.startswith("十") and len(raw) == 2 and raw[1] in digits:
        return 10 + digits[raw[1]]
    if raw.endswith("十") and len(raw) == 2 and raw[0] in digits:
        return digits[raw[0]] * 10
    m = re.fullmatch(r"([一二兩三四五六七八九])十([一二兩三四五六七八九])", raw)
    if m:
        return digits[m.group(1)] * 10 + digits[m.group(2)]
    return None


def _add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, monthrange(year, month)[1])
    return date(year, month, day)


def _is_maturity_query(text: str) -> bool:
    raw = text or ""
    return bool(re.search(r"(?:到期|到期日|即將到期|就到期|快到期)", raw))


def _maturity_months(text: str) -> int:
    raw = text or ""
    m = re.search(r"([0-9一二兩三四五六七八九十]+)\s*個?月\s*(?:內|以內|之內)", raw)
    if m:
        parsed = _parse_small_chinese_number(m.group(1))
        if parsed:
            return max(1, min(120, parsed))
    return 3


def _as400_date(value: date) -> str:
    return value.strftime("%Y%m%d")


def _top_inventory_limit(text: str) -> int:
    raw = text or ""
    m = re.search(r"前\s*([0-9一二兩三四五六七八九十]+)\s*(?:名|位)?", raw)
    if m:
        parsed = _parse_small_chinese_number(m.group(1))
        if parsed is not None:
            return max(1, min(500, parsed))
    return 1


def _fetch_assurr_sellers(security_code: str, f: dict[str, Any]) -> list[dict[str, Any]]:
    where = ["a.CBCODE = ?"]
    params: list[Any] = [security_code]
    before = _to_as400_date(str(f.get("trade_date_before") or ""))
    after = _to_as400_date(str(f.get("trade_date_after") or ""))
    date_from = _to_as400_date(str(f.get("trade_date_from") or ""))
    date_to = _to_as400_date(str(f.get("trade_date_to") or ""))
    if before:
        where.append("a.DUEDATE <= ?")
        params.append(before)
    if after:
        where.append("a.DUEDATE >= ?")
        params.append(after)
    if date_from:
        where.append("a.DUEDATE >= ?")
        params.append(date_from)
    if date_to:
        where.append("a.DUEDATE <= ?")
        params.append(date_to)

    having: list[str] = []
    sold_qty = int(f.get("sold_qty") or 0)
    min_sold_qty = int(f.get("min_sold_qty") or 0)
    max_sold_qty = int(f.get("max_sold_qty") or 0)
    if sold_qty:
        having.append("SUM(a.DEUQTY) = ?")
        params.append(sold_qty)
    if min_sold_qty:
        having.append("SUM(a.DEUQTY) >= ?")
        params.append(min_sold_qty)
    if max_sold_qty:
        having.append("SUM(a.DEUQTY) <= ?")
        params.append(max_sold_qty)

    sql = f"""
        SELECT
            a.CUSID AS CUSID,
            MAX(c.CUSNAME) AS CUSNAME,
            a.CBCODE AS SecurityCode,
            MAX(b.BDE015) AS SecurityName,
            SUM(a.DEUQTY) AS SoldQty,
            COUNT(*) AS SellDetailCount,
            MIN(a.DUEDATE) AS FirstTradeDate,
            MAX(a.DUEDATE) AS LastTradeDate
        FROM FSPFLIB.ASSURR a
        LEFT JOIN FSPFLIB.ASBDEM b
            ON a.CBCODE = SUBSTR(b.BDE010, 1, 6)
        LEFT JOIN FSPFLIB.FSPCS0M c
            ON a.CUSID = c.CUSID
        WHERE {" AND ".join(where)}
        GROUP BY a.CUSID, a.CBCODE
        {"HAVING " + " AND ".join(having) if having else ""}
        ORDER BY a.CUSID
    """
    with db_as400.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, tuple(params))
        return _rows_as_dicts(cur)


def _fetch_assurr_sellers_all(f: dict[str, Any]) -> list[dict[str, Any]]:
    where = ["1 = 1"]
    params: list[Any] = []
    before = _to_as400_date(str(f.get("trade_date_before") or ""))
    after = _to_as400_date(str(f.get("trade_date_after") or ""))
    date_from = _to_as400_date(str(f.get("trade_date_from") or ""))
    date_to = _to_as400_date(str(f.get("trade_date_to") or ""))
    if before:
        where.append("a.DUEDATE <= ?")
        params.append(before)
    if after:
        where.append("a.DUEDATE >= ?")
        params.append(after)
    if date_from:
        where.append("a.DUEDATE >= ?")
        params.append(date_from)
    if date_to:
        where.append("a.DUEDATE <= ?")
        params.append(date_to)

    having: list[str] = []
    sold_qty = int(f.get("sold_qty") or 0)
    min_sold_qty = int(f.get("min_sold_qty") or 0)
    max_sold_qty = int(f.get("max_sold_qty") or 0)
    if sold_qty:
        having.append("SUM(a.DEUQTY) = ?")
        params.append(sold_qty)
    if min_sold_qty:
        having.append("SUM(a.DEUQTY) >= ?")
        params.append(min_sold_qty)
    if max_sold_qty:
        having.append("SUM(a.DEUQTY) <= ?")
        params.append(max_sold_qty)

    sql = f"""
        SELECT
            a.CUSID AS CUSID,
            MAX(c.CUSNAME) AS CUSNAME,
            'ALL' AS SecurityCode,
            '全部標的' AS SecurityName,
            SUM(a.DEUQTY) AS SoldQty,
            COUNT(*) AS SellDetailCount,
            MIN(a.DUEDATE) AS FirstTradeDate,
            MAX(a.DUEDATE) AS LastTradeDate
        FROM FSPFLIB.ASSURR a
        LEFT JOIN FSPFLIB.FSPCS0M c
            ON a.CUSID = c.CUSID
        WHERE {" AND ".join(where)}
        GROUP BY a.CUSID
        {"HAVING " + " AND ".join(having) if having else ""}
        ORDER BY a.CUSID
    """
    with db_as400.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, tuple(params))
        return _rows_as_dicts(cur)


def _fetch_line_map(cusids: list[str]) -> dict[str, dict[str, Any]]:
    clean = sorted({str(c or "").strip().upper() for c in cusids if str(c or "").strip()})
    if not clean:
        return {}
    placeholders = ",".join("?" for _ in clean)
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT CUSID, CUSNAME, LineID, LineName, Email, Status
            FROM dbo.LineID
            WHERE CUSID IN ({placeholders})
            """,
            tuple(clean),
        )
        rows = db_linebot.rows_as_dicts(cur)
    return {str(row.get("CUSID") or "").strip().upper(): row for row in rows}


def _email_is_usable(value: Any) -> bool:
    text = str(value or "").strip()
    return bool(text and "@" in text and "." in text.rsplit("@", 1)[-1])


def _decode_excel_b64(value: str) -> bytes:
    text = str(value or "").strip()
    if not text:
        raise HTTPException(400, "excel_b64 is required")
    if "," in text and text.lower().startswith("data:"):
        text = text.split(",", 1)[1]
    try:
        return base64.b64decode(text, validate=True)
    except Exception as exc:
        raise HTTPException(400, "Excel base64 decode failed") from exc


def _xlsx_cell_text(cell: ET.Element, shared_strings: list[str], ns: dict[str, str]) -> str:
    cell_type = cell.attrib.get("t", "")
    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.findall(".//main:t", ns)).strip()
    value_node = cell.find("main:v", ns)
    raw = (value_node.text if value_node is not None else "") or ""
    if cell_type == "s":
        try:
            return shared_strings[int(raw)].strip()
        except Exception:
            return raw.strip()
    return raw.strip()


def _parse_allocation_xlsx(content: bytes) -> list[dict[str, Any]]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile as exc:
        raise HTTPException(400, "目前支援 .xlsx；請另存新式 Excel 檔後再匯入") from exc
    ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    shared_strings: list[str] = []
    if "xl/sharedStrings.xml" in zf.namelist():
        root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
        for item in root.findall("main:si", ns):
            shared_strings.append("".join(node.text or "" for node in item.findall(".//main:t", ns)))
    sheet_name = "xl/worksheets/sheet1.xml"
    if sheet_name not in zf.namelist():
        sheets = sorted(name for name in zf.namelist() if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"))
        if not sheets:
            raise HTTPException(400, "Excel 找不到 worksheet")
        sheet_name = sheets[0]
    root = ET.fromstring(zf.read(sheet_name))
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in root.findall(".//main:sheetData/main:row", ns):
        values: dict[str, str] = {}
        for cell in row.findall("main:c", ns):
            ref = str(cell.attrib.get("r", "")).upper()
            col = "".join(ch for ch in ref if ch.isalpha())
            if col in {"A", "C"}:
                values[col] = _xlsx_cell_text(cell, shared_strings, ns)
        cusid = str(values.get("A") or "").strip().upper()
        quota = str(values.get("C") or "").strip()
        if not cusid or cusid in {"ID", "CUSID", "客戶ID", "客戶代號"}:
            continue
        if not quota:
            continue
        if cusid in seen:
            continue
        seen.add(cusid)
        rows.append({"CUSID": cusid, "AllocationQuota": quota})
    if not rows:
        raise HTTPException(400, "Excel 未讀到有效資料：A欄需為 ID，C欄需為可分配額度")
    return rows


def _fetch_customer_inventory_qty(cusids: list[str]) -> dict[str, int]:
    """Fetch customer-level AS400 inventory by CUSID.

    For allocation broadcast, Wayne wants the customer's overall AS400 inventory,
    not inventory limited to the target CB. Use ASPROD.CUSID + SUM(STORQTY).
    """
    clean = sorted({str(c or "").strip().upper() for c in cusids if str(c or "").strip()})
    if not clean:
        return {}
    out: dict[str, int] = {}
    for i in range(0, len(clean), 200):
        chunk = clean[i:i + 200]
        placeholders = ",".join("?" for _ in chunk)
        sql = f"""
            SELECT CUSID AS CUSID, SUM(STORQTY) AS StorQty
            FROM FSPFLIB.ASPROD
            WHERE CUSID IN ({placeholders})
              AND TXTYPE = 'ASO'
              AND STORQTY <> 0
            GROUP BY CUSID
        """
        with db_as400.connect() as conn:
            cur = conn.cursor()
            cur.execute(sql, tuple(chunk))
            for row in _rows_as_dicts(cur):
                cusid = str(row.get("CUSID") or "").strip().upper()
                try:
                    out[cusid] = int(float(str(row.get("StorQty") or 0)))
                except Exception:
                    out[cusid] = 0
    return out


def _format_allocation_rate(value: Any) -> str:
    """Operator inputs numeric rates; append % for display/send content."""
    text = str(value or "").strip()
    if not text:
        return ""
    return text if text.endswith("%") else f"{text}%"


def _render_allocation_message(header: str, footer: str, target: str, quota: Any, rate: str) -> str:
    parts = []
    if str(header or "").strip():
        parts.append(str(header or "").strip())
    parts.append(f"標的名：{str(target or '').strip()}")
    parts.append(f"可分配額度：{str(quota or '').strip()}")
    parts.append(f"利率：{str(rate or '').strip()}")
    if str(footer or "").strip():
        parts.append(str(footer or "").strip())
    return "\n".join(parts).strip()


def _build_allocation_preview(req: AllocationPreviewReq) -> dict[str, Any]:
    target = (req.target or "").strip()
    if not target:
        raise HTTPException(400, "target is required")
    excel_rows = _parse_allocation_xlsx(_decode_excel_b64(req.excel_b64))
    resolved = _resolve_security(target)
    security_code = str(resolved.get("code") or "").strip().upper() if resolved.get("resolved") else ""
    security_name = str(resolved.get("name") or target).strip()
    if security_code and not security_name:
        security_name = target
    line_map = _fetch_line_map([row["CUSID"] for row in excel_rows])
    inventory_map = _fetch_customer_inventory_qty([row["CUSID"] for row in excel_rows])
    header = req.header or req.wording
    footer = req.footer
    rows: list[dict[str, Any]] = []
    for item in excel_rows:
        cusid = str(item.get("CUSID") or "").strip().upper()
        line = line_map.get(cusid) or {}
        inv_qty = int(inventory_map.get(cusid) or 0)
        rate = _format_allocation_rate(req.high_rate if inv_qty > 200 else req.low_rate)
        line_uid = str(line.get("LineID") or "").strip()
        row = {
            "CUSID": cusid,
            "CUSNAME": str(line.get("CUSNAME") or "").strip(),
            "LineID": line_uid,
            "LineName": str(line.get("LineName") or "").strip(),
            "AllocationQuota": item.get("AllocationQuota") or "",
            "StorQty": inv_qty,
            "Rate": str(rate or "").strip(),
            "CanSend": bool(line_uid),
        }
        row["MessagePreview"] = _render_allocation_message(header, footer, security_name, row["AllocationQuota"], row["Rate"])
        rows.append(row)
    return {
        "ok": True,
        "target_input": target,
        "security_code": security_code,
        "security_name": security_name,
        "resolved": bool(security_code),
        "inventory_scope": "customer_total_as400_storqty",
        "total_rows": len(rows),
        "sendable_count": sum(1 for r in rows if r.get("CanSend")),
        "unbound_count": sum(1 for r in rows if not r.get("CanSend")),
        "high_rate_count": sum(1 for r in rows if int(r.get("StorQty") or 0) > 200),
        "low_rate_count": sum(1 for r in rows if int(r.get("StorQty") or 0) <= 200),
        "rows": rows,
    }


def _write_allocation_batch_log(item: dict[str, Any]) -> None:
    ALLOCATION_BROADCAST_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with ALLOCATION_BROADCAST_LOG_PATH.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(item, ensure_ascii=False) + "\n")


def _validate_attachment_paths(paths: list[str]) -> list[str]:
    out: list[str] = []
    for raw in paths or []:
        text = str(raw or "").strip().strip('"')
        if not text:
            continue
        p = Path(text)
        if not p.exists() or not p.is_file():
            raise HTTPException(400, f"attachment not found: {text}")
        out.append(str(p))
    return out


def _build_preview(security: str) -> dict[str, Any]:
    resolved = _resolve_security(security)
    if not resolved.get("resolved"):
        return {
            "ok": False,
            "resolved": False,
            "ambiguous": bool(resolved.get("ambiguous")),
            "input": security,
            "candidates": resolved.get("candidates") or [],
            "message": "查無唯一標的，請改輸入更精確的代號或名稱。",
            "rows": [],
        }
    code = str(resolved.get("code") or "").strip().upper()
    holders = _fetch_as400_holders(code)
    line_map = _fetch_line_map([str(row.get("CUSID") or "") for row in holders])
    rows: list[dict[str, Any]] = []
    for row in holders:
        cusid = str(row.get("CUSID") or "").strip().upper()
        line = line_map.get(cusid) or {}
        line_uid = str(line.get("LineID") or "").strip()
        email = str(line.get("Email") or "").strip()
        rows.append({
            "CUSID": cusid,
            "CUSNAME": str(line.get("CUSNAME") or row.get("CUSNAME") or "").strip(),
            "SecurityCode": code,
            "SecurityName": str(resolved.get("name") or row.get("SecurityName") or "").strip(),
            "StorQty": row.get("StorQty") or 0,
            "ContractCount": row.get("ContractCount") or 0,
            "LineID": line_uid,
            "LineName": str(line.get("LineName") or "").strip(),
            "Email": email,
            "CanSend": bool(line_uid),
            "CanEmail": _email_is_usable(email),
        })
    return {
        "ok": True,
        "resolved": True,
        "security_input": security,
        "security_code": code,
        "security_name": str(resolved.get("name") or (rows[0].get("SecurityName") if rows else "") or "").strip(),
        "source_table": "FSPFLIB.ASPROD",
        "rows": rows,
        "total_holders": len(rows),
        "sendable_count": sum(1 for r in rows if r.get("CanSend")),
        "emailable_count": sum(1 for r in rows if r.get("CanEmail")),
        "unbound_count": sum(1 for r in rows if not r.get("CanSend")),
        "no_email_count": sum(1 for r in rows if not r.get("CanEmail")),
        "total_stor_qty": sum(int(float(str(r.get("StorQty") or 0))) for r in rows),
    }


def _build_preview_all() -> dict[str, Any]:
    holders = _fetch_as400_holders_all()
    line_map = _fetch_line_map([str(row.get("CUSID") or "") for row in holders])
    rows: list[dict[str, Any]] = []
    for row in holders:
        cusid = str(row.get("CUSID") or "").strip().upper()
        line = line_map.get(cusid) or {}
        line_uid = str(line.get("LineID") or "").strip()
        email = str(line.get("Email") or "").strip()
        rows.append({
            "CUSID": cusid,
            "CUSNAME": str(line.get("CUSNAME") or row.get("CUSNAME") or "").strip(),
            "SecurityCode": "ALL",
            "SecurityName": "全部標的",
            "StorQty": row.get("StorQty") or 0,
            "ContractCount": row.get("ContractCount") or 0,
            "LineID": line_uid,
            "LineName": str(line.get("LineName") or "").strip(),
            "Email": email,
            "CanSend": bool(line_uid),
            "CanEmail": _email_is_usable(email),
        })
    return {
        "ok": True,
        "resolved": True,
        "security_input": None,
        "security_code": "ALL",
        "security_name": "全部標的",
        "source_table": "FSPFLIB.ASPROD",
        "rows": rows,
        "total_holders": len(rows),
        "sendable_count": sum(1 for r in rows if r.get("CanSend")),
        "emailable_count": sum(1 for r in rows if r.get("CanEmail")),
        "unbound_count": sum(1 for r in rows if not r.get("CanSend")),
        "no_email_count": sum(1 for r in rows if not r.get("CanEmail")),
        "total_stor_qty": sum(int(float(str(r.get("StorQty") or 0))) for r in rows),
    }


def _build_sell_detail_preview(security: str, parsed_filter: dict[str, Any]) -> dict[str, Any]:
    resolved = _resolve_security(security)
    if not resolved.get("resolved"):
        return {
            "ok": False,
            "resolved": False,
            "ambiguous": bool(resolved.get("ambiguous")),
            "input": security,
            "candidates": resolved.get("candidates") or [],
            "message": "查無唯一標的，請改輸入更精確的代號或名稱。",
            "rows": [],
        }
    code = str(resolved.get("code") or "").strip().upper()
    sellers = _fetch_assurr_sellers(code, parsed_filter)
    line_map = _fetch_line_map([str(row.get("CUSID") or "") for row in sellers])
    holder_map = {
        str(row.get("CUSID") or "").strip().upper(): row
        for row in _fetch_as400_holders(code)
    }
    rows: list[dict[str, Any]] = []
    for row in sellers:
        cusid = str(row.get("CUSID") or "").strip().upper()
        line = line_map.get(cusid) or {}
        holder = holder_map.get(cusid) or {}
        line_uid = str(line.get("LineID") or "").strip()
        email = str(line.get("Email") or "").strip()
        rows.append({
            "CUSID": cusid,
            "CUSNAME": str(line.get("CUSNAME") or row.get("CUSNAME") or "").strip(),
            "SecurityCode": code,
            "SecurityName": str(resolved.get("name") or row.get("SecurityName") or holder.get("SecurityName") or "").strip(),
            "StorQty": holder.get("StorQty") or 0,
            "ContractCount": holder.get("ContractCount") or 0,
            "SoldQty": row.get("SoldQty") or 0,
            "SellDetailCount": row.get("SellDetailCount") or 0,
            "FirstTradeDate": row.get("FirstTradeDate") or "",
            "LastTradeDate": row.get("LastTradeDate") or "",
            "LineID": line_uid,
            "LineName": str(line.get("LineName") or "").strip(),
            "Email": email,
            "CanSend": bool(line_uid),
            "CanEmail": _email_is_usable(email),
        })
    return {
        "ok": True,
        "resolved": True,
        "security_input": security,
        "security_code": code,
        "security_name": str(resolved.get("name") or (rows[0].get("SecurityName") if rows else "") or "").strip(),
        "source_table": "FSPFLIB.ASSURR",
        "rows": rows,
        "total_holders": len(rows),
        "sendable_count": sum(1 for r in rows if r.get("CanSend")),
        "emailable_count": sum(1 for r in rows if r.get("CanEmail")),
        "unbound_count": sum(1 for r in rows if not r.get("CanSend")),
        "no_email_count": sum(1 for r in rows if not r.get("CanEmail")),
        "total_stor_qty": sum(int(float(str(r.get("StorQty") or 0))) for r in rows),
        "total_sold_qty": sum(int(float(str(r.get("SoldQty") or 0))) for r in rows),
    }


def _build_sell_detail_preview_all(parsed_filter: dict[str, Any]) -> dict[str, Any]:
    sellers = _fetch_assurr_sellers_all(parsed_filter)
    line_map = _fetch_line_map([str(row.get("CUSID") or "") for row in sellers])
    holder_map = {
        str(row.get("CUSID") or "").strip().upper(): row
        for row in _fetch_as400_holders_all()
    }
    rows: list[dict[str, Any]] = []
    for row in sellers:
        cusid = str(row.get("CUSID") or "").strip().upper()
        line = line_map.get(cusid) or {}
        holder = holder_map.get(cusid) or {}
        line_uid = str(line.get("LineID") or "").strip()
        email = str(line.get("Email") or "").strip()
        rows.append({
            "CUSID": cusid,
            "CUSNAME": str(line.get("CUSNAME") or row.get("CUSNAME") or "").strip(),
            "SecurityCode": "ALL",
            "SecurityName": "全部標的",
            "StorQty": holder.get("StorQty") or 0,
            "ContractCount": holder.get("ContractCount") or 0,
            "SoldQty": row.get("SoldQty") or 0,
            "SellDetailCount": row.get("SellDetailCount") or 0,
            "FirstTradeDate": row.get("FirstTradeDate") or "",
            "LastTradeDate": row.get("LastTradeDate") or "",
            "LineID": line_uid,
            "LineName": str(line.get("LineName") or "").strip(),
            "Email": email,
            "CanSend": bool(line_uid),
            "CanEmail": _email_is_usable(email),
        })
    return {
        "ok": True,
        "resolved": True,
        "security_input": None,
        "security_code": "ALL",
        "security_name": "全部標的",
        "source_table": "FSPFLIB.ASSURR",
        "rows": rows,
        "total_holders": len(rows),
        "sendable_count": sum(1 for r in rows if r.get("CanSend")),
        "emailable_count": sum(1 for r in rows if r.get("CanEmail")),
        "unbound_count": sum(1 for r in rows if not r.get("CanSend")),
        "no_email_count": sum(1 for r in rows if not r.get("CanEmail")),
        "total_stor_qty": sum(int(float(str(r.get("StorQty") or 0))) for r in rows),
        "total_sold_qty": sum(int(float(str(r.get("SoldQty") or 0))) for r in rows),
    }


def _build_maturity_preview(security: str | None, months: int) -> dict[str, Any]:
    today = datetime.now().date()
    end = _add_months(today, months)
    resolved: dict[str, Any] | None = None
    code: str | None = None
    if security:
        resolved = _resolve_security(security)
        if not resolved.get("resolved"):
            return {
                "ok": False,
                "resolved": False,
                "ambiguous": bool(resolved.get("ambiguous")),
                "input": security,
                "candidates": resolved.get("candidates") or [],
                "message": "查無唯一標的，請改輸入更精確的代號或名稱。",
                "rows": [],
            }
        code = str(resolved.get("code") or "").strip().upper()
    holders = _fetch_as400_maturing_holders(code, _as400_date(today), _as400_date(end))
    line_map = _fetch_line_map([str(row.get("CUSID") or "") for row in holders])
    rows: list[dict[str, Any]] = []
    for row in holders:
        cusid = str(row.get("CUSID") or "").strip().upper()
        line = line_map.get(cusid) or {}
        line_uid = str(line.get("LineID") or "").strip()
        email = str(line.get("Email") or "").strip()
        rows.append({
            "CUSID": cusid,
            "CUSNAME": str(line.get("CUSNAME") or row.get("CUSNAME") or "").strip(),
            "SecurityCode": code or "ALL",
            "SecurityName": str((resolved or {}).get("name") or row.get("SecurityName") or ("全部標的" if not code else "")).strip(),
            "StorQty": row.get("StorQty") or 0,
            "ContractCount": row.get("ContractCount") or 0,
            "MaturingSecurityCount": row.get("MaturingSecurityCount") or 0,
            "MaturityDate": row.get("MaturityDate") or "",
            "LineID": line_uid,
            "LineName": str(line.get("LineName") or "").strip(),
            "Email": email,
            "CanSend": bool(line_uid),
            "CanEmail": _email_is_usable(email),
        })
    return {
        "ok": True,
        "resolved": True,
        "security_input": security,
        "security_code": code or "ALL",
        "security_name": str((resolved or {}).get("name") or (rows[0].get("SecurityName") if rows else "") or ("全部標的" if not code else "")).strip(),
        "source_table": "FSPFLIB.ASPROD",
        "source_filter": f"TXTYPE='ASO' AND OPTEXDT BETWEEN {_as400_date(today)} AND {_as400_date(end)}",
        "rows": rows,
        "total_holders": len(rows),
        "sendable_count": sum(1 for r in rows if r.get("CanSend")),
        "emailable_count": sum(1 for r in rows if r.get("CanEmail")),
        "unbound_count": sum(1 for r in rows if not r.get("CanSend")),
        "no_email_count": sum(1 for r in rows if not r.get("CanEmail")),
        "total_stor_qty": sum(int(float(str(r.get("StorQty") or 0))) for r in rows),
        "maturity_date_from": today.isoformat(),
        "maturity_date_to": end.isoformat(),
    }


def _render_message(base: str, row: dict[str, Any], include_inventory_qty: bool) -> str:
    text = (base or "").strip()
    if include_inventory_qty:
        text = f"{text}\n\n您目前此標的庫存張數：{row.get('StorQty') or 0} 張" if text else f"您目前此標的庫存張數：{row.get('StorQty') or 0} 張"
    return text




AI_FILTER_PROMPT_VERSION = "broadcast_filter_v2"
AI_FILTER_SYSTEM = """
你是 CBAS Admin 的安全條件解析器。使用者會用中文自然語言描述要篩選的客戶名單。
你的工作只有把語句轉成 JSON 條件，不可以自行編 SQL，不可以新增資料，不可以發送 LINE/Email。
你不知道也不需要知道 AS400 欄位名稱；後端會自行將 JSON 條件對應到資料庫。

請只輸出 JSON object，schema 如下，所有欄位都要輸出，不得新增欄位：
{
  "security": "標的代號或名稱；沒有指定標的時填 null",
  "channel": "line|email|both|null",
  "min_inventory_qty": null,
  "max_inventory_qty": null,
  "sold_qty": null,
  "min_sold_qty": null,
  "max_sold_qty": null,
  "trade_date_before": "YYYY-MM-DD 或 null",
  "trade_date_after": "YYYY-MM-DD 或 null",
  "trade_date_from": "YYYY-MM-DD 或 null",
  "trade_date_to": "YYYY-MM-DD 或 null",
  "require_line_uid": false,
  "require_email": false,
  "name_contains": null,
  "cusid_contains": null,
  "needs_clarification": false,
  "clarification": null
}

規則：
- channel=line 表示要可 LINE 推播，require_line_uid=true。
- channel=email 表示要可寄 Email，require_email=true。
- channel=both 表示同時要有 LineID 與 Email。
- 「庫存大於/超過/至少/以上 N 張」=> min_inventory_qty=N。
- 「庫存小於/不超過/以下 N 張」=> max_inventory_qty=N。
- 「賣出 N 張」=> sold_qty=N。
- 「賣出 N 張以上/至少 N 張」=> min_sold_qty=N。
- 「賣出 N 張以下/不超過 N 張」=> max_sold_qty=N。
- ASSURR 是賣出明細；交易日期只代表 ASSURR 的 DUEDATE，但你不可輸出 DUEDATE 或任何 AS400 欄位名稱。
- 「交易日期在 4/14 前」=> trade_date_before=目前年度的 YYYY-04-14。
- 「4/1 到 4/14 有交易」=> trade_date_from=YYYY-04-01, trade_date_to=YYYY-04-14。
- 「4月賣出」且未指定年份 => trade_date_from=目前年度的 YYYY-04-01, trade_date_to=目前年度的 YYYY-04-30。
- 日期一律輸出西元 YYYY-MM-DD；如果使用者沒指定年份，使用訊息提供的 this_year/目前年度。
- 若使用者同時說日期與庫存/持有，例如「3月之前總庫存超過300張」，請同時填交易日期條件與 min_inventory_qty/max_inventory_qty；不要要求澄清。
- 只輸出 JSON，不要 markdown，不要 code block。
"""


def _extract_json_object(text: str) -> dict[str, Any]:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I | re.S).strip()
    try:
        return json.loads(raw)
    except Exception:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def _coerce_ai_filter(data: dict[str, Any], original_text: str) -> dict[str, Any]:
    def _num_or_none(key: str) -> int | None:
        raw = data.get(key)
        if raw is None:
            return None
        if isinstance(raw, str) and not raw.strip():
            return None
        try:
            value = int(float(str(raw).strip()))
        except Exception:
            return None
        return value if value > 0 else None

    def _text_or_none(key: str, *, upper: bool = False) -> str | None:
        raw = data.get(key)
        if raw is None:
            return None
        text = str(raw).strip()
        if not text or text.lower() in {"null", "none"}:
            return None
        return text.upper() if upper else text

    def _date_or_none(key: str) -> str | None:
        raw = str(data.get(key) or "").strip()
        return raw if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw) else None

    channel_raw = str(data.get("channel") or "").strip().lower()
    channel = channel_raw if channel_raw in {"line", "email", "both"} else None
    out = {
        "security": _text_or_none("security"),
        "channel": channel,
        "min_inventory_qty": _num_or_none("min_inventory_qty"),
        "max_inventory_qty": _num_or_none("max_inventory_qty"),
        "sold_qty": _num_or_none("sold_qty"),
        "min_sold_qty": _num_or_none("min_sold_qty"),
        "max_sold_qty": _num_or_none("max_sold_qty"),
        "trade_date_before": _date_or_none("trade_date_before"),
        "trade_date_after": _date_or_none("trade_date_after"),
        "trade_date_from": _date_or_none("trade_date_from"),
        "trade_date_to": _date_or_none("trade_date_to"),
        "require_line_uid": bool(data.get("require_line_uid")),
        "require_email": bool(data.get("require_email")),
        "name_contains": _text_or_none("name_contains"),
        "cusid_contains": _text_or_none("cusid_contains", upper=True),
        "needs_clarification": bool(data.get("needs_clarification")),
        "clarification": _text_or_none("clarification"),
    }
    if channel in {"line", "both"}:
        out["require_line_uid"] = True
    if channel in {"email", "both"}:
        out["require_email"] = True

    text = original_text or ""
    this_year = settings.this_year or settings.broadcast_filter_current_year or datetime.now().year

    inventory_range_match = re.search(
        r"(?:總庫存|庫存|持有|目前持有)\s*(?:介於|在)?\s*(\d+(?:\.\d+)?)\s*(?:~|～|-|至|到)\s*(\d+(?:\.\d+)?)\s*張?\s*(?:之間|間)?",
        text,
    )
    if inventory_range_match:
        low = int(float(inventory_range_match.group(1)))
        high = int(float(inventory_range_match.group(2)))
        out["min_inventory_qty"] = min(low, high)
        out["max_inventory_qty"] = max(low, high)

    inventory_match = re.search(
        r"(?:總庫存|庫存|持有|目前持有)\s*(?:(超過|大於|以上|至少|不少於|小於|低於|以下|以內|不超過)\s*)?(\d+(?:\.\d+)?)\s*張\s*(以上|至少|不少於|以下|以內|不超過)?",
        text,
    )
    if inventory_match and not any(out.get(k) for k in ("min_inventory_qty", "max_inventory_qty")):
        qty = int(float(inventory_match.group(2)))
        qualifier = inventory_match.group(1) or inventory_match.group(3) or ""
        if qualifier in {"小於", "低於", "以下", "以內", "不超過"}:
            out["max_inventory_qty"] = qty
        else:
            out["min_inventory_qty"] = qty

    month_before_match = re.search(r"(\d{1,2})\s*月\s*(?:前|之前|以前)", text)
    if month_before_match and not any(out.get(k) for k in ("trade_date_from", "trade_date_to")):
        month = int(month_before_match.group(1))
        if 1 <= month <= 12:
            last_day = monthrange(this_year, month)[1]
            out["trade_date_before"] = f"{this_year:04d}-{month:02d}-{last_day:02d}"

    sell_match = re.search(
        r"(?:賣出|售出|賣了|有賣出)\s*(?:(超過|以上|至少|不少於|以下|以內|不超過)\s*)?(\d+(?:\.\d+)?)\s*張\s*(以上|至少|不少於|以下|以內|不超過)?",
        text,
    )
    if sell_match and not any(out.get(k) for k in ("sold_qty", "min_sold_qty", "max_sold_qty")):
        qty = int(float(sell_match.group(2)))
        qualifier = sell_match.group(1) or sell_match.group(3) or ""
        if qualifier in {"超過", "以上", "至少", "不少於"}:
            out["min_sold_qty"] = qty
        elif qualifier in {"以下", "以內", "不超過"}:
            out["max_sold_qty"] = qty
        else:
            out["sold_qty"] = qty
        if out["security"]:
            out["needs_clarification"] = False
            out["clarification"] = None
    if out["security"] and any(
        out.get(k)
        for k in (
            "min_inventory_qty",
            "max_inventory_qty",
            "sold_qty",
            "min_sold_qty",
            "max_sold_qty",
            "trade_date_before",
            "trade_date_after",
            "trade_date_from",
            "trade_date_to",
            "require_line_uid",
            "require_email",
            "name_contains",
            "cusid_contains",
        )
    ):
        out["needs_clarification"] = False
        out["clarification"] = None
    if not out["security"] and not _has_any_filter_condition(out):
        out["needs_clarification"] = True
        out["clarification"] = out["clarification"] or "請補充篩選條件，例如：總庫存超過 300 張，或 3 月之前有交易。"
    elif not out["security"]:
        out["needs_clarification"] = False
        out["clarification"] = None
    return out


def _deterministic_ai_filter(text: str) -> dict[str, Any]:
    """Best-effort local parser used when the external LLM provider is unavailable.

    It intentionally only covers safe, business-facing filters that are also
    enforced by the normalizer. If it cannot find a usable condition, it returns
    a clarification payload instead of guessing.
    """
    return _coerce_ai_filter({}, text)


async def _parse_ai_filter(text: str) -> dict[str, Any]:
    started = time.perf_counter()
    provider = (settings.broadcast_filter_llm_provider or "openai").strip().lower()
    current_year = settings.this_year or settings.broadcast_filter_current_year or datetime.now().year
    input_data = {"provider": provider, "system": AI_FILTER_SYSTEM, "user": text, "this_year": current_year}
    model_name = settings.openai_classifier_model
    try:
        if provider == "copilot_studio":
            model_name = "copilot_studio:CBAS Broadcast Filter Parser"
            raw_data = await copilot_studio.parse_broadcast_filter(text, current_year=current_year)
            parsed = _coerce_ai_filter(raw_data, text)
        elif provider == "openai":
            resp = await openai_client.chat(
                model=settings.openai_classifier_model,
                messages=[
                    {"role": "system", "content": AI_FILTER_SYSTEM},
                    {"role": "user", "content": f"this_year：{current_year}\n目前年度：{current_year}\n使用者條件：{text}"},
                ],
                temperature=0,
                response_format={"type": "json_object"},
            )
            raw = resp["choices"][0]["message"].get("content") or "{}"
            parsed = _coerce_ai_filter(_extract_json_object(raw), text)
        else:
            raise RuntimeError(f"Unsupported BROADCAST_FILTER_LLM_PROVIDER: {provider}")
        await llm_run.insert(
            purpose="broadcast_filter_parse",
            model=model_name,
            prompt_version=AI_FILTER_PROMPT_VERSION,
            input_data=input_data,
            output_data=parsed,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
        return parsed
    except Exception as exc:
        fallback = _deterministic_ai_filter(text) if provider == "copilot_studio" else None
        if fallback and not fallback.get("needs_clarification"):
            await llm_run.insert(
                purpose="broadcast_filter_parse",
                model=f"{model_name}+deterministic_fallback",
                prompt_version=AI_FILTER_PROMPT_VERSION,
                input_data=input_data,
                output_data={"provider_error": str(exc), "fallback": fallback},
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
            return fallback
        await llm_run.insert(
            purpose="broadcast_filter_parse",
            model=model_name,
            prompt_version=AI_FILTER_PROMPT_VERSION,
            input_data=input_data,
            error=str(exc),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
        raise HTTPException(502, f"AI 條件解析失敗：{exc}")


def _row_matches_ai_filter(row: dict[str, Any], f: dict[str, Any]) -> bool:
    qty = int(float(str(row.get("StorQty") or 0)))
    if f.get("min_inventory_qty") and qty < int(f["min_inventory_qty"]):
        return False
    if f.get("max_inventory_qty") and qty > int(f["max_inventory_qty"]):
        return False
    if f.get("require_line_uid") and not row.get("CanSend"):
        return False
    if f.get("require_email") and not row.get("CanEmail"):
        return False
    if f.get("name_contains") and str(f["name_contains"]) not in str(row.get("CUSNAME") or ""):
        return False
    if f.get("cusid_contains") and str(f["cusid_contains"]).upper() not in str(row.get("CUSID") or "").upper():
        return False
    return True


def _build_email_preview(security: str) -> dict[str, Any]:
    data = _build_preview(security)
    if not data.get("ok"):
        return data
    data["channel"] = "email"
    data["sendable_count"] = int(data.get("emailable_count") or 0)
    data["no_email_count"] = sum(1 for r in data.get("rows", []) if not r.get("CanEmail"))
    return data


def _send_email_blocking(to_email: str, subject: str, body: str, attachments: list[str]) -> str:
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587") or "587")
    smtp_tls = os.getenv("SMTP_TLS", "true").strip().lower() not in {"0", "false", "no", "off"}
    if smtp_host:
        if not smtp_from:
            raise RuntimeError("SMTP_FROM/SMTP_USER is required when SMTP_HOST is set")
        msg = EmailMessage()
        msg["From"] = smtp_from
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)
        for item in attachments:
            path = Path(item)
            msg.add_attachment(path.read_bytes(), maintype="application", subtype="octet-stream", filename=path.name)
        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as smtp:
            if smtp_tls:
                smtp.starttls()
            if smtp_user:
                smtp.login(smtp_user, smtp_password)
            smtp.send_message(msg)
        return "smtp"

    # Fallback for the Windows operator machine: use the configured Outlook profile.
    try:
        import pythoncom  # type: ignore
        import win32com.client  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on Windows runtime
        raise RuntimeError("SMTP_HOST is not configured and Outlook COM is unavailable") from exc
    pythoncom.CoInitialize()
    try:
        outlook = win32com.client.Dispatch("Outlook.Application")
        mail = outlook.CreateItem(0)
        mail.To = to_email
        mail.Subject = subject
        mail.Body = body
        for item in attachments:
            mail.Attachments.Add(str(Path(item)))
        mail.Send()
        return "outlook"
    finally:
        pythoncom.CoUninitialize()


def _write_batch_log(item: dict[str, Any]) -> None:
    BROADCAST_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with BROADCAST_LOG_PATH.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(item, ensure_ascii=False) + "\n")


def _write_email_batch_log(item: dict[str, Any]) -> None:
    EMAIL_BROADCAST_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with EMAIL_BROADCAST_LOG_PATH.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(item, ensure_ascii=False) + "\n")


@router.post("/preview")
async def preview(req: BroadcastPreviewReq):
    if not (req.security or "").strip():
        raise HTTPException(400, "security is required")
    return await db_as400.run_blocking(_build_preview, req.security)


@router.post("/email/preview")
async def email_preview(req: BroadcastPreviewReq):
    if not (req.security or "").strip():
        raise HTTPException(400, "security is required")
    return await db_as400.run_blocking(_build_email_preview, req.security)


@router.post("/send")
async def send(req: BroadcastSendReq):
    security = (req.security or "").strip()
    ai_filter_text = (req.ai_filter_text or "").strip()
    message = (req.message or "").strip()
    if not security and not ai_filter_text:
        raise HTTPException(400, "security or ai_filter_text is required")
    if not message and not req.include_inventory_qty:
        raise HTTPException(400, "message is required")
    if ai_filter_text:
        preview_data = await _build_ai_filter_response(ai_filter_text)
        if not preview_data.get("ok"):
            raise HTTPException(400, preview_data.get("reply") or "AI filter did not resolve recipients")
    else:
        preview_data = await db_as400.run_blocking(_build_preview, security)
        if not preview_data.get("ok"):
            raise HTTPException(400, preview_data.get("message") or "security not resolved")
    selected = {str(c or "").strip().upper() for c in (req.recipients or []) if str(c or "").strip()}
    rows = [r for r in preview_data.get("rows", []) if r.get("CanSend")]
    if selected:
        rows = [r for r in rows if str(r.get("CUSID") or "").strip().upper() in selected]
    if not rows:
        raise HTTPException(400, "no sendable recipients")

    batch_id = uuid4().hex[:12]
    results: list[dict[str, Any]] = []
    success = 0
    failed = 0
    for row in rows:
        rendered = _render_message(message, row, req.include_inventory_qty)
        try:
            await line_client.push_text(str(row.get("LineID") or ""), rendered)
            status = "sent"
            error = ""
            success += 1
        except Exception as exc:
            status = "failed"
            error = f"{exc.__class__.__name__}: {exc}"
            failed += 1
        results.append({
            "CUSID": row.get("CUSID"),
            "CUSNAME": row.get("CUSNAME"),
            "LineID": row.get("LineID"),
            "StorQty": row.get("StorQty"),
            "status": status,
            "error": error,
        })
    await db_as400.run_blocking(_write_batch_log, {
        "batch_id": batch_id,
        "sent_at": datetime.now().isoformat(timespec="seconds"),
        "security_code": preview_data.get("security_code"),
        "security_name": preview_data.get("security_name"),
        "source_table": preview_data.get("source_table"),
        "source_filter": preview_data.get("source_filter"),
        "ai_filter_text": ai_filter_text or None,
        "message": message,
        "include_inventory_qty": req.include_inventory_qty,
        "recipients": [
            {"CUSID": r.get("CUSID"), "CUSNAME": r.get("CUSNAME"), "LineID": r.get("LineID"), "StorQty": r.get("StorQty"), "status": r.get("status")}
            for r in results
        ],
    })
    return {
        "ok": failed == 0,
        "batch_id": batch_id,
        "security_code": preview_data.get("security_code"),
        "security_name": preview_data.get("security_name"),
        "success": success,
        "failed": failed,
        "skipped_unbound": int(preview_data.get("unbound_count") or 0),
        "results": results,
        "log_path": str(BROADCAST_LOG_PATH),
    }


async def _build_ai_filter_response(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if not text:
        raise HTTPException(400, "text is required")
    parsed = await _parse_ai_filter(text)
    top_inventory_query = _is_top_inventory_query(text)
    maturity_query = _is_maturity_query(text)
    if top_inventory_query:
        parsed["needs_clarification"] = False
        parsed["clarification"] = None
        parsed["trade_date_before"] = None
        parsed["trade_date_after"] = None
        parsed["trade_date_from"] = None
        parsed["trade_date_to"] = None
        parsed["sold_qty"] = None
        parsed["min_sold_qty"] = None
        parsed["max_sold_qty"] = None
    if maturity_query:
        parsed["needs_clarification"] = False
        parsed["clarification"] = None
        parsed["trade_date_before"] = None
        parsed["trade_date_after"] = None
        parsed["trade_date_from"] = None
        parsed["trade_date_to"] = None
        parsed["sold_qty"] = None
        parsed["min_sold_qty"] = None
        parsed["max_sold_qty"] = None
    if parsed.get("needs_clarification"):
        return {
            "ok": False,
            "needs_clarification": True,
            "reply": parsed.get("clarification") or "請補充標的或篩選條件。",
            "parsed": parsed,
            "rows": [],
        }
    source_uses_sell_details = _has_sell_detail_filter(parsed)
    has_security = bool(parsed.get("security"))
    if maturity_query:
        preview_data = await db_as400.run_blocking(_build_maturity_preview, parsed.get("security"), _maturity_months(text))
    elif source_uses_sell_details and has_security:
        preview_data = await db_as400.run_blocking(_build_sell_detail_preview, parsed["security"], parsed)
    elif source_uses_sell_details:
        preview_data = await db_as400.run_blocking(_build_sell_detail_preview_all, parsed)
    elif has_security:
        preview_data = await db_as400.run_blocking(_build_preview, parsed["security"])
    else:
        preview_data = await db_as400.run_blocking(_build_preview_all)
    if not preview_data.get("ok"):
        return {
            "ok": False,
            "needs_clarification": True,
            "reply": preview_data.get("message") or "查無唯一標的，請改輸入更精確的代號或名稱。",
            "parsed": parsed,
            "candidates": preview_data.get("candidates") or [],
            "rows": [],
        }
    rows = [r for r in preview_data.get("rows", []) if _row_matches_ai_filter(r, parsed)]
    if top_inventory_query:
        rows = sorted(rows, key=lambda r: int(float(str(r.get("StorQty") or 0))), reverse=True)[: _top_inventory_limit(text)]
    return {
        "ok": True,
        "needs_clarification": False,
        "reply": f"已依條件篩出 {len(rows)} 筆；這只是預覽名單，尚未發送 LINE 或 Email。",
        "parsed": parsed,
        "security_code": preview_data.get("security_code"),
        "security_name": preview_data.get("security_name"),
        "source_total_holders": preview_data.get("total_holders"),
        "source_table": preview_data.get("source_table"),
        "source_filter": preview_data.get("source_filter"),
        "maturity_date_from": preview_data.get("maturity_date_from"),
        "maturity_date_to": preview_data.get("maturity_date_to"),
        "total_stor_qty": sum(int(float(str(r.get("StorQty") or 0))) for r in rows),
        "total_sold_qty": sum(int(float(str(r.get("SoldQty") or 0))) for r in rows),
        "line_sendable_count": sum(1 for r in rows if r.get("CanSend")),
        "email_sendable_count": sum(1 for r in rows if r.get("CanEmail")),
        "rows": rows,
    }


@router.post("/allocation/preview")
async def allocation_preview(req: AllocationPreviewReq):
    return await db_as400.run_blocking(_build_allocation_preview, req)


@router.post("/allocation/send")
async def allocation_send(req: AllocationSendReq):
    preview_data = await db_as400.run_blocking(_build_allocation_preview, req)
    selected = {str(c or "").strip().upper() for c in (req.recipients or []) if str(c or "").strip()}
    rows = [r for r in preview_data.get("rows", []) if r.get("CanSend")]
    if selected:
        rows = [r for r in rows if str(r.get("CUSID") or "").strip().upper() in selected]
    if not rows:
        raise HTTPException(400, "no sendable recipients")
    batch_id = uuid4().hex[:12]
    results: list[dict[str, Any]] = []
    success = 0
    failed = 0
    for row in rows:
        rendered = str(row.get("MessagePreview") or "").strip()
        try:
            await line_client.push_text(str(row.get("LineID") or ""), rendered)
            status = "sent"
            error = ""
            success += 1
        except Exception as exc:
            status = "failed"
            error = f"{exc.__class__.__name__}: {exc}"
            failed += 1
        results.append({
            "CUSID": row.get("CUSID"),
            "CUSNAME": row.get("CUSNAME"),
            "LineID": row.get("LineID"),
            "AllocationQuota": row.get("AllocationQuota"),
            "StorQty": row.get("StorQty"),
            "Rate": row.get("Rate"),
            "status": status,
            "error": error,
        })
    await db_as400.run_blocking(_write_allocation_batch_log, {
        "batch_id": batch_id,
        "sent_at": datetime.now().isoformat(timespec="seconds"),
        "target_input": req.target,
        "security_code": preview_data.get("security_code"),
        "security_name": preview_data.get("security_name"),
        "header": req.header or req.wording,
        "footer": req.footer,
        "high_rate": req.high_rate,
        "low_rate": req.low_rate,
        "filename": req.filename,
        "recipients": [
            {"CUSID": r.get("CUSID"), "CUSNAME": r.get("CUSNAME"), "LineID": r.get("LineID"), "AllocationQuota": r.get("AllocationQuota"), "StorQty": r.get("StorQty"), "Rate": r.get("Rate"), "status": r.get("status")}
            for r in results
        ],
    })
    return {
        "ok": failed == 0,
        "batch_id": batch_id,
        "security_code": preview_data.get("security_code"),
        "security_name": preview_data.get("security_name"),
        "success": success,
        "failed": failed,
        "skipped_unbound": int(preview_data.get("unbound_count") or 0),
        "results": results,
        "log_path": str(ALLOCATION_BROADCAST_LOG_PATH),
    }


@router.post("/ai/filter")
async def ai_filter(req: BroadcastAiFilterReq):
    return await _build_ai_filter_response(req.text)

@router.post("/email/send")
async def email_send(req: BroadcastEmailSendReq):
    security = (req.security or "").strip()
    ai_filter_text = (req.ai_filter_text or "").strip()
    subject = (req.subject or "").strip()
    body = (req.body or "").strip()
    if not security and not ai_filter_text:
        raise HTTPException(400, "security or ai_filter_text is required")
    if not subject:
        raise HTTPException(400, "subject is required")
    if not body and not req.include_inventory_qty:
        raise HTTPException(400, "body is required")
    attachments = _validate_attachment_paths(req.attachments)
    if ai_filter_text:
        preview_data = await _build_ai_filter_response(ai_filter_text)
        if not preview_data.get("ok"):
            raise HTTPException(400, preview_data.get("reply") or "AI filter did not resolve recipients")
    else:
        preview_data = await db_as400.run_blocking(_build_email_preview, security)
        if not preview_data.get("ok"):
            raise HTTPException(400, preview_data.get("message") or "security not resolved")
    selected = {str(c or "").strip().upper() for c in (req.recipients or []) if str(c or "").strip()}
    rows = [r for r in preview_data.get("rows", []) if r.get("CanEmail")]
    if selected:
        rows = [r for r in rows if str(r.get("CUSID") or "").strip().upper() in selected]
    if not rows:
        raise HTTPException(400, "no emailable recipients")

    batch_id = uuid4().hex[:12]
    results: list[dict[str, Any]] = []
    success = 0
    failed = 0
    methods: set[str] = set()
    for row in rows:
        rendered = _render_message(body, row, req.include_inventory_qty)
        try:
            method = await db_as400.run_blocking(_send_email_blocking, str(row.get("Email") or ""), subject, rendered, attachments)
            methods.add(method)
            status = "sent"
            error = ""
            success += 1
        except Exception as exc:
            status = "failed"
            error = f"{exc.__class__.__name__}: {exc}"
            failed += 1
        results.append({
            "CUSID": row.get("CUSID"),
            "CUSNAME": row.get("CUSNAME"),
            "Email": row.get("Email"),
            "StorQty": row.get("StorQty"),
            "status": status,
            "error": error,
        })
    await db_as400.run_blocking(_write_email_batch_log, {
        "batch_id": batch_id,
        "sent_at": datetime.now().isoformat(timespec="seconds"),
        "security_code": preview_data.get("security_code"),
        "security_name": preview_data.get("security_name"),
        "source_table": preview_data.get("source_table"),
        "source_filter": preview_data.get("source_filter"),
        "ai_filter_text": ai_filter_text or None,
        "subject": subject,
        "body": body,
        "include_inventory_qty": req.include_inventory_qty,
        "attachments": [Path(p).name for p in attachments],
        "recipients": [
            {"CUSID": r.get("CUSID"), "CUSNAME": r.get("CUSNAME"), "Email": r.get("Email"), "StorQty": r.get("StorQty"), "status": r.get("status")}
            for r in results
        ],
    })
    return {
        "ok": failed == 0,
        "batch_id": batch_id,
        "security_code": preview_data.get("security_code"),
        "security_name": preview_data.get("security_name"),
        "success": success,
        "failed": failed,
        "skipped_no_email": int(preview_data.get("no_email_count") or 0),
        "methods": sorted(methods),
        "results": results,
        "log_path": str(EMAIL_BROADCAST_LOG_PATH),
    }

