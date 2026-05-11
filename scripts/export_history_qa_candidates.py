from __future__ import annotations

import argparse
import csv
import hashlib
import re
from pathlib import Path

from cbas_linebot.features.learning.miner import mine_history_csv_folder, HistoryFaqCandidate

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHAT_DIR = ROOT / "learning_material" / "chats"
DEFAULT_OUT_DIR = ROOT / "docs" / "reviews"

EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RX = re.compile(r"(?<!\d)(?:09\d{2}[-\s]?\d{3}[-\s]?\d{3}|0\d{1,2}[-\s]?\d{6,8})(?!\d)")
TW_ID_RX = re.compile(r"\b[A-Z][12]\d{8}\b", re.IGNORECASE)
ACCOUNT_RX = re.compile(r"(?<!\d)\d{8,14}(?!\d)")
URL_RX = re.compile(r"https?://\S+")

SKIP_ANSWER_RX = re.compile(
    r"(不好意思，目前不太理解|已將您的訊息轉給客服|請問有需要什麼協助|您好，請問|謝謝|^OK$|^ok$|^收到$)"
)
CATEGORY_RULES = [
    ("開戶/綁定", re.compile(r"開戶|綁定|email|Email|EMAIL|身分|驗證|登入|帳號")),
    ("下單/委託", re.compile(r"下單|委託|買進|賣出|成交|張|價格|取消")),
    ("額度", re.compile(r"額度|可買|庫存")),
    ("交割/款項", re.compile(r"交割|扣款|款項|入金|出金|匯款")),
    ("行情/報價/續約", re.compile(r"報價|百元|利率|到期日|續約|選擇權")),
    ("CBAS/操作", re.compile(r"CBAS|APP|app|操作|權利金|手續費")),
]
DYNAMIC_OR_TRADE_RX = re.compile(r"(報價|百元|利率|到期日|續約|選擇權|下單|委託|成交|額度|交易|買進|賣出|庫存)")
HIGH_RISK_EXPORT_RX = re.compile(r"(交割|扣款|款項|入金|出金|匯款|違約|權益|法規|申訴|賠償|身分證|個資)")

def redact(text: str) -> str:
    s = (text or "").strip().replace("\r\n", "\n").replace("\r", "\n")
    s = EMAIL_RX.sub("[EMAIL]", s)
    s = PHONE_RX.sub("[PHONE]", s)
    s = TW_ID_RX.sub("[ID]", s)
    s = URL_RX.sub("[URL]", s)
    # Avoid masking common CB codes/prices too aggressively by only masking long standalone numbers.
    s = ACCOUNT_RX.sub("[NUMBER]", s)
    return s

def one_line(text: str, max_len: int = 240) -> str:
    s = " ".join(redact(text).split())
    return s[:max_len] + ("…" if len(s) > max_len else "")

def category(q: str, a: str) -> str:
    text = f"{q}\n{a}"
    for name, rx in CATEGORY_RULES:
        if rx.search(text):
            return name
    return "一般FAQ"


def export_risk(original_risk: str, q: str, a: str) -> str:
    text = f"{q}\n{a}"
    if HIGH_RISK_EXPORT_RX.search(text):
        return "high"
    if DYNAMIC_OR_TRADE_RX.search(text):
        return "medium"
    return original_risk


def quality_score(c: HistoryFaqCandidate) -> int:
    q = redact(c.question)
    a = redact(c.answer)
    score = 0
    if 6 <= len(q) <= 120: score += 3
    if 15 <= len(a) <= 500: score += 3
    if any(m in q for m in ("請問", "?", "？", "怎麼", "如何", "可以", "能否")): score += 2
    if "\n" in a or "。" in a or "，" in a: score += 1
    if c.risk_level == "low": score += 2
    elif c.risk_level == "medium": score += 1
    if SKIP_ANSWER_RX.search(a): score -= 5
    if len(q) < 4 or len(a) < 10: score -= 5
    return score

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat-dir", type=Path, default=DEFAULT_CHAT_DIR)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--limit", type=int, default=200)
    args = ap.parse_args()

    candidates = mine_history_csv_folder(args.chat_dir)
    rows = []
    seen = set()
    for c in candidates:
        q = one_line(c.question, 260)
        a = one_line(c.answer, 420)
        if SKIP_ANSWER_RX.search(a):
            continue
        key = (q, a)
        if key in seen:
            continue
        seen.add(key)
        score = quality_score(c)
        if score < 3:
            continue
        risk = export_risk(c.risk_level, q, a)
        rows.append({
            "approve": "",
            "id": f"HQA-{len(rows)+1:04d}",
            "risk": risk,
            "category": category(c.question, c.answer),
            "score": score,
            "question": q,
            "proposed_answer": a,
            "source_ref": f"history_csv:{hashlib.sha1((c.source_file or 'unknown').encode('utf-8')).hexdigest()[:10]}",
            "notes": "",
        })

    risk_rank = {"low": 0, "medium": 1, "high": 2}
    rows.sort(key=lambda r: (risk_rank.get(r["risk"], 9), -int(r["score"]), r["category"], r["question"]))
    rows = rows[: args.limit]
    for i, r in enumerate(rows, 1):
        r["id"] = f"HQA-{i:04d}"

    args.out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.out_dir / "history_qa_candidates_for_approval.csv"
    md_path = args.out_dir / "history_qa_candidates_for_approval.md"

    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["approve", "id", "risk", "category", "score", "question", "proposed_answer", "source_ref", "notes"])
        writer.writeheader()
        writer.writerows(rows)

    counts = {}
    for r in rows:
        counts[r["risk"]] = counts.get(r["risk"], 0) + 1
    md = []
    md.append("# History Q&A candidates for owner approval\n")
    md.append("來源：learning_material/chats/*.csv；本檔已做基本 email/電話/身分證/長數字遮罩。\n")
    md.append("使用方式：在每筆前面勾選 approve / edit / reject；核准後才可寫入 active FAQ。\n")
    md.append(f"總候選輸出：{len(rows)}；風險統計：{counts}\n")
    for r in rows:
        md.append(f"## {r['id']} [{r['risk']}] {r['category']} score={r['score']}\n")
        md.append("- approve: [ ] yes  [ ] edit  [ ] reject\n")
        md.append(f"- Q: {r['question']}\n")
        md.append(f"- A: {r['proposed_answer']}\n")
        md.append(f"- source_ref: {r['source_ref']}\n")
        md.append("- notes:\n")
    md_path.write_text("\n".join(md), encoding="utf-8")

    print(f"mined_total={len(candidates)} exported={len(rows)}")
    print(f"csv={csv_path}")
    print(f"md={md_path}")
    print(f"risk_counts={counts}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
