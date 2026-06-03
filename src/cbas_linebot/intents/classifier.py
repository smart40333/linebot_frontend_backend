"""Single-LLM-call message classifier.

Inputs:  text, customer-bound flag, active-task summary.
Outputs: an `IntentResult` — the chosen intent + any pre-extracted slots.

Crucially, the LLM is *only* asked to classify and extract structured fields.
It never makes side-effect decisions (bind / write CSV / push). Those happen
in the per-intent handlers (see `intents/router.py`).
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from enum import StrEnum

from cbas_linebot.core.config import settings
from cbas_linebot.integrations import openai_client
from cbas_linebot.storage.repos import llm_run

log = logging.getLogger(__name__)
PROMPT_VERSION = "intent_classifier_v1"

QUOTA_WORDS = (
    "額度", "有額度", "沒有額度", "還有嗎", "有嗎", "能給", "可以給", "可以買幾張",
    "可買幾張", "能買幾張", "可以拆", "能拆", "留多久", "保留多久", "回覆張數",
)


def _extract_security_code(text: str) -> str:
    m = re.search(r"(?<!\d)(\d{4,6})(?!\d)", text or "")
    return m.group(1) if m else ""


def _extract_quantity(text: str) -> int:
    matches = re.findall(r"(\d+)\s*張", text or "")
    if matches:
        try:
            return int(matches[-1])
        except ValueError:
            return 0
    return 0


def _looks_like_quota_request(text: str) -> bool:
    clean = (text or "").strip()
    if not clean:
        return False
    has_quota_word = any(w in clean for w in QUOTA_WORDS)
    if not has_quota_word:
        return False
    explicit_order = any(w in clean for w in ("買進", "賣出", "下單", "委託")) or bool(re.search(r"\b[BS]\b|@", clean, re.I))
    if explicit_order and not ("額度" in clean or "可以給" in clean or "能給" in clean):
        return False
    return True


class Intent(StrEnum):
    IDENTITY    = "identity"      # 客戶提供姓名 + Email 做身分綁定
    ORDER       = "order"         # 下單意圖（買 / 賣，可能含證券代號 / 張數 / 價格）
    QUOTA       = "quota"         # 詢問可用額度（「還有額度嗎」「能買幾張」）
    SETTLEMENT  = "settlement"    # 交割款 / 扣款 / T+2 / 違約交割
    CBAS_QA     = "cbas_qa"       # CBAS 商品 / 業務相關問答
    SYSTEM_HELP = "system_help"   # APP / 中台 / 系統操作問題
    UNCLEAR     = "unclear"       # 看不懂 → handoff


@dataclass
class IntentResult:
    intent: Intent
    confidence: str = "high"           # "high" | "medium" | "low"

    # Identity slots
    name: str = ""
    email: str = ""

    # Order slots
    security_code: str = ""
    security_name: str = ""
    bs: str = ""                        # "B" | "S" | ""
    quantity: int = 0
    price: float = 0.0

    # Free-form note for the handler (LLM-written summary of the request)
    summary: str = ""

    raw: dict = field(default_factory=dict)


SYSTEM = """\
你是 CBAS LINE Bot 的訊息分類器。輸入是客戶傳給 bot 的單一訊息和當前對話狀態。
你的工作只有兩件事：

1. 把訊息歸類到下面其中一個 intent：
   - identity      ：客戶在提供姓名 + Email，要做身分驗證 / 綁定。
   - order         ：客戶想買/賣可轉債（可能含代號、張數、價格、買賣別）。
   - quota         ：客戶在問「還有沒有額度」「可以買幾張」這類額度查詢。
   - settlement    ：交割款 / 扣款 / T+2 / 違約交割相關。
   - cbas_qa       ：CBAS 商品本身或業務面問題（履約 / 強贖 / 賣回 / 利率）。
   - system_help   ：APP / 中台 / 操作 / 登入 / 按鈕 等系統使用問題。
   - unclear       ：看不出客戶想做什麼。

2. 從訊息抽出對應的結構化欄位（intent 是哪個就只填哪些；其它留空）：
   - identity:   name, email
   - order:      security_code, security_name, bs(B/S), quantity, price
   - quota:      security_code, security_name, quantity (客戶想買的張數，若沒提就 0)
   - 其他 intent：留空

# 下單欄位抽取規則（很重要）
- security_code 只能放數字型可轉債代號，通常是 4–6 位數字，例如 36913、82993；不要把中文名稱放進 security_code。
- security_name 放中文 / 英文可轉債名稱或客戶提供的模糊標的文字，例如「宇瞻」、「宇瞻一」、「群聯三」。
- 若客戶說「宇瞻買進10張」但沒有數字代號，請填 security_name="宇瞻"、security_code=""。
- 若客戶只說「宇瞻10張」或「宇瞻 10張」這種標的名稱 + 張數、沒有其他文字，仍視為 order；security_name="宇瞻"、quantity=10、bs="B"（預設買進）、price=0，後續只詢問價格。
- 若沒有明確「賣 / 賣出 / sell / S」，但訊息看起來是下單且已有標的 + 張數，bs 預設填 "B"。
- 若客戶說「群聯三 S 7張@178」，請填 security_name="群聯三"、security_code=""、bs="S"、quantity=7、price=178。
- 若客戶說「買 82993 7張 178」，請填 security_code="82993"、security_name=""。

