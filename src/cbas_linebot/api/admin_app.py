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

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from cbas_linebot.api.dashboard_state import broadcaster, unbound_ring
from cbas_linebot.core.logging import setup_logging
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
            {"key": "overview", "label": "Dashboard / 總覽", "status": "live"},
            {"key": "faq-learning", "label": "FAQ 學習", "status": "template"},
            {"key": "inventory", "label": "客戶庫存 / 額度", "status": "live"},
            {"key": "orders", "label": "下單", "status": "partial"},
            {"key": "teams", "label": "Teams / Settlement", "status": "deferred"},
            {"key": "monitors", "label": "133008 / 105070", "status": "live"},
            {"key": "system", "label": "System / Logs", "status": "partial"},
        ]
    }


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
