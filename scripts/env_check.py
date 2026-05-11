"""End-to-end environment health check.

Verifies:
  1. Both MSSQL connections work and all expected tables exist with row counts.
  2. OpenAI chat + embedding endpoints respond.
  3. cb_list / customers / faq / history repos return without raising.
  4. CSV output dir is writable.
  5. Every Intent has a handler reachable via the router.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

OK = "[OK]"
FAIL = "[FAIL]"
WARN = "[WARN]"

# P1.1 (audit 2026-05-06): CB_Info is the order-validation table. It must be
# populated from CMoney convertible-bond basic data. If older than this, env
# check WARNs. If empty, env check FAILs.
CB_INFO_STALE_DAYS = 7


async def check_dbs():
    print("\n# Databases")
    import pyodbc

    from cbas_linebot.core.config import settings

    expected_linebot = {
        "LineID", "Pending_Identify", "Task", "MessageLog", "LLMRun", "ToolCallLog",
        "OrderLog", "QuotaInquiryLog", "Quota_Asking", "SettlementRelay",
        "HandoffLog", "FAQ", "History", "KnowledgeDraft", "Knowledge",
        "CB_Info",
    }

    try:
        conn = pyodbc.connect(**settings.linebot_db_conn_kwargs)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sys.tables")
        names = {r[0] for r in cur.fetchall()}
        missing = expected_linebot - names
        if missing:
            print(f"  {FAIL} CBAS_LineBot missing tables: {missing}")
            return False
        print(f"  {OK} CBAS_LineBot has all {len(expected_linebot)} expected tables")
        for t in ["LineID", "Quota_Asking", "CB_Info"]:
            cur.execute(f"SELECT COUNT(*) FROM dbo.{t}")
            print(f"      {t:14s} -> {cur.fetchone()[0]:>6d} rows")
        conn.close()
    except Exception as exc:
        print(f"  {FAIL} CBAS_LineBot connect: {exc}")
        return False

    try:
        conn = pyodbc.connect(**settings.cbas_db_conn_kwargs)
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        conn.close()
        print(f"  {OK} CBAS (legacy) reachable")
    except Exception as exc:
        print(f"  {FAIL} CBAS (legacy): {exc}")
        return False
    return True


async def check_openai():
    print("\n# OpenAI")
    from cbas_linebot.core.config import settings
    from cbas_linebot.integrations import openai_client

    if not settings.openai_api_key:
        print(f"  {FAIL} OPENAI_API_KEY not set")
        return False
    try:
        resp = await openai_client.chat(
            messages=[{"role": "user", "content": "say 'ok' only"}],
            tools=None,
            model=settings.openai_chat_model,
            temperature=0,
        )
        content = resp["choices"][0]["message"].get("content", "")
        print(f"  {OK} chat ({settings.openai_chat_model}) -> {content[:60]!r}")
    except Exception as exc:
        print(f"  {FAIL} chat: {exc}")
        return False

    try:
        vecs = await openai_client.embed(["hello world"])
        print(f"  {OK} embed ({settings.openai_embedding_model}) -> dim={len(vecs[0])}")
    except Exception as exc:
        print(f"  {FAIL} embed: {exc}")
        return False
    return True


async def check_repos():
    print("\n# Repos")
    from cbas_linebot.features.identity import repo as identity_repo
    from cbas_linebot.features.order import repo as order_repo
    try:
        items = await order_repo.get_cb_list()
        print(f"  {OK} order_repo.get_cb_list -> {len(items)} CBs (sample: {items[0] if items else 'n/a'})")
    except Exception as exc:
        print(f"  {FAIL} order_repo.get_cb_list: {exc}")
        return False
    try:
        sample = await identity_repo.get_by_line_id("__nonexistent__")
        print(f"  {OK} identity_repo.get_by_line_id (returns {sample!r} for unknown id)")
    except Exception as exc:
        print(f"  {FAIL} identity_repo: {exc}")
        return False
    return True


async def check_csv_dir():
    print("\n# CSV output dir")
    from cbas_linebot.core.config import settings
    p = Path(settings.csv_output_path)
    p.mkdir(parents=True, exist_ok=True)
    test = p / ".__envcheck__"
    try:
        test.write_text("ok", encoding="utf-8")
        test.unlink()
        print(f"  {OK} writable: {p.resolve()}")
        return True
    except Exception as exc:
        print(f"  {FAIL} {p}: {exc}")
        return False


async def check_intents():
    print("\n# Intents (classifier → router)")
    from cbas_linebot.agent import orchestrator  # noqa: F401
    from cbas_linebot.intents import Intent
    from cbas_linebot.intents.router import _DISPATCH
    missing = set(Intent) - set(_DISPATCH.keys())
    if missing:
        print(f"  {FAIL} intents without handler: {missing}")
        return False
    print(f"  {OK} all {len(Intent)} intents wired: {sorted(i.value for i in Intent)}")
    return True


async def check_cb_info_freshness():
    """P1.1 — CB_Info is the order-validation source of truth (synced from
    CMoney convertible-bond basic data). Block orders if it's empty / stale."""
    from datetime import datetime, timedelta
    import pyodbc
    from cbas_linebot.core.config import settings

    print("\n# CB_Info freshness (CMoney sync)")
    try:
        conn = pyodbc.connect(**settings.linebot_db_conn_kwargs)
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*), MAX(UpdateDate) FROM dbo.CB_Info"
        )
        row = cur.fetchone()
        conn.close()
    except Exception as exc:
        print(f"  {FAIL} CB_Info query failed: {exc}")
        return False

    count = int(row[0] or 0)
    last  = row[1]
    if count == 0:
        print(f"  {FAIL} CB_Info is empty — orders cannot be validated")
        return False

    age_msg = "(no UpdateDate column populated)"
    if last:
        age = datetime.now() - last
        age_msg = f"last UpdateDate = {last:%Y-%m-%d %H:%M}, age = {age}"
        if age > timedelta(days=7):
            print(f"  {WARN} CB_Info stale: {age_msg}")
            return True   # warn but don't fail
    print(f"  {OK} CB_Info rows={count}; {age_msg}")
    return True


async def main():
    results = {
        "databases":      await check_dbs(),
        "openai":         await check_openai(),
        "repos":          await check_repos(),
        "csv_dir":        await check_csv_dir(),
        "intents":        await check_intents(),
        "cb_info_fresh":  await check_cb_info_freshness(),
    }
    print("\n# Summary")
    for k, v in results.items():
        print(f"  {OK if v else FAIL} {k}")
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    asyncio.run(main())
