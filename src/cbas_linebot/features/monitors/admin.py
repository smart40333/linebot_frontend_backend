"""Admin endpoints for CBAS 133008 / 105070 operational monitors."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from cbas_linebot.features.monitors import repo
from cbas_linebot.storage.db_linebot import run_blocking

router = APIRouter(prefix="/api/monitors", tags=["monitors"])


@router.get("/status")
async def monitor_status(limit: int = Query(default=50, ge=1, le=200)):
    rows = await run_blocking(repo.recent_notifications, limit)
    return {"ok": True, "notifications": rows}


@router.get("/{monitor_code}/check")
@router.post("/{monitor_code}/check")
async def monitor_check(
    monitor_code: str,
    notify: bool = Query(default=False),
    dry_run: bool = Query(default=True),
):
    try:
        return await run_blocking(repo.check_monitor, monitor_code, notify, dry_run)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
