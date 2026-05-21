"""Repository and detection logic for CBAS 133008 / 105070 monitors."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

from cbas_linebot.features.monitors.notifier import NotifyResult, send_power_automate
from cbas_linebot.storage import db_as400, db_cbas, db_linebot
from cbas_linebot.storage.db_linebot import row_as_dict, rows_as_dicts


def _clean(v) -> str:
    return str(v or "").strip()


def _today() -> str:
    return datetime.now().strftime("%Y%m%d")


def _monitor_table_ensure() -> None:
    sql = """
    IF OBJECT_ID('dbo.MonitorNotification', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.MonitorNotification (
            ID int IDENTITY(1,1) PRIMARY KEY,
            MonitorCode varchar(20) NOT NULL,
            EventKey nvarchar(200) NOT NULL,
            TradeDate char(8) NOT NULL,
            StockCode nvarchar(30) NULL,
            StockName nvarchar(200) NULL,
            PayloadJson nvarchar(max) NULL,
            NotifyStatus varchar(20) NOT NULL DEFAULT('pending'),
            ErrorText nvarchar(1000) NULL,
            NotifiedAt datetime NULL,
            CreatedAt datetime NOT NULL DEFAULT(GETDATE())
        );
        CREATE UNIQUE INDEX UX_MonitorNotification_Event
            ON dbo.MonitorNotification(MonitorCode, EventKey, TradeDate);
    END
    """
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        conn.commit()


def ensure_monitor_table() -> None:
    _monitor_table_ensure()


def _notified_keys(monitor_code: str, trade_date: str) -> set[str]:
    _monitor_table_ensure()
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT EventKey
            FROM dbo.MonitorNotification
            WHERE MonitorCode=? AND TradeDate=? AND NotifyStatus='success'
            """,
            (monitor_code, trade_date),
        )
        return {_clean(r[0]) for r in cur.fetchall()}


def _record_notification(
    monitor_code: str,
    event_key: str,
    trade_date: str,
    stock_code: str,
    stock_name: str,
    payload_json: str,
    result: NotifyResult,
) -> None:
    _monitor_table_ensure()
    status = "success" if result.ok else "failed"
    err = "" if result.ok else (result.error or "notify failed")[:1000]
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            IF EXISTS (SELECT 1 FROM dbo.MonitorNotification WHERE MonitorCode=? AND EventKey=? AND TradeDate=?)
                UPDATE dbo.MonitorNotification
                SET StockCode=?, StockName=?, PayloadJson=?, NotifyStatus=?, ErrorText=?,
                    NotifiedAt=CASE WHEN ?='success' THEN GETDATE() ELSE NotifiedAt END
                WHERE MonitorCode=? AND EventKey=? AND TradeDate=?
            ELSE
                INSERT INTO dbo.MonitorNotification
                (MonitorCode, EventKey, TradeDate, StockCode, StockName, PayloadJson, NotifyStatus, ErrorText, NotifiedAt)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, CASE WHEN ?='success' THEN GETDATE() ELSE NULL END)
            """,
            (
                monitor_code,
                event_key,
                trade_date,
                stock_code,
                stock_name,
                payload_json,
                status,
                err,
                status,
                monitor_code,
                event_key,
                trade_date,
                monitor_code,
                event_key,
                trade_date,
                stock_code,
                stock_name,
                payload_json,
                status,
                err,
                status,
            ),
        )
        conn.commit()


def recent_notifications(limit: int = 50) -> list[dict]:
    _monitor_table_ensure()
    limit = max(1, min(int(limit), 200))
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT TOP ({limit}) ID, MonitorCode, EventKey, TradeDate, StockCode, StockName,
                   NotifyStatus, ErrorText, NotifiedAt, CreatedAt
            FROM dbo.MonitorNotification
            ORDER BY ID DESC
            """
        )
        return rows_as_dicts(cur)


