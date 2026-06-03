"""Admin FastAPI app — central control console.

Layout:
- `/`                   → static dashboard HTML
- `/api/identity/...`   → features/identity/admin.py
- `/api/orders`         → features/order/admin.py
- `/api/quota/...`      → features/quota/admin.py
- `/api/relays`         → features/settlement/admin.py
- `/api/faq/...`        → features/faq/admin.py
- `/api/{tasks, messages, llm-runs, tool-calls}` cross-cutting audit
- `/ws/dashboard`       → broadcast channel for live dashboard updates
- `/internal/notify/*`  → fire-and-forget hooks the bot calls
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from cbas_linebot.api.dashboard_state import broadcaster, unbound_ring
from cbas_linebot.core.logging import setup_logging
from cbas_linebot.features.broadcast.admin import router as broadcast_router
from cbas_linebot.features.analytics.admin import router as analytics_pnl_router
from cbas_linebot.features.faq.admin import router as faq_router
from cbas_linebot.features.identity import scheduler as identity_scheduler
from cbas_linebot.features.identity.admin import router as identity_router
from cbas_linebot.features.monitors.admin import router as monitors_router
from cbas_linebot.features.order.admin import router as order_router
from cbas_linebot.features.quota import inventory as inventory_repo
from cbas_linebot.features.quota.admin import router as quota_router
from cbas_linebot.features.settlement.admin import router as settlement_router
from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking

setup_logging()
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    identity_scheduler.start()
    log.info("Admin lifespan: scheduler started")
    try:
        yield
    finally:
        identity_scheduler.stop()
        log.info("Admin lifespan: scheduler stopped")


app = FastAPI(title="CBAS Console", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(identity_router)
app.include_router(order_router)
app.include_router(monitors_router)
app.include_router(quota_router)
app.include_router(settlement_router)
app.include_router(faq_router)
app.include_router(broadcast_router)
app.include_router(analytics_pnl_router)

DASHBOARD_HTML = (Path(__file__).parent / "templates" / "dashboard.html").read_text(
    encoding="utf-8"
)


# ---------- dashboard root ---------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    return DASHBOARD_HTML


@app.get("/health")
async def health():
    return {"status": "ok", "service": "cbas-linebot-admin",
            "source": "direct_admin_app",
            "ws_clients": broadcaster.client_count,
            "unbound_size": len(unbound_ring),
            "scheduler_next_runs": identity_scheduler.next_run_times()}


# ---------- websocket ---------------------------------------------------

@app.websocket("/ws/dashboard")
async def ws_dashboard(ws: WebSocket):
    await ws.accept()
    await broadcaster.add(ws)
    try:
        await ws.send_json({"type": "feed", "ev": "WS", "what": "connected"})
        while True:
            # We don't expect messages from the client; receive_text keeps the
            # connection alive and lets disconnects raise.
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("WS error")
    finally:
        await broadcaster.remove(ws)


# ---------- internal hooks (called by bot) ------------------------------

class NotifyReq(BaseModel):
    line_id: str = ""
    display_name: str = ""
    event: str = ""
    summary: str = ""


@app.post("/internal/notify/unbound")
async def notify_unbound(req: NotifyReq):
    """Bot calls this when an unbound LINE user sends a message."""
    if req.line_id:
        unbound_ring.touch(req.line_id, req.display_name)
        await broadcaster.broadcast({"type": "unbound"})
        await broadcaster.broadcast({
            "type": "feed", "ev": "UNBOUND",
            "what": f"{req.line_id[:16]}… {req.display_name or ''}".strip(),
        })
    return {"ok": True}


@app.post("/internal/notify/unbound/drop")
async def drop_unbound(req: NotifyReq):
    """Remove a LINE user from the in-memory unbound queue after bind/block."""
    if req.line_id:
        unbound_ring.remove(req.line_id)
        await broadcaster.broadcast({"type": "unbound"})
        await broadcaster.broadcast({
            "type": "feed", "ev": "UNBOUND-DROP",
            "what": f"{req.line_id[:16]}… removed".strip(),
        })
    return {"ok": True}


@app.post("/internal/notify/pending")
async def notify_pending(req: NotifyReq):
    await broadcaster.broadcast({"type": "pending"})
    if req.summary:
        await broadcaster.broadcast({"type": "feed", "ev": "PENDING", "what": req.summary})
    return {"ok": True}


@app.post("/internal/notify/quota")
async def notify_quota(req: NotifyReq):
    await broadcaster.broadcast({"type": "quota"})
    if req.summary:
        await broadcaster.broadcast({"type": "feed", "ev": "QUOTA", "what": req.summary})
    return {"ok": True}


@app.post("/internal/notify/feed")
async def notify_feed(req: NotifyReq):
    await broadcaster.broadcast({
        "type": "feed", "ev": req.event or "INFO", "what": req.summary or "",
    })
    return {"ok": True}


# ---------- customer inventory / quota context skeleton -----------------

@app.get("/api/customer/inventory")
async def customer_inventory(
    cusid: str = Query(default=""),
    security_code: str = Query(default=""),
):
    """Customer ASPROD inventory grouped by security code plus TCRI quota context."""
    return await inventory_repo.get_customer_inventory(cusid, security_code)


@app.get("/api/dashboard/modules")
async def dashboard_modules():
    return {
        "tabs": [
            {"key": "overview", "label": "Overview", "status": "direct"},
            {"key": "identity", "label": "LINE帳號綁定", "status": "direct"},
            {"key": "quota", "label": "額度詢問", "status": "direct"},
            {"key": "monitors", "label": "在途/處置股", "status": "direct"},
            {"key": "orders", "label": "產csv檔", "status": "direct"},
            {"key": "rag", "label": "RAG檢索學習", "status": "direct"},
            {"key": "logs", "label": "Logs", "status": "direct"},
        ]
    }



@app.get("/api/system/secrets/status")
async def secrets_status():
    keys = [
        "LINE_CHANNEL_SECRET", "LINE_CHANNEL_TOKEN", "OPENAI_API_KEY",
        "LINEBOT_DB_SERVER", "LINEBOT_DB_NAME", "LINEBOT_DB_USER",
        "CBAS_DB_SERVER", "CBAS_DB_NAME", "CBAS_DB_USER",
        "AS400_DSN", "AS400_USER", "BOT_HOST", "BOT_PORT",
        "ADMIN_HOST", "ADMIN_PORT",
    ]
    loaded = [{"key": k, "present": bool(os.getenv(k, "").strip()), "length": len(os.getenv(k, ""))} for k in keys]
    return {"loaded_keys": loaded, "missing_keys": [x["key"] for x in loaded if not x["present"]], "note": "Values are masked."}


def safe_stat(path: str) -> dict:
    p = Path(path)
    try:
        st = p.stat()
        mtime = datetime.fromtimestamp(st.st_mtime)
        return {"path": path, "exists": True, "size": st.st_size, "mtime": mtime, "age_minutes": round((datetime.now() - mtime).total_seconds() / 60, 1)}
    except Exception as exc:
        return {"path": path, "exists": False, "error": exc.__class__.__name__}


def tail_file(path: str, max_lines: int = 80) -> list[str]:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return [line.rstrip("\n") for line in f.readlines()[-max_lines:]]
    except Exception:
        return []


def latest_line_matching(lines: list[str], needles: list[str]) -> str:
    low_needles = [n.lower() for n in needles]
    for line in reversed(lines):
        low = line.lower()
        if any(n in low for n in low_needles):
            return line
    return ""


def status_from_age(age_min, warn_min: float, fail_min: float) -> str:
    if age_min is None:
        return "unknown"
    if age_min <= warn_min:
        return "ok"
    if age_min <= fail_min:
        return "stale"
    return "error"


PROCESS_MONITOR_DB = r"\\10.72.228.121\Py_Project\Process_Monitor\deploy_121\monitor.db"
LINE_PUSH_LOG = r"\\10.72.228.121\Py_Project\Line\monitor.log"
FTP_SCRIPT = r"\\10.72.232.190\Py_Project\CBAS_Web\CB_web_ftp_upload_Wayne.py"
HEATMAP_LOG = r"\\10.72.232.190\Py_Project\CBAS_Web\Heatmap\heatmap.log"
HEATMAP_HTML_DIR = r"\\10.72.232.190\cbas\OfficialWebSite\HeatMap"
CUSTOMER_POS_SCRIPT = r"\\10.72.232.190\Py_Project\CBAS_Daily_Routine\CustomerPositionsConsolidated_v2.py"
CONTROL_TABLE_SCRIPT = r"\\10.72.232.190\Py_Project\CBAS_Daily_Routine\controlTableFinal.py"


def process_monitor_latest(machine_name: str = "Trading-121") -> dict:
    if not Path(PROCESS_MONITOR_DB).exists():
        return {"ok": False, "error": "monitor.db not found", "path": PROCESS_MONITOR_DB}
    try:
        conn = sqlite3.connect(PROCESS_MONITOR_DB)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT machine_name, machine_ip, timestamp, payload FROM heartbeats WHERE machine_name = ? ORDER BY id DESC LIMIT 1",
            (machine_name,),
        ).fetchone()
        conn.close()
        if not row:
            return {"ok": False, "error": "no heartbeat", "path": PROCESS_MONITOR_DB}
        return {"ok": True, "timestamp": row["timestamp"], "payload": json.loads(row["payload"]), "path": PROCESS_MONITOR_DB}
    except Exception as exc:
        return {"ok": False, "error": f"{exc.__class__.__name__}: {exc}", "path": PROCESS_MONITOR_DB}


def find_process(payload: dict, name: str) -> dict | None:
    for proc in payload.get("processes", []) or []:
        if proc.get("name") == name:
            return proc
    return None


def script_status_from_logs(name: str, script: str, log_path: str | None = None, warn_min: int = 1440) -> dict:
    stat = safe_stat(script)
    lines = tail_file(log_path, 120) if log_path else []
    latest_error = latest_line_matching(lines, ["error", "exception", "failed", "失敗", "錯誤", "異常"])
    latest_success = latest_line_matching(lines, ["success", "finished", "completed", "上傳完成", "正常", "成功", "寄送"])
    log_stat = safe_stat(log_path) if log_path else {}
    age = log_stat.get("age_minutes") if log_stat.get("exists") else stat.get("age_minutes")
    return {
        "name": name,
        "status": status_from_age(age if isinstance(age, (int, float)) else None, warn_min, warn_min * 2),
        "script": script,
        "script_stat": stat,
        "log_path": log_path or "",
        "log_stat": log_stat,
        "last_success": latest_success,
        "latest_error": latest_error,
        "source": script,
        "next_action": "檢查 log 最新時間與錯誤；正式串接時改讀結構化 run log",
    }


@app.get("/api/system/line-push-order-fill/status")
async def line_push_status():
    hb = await run_blocking(process_monitor_latest)
    proc = find_process(hb.get("payload", {}), "0830 Line Push Noti") if hb.get("ok") else None
    lines = tail_file(LINE_PUSH_LOG, 160)
    hb_time = hb.get("timestamp")
    age_min = None
    try:
        age_min = (datetime.now() - datetime.fromisoformat(str(hb_time))).total_seconds() / 60
    except Exception:
        pass
    return {
        "name": "Line推播委託成交功能",
        "status": "ok" if proc and proc.get("running") else ("stale" if hb.get("ok") else "unknown"),
        "running": bool(proc and proc.get("running")),
        "process": proc or {},
        "last_heartbeat": hb_time,
        "heartbeat_age_minutes": round(age_min, 1) if age_min is not None else None,
        "last_success": latest_line_matching(lines, ["push", "sent", "success", "成交", "委託", "正常", "完成"]),
        "latest_error": latest_line_matching(lines, ["error", "exception", "failed", "失敗", "錯誤", "異常"]),
        "source": r"\\10.72.228.121\Py_Project\Process_Monitor\deploy_121\wrappers\wrapper_line.py -> C:\Py_Project\Line\cbas_monitor.py",
        "log_path": LINE_PUSH_LOG,
        "monitor_db": PROCESS_MONITOR_DB,
        "next_action": "若交易時段 running=false 或 heartbeat stale，檢查 121 的 Process_Monitor 視窗與 cbas_monitor.py log",
    }


@app.get("/api/system/ftp-upload/status")
async def ftp_upload_status():
    return script_status_from_logs("ftp上傳狀態", FTP_SCRIPT, None, warn_min=24 * 60)


@app.get("/api/system/heatmap/status")
async def heatmap_status():
    expected = ["CB.html", "CB(ave_q).html", "CB(transactions).html", "CB_Stock.html", "Stock.html", "Stock_Futures.html"]
    files = [safe_stat(str(Path(HEATMAP_HTML_DIR) / name)) for name in expected]
    missing = [f for f in files if not f.get("exists")]
    stale = [f for f in files if f.get("exists") and isinstance(f.get("age_minutes"), (int, float)) and f["age_minutes"] > 30]
    lines = tail_file(HEATMAP_LOG, 120)
    return {
        "name": "熱力圖上傳狀態",
        "status": "ok" if not missing and not stale else ("stale" if stale else "error"),
        "script": r"\\10.72.232.190\Py_Project\CBAS_Web\Heatmap\heatmap_launcher.py",
        "log_path": HEATMAP_LOG,
        "last_success": latest_line_matching(lines, ["HTML", "正常", "通過", "success"]),
        "latest_error": latest_line_matching(lines, ["error", "failed", "異常", "錯誤"]),
        "files": files,
        "missing_count": len(missing),
        "stale_count": len(stale),
        "source": HEATMAP_HTML_DIR,
        "next_action": "若 stale/missing，檢查 heatmap.log、DQ2、CB_Heatmap_Wayne_v2.py 是否仍在執行",
    }


@app.get("/api/system/customer-positions/status")
async def customer_positions_status():
    return script_status_from_logs("客戶部位表產+寄", CUSTOMER_POS_SCRIPT, None, warn_min=24 * 60)


@app.get("/api/system/control-table/status")
async def control_table_status():
    return script_status_from_logs("控管表產+寄", CONTROL_TABLE_SCRIPT, None, warn_min=24 * 60)


@app.get("/api/system/n8n/recent")
async def n8n_recent():
    root = Path(r"\\10.72.232.190\Claude_Code\_STARTUP\n8n")
    files = [safe_stat(str(root / name)) for name in ["wf_list.json", "tmp_exec.json", "tmp_err.json", "README.md", "start.ps1"]]
    newest = min((f.get("age_minutes") for f in files if isinstance(f.get("age_minutes"), (int, float))), default=None)
    return {
        "name": "n8n近期執行狀況",
        "status": status_from_age(newest, 24 * 60, 72 * 60),
        "root": str(root),
        "files": files,
        "last_success": "read-only file freshness check",
        "latest_error": "",
        "source": str(root),
        "next_action": "正式版建議接 n8n REST API /executions 取得最近 workflow success/error",
    }


@app.get("/api/system/linebot/status")
async def linebot_status():
    return await health()


@app.get("/api/system/admin/status")
async def admin_status():
    return {"name": "Admin Board狀態", "status": "ok", "service": "cbas-linebot-admin", "source": "direct_admin_app", "next_action": "Direct canonical Admin runtime on port 8002"}


@app.get("/api/system/overview-watch")
async def overview_watch():
    statuses = await asyncio.gather(
        line_push_status(),
        n8n_recent(),
        ftp_upload_status(),
        heatmap_status(),
        customer_positions_status(),
        control_table_status(),
        health(),
        admin_status(),
        return_exceptions=True,
    )
    rows = []
    for item in statuses:
        if isinstance(item, Exception):
            rows.append({"name": "overview item", "status": "error", "latest_error": f"{item.__class__.__name__}: {item}", "source": "direct_admin_app", "next_action": "檢查 endpoint exception"})
        elif isinstance(item, dict) and "service" in item:
            rows.append({"name": "LineBot / Admin Health", "status": item.get("status", "unknown"), "last_success": item.get("service", ""), "latest_error": "", "source": item.get("source", "direct_admin_app"), "next_action": "Direct Admin health"})
        else:
            rows.append(item)
    return {"rows": rows, "count": len(rows), "source": "direct_admin_app"}


# ---------- cross-cutting audit ----------------------------------------

def _query(sql: str, params: tuple = ()) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return rows_as_dicts(cur)


@app.get("/api/tasks")
async def list_tasks(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
):
    if status:
        sql = (
            f"SELECT TOP ({int(limit)}) TaskID, LineID, CUSID, TaskType, Status, "
            "Summary, LastUserText, LastBotText, UpdatedAt "
            "FROM dbo.Task WHERE Status = ? ORDER BY UpdatedAt DESC"
        )
        return await run_blocking(_query, sql, (status,))
    sql = (
        f"SELECT TOP ({int(limit)}) TaskID, LineID, CUSID, TaskType, Status, "
        "Summary, LastUserText, LastBotText, UpdatedAt "
        "FROM dbo.Task ORDER BY UpdatedAt DESC"
    )
    return await run_blocking(_query, sql)


@app.get("/api/tasks/{task_id}/messages")
async def task_messages(task_id: int):
    sql = (
        "SELECT MessageID, Role, Content, ToolName, ToolArgsJson, "
        "ToolResultJson, CreatedAt "
        "FROM dbo.MessageLog WHERE TaskID = ? ORDER BY CreatedAt"
    )
    return await run_blocking(_query, sql, (task_id,))


@app.get("/api/messages")
async def list_messages(
    line_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
):
    if line_id:
        sql = (
            f"SELECT TOP ({int(limit)}) MessageID, LineID, CUSID, Role, Content, "
            "ToolName, TaskID, CreatedAt "
            "FROM dbo.MessageLog WHERE LineID = ? ORDER BY CreatedAt DESC"
        )
        return await run_blocking(_query, sql, (line_id,))
    sql = (
        f"SELECT TOP ({int(limit)}) MessageID, LineID, CUSID, Role, Content, "
        "ToolName, TaskID, CreatedAt "
        "FROM dbo.MessageLog ORDER BY CreatedAt DESC"
    )
    return await run_blocking(_query, sql)


@app.get("/api/llm-runs")
async def list_llm_runs(line_id: str | None = None, limit: int = 50):
    if line_id:
        sql = (
            f"SELECT TOP ({int(limit)}) RunID, LineID, Purpose, Model, "
            "TokensIn, TokensOut, LatencyMs, Error, CreatedAt "
            "FROM dbo.LLMRun WHERE LineID = ? ORDER BY CreatedAt DESC"
        )
        return await run_blocking(_query, sql, (line_id,))
    sql = (
        f"SELECT TOP ({int(limit)}) RunID, LineID, Purpose, Model, "
        "TokensIn, TokensOut, LatencyMs, Error, CreatedAt "
        "FROM dbo.LLMRun ORDER BY CreatedAt DESC"
    )
    return await run_blocking(_query, sql)


@app.get("/api/tool-calls")
async def list_tool_calls(line_id: str | None = None, limit: int = 100):
    if line_id:
        sql = (
            f"SELECT TOP ({int(limit)}) ToolCallID, LineID, ToolName, Ok, "
            "Error, LatencyMs, CreatedAt "
            "FROM dbo.ToolCallLog WHERE LineID = ? ORDER BY CreatedAt DESC"
        )
        return await run_blocking(_query, sql, (line_id,))
    sql = (
        f"SELECT TOP ({int(limit)}) ToolCallID, LineID, ToolName, Ok, "
        "Error, LatencyMs, CreatedAt "
        "FROM dbo.ToolCallLog ORDER BY CreatedAt DESC"
    )
    return await run_blocking(_query, sql)
