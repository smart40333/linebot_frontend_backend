from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
REVIEW_MD = ROOT / "docs" / "reviews" / "history_qa_candidates_docx_answered_for_review.md"
DOCX_PATH = ROOT / "learning_material" / "FAQ" / "統一證券CBAS開戶與交易攻略.docx"
PPTX_PATH = ROOT / "learning_material" / "FAQ" / "cbas_qa.pptx"
BACKUP_DIR = ROOT / "docs" / "reviews" / "db_backups"

REVIEW_SOURCE = REVIEW_MD.name
DOCX_SOURCE = DOCX_PATH.name
PPTX_SOURCE = PPTX_PATH.name
SOURCE_FILES = [REVIEW_SOURCE, DOCX_SOURCE, PPTX_SOURCE]
PLACEHOLDER_PREFIX = "（若選 edit"


@dataclass
class FaqEntry:
    category: str | None
    question: str
    answer: str
    source_file: str
    source_id: str | None = None


def _load_env() -> dict[str, str]:
    from dotenv import dotenv_values

    env = {k.lower(): v for k, v in dotenv_values(ROOT / ".env").items() if v is not None}
    for k, v in os.environ.items():
        env[k.lower()] = v
    return env


def _checked(line: str, label: str) -> bool:
    # Handles [v], [ v], [v ], [x], [ V ] before the label.
    return bool(re.search(r"\[[^\]]*[vxVX][^\]]*\]\s*" + re.escape(label), line))


def _field(block: str, label: str, next_labels: list[str]) -> str:
    next_pat = "|".join(re.escape(x) for x in next_labels)
    m = re.search(rf"\n- {re.escape(label)}:\s*(.*?)(?=\n\s*\n- (?:{next_pat}):|\n## HQA-|\Z)", block, re.S)
    return m.group(1).strip() if m else ""


def parse_review_md(path: Path = REVIEW_MD) -> tuple[list[FaqEntry], dict[str, int]]:
    text = path.read_text(encoding="utf-8")
    blocks = re.split(r"\n(?=## HQA-\d+)", text)
    entries: list[FaqEntry] = []
    stats = {"total": 0, "yes": 0, "edit": 0, "reject": 0, "skipped": 0}
    for block in blocks[1:]:
        hm = re.match(r"##\s+(HQA-\d+)\s+\[([^\]]+)\]", block)
        if not hm:
            continue
        hqa_id, category = hm.group(1), hm.group(2)
        stats["total"] += 1
        approve_m = re.search(r"\n- approve:\s*(.*)", block)
        approve = approve_m.group(1).strip() if approve_m else ""
        yes = _checked(approve, "yes")
        edit = _checked(approve, "edit")
        reject = _checked(approve, "reject")
        if reject:
            stats["reject"] += 1
            continue
        question = _field(block, "客戶問題", ["Word所述", "原chat回答", "我edit過後的回答", "source_ref", "notes"])
        word_answer = _field(block, "Word所述", ["原chat回答", "我edit過後的回答", "source_ref", "notes"])
        owner_answer = _field(block, "我edit過後的回答", ["source_ref", "notes"])
        if edit:
            answer = owner_answer.strip()
            stats["edit"] += 1
        elif yes:
            answer = word_answer.strip()
            stats["yes"] += 1
        else:
            # If the owner filled an edited answer but did not tick a box, keep it as edit.
            if owner_answer and not owner_answer.startswith(PLACEHOLDER_PREFIX):
                answer = owner_answer.strip()
                stats["edit"] += 1
            else:
                stats["skipped"] += 1
                continue
        if not question or not answer or answer.startswith(PLACEHOLDER_PREFIX):
            stats["skipped"] += 1
            continue
        entries.append(FaqEntry(category=category, question=question, answer=answer, source_file=REVIEW_SOURCE, source_id=hqa_id))
    return entries, stats


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def parse_docx_sections(path: Path = DOCX_PATH) -> list[FaqEntry]:
    from docx import Document

    doc = Document(str(path))
    raw: list[str] = []
    for p in doc.paragraphs:
        t = _clean_text(p.text)
        if t:
            raw.append(t)
    for table in doc.tables:
        for row in table.rows:
            cells = [_clean_text(c.text) for c in row.cells if _clean_text(c.text)]
            if cells:
                raw.append(" | ".join(cells))

    # Split the authored manual into semantically useful FAQ chunks.
    section_titles = {
        "開戶篇", "約定轉帳篇", "登錄電子交易平台篇", "加入官方LINE篇",
        "交易篇", "報價篇", "交易限制篇", "扣款交割篇", "庫存查詢篇",
        "可轉債知識篇", "手續費篇", "KYC篇",
    }
    sections: list[tuple[str, list[str]]] = []
    current = "統一證券CBAS開戶與交易攻略"
    buf: list[str] = []

    def flush() -> None:
        nonlocal buf
        body = [x for x in buf if x and x != current]
        if body:
            sections.append((current, body))
        buf = []

    for t in raw:
        compact = t.replace(" ", "")
        is_title = compact in section_titles or (compact.endswith("篇") and len(compact) <= 14)
        if is_title:
            flush()
            current = compact
        else:
            buf.append(t)
    flush()

    if not sections and raw:
        sections = [("統一證券CBAS開戶與交易攻略", raw)]

    entries: list[FaqEntry] = []
    for i, (title, body_parts) in enumerate(sections, start=1):
        answer = "\n".join(body_parts).strip()
        if not answer:
            continue
        q_title = title.replace("篇", "")
        question = f"CBAS {q_title} 如何辦理或注意什麼？"
        entries.append(FaqEntry(category=f"Word手冊/{title}", question=question, answer=answer, source_file=DOCX_SOURCE, source_id=f"DOCX-{i:03d}"))
    return entries


