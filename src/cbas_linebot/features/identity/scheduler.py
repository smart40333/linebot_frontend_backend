"""Daily AS400 → SQL sync at 17:00 (Asia/Taipei) + retry pending bindings.

Started/stopped via admin_app's lifespan. Manual trigger via
POST /api/identity/sync-now.
"""

from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from cbas_linebot.api.dashboard_state import broadcaster
from cbas_linebot.features.cmoney_sync.repo import sync_cb_info_from_cbas
from cbas_linebot.features.identity.sync import sync_from_as400

log = logging.getLogger(__name__)

DEFAULT_HOUR = 17
DEFAULT_MINUTE = 0
CB_INFO_SYNC_HOUR = 17
CB_INFO_SYNC_MINUTE = 10
TIMEZONE = "Asia/Taipei"


async def scheduled_sync() -> None:
    """The actual job that fires at 17:00. Logs + broadcasts to dashboard."""
    log.info("Running scheduled AS400 sync")
    try:
        res = await sync_from_as400(retry_pending=True, trigger="scheduled")
        msg = (
            f"AS400 sync ✓ pulled={res.pulled} ins={res.inserted} "
            f"upd={res.updated} pending→bound={res.matched_pending} "
            f"({res.elapsed_ms} ms)"
        )
        log.info(msg)
        await broadcaster.broadcast({"type": "feed", "ev": "SYNC", "what": msg})
        await broadcaster.broadcast({"type": "pending"})
        await broadcaster.broadcast({"type": "unbound"})
    except Exception as exc:
        log.exception("AS400 sync failed")
        await broadcaster.broadcast({
            "type": "feed", "ev": "SYNC-FAIL", "what": str(exc),
        })


async def scheduled_cb_info_sync() -> None:
    """Daily CBAS.dbo.CB_Info -> CBAS_LineBot.dbo.CB_Info cache refresh."""
    log.info("Running scheduled CB_Info sync")
    try:
        res = await run_in_thread(sync_cb_info_from_cbas)
        msg = (
            f"CB_Info sync ✓ source={res.source_rows} before={res.target_rows_before} "
            f"after={res.target_rows_after} max_update={res.max_update_date}"
        )
        log.info(msg)
        await broadcaster.broadcast({"type": "feed", "ev": "CBINFO-SYNC", "what": msg})
    except Exception as exc:
        log.exception("CB_Info sync failed")
        await broadcaster.broadcast({
            "type": "feed", "ev": "CBINFO-SYNC-FAIL", "what": str(exc),
        })


async def run_in_thread(fn, *args, **kwargs):
    import asyncio
    return await asyncio.to_thread(fn, *args, **kwargs)


_scheduler: AsyncIOScheduler | None = None


def start(hour: int = DEFAULT_HOUR, minute: int = DEFAULT_MINUTE) -> AsyncIOScheduler:
    global _scheduler
    if _scheduler and _scheduler.running:
        return _scheduler
    _scheduler = AsyncIOScheduler(timezone=TIMEZONE)
    _scheduler.add_job(
        scheduled_sync,
        CronTrigger(hour=hour, minute=minute, timezone=TIMEZONE),
        id="as400_sync_daily",
        replace_existing=True,
    )
    _scheduler.add_job(
        scheduled_cb_info_sync,
        CronTrigger(hour=CB_INFO_SYNC_HOUR, minute=CB_INFO_SYNC_MINUTE, timezone=TIMEZONE),
        id="cb_info_sync_daily",
        replace_existing=True,
    )
    _scheduler.start()
    log.info(
        "Scheduler started — AS400 sync daily at %02d:%02d; CB_Info sync daily at %02d:%02d %s",
        hour,
        minute,
        CB_INFO_SYNC_HOUR,
        CB_INFO_SYNC_MINUTE,
        TIMEZONE,
    )
    return _scheduler


def stop() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        log.info("Scheduler stopped")
    _scheduler = None


def next_run_time() -> str | None:
    return next_run_times().get("as400_sync_daily")


def next_run_times() -> dict[str, str | None]:
    job_ids = ("as400_sync_daily", "cb_info_sync_daily")
    if not _scheduler or not _scheduler.running:
        return {job_id: None for job_id in job_ids}
    out: dict[str, str | None] = {}
    for job_id in job_ids:
        job = _scheduler.get_job(job_id)
        out[job_id] = job.next_run_time.isoformat() if job and job.next_run_time else None
    return out
