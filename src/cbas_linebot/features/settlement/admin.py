"""Admin REST endpoints for settlement relays.

Mounted at /api/relays in admin_app.
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from cbas_linebot.features.settlement import repo

router = APIRouter(prefix="/api/relays", tags=["settlement"])


@router.get("")
async def list_relays(
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    return {"rows": await repo.list_relays(status=status, limit=limit)}


# TODO: POST /api/relays/{id}/resolve  → 結算部標記處理完成 + push LINE 給客戶