def _shape_text(shape) -> list[str]:
    out: list[str] = []
    if getattr(shape, "has_text_frame", False):
        for para in shape.text_frame.paragraphs:
            t = _clean_text("".join(run.text for run in para.runs))
            if t:
                out.append(t)
    if getattr(shape, "has_table", False):
        for row in shape.table.rows:
            cells = [_clean_text(cell.text) for cell in row.cells if _clean_text(cell.text)]
            if cells:
                out.append(" | ".join(cells))
    if getattr(shape, "shape_type", None) == 6:  # group
        for sub in shape.shapes:
            out.extend(_shape_text(sub))
    return out


def parse_pptx_slides(path: Path = PPTX_PATH) -> list[FaqEntry]:
    from pptx import Presentation

    prs = Presentation(str(path))
    entries: list[FaqEntry] = []
    for idx, slide in enumerate(prs.slides, start=1):
        texts: list[str] = []
        for shape in slide.shapes:
            texts.extend(_shape_text(shape))
        # Remove obvious duplicates while preserving order.
        seen: set[str] = set()
        texts = [t for t in texts if not (t in seen or seen.add(t))]
        if not texts:
            continue
        title = texts[0]
        body = "\n".join(texts[1:]).strip() or title
        question = f"CBAS APP/交易平台說明：{title}"
        entries.append(FaqEntry(category="PowerPoint教材", question=question, answer=body, source_file=PPTX_SOURCE, source_id=f"PPTX-{idx:03d}"))
    return entries


def dedupe(entries: Iterable[FaqEntry]) -> list[FaqEntry]:
    out: list[FaqEntry] = []
    seen: set[tuple[str, str]] = set()
    for e in entries:
        q = _clean_text(e.question)
        a = e.answer.strip()
        if not q or not a:
            continue
        key = (q, a[:300])
        if key in seen:
            continue
        seen.add(key)
        out.append(FaqEntry(e.category, q, a, e.source_file, e.source_id))
    return out


def embed_texts(texts: list[str], *, env: dict[str, str], batch_size: int = 64) -> list[list[float]]:
    import requests

    api_key = env.get("openai_api_key", "")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is missing")
    base_url = env.get("openai_base_url", "https://api.openai.com/v1").rstrip("/")
    model = env.get("openai_embedding_model", "text-embedding-3-small")
    vectors: list[list[float]] = []
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        resp = requests.post(f"{base_url}/embeddings", headers=headers, json={"model": model, "input": batch}, timeout=90)
        resp.raise_for_status()
        data = resp.json()["data"]
        data.sort(key=lambda row: row["index"])
        vectors.extend(row["embedding"] for row in data)
        print(f"embedded {min(i + batch_size, len(texts))}/{len(texts)}")
    return vectors