def detect_105070() -> list[dict]:
    """Detect current 105070 rows from legacy CBAS RPT_Monitor."""
    with db_cbas.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT DISTINCT 商品代碼 AS StockCode, 商品名稱 AS StockName
            FROM dbo.RPT_Monitor
            WHERE 委託狀態 LIKE '%[[]105070]%'
            ORDER BY 商品代碼
            """
        )
        return [{"StockCode": _clean(r[0]), "StockName": _clean(r[1])} for r in cur.fetchall()]


def _fetch_cbasprod_by_stkids(stkids: list[str]) -> list[dict]:
    if not stkids:
        return []
    placeholders = ",".join("?" for _ in stkids)
    sql = f"""
        SELECT STKID, PRTYPE, STOQTY
        FROM FSPFLIB.CBASPROD
        WHERE STKID IN ({placeholders})
    """
    with db_as400.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, tuple(stkids))
        return [
            {"STKID": _clean(r[0]), "PRTYPE": _clean(r[1]), "STOQTY": int(float(r[2] or 0))}
            for r in cur.fetchall()
        ]


def detect_133008() -> list[dict]:
    """Detect current 133008 stocks and matching CBASPROD inventory context."""
    with db_cbas.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT DISTINCT 商品代碼 AS StockCode, 商品名稱 AS StockName
            FROM dbo.RPT_Monitor
            WHERE 委託狀態 LIKE '%[[]133008]%'
            ORDER BY 商品代碼
            """
        )
        monitor_rows = [{"StockCode": _clean(r[0]), "StockName": _clean(r[1])} for r in cur.fetchall()]
    by_code = {r["StockCode"]: r for r in monitor_rows if r.get("StockCode")}
    prod_rows = _fetch_cbasprod_by_stkids(list(by_code))

    grouped: dict[str, dict] = {}
    for row in prod_rows:
        code = row["STKID"]
        item = grouped.setdefault(
            code,
            {
                "StockCode": code,
                "StockName": by_code.get(code, {}).get("StockName", ""),
                "CLNQty": 0,
                "ASWQty": 0,
                "TotalQty": 0,
                "TransferLines": [],
            },
        )
        qty = int(row.get("STOQTY") or 0)
        if row.get("PRTYPE") == "CLN":
            item["CLNQty"] += qty
        elif row.get("PRTYPE") == "ASW":
            item["ASWQty"] += qty

    out = []
    for code, item in grouped.items():
        cln = int(item["CLNQty"]) * 1000
        asw = int(item["ASWQty"]) * 1000
        total = cln + asw
        if total <= 0:
            continue
        lines = []
        if cln > 0:
            lines.append(f"3,585T-8888881-923,{code},{cln}")
        lines.append(f"4,585T-8888881-751,{code},{total}")
        item["CLNTransferQty"] = cln
        item["ASWTransferQty"] = asw
        item["TotalTransferQty"] = total
        item["TransferLines"] = lines
        out.append(item)
    return sorted(out, key=lambda r: r["StockCode"])


def _event_key_for_rows(trade_date: str, rows: list[dict]) -> str:
    codes = [str(r.get("StockCode") or "").strip() for r in rows]
    codes = [c for c in codes if c]
    return f"{trade_date}:{','.join(codes)}" if codes else f"{trade_date}:none"


