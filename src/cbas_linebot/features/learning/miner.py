"""Mine customer-question/answer candidates from History for human review.

Guardrail: mined History is never inserted into active FAQ. Candidates are review
pending KnowledgeDraft rows only when --commit is supplied; default is dry-run.
The CLI prints counts only and does not print raw chat content.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pyodbc

from cbas_linebot.core.config import settings
from cbas_linebot.features.faq import repo as faq_repo
from cbas_linebot.features.learning.ingest_history import _parse_dt

try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

DEFAULT_HISTORY_DIR = Path(__file__).resolve().parents[4] / "learning_material" / "chats"
QUESTION_MARKERS = ("?", "？", "請問", "如何", "怎麼", "為什麼", "何時", "哪裡", "可以", "能否")
ANSWER_MIN_LEN = 8
HIGH_RISK_RX = re.compile(r"(交割|款項|入金|出金|匯款|違約|權益|法規|申訴|賠償)")
MEDIUM_RISK_RX = re.compile(r"(下單|委託|成交|額度|庫存|交易|買進|賣出)")


@dataclass(frozen=True)
class HistoryFaqCandidate:
    question: str
    answer: str
    source_kind: str
    source_file: str | None = None
    source_task_ids: tuple[int, ...] = ()
    source_msg_ids: tuple[int, ...] = ()
    risk_level: str = "low"
    status: str = "pending"

    @property
    def title(self) -> str:
        return self.question[:80]

    def to_draft_kwargs(self) -> dict:
        return {
            "title": self.title,
            "category": "history_candidate",
            "proposed_q": self.question,
            "proposed_a": self.answer,
            "risk_level": self.risk_level,
            "source_task_ids": json.dumps(list(self.source_task_ids), ensure_ascii=False) if self.source_task_ids else None,
            "source_msg_ids": json.dumps(list(self.source_msg_ids), ensure_ascii=False) if self.source_msg_ids else None,
            "why_it_matters": "Mined from a historical customer question followed by an account/assistant response; pending human review before promotion.",
        }


def _read_history_csv(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        all_rows = list(csv.reader(f))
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


def _is_customer_question(message: str) -> bool:
    if len(message.strip()) < 4:
        return False
    return any(marker in message for marker in QUESTION_MARKERS)


def _is_answer(sender_type: str, message: str) -> bool:
    sender = (sender_type or "").lower()
    if sender == "user":
        return False
    return len(message.strip()) >= ANSWER_MIN_LEN


def _risk_level(question: str, answer: str) -> str:
    text = f"{question}\n{answer}"
    if HIGH_RISK_RX.search(text):
        return "high"
    if MEDIUM_RISK_RX.search(text):
        return "medium"
    return "low"


def _mine_ordered_rows(rows: list[dict], *, source_kind: str, source_file: str | None = None) -> list[HistoryFaqCandidate]:
    candidates: list[HistoryFaqCandidate] = []
    seen: set[tuple[str, str]] = set()
    for idx, row in enumerate(rows):
        sender = (row.get("sender_type") or row.get("Role") or "").lower()
        question = (row.get("message") or row.get("Content") or "").strip()
        if sender != "user" or not _is_customer_question(question):
            continue
        for nxt in rows[idx + 1: idx + 4]:
            answer_sender = nxt.get("sender_type") or nxt.get("Role") or ""
            answer = (nxt.get("message") or nxt.get("Content") or "").strip()
            if _is_answer(answer_sender, answer):
                key = (question, answer)
                if key in seen:
                    break
                seen.add(key)
                task_id = row.get("TaskID") or nxt.get("TaskID")
                msg_ids = tuple(int(v) for v in (row.get("MessageID"), nxt.get("MessageID")) if v is not None)
                candidates.append(HistoryFaqCandidate(
                    question=question,
                    answer=answer,
                    source_kind=source_kind,
                    source_file=source_file,
                    source_task_ids=(int(task_id),) if task_id is not None else (),
                    source_msg_ids=msg_ids,
                    risk_level=_risk_level(question, answer),
                ))
                break
    return candidates


def mine_history_csv_file(path: Path) -> list[HistoryFaqCandidate]:
    return _mine_ordered_rows(_read_history_csv(path), source_kind="history_csv", source_file=path.name)


def mine_history_csv_folder(folder: Path) -> list[HistoryFaqCandidate]:
    candidates: list[HistoryFaqCandidate] = []
    for path in sorted(folder.glob("*.csv")):
        candidates.extend(mine_history_csv_file(path))
    return candidates


def _fetch_history_rows(limit: int) -> list[dict]:
    sql = f"""
        SELECT TOP ({int(limit)})
            HistoryID AS MessageID,
            CustomerSeq,
            SenderType,
            SentAt,
            Message,
            SourceFile
        FROM dbo.History
        WHERE Message IS NOT NULL
        ORDER BY CustomerSeq, SentAt, HistoryID
    """
    conn = pyodbc.connect(**settings.linebot_db_conn_kwargs)
    try:
        cur = conn.cursor()
        cur.execute(sql)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def mine_history_db(limit: int = 5000) -> list[HistoryFaqCandidate]:
    rows = _fetch_history_rows(limit)
    by_customer: dict[str, list[dict]] = {}
    for row in rows:
        key = str(row.get("CustomerSeq") or row.get("SourceFile") or "unknown")
        by_customer.setdefault(key, []).append(row)
    candidates: list[HistoryFaqCandidate] = []
    for grouped in by_customer.values():
        candidates.extend(_mine_ordered_rows(grouped, source_kind="history_db"))
    return candidates


async def insert_drafts(candidates: list[HistoryFaqCandidate]) -> int:
    inserted = 0
    for candidate in candidates:
        await faq_repo.knowledge_draft_insert(**candidate.to_draft_kwargs())
        inserted += 1
    return inserted


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mine History Q&A into pending KnowledgeDraft candidates")
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--csv-folder", type=Path, default=None, help="mine learning_material chat CSV files")
    src.add_argument("--db", action="store_true", help="read dbo.History using a read-only SELECT")
    parser.add_argument("--limit", type=int, default=5000, help="max dbo.History rows to inspect")
    parser.add_argument("--commit", action="store_true", help="insert pending KnowledgeDraft rows; default dry-run")
    return parser.parse_args(argv)


async def async_main(argv: list[str]) -> int:
    args = _parse_args(argv)
    if args.db:
        candidates = mine_history_db(limit=args.limit)
        source = "dbo.History"
    else:
        folder = args.csv_folder or DEFAULT_HISTORY_DIR
        candidates = mine_history_csv_folder(folder)
        source = str(folder)

    by_risk: dict[str, int] = {"low": 0, "medium": 0, "high": 0}
    for candidate in candidates:
        by_risk[candidate.risk_level] = by_risk.get(candidate.risk_level, 0) + 1
    print(
        f"Mined {len(candidates)} pending candidates from {source}; "
        f"risk_counts={by_risk}; commit={args.commit}"
    )
    if args.commit:
        inserted = await insert_drafts(candidates)
        print(f"Inserted {inserted} KnowledgeDraft rows with Status='pending'")
    else:
        print("Dry-run only; no DB writes performed")
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(async_main(sys.argv[1:])))


if __name__ == "__main__":
    main()