def connect_db(env: dict[str, str]):
    import pymssql

    server = env.get("linebot_db_server", "")
    user = env.get("linebot_db_user", "")
    password = env.get("linebot_db_password", "")
    database = env.get("linebot_db_name", "CBAS_LineBot")
    if not server or not user or not password:
        raise RuntimeError("LineBot DB server/user/password is missing")
    return pymssql.connect(server=server, user=user, password=password, database=database, charset="UTF-8", login_timeout=10, timeout=60)


def backup_active_faq(conn) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = BACKUP_DIR / f"faq_active_backup_before_curated_import_{ts}.json"
    cur = conn.cursor(as_dict=True)
    cur.execute("SELECT FaqID, Category, Question, Answer, SourceFile, EmbeddingModel, Status, CreatedAt, UpdatedAt FROM dbo.FAQ WHERE Status='active' ORDER BY FaqID")
    rows = list(cur.fetchall())
    for r in rows:
        for k in ("CreatedAt", "UpdatedAt"):
            if r.get(k) is not None:
                r[k] = str(r[k])
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def db_counts(conn) -> dict[str, int]:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM dbo.FAQ WHERE Status='active'")
    active = int(cur.fetchone()[0])
    cur.execute("SELECT COUNT(*) FROM dbo.FAQ WHERE Status='active' AND EmbeddingJson IS NOT NULL")
    searchable = int(cur.fetchone()[0])
    return {"active": active, "searchable": searchable}


def commit_entries(entries: list[FaqEntry], vectors: list[list[float]], env: dict[str, str]) -> dict:
    if len(entries) != len(vectors):
        raise RuntimeError("entries/vector count mismatch")
    model = env.get("openai_embedding_model", "text-embedding-3-small")
    conn = connect_db(env)
    try:
        before = db_counts(conn)
        backup_path = backup_active_faq(conn)
        cur = conn.cursor()
        placeholders = ",".join(["%s"] * len(SOURCE_FILES))
        cur.execute(f"UPDATE dbo.FAQ SET Status='inactive', UpdatedAt=GETDATE() WHERE Status='active' AND SourceFile IN ({placeholders})", tuple(SOURCE_FILES))
        deactivated = cur.rowcount
        insert_sql = """
            INSERT INTO dbo.FAQ
                (Category, Question, Answer, SourceFile, EmbeddingJson, EmbeddingModel, Status)
            VALUES (%s, %s, %s, %s, %s, %s, 'active')
        """
        for e, vec in zip(entries, vectors):
            cur.execute(insert_sql, (e.category, e.question, e.answer, e.source_file, json.dumps(vec), model))
        conn.commit()
        after = db_counts(conn)
        return {"before": before, "after": after, "backup_path": str(backup_path), "deactivated": deactivated, "inserted": len(entries)}
    finally:
        conn.close()


def build_entries() -> tuple[list[FaqEntry], dict]:
    review_entries, review_stats = parse_review_md()
    docx_entries = parse_docx_sections()
    pptx_entries = parse_pptx_slides()
    all_entries = dedupe([*review_entries, *docx_entries, *pptx_entries])
    stats = {
        "review": review_stats,
        "review_entries": len(review_entries),
        "docx_entries": len(docx_entries),
        "pptx_entries": len(pptx_entries),
        "total_after_dedupe": len(all_entries),
    }
    return all_entries, stats


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(description="Import owner-reviewed FAQ MD + Word + PowerPoint into dbo.FAQ")
    ap.add_argument("--commit", action="store_true", help="write to DB; without this, parse/count only")
    ap.add_argument("--preview", type=int, default=5)
    args = ap.parse_args(argv)

    entries, stats = build_entries()
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    for e in entries[:args.preview]:
        print(f"PREVIEW [{e.source_file}] {e.category} :: {e.question} -> {e.answer[:80].replace(chr(10), ' ')}")
    if not args.commit:
        print("dry-run only; no DB writes")
        return
    env = _load_env()
    vectors = embed_texts([e.question for e in entries], env=env)
    result = commit_entries(entries, vectors, env)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
