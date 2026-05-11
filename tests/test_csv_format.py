"""Verify CSV byte-for-byte matches the established middle-office contract."""

from __future__ import annotations

from datetime import datetime

from cbas_linebot.features.order.handler import _build_csv_text, _build_serial


def test_build_csv_text_matches_sample():
    text = _build_csv_text(
        cusid="E123567638",
        code="36913",
        bs="B",
        qty=8,
        price=122.65,
        serial="2026050511553",
    )
    expected = (
        "身分證,證券代號,BS,張數,價格,流水號\n"
        "E123567638,36913,B,8,122.65,2026050511553\n"
        "END"
    )
    assert text == expected


def test_serial_format_yyyymmdd_plus_5digits():
    now = datetime(2026, 5, 5, 3, 12, 33)
    full, tail = _build_serial(now)
    assert tail == f"{3*3600 + 12*60 + 33:05d}"
    assert full == f"20260505{tail}"
    assert len(full) == 13
