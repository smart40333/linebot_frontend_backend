"""Background scheduler for CBAS 133008 / 105070 operational monitors.

The bot-facing process starts this scheduler so that when LineBot is ON, the
monitor checks are also ON. Checks only run during the business window
08:35–13:30 local machine time. Notification de-duplication is still owned by
repo.check_monitor()/MonitorNotification, so repeated loops do not spam Teams.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import datetime, time

from cbas_linebot.features.monitors import repo

log = logging.getLogger(__name__)

_WINDOW_START = time(8, 35)
_WINDOW_END = time(13, 30)
_INTERVAL_SECONDS = 300  # 5 minutes
_MONITOR_CODES = ("133008", "105070")

_task: asyncio.Task | None = None
_stop_event: asyncio.Event | None = None
_last_status: dict = {
    "running": False,
    "window_start": "08:35",
    "window_end": "13:30",
    "interval_seconds": _INTERVAL_SECONDS,
    "last_tick_at": None,
    "last_in_window": False,
    "last_results": [],
    "last_error": "",
}


def _in_window(now: datetime | None = None) -> bool:
    now = now or datetime.now()
    current = now.time().replace(second=0, microsecond=0)
    return _WINDOW_START <= current <= _WINDOW_END


def status() -> dict:
    """Return scheduler status for health/debug endpoints."""
    return dict(_last_status)


def start() -> None:
    """Start the monitor scheduler if it is not already running."""
    global _task, _stop_event
    if _task and not _task.done():
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        log.warning("monitor scheduler start skipped: no running asyncio loop")
        return
    _stop_event = asyncio.Event()
    _task = loop.create_task(_run_loop(), name="cbas-monitor-scheduler")
    _last_status["running"] = True
    log.info("monitor scheduler started: window=08:35-13:30 interval=%ss", _INTERVAL_SECONDS)


async def stop() -> None:
    """Stop the monitor scheduler gracefully."""
    global _task, _stop_event
    if not _task:
        _last_status["running"] = False
        return
    if _stop_event:
        _stop_event.set()
    _task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await _task
    _task = None
    _stop_event = None
    _last_status["running"] = False
    log.info("monitor scheduler stopped")


async def _run_loop() -> None:
    assert _stop_event is not None
    while not _stop_event.is_set():
        await run_once_if_in_window()
        try:
            await asyncio.wait_for(_stop_event.wait(), timeout=_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass


async def run_once_if_in_window() -> dict:
    """Run one monitor tick if now is inside the configured time window."""
    now = datetime.now()
    _last_status["last_tick_at"] = now.strftime("%Y-%m-%d %H:%M")
    in_window = _in_window(now)
    _last_status["last_in_window"] = in_window
    if not in_window:
        _last_status["last_results"] = []
        _last_status["last_error"] = "outside monitor window"
        return status()

    results = []
    try:
        for code in _MONITOR_CODES:
            # repo.check_monitor is sync DB/network code; keep it off the event loop.
            result = await asyncio.to_thread(repo.check_monitor, code, True, False)
            results.append({
                "monitor_code": code,
                "detected_count": result.get("detected_count"),
                "new_count": result.get("new_count"),
                "notify_result": result.get("notify_result"),
                "email_results": result.get("email_results", []),
            })
        _last_status["last_results"] = results
        _last_status["last_error"] = ""
    except Exception as exc:
        log.exception("monitor scheduler tick failed")
        _last_status["last_error"] = str(exc)
    return status()
