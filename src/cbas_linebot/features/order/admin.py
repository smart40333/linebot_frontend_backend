"""Admin REST endpoints for orders.

Mounted at /api/orders in admin_app.
TODO: A-1-1-1 「後台完成下單」 mark-complete + push back to client.
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from cbas_linebot.features.order import repo

router = APIRouter(prefix="/api/orders", tags=["order"])


@router.get("")
async def list_orders(
    cusid: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    return {"rows": await repo.list_orders(cusid=cusid, limit=limit)}


# TODO A-1-1-1: POST /api/orders/{order_log_id}/mark-complete
#   - Update OrderLog.Status = 'completed_by_trader'
#   - Notify the customer via line_client.push_text
#   - Move customer Task to 'done' if still open
