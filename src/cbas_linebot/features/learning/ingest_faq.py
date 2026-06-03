"""Parse authored FAQ learning material.

Database writes from PPTX/DOCX are disabled. The active FAQ table is rebuilt only
from the fixed-format JSONL corpus via tools/db/import_faq_embedding_corpus.py.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path


try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

DEFAULT_PATH = (
    Path(__file__).resolve().parents[4] / "learning_material" / "FAQ" / "cbas_qa.pptx"
)

SLIDE_RX = re.compile(r"<!--\s*Slide number:\s*\d+\s*-->")
TITLE_RX = re.compile(r"^#\s*(.+?)\s*$", re.MULTILINE)
Q_RX = re.compile(r"(?:^|\n)\s*Q\d+[.．:：]\s*", re.IGNORECASE)
INLINE_QA_RX = re.compile(r"^\s*Q\d*\s*[.．:：]\s*(?P<q>.+?)\s*$", re.IGNORECASE)
INLINE_A_RX = re.compile(r"^\s*A\d*\s*[.．:：]\s*(?P<a>.+?)\s*$", re.IGNORECASE)
ZH_Q_RX = re.compile(r"^\s*(?:問|問題)\s*[.．:：]\s*(?P<q>.+?)\s*$")
ZH_A_RX = re.compile(r"^\s*(?:答|答案)\s*[.．:：]\s*(?P<a>.+?)\s*$")


def _strip_image_refs(text: str) -> str:
    return re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)


def _split_qa_block(body: str) -> list[tuple[str, str]]:
    """If body has Q1./Q2./... pattern, split it. Otherwise return []."""
    if not Q_RX.search(body):
        return []
    parts = Q_RX.split(body)
    head = parts[0].strip()
    qa_chunks = parts[1:]
    pairs: list[tuple[str, str]] = []
    for chunk in qa_chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        if "\n" in chunk:
            q, _, a = chunk.partition("\n")
            pairs.append((q.strip(), a.strip()))
        else:
            pairs.append((chunk, ""))
    if head:
        pairs = [(q, f"{head}\n{a}".strip() if a else head) for q, a in pairs]
    return pairs


def parse_pptx(md_text: str) -> list[dict]:
    slides = SLIDE_RX.split(md_text)
    out: list[dict] = []
    for slide in slides:
        slide = _strip_image_refs(slide).strip()
        if not slide:
            continue
        m = TITLE_RX.search(slide)
        title = m.group(1).strip() if m else ""
        body = TITLE_RX.sub("", slide, count=1).strip()
        if not (title or body):
            continue
        qa = _split_qa_block(body)
        if qa:
            for q, a in qa:
                out.append({"category": title or None, "question": q, "answer": a or title})
        else:
            out.append({"category": None, "question": title or body[:80], "answer": body or title})
    return out


def _docx_paragraphs(docx_path: Path) -> list[tuple[str, str | None]]:
    try:
        from docx import Document  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("python-docx is required for DOCX ingestion") from exc

    doc = Document(str(docx_path))
    paragraphs: list[tuple[str, str | None]] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = getattr(getattr(para, "style", None), "name", None)
        paragraphs.append((text, style))
    return paragraphs


def _qa_match(text: str) -> tuple[str, str] | None:
    for kind, rx in (("q", INLINE_QA_RX), ("a", INLINE_A_RX), ("q", ZH_Q_RX), ("a", ZH_A_RX)):
        m = rx.match(text)
        if m:
            return kind, (m.group("q") if kind == "q" else m.group("a")).strip()
    return None


def parse_docx(docx_path: Path) -> list[dict]:
    """Extract FAQ-like entries from a DOCX without writing to the DB."""
    paragraphs = _docx_paragraphs(docx_path)
    path_hint = "/".join(part.lower() for part in docx_path.parts)
    has_faq_hint = "faq" in path_hint or "問答" in docx_path.name or "qa" in docx_path.name.lower()
    has_knowledge_hint = any(hint in docx_path.name for hint in ("攻略", "說明", "手冊", "指南", "知識"))
    in_learning_faq_dir = "learning_material/faq" in path_hint.replace("\\", "/")
    has_qa_markers = any(_qa_match(text) for text, _style in paragraphs)
    approved_source = bool(
        (has_faq_hint and has_qa_markers)
        or (in_learning_faq_dir and has_knowledge_hint and len(paragraphs) >= 3)
    )

    entries: list[dict] = []
    current_category: str | None = None
    pending_q: str | None = None
    pending_a: list[str] = []
    plain_text: list[str] = []

    def flush() -> None:
        nonlocal pending_q, pending_a
        if pending_q and pending_a:
            entries.append({
                "category": current_category,
                "question": pending_q.strip(),
                "answer": "\n".join(pending_a).strip(),
                "source_file": docx_path.name,
                "approved_source": approved_source,
            })
        pending_q = None
        pending_a = []

    for text, style in paragraphs:
        is_heading = bool(style and style.lower().startswith("heading"))
        matched = _qa_match(text)
        if is_heading:
            flush()
            current_category = text
            plain_text.append(text)
            continue
        if matched:
            kind, value = matched
            if kind == "q":
                flush()
                pending_q = value
            elif pending_q:
                pending_a.append(value)
            else:
                plain_text.append(value)
            continue
        if pending_q:
            pending_a.append(text)
        else:
            plain_text.append(text)
    flush()

    if entries:
        return entries

    title = current_category or (plain_text[0] if plain_text else docx_path.stem)
    body = "\n".join(p for p in plain_text if p != title).strip() or title
    return [{
        "category": None,
        "question": title,
        "answer": body,
        "source_file": docx_path.name,
        "approved_source": approved_source,
    }]


async def ingest(pptx_path: Path) -> int:
    raise RuntimeError(
        "Legacy PPTX/DOCX DB ingestion is disabled. Update the fixed corpus JSONL "
        "and run tools/db/import_faq_embedding_corpus.py instead."
    )


async def ingest_docx(docx_path: Path, *, commit: bool = False) -> int:
    entries = parse_docx(docx_path)
    approved = [e for e in entries if e.get("approved_source")]
    print(
        f"Parsed {len(entries)} DOCX entries from {docx_path.name}; "
        f"{len(approved)} approved-source entries; commit={commit}"
    )
    if not commit:
        return 0
    if len(approved) != len(entries):
        raise RuntimeError(
            "Refusing non-FAQ DOCX content. Edit the fixed Markdown/JSONL corpus "
            "instead of writing review drafts to legacy DB tables."
        )

    raise RuntimeError(
        "Direct DOCX-to-FAQ DB writes are disabled. Update "
        "learning_material/FAQ/cbas_faq_learning_final.md and "
        "cbas_faq_embedding_corpus.jsonl, then run tools/db/import_faq_embedding_corpus.py."
    )


async def main(p: Path) -> None:
    n = await ingest(p)
    print(f"Inserted {n} FAQ rows from {p}")


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest authored FAQ PPTX/DOCX material")
    parser.add_argument("path", nargs="?", default=str(DEFAULT_PATH))
    parser.add_argument("--commit", action="store_true", help="write active FAQ rows for approved DOCX; default dry-run")
    return parser.parse_args(argv)


async def cli(argv: list[str]) -> None:
    args = _parse_args(argv)
    path = Path(args.path)
    if path.suffix.lower() == ".docx":
        n = await ingest_docx(path, commit=args.commit)
        if args.commit:
            print(f"Inserted {n} FAQ rows from {path}")
        else:
            print("Dry-run only; no DB writes performed")
    else:
        await main(path)


if __name__ == "__main__":
    asyncio.run(cli(sys.argv[1:]))