def _payload_for_105070(rows: list[dict], trade_date: str | None = None) -> dict:
    trade_date = trade_date or _today()
    stock_list = "\n".join(f"{r['StockCode']} {r.get('StockName','')}".strip() for r in rows)
    application_list = stock_list or "目前沒有新的 105070 偵測標的"
    transfer_text = (
        "⚠️ 處置股票申請開放通知\n\n"
        f"申請開放處置股票：{application_list}\n\n\n"
        "股票交易例外管理申請單將另外email\n\n"
        "後續再蓋章補上~再麻煩了!\n\n"
        "謝謝"
    )
    return {
        "monitor_code": "105070",
        "title": "⚠️ 處置股票申請開放通知",
        "stock_list": stock_list,
        "transfer_text": transfer_text,
        "event_key": _event_key_for_rows(trade_date, rows),
        "trade_date": trade_date,
        "items": rows,
        "detected_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


def _filename_for_133008(row: dict, trade_date: str) -> str:
    code = str(row.get("StockCode") or "").strip()
    cln = int(row.get("CLNTransferQty") or 0)
    asw = int(row.get("ASWTransferQty") or 0)
    if cln > 0 and asw > 0:
        suffix = "CLN_ASW"
    elif cln > 0:
        suffix = "CLN"
    elif asw > 0:
        suffix = "ASW"
    else:
        suffix = "NO_STOCK"
    return f"{trade_date}_{code}_{suffix}.txt" if code else f"{trade_date}_UNKNOWN_{suffix}.txt"


def _file_names_for_133008(row: dict, trade_date: str) -> str:
    code = str(row.get("StockCode") or "").strip()
    if not code:
        return ""
    return _filename_for_133008(row, trade_date)


def _default_outlook_sender(filename: str, attachment_path: str, subject: str, body: str, recipients: str) -> None:
    """Send one 133008 attachment through local Outlook COM. Import COM lazily for test/Linux safety."""
    import win32com.client  # type: ignore[import-not-found]

    outlook = win32com.client.Dispatch("Outlook.Application")
    mail = outlook.CreateItem(0)
    mail.To = recipients
    mail.Subject = subject
    mail.Body = body
    mail.Attachments.Add(attachment_path)
    mail.Send()


def send_133008_email_files(
    rows: list[dict],
    trade_date: str,
    output_dir: str | None = None,
    sender: Callable[[str, str, str, str, str], None] | None = None,
) -> list[dict]:
    """Write legacy 133008 transfer txt files and send them by Outlook email.

    This restores the old ON_THE_WAY_133008 behavior inside the LineBot scheduler.
    The function is only called from check_monitor() when notify=True and dry_run=False.
    """
    from cbas_linebot.core.config import settings

    out_dir = Path(output_dir or settings.monitor_133008_output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    send = sender or _default_outlook_sender
    recipients = settings.monitor_133008_email_recipients
    subject = f"CBAS_提解_在途庫存新增_{trade_date}"
    results: list[dict] = []

    for row in rows:
        code = str(row.get("StockCode") or "").strip()
        filename = _filename_for_133008(row, trade_date)
        path = out_dir / filename
        transfer_lines = [str(x) for x in (row.get("TransferLines") or []) if str(x).strip()]
        if not code or not transfer_lines:
            results.append({
                "ok": False,
                "stock_code": code,
                "filename": filename,
                "path": str(path),
                "error": "missing stock code or transfer lines",
            })
            continue
        try:
            path.write_text("\n".join(transfer_lines), encoding="utf-8")
            send(
                filename,
                str(path),
                subject,
                f"請查收附件: {filename}",
                recipients,
            )
            results.append({"ok": True, "stock_code": code, "filename": filename, "path": str(path), "error": ""})
        except Exception as exc:
            results.append({"ok": False, "stock_code": code, "filename": filename, "path": str(path), "error": str(exc)[:500]})
    return results


def _format_133008_item(row: dict, trade_date: str) -> str:
    cln = int(row.get("CLNTransferQty") or 0)
    asw = int(row.get("ASWTransferQty") or 0)
    total = int(row.get("TotalTransferQty") or (cln + asw))
    return (
        "CBAS 在途庫存新增通知\n"
        f"商品代碼: {row.get('StockCode', '')}\n"
        f"CLN: {cln}\n"
        f"ASW: {asw}\n"
        f"合計: {total}\n"
        f"檔案: {_file_names_for_133008(row, trade_date)}"
    )


def _payload_for_133008(rows: list[dict], trade_date: str | None = None) -> dict:
    trade_date = trade_date or _today()
    stock_list = "\n".join(
        f"{r['StockCode']} CLN={int(r.get('CLNTransferQty') or 0)} ASW={int(r.get('ASWTransferQty') or 0)} 合計={int(r.get('TotalTransferQty') or 0)}"
        for r in rows
    )
    transfer_text = "\n\n".join(_format_133008_item(r, trade_date) for r in rows)
    return {
        "monitor_code": "133008",
        "title": "CBAS 在途庫存新增通知",
        "stock_list": stock_list,
        "transfer_text": transfer_text or "目前沒有新的 133008 偵測標的。",
        "event_key": _event_key_for_rows(trade_date, rows),
        "trade_date": trade_date,
        "items": rows,
        "detected_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


def _valid_monitor_rows(rows: list[dict]) -> list[dict]:
    """Drop detector rows that cannot identify a concrete stock/event."""
    return [r for r in rows if str(r.get("StockCode") or "").strip()]


def check_monitor(monitor_code: str, notify: bool = False, dry_run: bool = True) -> dict:
    monitor_code = str(monitor_code).strip()
    trade_date = _today()
    if monitor_code == "105070":
        rows = _valid_monitor_rows(detect_105070())
        payload_builder = _payload_for_105070
    elif monitor_code == "133008":
        rows = _valid_monitor_rows(detect_133008())
        payload_builder = _payload_for_133008
    else:
        raise ValueError("monitor_code must be 105070 or 133008")

    notified = _notified_keys(monitor_code, trade_date)
    new_rows = [r for r in rows if f"{trade_date}:{r['StockCode']}" not in notified]
    payload = payload_builder(new_rows, trade_date) if new_rows else payload_builder([], trade_date)
    result = None
    email_results: list[dict] = []
    if notify:
        if new_rows:
            if monitor_code == "133008" and not dry_run:
                email_results = send_133008_email_files(new_rows, trade_date)
                failed_email = [r for r in email_results if not r.get("ok")]
                if failed_email:
                    result = NotifyResult(
                        ok=False,
                        configured=True,
                        error="133008 email failed before Teams send; Teams notification skipped to avoid duplicate Teams posts: "
                        + "; ".join(str(r.get("error") or "unknown") for r in failed_email[:3]),
                    )
                else:
                    result = send_power_automate(monitor_code, payload, dry_run=dry_run)
            else:
                result = send_power_automate(monitor_code, payload, dry_run=dry_run)
            import json
            payload_json = json.dumps(payload, ensure_ascii=False, default=str)
            if not dry_run:
                for row in new_rows:
                    event_key = f"{trade_date}:{row['StockCode']}"
                    _record_notification(
                        monitor_code,
                        event_key,
                        trade_date,
                        row.get("StockCode", ""),
                        row.get("StockName", ""),
                        payload_json,
                        result,
                    )
        else:
            result = NotifyResult(
                ok=False,
                dry_run=dry_run,
                configured=True,
                skipped=True,
                error=f"no detected rows for {monitor_code}; Teams notification skipped",
            )
    return {
        "monitor_code": monitor_code,
        "trade_date": trade_date,
        "detected_count": len(rows),
        "new_count": len(new_rows),
        "rows": rows,
        "new_rows": new_rows,
        "notify_requested": notify,
        "dry_run": dry_run,
        "notify_result": result.__dict__ if result else None,
        "email_results": email_results,
        "payload_preview": {k: v for k, v in payload.items() if k != "items"},
    }
