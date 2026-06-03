from cbas_linebot.intents.classifier import _looks_like_quota_request, _extract_security_code, _extract_quantity
from cbas_linebot.features.faq.admin import _looks_like_quota_question, build_context_learning_candidates


def test_quota_gate_recognizes_common_quota_questions():
    samples = [
        "滙德一有額度給嗎？",
        "請問47491有嗎？需要15",
        "請問一下32571有額度嗎？",
        "47602有額度嗎？",
        "這一檔目前溢價太高，請問額度可以保留多久？",
    ]
    assert all(_looks_like_quota_request(s) for s in samples)
    assert _extract_security_code("請問47491有嗎？需要15") == "47491"
    assert _extract_quantity("亞力額度只有2張？") == 2


def test_quota_and_order_tasks_are_not_faq_learning_candidates():
    rows = [
        {"MessageID": 1, "LineID": "U1", "Role": "user", "Content": "請問47491有嗎？需要15", "TaskID": 10, "TaskType": "quota", "CreatedAt": "2026-05-29 09:00:00"},
        {"MessageID": 2, "LineID": "U1", "Role": "assistant", "Content": "已登記額度詢問", "TaskID": 10, "TaskType": "quota", "CreatedAt": "2026-05-29 09:00:02"},
        {"MessageID": 3, "LineID": "U2", "Role": "user", "Content": "我要如何掛單", "TaskID": 11, "TaskType": "system_help", "CreatedAt": "2026-05-29 09:01:00"},
    ]
    candidates = build_context_learning_candidates(rows)
    assert len(candidates) == 1
    assert candidates[0]["Question"] == "我要如何掛單"
    assert _looks_like_quota_question("亞力額度只有2張？")
