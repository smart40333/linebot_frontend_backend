from __future__ import annotations

import csv
from pathlib import Path

from docx import Document

from cbas_linebot.features.learning import ingest_faq, miner


def test_docx_faq_parser_extracts_authored_qa_pairs(tmp_path: Path):
    docx_path = tmp_path / "authored_faq.docx"
    doc = Document()
    doc.add_heading("開戶 FAQ", level=1)
    doc.add_paragraph("Q1：如何開戶？")
    doc.add_paragraph("A1：請準備雙證件並依照線上流程申請。")
    doc.add_paragraph("Q2：何時可以交易？")
    doc.add_paragraph("A2：開戶審核完成後即可交易。")
    doc.save(docx_path)

    entries = ingest_faq.parse_docx(docx_path)

    assert len(entries) == 2
    assert entries[0]["category"] == "開戶 FAQ"
    assert entries[0]["question"] == "如何開戶？"
    assert entries[0]["answer"] == "請準備雙證件並依照線上流程申請。"
    assert all(entry["approved_source"] is True for entry in entries)


def test_docx_non_faq_is_not_auto_approved(tmp_path: Path):
    docx_path = tmp_path / "notes.docx"
    doc = Document()
    doc.add_heading("內部會議紀錄", level=1)
    doc.add_paragraph("客戶詢問交易問題，營業員回覆另行確認。")
    doc.save(docx_path)

    entries = ingest_faq.parse_docx(docx_path)

    assert len(entries) == 1
    assert entries[0]["approved_source"] is False
    assert entries[0]["question"] == "內部會議紀錄"


def test_history_csv_miner_outputs_pending_review_candidates(tmp_path: Path):
    chat_path = tmp_path / "1000_20260501_20260501_customer.csv"
    with chat_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Sender type", "Sender name", "Date", "Time", "Message"])
        writer.writerow(["User", "customer", "2026/05/01", "09:00:00", "請問如何查詢庫存？"])
        writer.writerow(["Account", "agent", "2026/05/01", "09:01:00", "請到功能選單點選庫存查詢，即可查看目前庫存。"])

    candidates = miner.mine_history_csv_folder(chat_path.parent)

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.status == "pending"
    assert candidate.question == "請問如何查詢庫存？"
    assert candidate.answer == "請到功能選單點選庫存查詢，即可查看目前庫存。"
    assert candidate.source_kind == "history_csv"
    assert candidate.risk_level == "medium"
