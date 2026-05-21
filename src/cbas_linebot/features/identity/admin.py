"""Admin REST endpoints for identity / binding.

Mounted at /api/identity in admin_app.
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from cbas_linebot.api.dashboard_state import broadcaster, unbound_ring
from cbas_linebot.features.identity import notifications, repo, scheduler, sync

router = APIRouter(prefix="/api/identity", tags=["identity"])


class BindReq(BaseModel):
    line_uid: str
    cusid: str


class PushReq(BaseModel):
    cusid: str
    push: dict


class TouchReq(BaseModel):
    line_id: str
    display_name: str = ""


# ---------- unbound (in-memory ring) ------------------------------------

@router.get("/unbound")
async def list_unbound():
    users = unbound_ring.list()
    return {"users": users, "count": len(users)}


@router.post("/unbound/touch")
async def touch_unbound(req: TouchReq):
    """Bot calls this when it sees a message from an unbound LINE user."""
    unbound_ring.touch(req.line_id, req.display_name)
    await broadcaster.broadcast({"type": "unbound"})
    return {"ok": True, "count": len(unbound_ring)}


@router.delete("/unbound")
async def clear_unbound():
    unbound_ring.clear()
    await broadcaster.broadcast({"type": "unbound"})
    return {"ok": True}


@router.delete("/unbound/{line_id}")
async def drop_unbound(line_id: str):
    unbound_ring.remove(line_id)
    await broadcaster.broadcast({"type": "unbound"})
    return {"ok": True}


@router.get("/search")
async def search_customer(
    cusid: str = Query(default=""),
    cusname: str = Query(default=""),
):
    if not cusid and not cusname:
        return {"results": []}
    return {"results": await repo.search(cusid=cusid, cusname=cusname)}


@router.post("/bind")
async def bind(req: BindReq):
    if not req.line_uid or not req.cusid:
        raise HTTPException(400, "line_uid and cusid are required")
    rc = await repo.bind_line_id_to_cusid(req.line_uid, req.cusid)
    if rc == 0:
        raise HTTPException(409, "row not found or already bound")
    unbound_ring.remove(req.line_uid)
    # Push bind-success message; pull cusname for the greeting.
    cust = await repo.get_by_cusid(req.cusid)
    await notifications.push_bind_success(
        line_id=req.line_uid, cusid=req.cusid,
        cusname=(cust or {}).get("CUSNAME"),
    )
    await broadcaster.broadcast({"type": "unbound"})
    await broadcaster.broadcast({"type": "feed", "ev": "BIND",
                                 "what": f"{req.cusid} ⇆ {req.line_uid[:16]}…"})
    return {"ok": True, "rows_affected": rc}


@router.delete("/unbind/{line_id}")
async def unbind(line_id: str):
    rc = await repo.unbind(line_id)
    await broadcaster.broadcast({"type": "feed", "ev": "UNBIND",
                                 "what": f"{line_id[:16]}…"})
    return {"ok": True, "rows_affected": rc}


@router.get("/pending")
async def list_pending():
    return {"rows": await repo.pending_list()}


@router.post("/pending/match")
async def match_all_pending():
    matched = await repo.pending_match_all()
    for m in matched:
        unbound_ring.remove(m["line_id"])
        # Push bind-success greeting on the customer's behalf.
        await notifications.push_bind_success(
            line_id=m["line_id"], cusid=m.get("cusid"), cusname=m.get("name"),
        )
    await broadcaster.broadcast({"type": "pending"})
    await broadcaster.broadcast({"type": "unbound"})
    if matched:
        await broadcaster.broadcast({
            "type": "feed", "ev": "MATCH",
            "what": f"{len(matched)} pending bound (auto)",
        })
    return {"ok": True, "matched": matched, "count": len(matched)}


@router.delete("/pending/by-id/{pending_id}")
async def delete_pending_by_id(pending_id: int):
    rc = await repo.pending_delete_by_id(pending_id)
    await broadcaster.broadcast({"type": "pending"})
    return {"ok": True, "rows_affected": rc, "pending_id": pending_id}


@router.delete("/pending/{line_id}")
async def delete_pending(line_id: str):
    rc = await repo.pending_delete(line_id)
    await broadcaster.broadcast({"type": "pending"})
    return {"ok": True, "rows_affected": rc}


@router.post("/push-prefs")
async def save_push(req: PushReq):
    if not req.cusid:
        raise HTTPException(400, "cusid is required")
    rc = await repo.save_push_prefs(req.cusid, req.push)
    return {"ok": True, "rows_affected": rc}


# ---------- AS400 sync (manual + status) -------------------------------

@router.post("/sync-now")
async def sync_now():
    """Manually trigger AS400 → SQL sync + pending retry."""
    await broadcaster.broadcast({"type": "feed", "ev": "SYNC", "what": "manual sync starting…"})
    res = await sync.sync_from_as400(retry_pending=True, trigger="manual")
    msg = (
        f"AS400 sync ✓ pulled={res.pulled} ins={res.inserted} "
        f"upd={res.updated} pending→bound={res.matched_pending} "
        f"({res.elapsed_ms} ms)"
    )
    await broadcaster.broadcast({"type": "feed", "ev": "SYNC", "what": msg})
    await broadcaster.broadcast({"type": "pending"})
    await broadcaster.broadcast({"type": "unbound"})
    return {
        "ok": True,
        "pulled": res.pulled,
        "inserted": res.inserted,
        "updated": res.updated,
        "matched_pending": res.matched_pending,
        "elapsed_ms": res.elapsed_ms,
    }


@router.get("/sync-status")
async def sync_status():
    return {
        "scheduler_running": scheduler._scheduler is not None and scheduler._scheduler.running,
        "next_run": scheduler.next_run_time(),
        "schedule": "17:00 Asia/Taipei daily",
    }


@router.get("/sync-dry-run-status")
async def sync_dry_run_status():
    """Read-only AS400/LineID/Pending comparison for Dashboard operators."""
    return await asyncio.to_thread(sync.build_sync_dry_run_status)
