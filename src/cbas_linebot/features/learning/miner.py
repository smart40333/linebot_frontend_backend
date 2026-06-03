"""Mine offline chat CSV files into review-only FAQ candidates.

This module does not read/write DB learning tables. It only parses exported chat
CSV files and returns candidate Q&A pairs for manual review.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

DEFAULT_CHAT_DIR = Path(__file__).resolve().parents[4] / "learning_material" / "chats"
QUESTION_MARKERS = ("?", "？", "請問", "如何", "怎麼", "為什麼", "何時", "哪裡", "可以", "能否")
ANSWER_MIN_LEN = 8
HIGH_RISK_RX = re.compile(r"(交割|款項|入金|出金|匯款|違約|權益|法規|申訴|賠償)")
MEDIUM_RISK_RX = re.compile(r"(下單|委託|成交|額度|庫存|交易|買進|賣出)")


@dataclass(frozen=True)
class ChatFaqCandidate:
    question: str
    answer: str
    source_kind: str
    source_file: str | None = None
    risk_level: str = "low"
    status: str = "pending"

    @property
    def title(self) -> str:
        return self.question[:80]


# Backward-compatible type alias for older validation scripts only.
HistoryFaqCandidate = ChatFaqCandidate


def parse_dt(date_s: str, time_s: str) -> datetime | None:
    raw = f"{date_s} {time_s}".strip()
    for fmt in ("%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def _read_chat_csv(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        all_rows = list(csv.reader(f))
    header_idx = next((i for i, row in enumerate(all_rows) if row and row[0].strip() == "Sender type"), -1)
    if header_idx < 0:
        return rows
    for row in all_rows[header_idx + 1:]:
        if len(row) < 5:
            continue
        sender_type, sender_name, date_s, time_s, message = row[:5]
        message = (message or "").strip().lstrip("'")
        if message:
            rows.append({
                "sender_type": sender_type.strip(),
                "sender_name": sender_name.strip(),
                "sent_at": parse_dt(date_s.strip(), time_s.strip()),
                "message": message,
            })
    return rows


def _is_customer_question(message: str) -> bool:
    return len(message.strip()) >= 4 and any(marker in message for marker in QUESTION_MARKERS)


def _is_answer(sender_type: str, message: str) -> bool:
    return (sender_type or "").lower() != "user" and len(message.strip()) >= ANSWER_MIN_LEN


def _risk_level(question: str, answer: str) -> str:
    text = f"{question}\n{answer}"
    if HIGH_RISK_RX.search(text):
        return "high"
    if MEDIUM_RISK_RX.search(text):
        return "medium"
    return "low"


def _mine_ordered_rows(rows: list[dict], *, source_file: str | None = None) -> list[ChatFaqCandidate]:
    candidates: list[ChatFaqCandidate] = []
    seen: set[tuple[str, str]] = set()
    for idx, row in enumerate(rows):
        if (row.get("sender_type") or "").lower() != "user":
            continue
        question = (row.get("message") or "").strip()
        if not _is_customer_question(question):
            continue
        for nxt in rows[idx + 1: idx + 4]:
            answer = (nxt.get("message") or "").strip()
            if not _is_answer(nxt.get("sender_type") or "", answer):
                continue
            key = (question, answer)
            if key in seen:
                break
            seen.add(key)
            candidates.append(ChatFaqCandidate(
                question=question,
                answer=answer,
                source_kind="chat_csv",
                source_file=source_file,
                risk_level=_risk_level(question, answer),
            ))
            break
    return candidates


def mine_chat_csv_file(path: Path) -> list[ChatFaqCandidate]:
    return _mine_ordered_rows(_read_chat_csv(path), source_file=path.name)


def mine_chat_csv_folder(folder: Path) -> list[ChatFaqCandidate]:
    candidates: list[ChatFaqCandidate] = []
    for path in sorted(folder.glob("*.csv")):
        candidates.extend(mine_chat_csv_file(path))
    return candidates


# Backward-compatible wrappers; no DB access.
def mine_history_csv_file(path: Path) -> list[ChatFaqCandidate]:
    return mine_chat_csv_file(path)


def mine_history_csv_folder(folder: Path) -> list[ChatFaqCandidate]:
    return mine_chat_csv_folder(folder)


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mine exported chat CSV files into review-only FAQ candidates")
    parser.add_argument("--csv-folder", type=Path, default=None, help="folder containing exported chat CSV files")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    folder = args.csv_folder or DEFAULT_CHAT_DIR
    candidates = mine_chat_csv_folder(folder)
    by_risk: dict[str, int] = {"low": 0, "medium": 0, "high": 0}
    for candidate in candidates:
        by_risk[candidate.risk_level] = by_risk.get(candidate.risk_level, 0) + 1
    print(f"Mined {len(candidates)} review-only candidates from {folder}; risk_counts={by_risk}")
    print("No DB writes performed. Update the fixed FAQ Markdown/JSONL corpus manually if needed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
