"""Order workflow scheduler jobs.

Runs with the Bot service so stale order pending state is cleaned even when the
Admin console is not running.
"""

from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from cbas_linebot.api.dashboard_state import broadcaster
from cbas_linebot.storage.repos import task as task_repo

log = logging.getLogger(__name__)

ORDER_PENDING_CLEANUP_HOUR = 14
ORDER_PENDING_CLEANUP_MINUTE = 0
TIMEZONE = "Asia/Taipei"
JOB_ID_ORDER_PENDING_CLEANUP = "order_pending_cleanup_daily"

_scheduler: AsyncIOScheduler | None = None


async def scheduled_order_pending_cleanup() -> None:
    """Daily cleanup for stale order pending state.

    Every trading day/order message is independent; pending_slot_fill and
    pending_confirmation must not survive to catch tomorrow's instruction.
    """
    log.info("Running scheduled order pending-state cleanup")
    try:
        count = await task_repo.cleanup_stale_order_pending_states()
        msg = f"Order pending cleanup ✓ cancelled={count}"
        log.info(msg)
        await broadcaster.broadcast({"type": "feed", "ev": "ORDER-PENDING-CLEANUP", "what": msg})
    except Exception as exc:
        log.exception("Order pending cleanup failed")
        await broadcaster.broadcast({
            "type": "feed", "ev": "ORDER-PENDING-CLEANUP-FAIL", "what": str(exc),
        })


def start() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler and _scheduler.running:
        return _scheduler
    _scheduler = AsyncIOScheduler(timezone=TIMEZONE)
    _scheduler.add_job(
        scheduled_order_pending_cleanup,
        CronTrigger(
            hour=ORDER_PENDING_CLEANUP_HOUR,
            minute=ORDER_PENDING_CLEANUP_MINUTE,
            timezone=TIMEZONE,
        ),
        id=JOB_ID_ORDER_PENDING_CLEANUP,
        replace_existing=True,
    )
    _scheduler.start()
    log.info(
        "Order scheduler started — pending cleanup daily at %02d:%02d %s",
        ORDER_PENDING_CLEANUP_HOUR,
        ORDER_PENDING_CLEANUP_MINUTE,
        TIMEZONE,
    )
    return _scheduler


def stop() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        log.info("Order scheduler stopped")
    _scheduler = None


def next_run_times() -> dict[str, str | None]:
    if not _scheduler or not _scheduler.running:
        return {JOB_ID_ORDER_PENDING_CLEANUP: None}
    job = _scheduler.get_job(JOB_ID_ORDER_PENDING_CLEANUP)
    return {
        JOB_ID_ORDER_PENDING_CLEANUP: (
            job.next_run_time.isoformat() if job and job.next_run_time else None
        )
    }
