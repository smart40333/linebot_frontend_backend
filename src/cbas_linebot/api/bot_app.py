"""LINE webhook FastAPI app."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, Request, Response

from cbas_linebot.agent import orchestrator
from cbas_linebot.core.logging import get_logger, setup_logging
from cbas_linebot.features.monitors import scheduler as monitor_scheduler
from cbas_linebot.features.order import scheduler as order_scheduler
from cbas_linebot.integrations import line_client

setup_logging()
log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    monitor_scheduler.start()
    order_scheduler.start()
    try:
        yield
    finally:
        order_scheduler.stop()
        await monitor_scheduler.stop()


app = FastAPI(title="CBAS LINE Bot", lifespan=lifespan)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "cbas-linebot",
        "monitor_scheduler": monitor_scheduler.status(),
        "order_scheduler_next_runs": order_scheduler.next_run_times(),
    }


@app.post("/webhook/line-bot")
@app.post("/webhook/line-bot/")
async def webhook(request: Request, background_tasks: BackgroundTasks):
    body = await request.body()
    signature = request.headers.get("X-Line-Signature", "")
    if not line_client.verify_signature(body, signature):
        log.warning("LINE signature mismatch")
        return Response("OK", status_code=200)

    try:
        data = await request.json()
    except Exception:
        return Response("OK", status_code=200)

    background_tasks.add_task(_dispatch, data)
    return Response("OK", status_code=200)


async def _dispatch(data: dict) -> None:
    for event in data.get("events", []):
        if event.get("type") != "message":
            continue
        msg = event.get("message", {})
        if msg.get("type") != "text":
            continue
        line_user_id = event.get("source", {}).get("userId")
        text = (msg.get("text") or "").strip()
        line_message_id = msg.get("id")
        if not line_user_id or not text:
            continue
        try:
            await orchestrator.handle_user_message(
                line_id=line_user_id, text=text, line_message_id=line_message_id
            )
        except Exception:
            log.exception("orchestrator failed for line_id=%s", line_user_id)
