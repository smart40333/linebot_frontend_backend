from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCX_PATH = ROOT / "learning_material" / "FAQ" / "統一證券CBAS開戶與交易攻略.docx"
SRC_MD = ROOT / "docs" / "reviews" / "history_qa_candidates_for_approval.md"
OUT_MD = ROOT / "docs" / "reviews" / "history_qa_candidates_docx_answered_for_review.md"
OUT_CSV = ROOT / "docs" / "reviews" / "history_qa_candidates_docx_answered_for_review.csv"
KB_TXT = ROOT / "docs" / "reviews" / "cbas_docx_knowledge_extract.txt"

MASK_RULES = [
    (re.compile(r"[A-Z][12]\d{8}"), "[ID]"),
    (re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"), "[EMAIL]"),
    (re.compile(r"09\d{2}[- ]?\d{3}[- ]?\d{3}"), "[PHONE]"),
    (re.compile(r"https?://\S+"), "[URL]"),
]

def mask(s: str) -> str:
    out = s or ""
    for rx, repl in MASK_RULES:
        out = rx.sub(repl, out)
    return out.strip()


def read_docx_text() -> str:
    from docx import Document
    doc = Document(str(DOCX_PATH))
    parts: list[str] = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if t:
            parts.append(t)
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def parse_md_rows() -> list[dict]:
    text = SRC_MD.read_text(encoding="utf-8")
    chunks = re.split(r"\n(?=## HQA-\d+)", text)
    rows: list[dict] = []
    for ch in chunks:
        m = re.search(r"##\s+(HQA-\d+)\s+\[([^\]]+)\]\s+(.*?)\s+score=(\d+)", ch)
        if not m:
            continue
        q = re.search(r"\n- Q:\s*(.*?)(?=\n\s*\n- A:)", ch, re.S)
        a = re.search(r"\n- A:\s*(.*?)(?=\n\s*\n- source_ref:)", ch, re.S)
        src = re.search(r"\n- source_ref:\s*(.*)", ch)
        app = re.search(r"\n- approve:\s*(.*)", ch)
        notes = re.search(r"\n- notes:\s*(.*)", ch)
        rows.append({
            "id": m.group(1), "category": m.group(3), "risk": m.group(2), "score": m.group(4),
            "approve": app.group(1).strip() if app else "",
            "question": mask(q.group(1).strip()) if q else "",
            "proposed_answer": mask(a.group(1).strip()) if a else "",
            "source_ref": src.group(1).strip() if src else "",
            "notes": notes.group(1).strip() if notes else "",
        })
    return rows


def answer_for(q: str, old_a: str) -> tuple[str, str, str]:
    t = f"{q}\n{old_a}"
    # High-confidence question patterns from the owner-edited Q should win over
    # noisy historical admin answers.
    if re.search(r"CBAS如何設定|CBAS要怎麼|CBAS 怎麼|設定", q):
        return "CBAS設定/操作", "依手冊，客戶需先完成開戶、KYC 符合積極型、取得密碼並加入官方 LINE（LINE ID: PSC.CBAS），以開戶大名與留存 Mail 完成綁定。首次登入請先進統一 e指發或 e統金變更密碼，再進 CBAS 資訊網；後續可透過 LINE 功能查詢報價、部位、庫存與交易相關資訊。", "edit/approve"
    if re.search(r"掛牌|拆解日|拆解", q):
        return "可轉債/拆解", "依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。", "edit/approve"
    if re.search(r"KYC|kyc|風險屬性|積極型|承作", q):
        return "KYC/開戶", "依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。", "edit/approve"
    # Reject / non-FAQ patterns first.
    if re.search(r"棒球|大巨蛋|門票|抽獎|禮券|活動|生日|聚餐|午安|早安|方便問|可以問", t):
        return "非FAQ/閒聊", "這筆較像閒聊、活動通知或非標準客服知識，不建議納入 FAQ。", "reject"
    if re.search(r"競拍|證明|證券營業員|不是CB|不是 CB", t):
        return "非CBAS範圍", "本服務主要回答 CBAS 開戶、報價、交易、扣款與可轉債資產交換相關問題；一般 CB 競拍、證券資料證明或非 CBAS 業務，請洽客戶所屬證券營業員/分公司。", "edit/approve"
    # KYC / opening
    if re.search(r"KYC|kyc|風險屬性|積極型|承作|證券跟期貨", t):
        return "KYC/開戶", "依手冊，KYC（風險屬性等級）若有異動或未達積極型，不可承作可轉債資產交換選擇權（CBAS）。線上重作 KYC 須間隔七天；可從 e指發 APP「統一專區→KYC評估」或統一證券官網線上 KYC 評估作業更新。是否已符合承作資格仍需以系統/專人查核結果為準。", "edit/approve"
    if re.search(r"開戶|臨櫃|多久|文件|應備|自然人|法人|密碼條|密碼|LINE|line|Mail|mail|email|綁定|帳戶狀態", t):
        return "開戶/綁定", "依手冊，自然人開戶需本人與被授權人身分證及第二身分證明文件、銀行存摺封面影本、集保存摺封面影本；法人另需公司登記/授權等文件。開戶完成約需兩週，銀行和印時間較不確定；完成後會收到兩份密碼條，官方 LINE 加入後請填開戶大名與留存 Mail 進行綁定。若急需下單，請洽交易室/專人協助。", "edit/approve"
    # Trading and order
    if re.search(r"下單|委託|買進|賣出|買 |賣 |交易指示|刪單|改單|撤單|錄音", t):
        return "交易/下單", "依手冊，CBAS 有兩種交易指示方式：官方帳號內「交易指示表格」或在對話區寫明指示文字。文字指示需清楚寫明買賣別（買進/進/B/Buy 或 賣出/出/S/Sell）、可轉債代號/名稱、張數與價格，例如「288701 buy 5@102」。人工下單無法確保刪改單即時性，請預留刪改時間。", "edit/approve"
    if re.search(r"最低|五張|5張|張數", t):
        return "交易/張數限制", "依手冊，買進最低下單張數為五張（使用交易指示介面下單者除外）；賣出不限張數，可分批賣出。", "approve"
    if re.search(r"額度|報價表|請先詢問|未列於報價表|TCRI|庫存", t):
        return "額度/報價", "依手冊，報價表上標註「請先詢問」的標的，以及未列於報價表上的標的，需事先詢問額度。無擔保 TCRI 5~7 級有個別標的額度限制，也會限制客戶承作比例；TCRI 6~7 級限制更嚴。實際可承作額度需以系統/交易室確認為準。", "edit/approve"
    # Quote, premium, fees, payment
    if re.search(r"權利金|百元|報價|低於100|100以下|到期|放到到期|一張多少|成本|折現率|利率", t):
        return "權利金/報價", "依手冊，權利金＝[(成交價格－100)+百元報價]×1000，實際金額視成交價格與當天百元報價而定。若 CB 買在 100 元以下，成交總金額與成交張數×100,000 的差額可作為權利金減項；若計算後權利金為負，最低權利金為每張 100 元。百元價主要反映利息與手續費等因素，報價請以 CBAS 報價表/系統為準。", "edit/approve"
    if re.search(r"手續費|150|100元|100 元", t):
        return "手續費", "依手冊，手續費買進賣出僅收一次，目前標準為 150 元/張；當日同一檔 CB 買滿 10 張則降為 100 元/張，庫存達 200 張則不限張數皆為 100 元/張。手續費已包含在 CB 選擇權權利金百元報價中，賣出時不另收手續費。", "approve"
    if re.search(r"扣款|交割|匯款|轉帳|入金|出金|T\+2|帳號|銀行", t):
        return "扣款/交割", "依手冊，成交扣款為 T+2 日；若帳上無法扣到款項，早上會另行通知客戶將交割款匯入指定帳號。扣款授權尚未完成或急需交易時，須以匯款或轉帳方式交割。涉及客戶實際交割金額或帳務狀態，Bot 不直接回答金額，需轉由結算/專人確認。", "edit/approve"
    if re.search(r"庫存查詢|部位|損益|成交明細|部位表|通知", t):
        return "庫存/成交通知", "依手冊，當天有成交約下午三點寄發「當日成交明細」，內含新作權利金、應收應付交割資訊及已實現損益；下午三點半/四點左右寄發部位表，第一頁為最新庫存及參考未實現損益，第三頁可查已實現損益。也可使用官方 LINE 下方功能「部位查詢」查詢部位及參考未實現損益。", "approve"
    # CB product education
    if re.search(r"轉換|股票|轉換價格|合理價格|掛牌|拆解日|拆解|履約|賣回|創新板", t):
        if re.search(r"創新板", t):
            return "創新板", "依手冊，創新板標的可轉債需先簽署創新板風險預告書，並符合兩年以上證券交易經驗及財力/所得條件之一。是否可承作仍需以實際文件與審核結果為準。", "edit/approve"
        if re.search(r"掛牌|拆解日|拆解", t):
            return "可轉債/拆解", "依手冊，CB 發行日上市（櫃）屆滿 6 個交易日可拆解；個別標的實際日期仍需以官方/報價資訊與發行條件為準。", "edit/approve"
        return "可轉債知識", "依手冊，CB 發行後滿三個月之翌日起至到期日止可申請轉換；轉換股數可用 100,000 ÷ 轉換價格估算。轉換程序需聯絡所屬證券商分公司，攜帶集保存摺及原留印鑑辦理，約 3–5 個工作天，實際依股務代理程序為準。", "edit/approve"
    # Generic CBAS setup
    if re.search(r"CBAS如何設定|CBAS操作|CBAS要怎麼|CBAS 怎麼|設定", t):
        return "CBAS設定/操作", "依手冊，客戶需先完成開戶、KYC 符合積極型、取得密碼並加入官方 LINE（LINE ID: PSC.CBAS），以開戶大名與留存 Mail 完成綁定。首次登入請先進統一 e指發或 e統金變更密碼，再進 CBAS 資訊網；後續可透過 LINE 功能查詢報價、部位、庫存與交易相關資訊。", "edit/approve"
    return "需人工補充", "此題在手冊中沒有足夠明確或可直接對外使用的標準答案；建議保留 pending review，由管理員補充正式回答後再決定是否納入 FAQ。", "needs_admin_answer"


def main() -> None:
    doc_text = read_docx_text()
    KB_TXT.write_text(doc_text, encoding="utf-8")
    rows = parse_md_rows()
    out_rows: list[dict] = []
    for r in rows:
        cat, ans, suggestion = answer_for(r["question"], r["proposed_answer"])
        edit_checked = bool(re.search(r"\[[^\]]*v[^\]]*\]\s*edit", r["approve"], re.I))
        out_rows.append({
            "approve": r["approve"],
            "id": r["id"],
            "risk": r["risk"],
            "category": cat,
            "question": r["question"],
            "word_answer": ans,
            "original_chat_answer": r["proposed_answer"],
            "owner_edited_answer": ans if edit_checked else "（若選 edit，請在此填寫；匯入時以本欄為準）",
            "review_suggestion": suggestion,
            "source_ref": r["source_ref"],
            "notes": (r["notes"] + "; docx_rewrite_preserved_owner_md_edits").strip("; "),
            "import_rule": "yes=word_answer; edit=owner_edited_answer; reject=skip",
        })
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        writer.writeheader(); writer.writerows(out_rows)
    md: list[str] = []
    md.append("# History Q&A Candidates — FAQ review with Word / chat / owner-edit fields\n\n")
    md.append(f"Source manual: `{DOCX_PATH.name}`\n\n")
    md.append(f"Count: {len(out_rows)}\n\n")
    md.append("說明：本檔供人工驗證 FAQ 正確性；尚未寫入 DB。每題包含「客戶問題」、「Word所述」、「原chat回答」與「我edit過後的回答」。\n\n")
    md.append("匯入規則：\n")
    md.append("- 勾 yes：採用「Word所述」。\n")
    md.append("- 勾 edit：採用「我edit過後的回答」。\n")
    md.append("- 勾 reject：不納入 FAQ。\n")
    md.append("- 若勾 edit，請務必修改/填寫「我edit過後的回答」；後續匯入以該欄為準，不以 Word 或原 chat 回答為準。\n")
    for r in out_rows:
        md.append(f"\n## {r['id']} [{r['category']}] risk={r['risk']} suggestion={r['review_suggestion']}\n\n")
        md.append(f"- approve: {r['approve']}\n\n")
        md.append(f"- 客戶問題: {r['question']}\n\n")
        md.append(f"- Word所述: {r['word_answer']}\n\n")
        md.append(f"- 原chat回答: {r['original_chat_answer']}\n\n")
        md.append(f"- 我edit過後的回答: {r['owner_edited_answer']}\n\n")
        md.append(f"- source_ref: {r['source_ref']}\n\n")
        md.append(f"- notes: {r['notes']}\n")
    OUT_MD.write_text("".join(md), encoding="utf-8")
    print(f"wrote {len(out_rows)} rows\n{OUT_MD}\n{OUT_CSV}\n{KB_TXT}")

if __name__ == "__main__":
    main()