# 重要規則
- 只輸出 JSON，不要任何 markdown 或解釋文字。
- 不確定時 confidence="low"，intent 給最可能的，欄位寧缺勿濫。
- 「買36913 8張 122.65」這種一句完整下單 → intent=order，全欄位填好。
- 「還有額度嗎」沒給代號 → intent=quota，security_code 留空。
- 「中台沒跑出按鈕」→ system_help。
- 「我明天要繳多少」→ settlement。
- 「王小明 abc@def.com」→ identity，name="王小明" email="abc@def.com"。

# 輸出 JSON schema
{
  "intent": "identity|order|quota|settlement|cbas_qa|system_help|unclear",
  "confidence": "high|medium|low",
  "name": "",
  "email": "",
  "security_code": "",
  "security_name": "",
  "bs": "B|S|",
  "quantity": 0,
  "price": 0,
  "summary": "一句中文紀錄，描述客戶在做什麼"
}
"""


def _build_user_prompt(
    *, text: str, bound: bool, cusname: str | None,
    active_task: dict | None,
) -> str:
    state_lines = [
        f"customer.bound = {bound}",
        f"customer.cusname = {cusname or ''}",
    ]
    if active_task:
        state_lines.append(
            f"active_task = {{type: {active_task.get('type','')}, "
            f"status: {active_task.get('status','')}, "
            f"summary: {active_task.get('summary','')}}}"
        )
    state = "\n".join(state_lines)
    return f"# Conversation state\n{state}\n\n# Customer message\n{text}"


async def classify_message(
    *,
    text: str,
    bound: bool,
    cusname: str | None = None,
    active_task: dict | None = None,
    line_id: str | None = None,
    cusid: str | None = None,
) -> IntentResult:
    started = time.perf_counter()
    if _looks_like_quota_request(text):
        security_code = _extract_security_code(text)
        data = {
            "intent": "quota",
            "confidence": "high",
            "name": "",
            "email": "",
            "security_code": security_code,
            "security_name": "" if security_code else (text or "").strip(),
            "bs": "",
            "quantity": _extract_quantity(text),
            "price": 0,
            "summary": "客戶詢問額度或可給張數",
            "route_source": "deterministic_quota_gate",
        }
        await llm_run.insert(
            purpose="intent_classify", line_id=line_id, cusid=cusid,
            model="deterministic", prompt_version=PROMPT_VERSION,
            input_data={"system": "deterministic_quota_gate", "user": text}, output_data=data,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
        return IntentResult(
            intent=Intent.QUOTA,
            confidence="high",
            security_code=security_code,
            security_name=data["security_name"],
            quantity=data["quantity"],
            summary=data["summary"],
            raw=data,
        )
    user_prompt = _build_user_prompt(
        text=text, bound=bound, cusname=cusname, active_task=active_task,
    )
    input_data = {"system": SYSTEM, "user": user_prompt}
    try:
        resp = await openai_client.chat(
            model=settings.openai_classifier_model,
            messages=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        raw_str = resp["choices"][0]["message"].get("content") or "{}"
        try:
            data = json.loads(raw_str)
        except json.JSONDecodeError:
            data = {}
    except Exception as exc:
        log.exception("classifier failed")
        await llm_run.insert(
            purpose="intent_classify", line_id=line_id, cusid=cusid,
            model=settings.openai_classifier_model, prompt_version=PROMPT_VERSION,
            input_data=input_data, error=str(exc),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
        return IntentResult(intent=Intent.UNCLEAR, confidence="low",
                            summary=f"classifier error: {exc}", raw={})

    # Parse + coerce
    intent_raw = str(data.get("intent") or "unclear").lower()
    try:
        intent = Intent(intent_raw)
    except ValueError:
        intent = Intent.UNCLEAR

    def _f(k: str, default: float = 0.0) -> float:
        try:
            return float(data.get(k) or 0)
        except (TypeError, ValueError):
            return default

    def _i(k: str, default: int = 0) -> int:
        try:
            return int(data.get(k) or 0)
        except (TypeError, ValueError):
            return default

    bs = str(data.get("bs") or "").strip().upper()
    if bs not in ("B", "S"):
        bs = ""

    res = IntentResult(
        intent=intent,
        confidence=str(data.get("confidence") or "high").lower(),
        name=str(data.get("name") or "").strip(),
        email=str(data.get("email") or "").strip(),
        security_code=str(data.get("security_code") or "").strip(),
        security_name=str(data.get("security_name") or "").strip(),
        bs=bs,
        quantity=_i("quantity"),
        price=_f("price"),
        summary=str(data.get("summary") or "").strip(),
        raw=data,
    )

    await llm_run.insert(
        purpose="intent_classify", line_id=line_id, cusid=cusid,
        model=settings.openai_classifier_model, prompt_version=PROMPT_VERSION,
        input_data=input_data, output_data=data,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
    return res
