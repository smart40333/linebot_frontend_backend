"""Ingest learning_material/chats/*.csv into dbo.History with embeddings.

Optimised:
- one connection per file
- pyodbc fast_executemany batch insert
- embeddings only for User messages, batched 64 at a time

Run: python -m cbas_linebot.features.learning.ingest_history [folder]
"""

from __future__ import annotations

import asyncio
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import pyodbc

from cbas_linebot.core.config import settings
from cbas_linebot.integrations import openai_client

# Windows default console is cp950; force utf-8 so Chinese filenames print without crash.
try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

DEFAULT_DIR = Path(__file__).resolve().parents[4] / "learning_material" / "chats"
EMBED_BATCH = 64
NAME_RX = re.compile(r"^(?P<seq>\d+)_(?P<d1>\d{8})_(?P<d2>\d{8})_(?P<label>.+)\.csv$")

INSERT_SQL = """
INSERT INTO dbo.History
    (CustomerSeq, CustomerLabel, SenderType, SenderName, SentAt,
     Message, EmbeddingJson, EmbeddingModel, SourceFile)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def _parse_filename(path: Path) -> tuple[str | None, str | None]:
    m = NAME_RX.match(path.name)
    if not m:
        return None, path.stem
    return m.group("seq"), m.group("label")


def _parse_dt(date_s: str, time_s: str) -> datetime | None:
    try:
        return datetime.strptime(f"{date_s} {time_s}", "%Y/%m/%d %H:%M:%S")
    except Exception:
        return None


def _read_rows(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        all_rows = list(reader)
    header_idx = -1
    for i, row in enumerate(all_rows):
        if row and row[0].strip() == "Sender type":
            header_idx = i
            break
    if header_idx < 0:
        return rows
    for row in all_rows[header_idx + 1:]:
        if len(row) < 5:
            continue
        sender_type, sender_name, date_s, time_s, message = row[:5]
        message = (message or "").strip().lstrip("'")
        if not message:
            continue
        rows.append({
            "sender_type": sender_type.strip(),
            "sender_name": sender_name.strip(),
            "sent_at": _parse_dt(date_s.strip(), time_s.strip()),
            "message": message,
        })
    return rows


async def _embed_user_messages(rows: list[dict]) -> dict[int, list[float]]:
    embeddable_idx = [i for i, r in enumerate(rows) if r["sender_type"].lower() == "user"]
    embeddings: dict[int, list[float]] = {}
    for batch_start in range(0, len(embeddable_idx), EMBED_BATCH):
        batch = embeddable_idx[batch_start:batch_start + EMBED_BATCH]
        texts = [rows[i]["message"][:2000] for i in batch]
        try:
            vecs = await openai_client.embed(texts)
        except Exception as exc:
            print(f"    embedding failed: {exc}; skipping {len(batch)} messages")
            continue
        for i, v in zip(batch, vecs):
            embeddings[i] = v
    return embeddings


def _bulk_insert(conn: pyodbc.Connection, rows: list[dict], seq: str | None,
                 label: str | None, embeddings: dict[int, list[float]],
                 source_file: str) -> None:
    cur = conn.cursor()
    cur.fast_executemany = True
    payload = []
    model = settings.openai_embedding_model
    for i, r in enumerate(rows):
        emb = embeddings.get(i)
        payload.append((
            seq, label, r["sender_type"], r["sender_name"], r["sent_at"],
            r["message"],
            json.dumps(emb) if emb is not None else None,
            model if emb is not None else None,
            source_file,
        ))
    if payload:
        cur.executemany(INSERT_SQL, payload)
    conn.commit()


async def ingest_file(path: Path) -> int:
    seq, label = _parse_filename(path)
    rows = _read_rows(path)
    if not rows:
        return 0
    embeddings = await _embed_user_messages(rows)
    conn = pyodbc.connect(**settings.linebot_db_conn_kwargs, autocommit=False)
    try:
        _bulk_insert(conn, rows, seq, label, embeddings, path.name)
    finally:
        conn.close()
    return len(rows)


def _already_ingested_files() -> set[str]:
    """Return the set of SourceFile values already present in dbo.History."""
    conn = pyodbc.connect(**settings.linebot_db_conn_kwargs)
    try:
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT SourceFile FROM dbo.History WHERE SourceFile IS NOT NULL")
        return {r[0] for r in cur.fetchall()}
    finally:
        conn.close()


async def main(folder: Path) -> None:
    files = sorted(folder.glob("*.csv"))
    done = _already_ingested_files()
    pending = [p for p in files if p.name not in done]
    print(f"Found {len(files)} chat files; {len(done)} already ingested; "
          f"{len(pending)} to process")
    total = 0
    started = datetime.now()
    for i, p in enumerate(pending, 1):
        try:
            n = await ingest_file(p)
            total += n
            elapsed = (datetime.now() - started).total_seconds()
            eta_sec = (elapsed / i) * (len(pending) - i) if i else 0
            print(f"[{i}/{len(pending)}] {p.name}: +{n} (total {total}, "
                  f"elapsed {elapsed:.0f}s, eta {eta_sec:.0f}s)", flush=True)
        except Exception as exc:
            print(f"[{i}/{len(pending)}] {p.name}: ERROR {exc}", flush=True)
    print(f"Done. Inserted {total} rows in "
          f"{(datetime.now() - started).total_seconds():.0f}s.")


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    asyncio.run(main(folder))
