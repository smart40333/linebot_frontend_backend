"""Order intent handler.

Classifier has already pre-extracted security_code / bs / quantity / price
from the message. This handler:
  1. If unbound → records a polite "請先綁定身分" message for Admin review.
  2. If slots complete → asks for final confirmation before CSV.
  3. If slots missing → records the specific missing-field prompt for Admin review.

Order responses are currently backend/Admin-only: exact text is saved to
MessageLog + Task.last_bot_text, but not pushed to LINE while wording is tuned.

P0.1 (audit 2026-05-06): if the LINE webhook resends the same `line_message_id`
(rare but possible) we short-circuit by checking OrderLog and not re-writing.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime
from pathlib import Path

from cbas_linebot.core.config import settings
from cbas_linebot.features.order import repo
from cbas_linebot.integrations import line_client  # imported for legacy tests; order responses do not call push_text
from cbas_linebot.intents import IntentResult
from cbas_linebot.storage.repos import message_log, task as task_repo


log = logging.getLogger(__name__)


_RX_NAME_QTY_ORDER = re.compile(
    r"^\s*(?P<name>[^\d\s@，,。；;：:]+)\s*(?P<qty>\d+)\s*張\s*$",
    re.IGNORECASE,
)
_RX_EXPLICIT_SELL = re.compile(r"(?:賣|賣出|sell|\bS\b)", re.IGNORECASE)
_RX_EXPLICIT_BUY = re.compile(r"(?:買|買進|buy|\bB\b)", re.IGNORECASE)
_RX_CODE_PRICE_SIDE_QTY = re.compile(
    r"^\s*(?P<code>\d{4,6})\s+(?P<price>\d+(?:\.\d+)?)\s*"
    r"(?P<side>買進|買|賣出|賣|buy|sell|B|S)\s*"
    r"(?P<qty>\d+)\s*(?:張)?\s*$",
    re.IGNORECASE,
)
_RX_CODE_PRICE_SIDE_QTY_COMPACT = re.compile(
    r"^\s*(?P<code>\d{4,6})\s*(?P<price>\d+(?:\.\d+)?)\s*"
    r"(?P<side>買進|買|賣出|賣|buy|sell|B|S)\s*"
    r"(?P<qty>\d+)\s*(?:張)?\s*$",
    re.IGNORECASE,
)
_RX_SIDE_CODE_PRICE_STAR_QTY = re.compile(
    r"^\s*(?P<side>買進|買|賣出|賣|buy|sell|B|S)\s+"
    r"(?P<code>\d{4,6})\s+"
    r"(?P<price>\d+(?:\.\d+)?)\s*[＊*xX]\s*"
    r"(?P<qty>\d+)\s*(?:張)?\s*$",
    re.IGNORECASE,
)
_RX_SIDE_STAR_QTY_AT_PRICE = re.compile(
    r"(?P<side>買進|買|賣出|賣|buy|sell|B|S)\s*[＊*xX]\s*"
    r"(?P<qty>\d+)\s*[@＠]\s*(?P<price>\d+(?:\.\d+)?)",
    re.IGNORECASE,
)


def looks_like_orderish_text(text: str) -> bool:
    """Return True for customer text that is clearly an order instruction.

    This intentionally catches multi-line order sheets and trader shorthand that
    the single-order parser cannot fully turn into one `IntentResult`, because
    identity gates must not consume those messages or push identity replies.
    Examples from production incidents:
    - ``66702復盛應用二 <> S*5@120.0 改價119.05``
    - many lines like ``16095   B*20@101.05`` / ``140202 S*22@101.45``
    """
    raw = (text or "").strip()
    if not raw:
        return False
    if build_orderish_intent(raw) is not None:
        return True

    orderish_lines = 0
    for line in raw.splitlines():
        s = line.strip()
        if not s:
            continue
        has_code = bool(re.search(r"\b\d{4,6}\b", s))
        has_side_qty_price = bool(_RX_SIDE_STAR_QTY_AT_PRICE.search(s))
        has_side = bool(_RX_EXPLICIT_BUY.search(s) or _RX_EXPLICIT_SELL.search(s))
        has_at_price = bool(re.search(r"[@＠]\s*\d+(?:\.\d+)?", s))
        if has_code and (has_side_qty_price or (has_side and has_at_price)):
            orderish_lines += 1

    if orderish_lines >= 1 and len(raw.splitlines()) <= 3:
        return True
    if orderish_lines >= 2:
        return True
    if orderish_lines >= 1 and any(k in raw for k in ("委託", "改價", "漲跌幅", "不掛")):
        return True
    return False


def build_orderish_intent(text: str, *, default_side: str = "") -> IntentResult | None:
    """Deterministic pre-gate for fresh order-shaped text.

    This is intentionally independent of the GPT-4o entrance classifier. It is
    used before merging into an old pending order so a new order like
    ``30882 10張`` cannot be misread as the old order's missing price, and a
    complete new order during ``pending_confirmation`` supersedes the stale one.
    """
    from cbas_linebot.intents import Intent

    raw = (text or "").strip()
    if not raw:
        return None

    compact = (
        _RX_SIDE_CODE_PRICE_STAR_QTY.match(raw)
        or _RX_CODE_PRICE_SIDE_QTY_COMPACT.match(raw)
        or _RX_CODE_PRICE_SIDE_QTY.match(raw)
    )
    if compact:
        side_token = compact.group("side")
        price_token = compact.group("price")
        return IntentResult(
            intent=Intent.ORDER,
            confidence="high",
            security_code=compact.group("code"),
            bs="S" if _RX_EXPLICIT_SELL.search(side_token) else "B",
            quantity=int(compact.group("qty")),
            price=float(price_token) if "." in price_token else int(price_token),
            summary="deterministic fresh compact order",
        )

    side = default_side if default_side in ("B", "S") else ""
    if _RX_EXPLICIT_SELL.search(raw):
        side = "S"
    elif _RX_EXPLICIT_BUY.search(raw):
        side = "B"

    m_code = re.search(r"\b(\d{4,6})\b", raw)
    m_qty = re.search(r"(\d+)\s*張", raw)
    m_at = re.search(r"[@＠]\s*(\d+(?:\.\d+)?)", raw)

    price: float = 0.0
    if m_at:
        price = float(m_at.group(1))
    elif re.search(r"改\s*價|改到|到", raw):
        # Correction semantics: use the final target price, not the first old
        # price mentioned in text such as "120 改價 125".
        no_qty = re.sub(r"\d+\s*張", " ", raw)
        nums = re.findall(r"\d+(?:\.\d+)?", no_qty)
        if nums:
            price = float(nums[-1])
    else:
        no_code_qty = raw
        if m_code:
            no_code_qty = no_code_qty[:m_code.start()] + " " + no_code_qty[m_code.end():]
        no_code_qty = re.sub(r"\d+\s*張", " ", no_code_qty)
        nums = re.findall(r"\d+(?:\.\d+)?", no_code_qty)
        if nums:
            price = float(nums[-1])

    qty = int(m_qty.group(1)) if m_qty else 0

    name = raw
    name = re.sub(r"^(?:我想|我要|想要|請幫我|幫我|麻煩)?\s*", "", name, flags=re.IGNORECASE)
    name = re.sub(r"(?:買進|賣出|買|賣|buy|sell|\bB\b|\bS\b)", " ", name, flags=re.IGNORECASE)
    name = re.sub(r"\b\d{4,6}\b", " ", name)
    name = re.sub(r"\d+\s*張", " ", name)
    name = re.sub(r"[@＠]\s*\d+(?:\.\d+)?", " ", name)
    if price > 0:
        name = re.sub(rf"(?<!\d){re.escape(str(int(price) if price.is_integer() else price))}(?!\d)", " ", name, count=1)
    name = re.sub(r"(?:可轉債|轉債|公司債|CB|改\s*價|改到|到)", " ", name, flags=re.IGNORECASE)
    name = re.sub(r"[\s，,。；;：:]+", " ", name).strip()

    has_security = bool(m_code or name)
    has_order_word = bool(_RX_EXPLICIT_BUY.search(raw) or _RX_EXPLICIT_SELL.search(raw))
    has_slots = bool(qty > 0 or price > 0)
    if not has_security or not (has_order_word or (m_code and has_slots) or (name and (has_order_word or qty > 0))):
        return None

    if not side and has_security and qty > 0:
        side = "B"

    return IntentResult(
        intent=Intent.ORDER,
        confidence="high",
        security_code=m_code.group(1) if m_code else "",
        security_name="" if m_code else name,
        bs=side,
        quantity=qty,
        price=price,
        summary="deterministic fresh order pre-gate",
    )


def normalize_order_intent(intent: IntentResult, text: str = "") -> IntentResult:
    """Deterministically repair common order-slot classifier mistakes."""
    from cbas_linebot.intents import Intent

    raw_text = (text or "").strip()
    orderish_text = looks_like_orderish_text(raw_text)
    bare = _RX_NAME_QTY_ORDER.match(raw_text)
    code_price_side_qty = (
        _RX_SIDE_CODE_PRICE_STAR_QTY.match(raw_text)
        or _RX_CODE_PRICE_SIDE_QTY.match(raw_text)
        or _RX_CODE_PRICE_SIDE_QTY_COMPACT.match(raw_text)
    )

    if code_price_side_qty and intent.intent != Intent.ORDER:
        intent.intent = Intent.ORDER
        intent.confidence = "medium"
        intent.summary = intent.summary or "code + price-before-side order draft"

    if code_price_side_qty:
        intent.security_code = code_price_side_qty.group("code")
        side_token = code_price_side_qty.group("side")
        intent.bs = "S" if _RX_EXPLICIT_SELL.search(side_token) else "B"
        intent.quantity = int(code_price_side_qty.group("qty"))
        price_token = code_price_side_qty.group("price")
        intent.price = float(price_token) if "." in price_token else int(price_token)

    if bare and intent.intent != Intent.ORDER:
        intent.intent = Intent.ORDER
        intent.confidence = "medium"
        intent.security_name = bare.group("name").strip()
        intent.quantity = int(bare.group("qty"))
        intent.summary = intent.summary or "bare security name + quantity order draft"

    if orderish_text and intent.intent != Intent.ORDER:
        intent.intent = Intent.ORDER
        intent.confidence = "high"
        intent.summary = intent.summary or "deterministic order-shaped text fallback"

    if intent.intent != Intent.ORDER:
        return intent

    code = (intent.security_code or "").strip()
    name = (intent.security_name or "").strip()

    # security_code is for numeric CB codes only; promote Chinese/free-text hints.
    if code and not code.isdigit():
        if not name:
            name = code
        code = ""

    if bare:
        if not code and not name:
            name = bare.group("name").strip()
        if not intent.quantity:
            intent.quantity = int(bare.group("qty"))

    intent.security_code = code
    intent.security_name = name

    if raw_text and _RX_EXPLICIT_SELL.search(raw_text):
        intent.bs = "S"
    elif raw_text and _RX_EXPLICIT_BUY.search(raw_text):
        intent.bs = "B"
    elif not intent.bs and (intent.security_code or intent.security_name) and intent.quantity > 0:
        intent.bs = "B"

    return intent


def _build_serial(now: datetime) -> tuple[str, str]:
    """Build (full_serial, tail_5) — YYYYMMDD + seconds-since-midnight zfill(5)."""
    seconds_today = now.hour * 3600 + now.minute * 60 + now.second
    tail = f"{seconds_today:05d}"
    full = f"{now.strftime('%Y%m%d')}{tail}"
    return full, tail


# Audit fix #1 (2026-05-06 follow-up): truly atomic, never-overwrite CSV.
#
# We use `os.open(... O_CREAT|O_EXCL|O_WRONLY)` because that's a SINGLE
# syscall that the kernel resolves atomically: if the file already exists
# the call raises FileExistsError. Two writers racing on the same path
# can never both succeed. We do NOT use os.replace() against the final
# target because that silently overwrites the winner.

def _atomic_write_csv(path: Path, body: str, encoding: str) -> Path:
    """Create `path` exclusively (FileExistsError if already present),
    write `body`, return `path`. On any write failure the partial file
    is removed so a retry can claim the slot."""
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(str(path), flags)
    encoded = body.encode(encoding)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(encoded)
    except Exception:
        try:
            os.remove(str(path))
        except OSError:
            pass
        raise
    return path


def _atomic_write_with_collision_retry(
    out_dir: Path, cusid: str, tail: str, body: str, encoding: str,
    max_attempts: int = 999,
) -> Path:
    """Atomic write with collision-safe filename. Tries
    `{cusid}_{tail}.csv` then `_2.csv`, `_3.csv`, … each attempt itself
    uses O_CREAT|O_EXCL so the loop is safe under concurrent writers."""
    target = out_dir / f"{cusid}_{tail}.csv"
    for n in range(1, max_attempts + 1):
        try:
            return _atomic_write_csv(target, body, encoding)
        except FileExistsError:
            target = out_dir / f"{cusid}_{tail}_{n + 1}.csv"
    raise RuntimeError(f"too many CSV collisions for {cusid} at tail={tail}")


def _build_csv_text(cusid: str, code: str, bs: str, qty: int, price: float, serial: str) -> str:
    """Middle-office CSV format (cp950 on disk)."""
    return (
        "身分證,證券代號,BS,張數,價格,流水號\n"
        f"{cusid},{code},{bs},{qty},{price},{serial}\n"
        "END"
    )


PROMPT_NOT_BOUND = (
    "下單前需要先完成身分綁定，請以一行傳送：\n"
    "「您的姓名 開戶 Email」\n"
    "例如：王小明 abc@example.com"
)


def _missing_fields(intent: IntentResult) -> list[str]:
    out: list[str] = []
    if not intent.security_code and not intent.security_name:
        out.append("證券代號")
    if not intent.bs:
        out.append("買賣別 (買 / 賣)")
    if not intent.quantity or intent.quantity <= 0:
        out.append("張數")
    if not intent.price or intent.price <= 0:
        out.append("價格")
    return out


def _missing_message(missing: list[str]) -> str:
    return (
        "您的委託資訊尚不完整，請補充以下欄位：\n"
        + "、".join(missing)
        + "\n例如：買 36913 8張 122.65"
    )


def _side_zh(side: str) -> str:
    return "買進" if side == "B" else "賣出" if side == "S" else "委託"


def _security_label(intent: IntentResult) -> str:
    if intent.security_name and intent.security_code:
        return f"{intent.security_name} ({intent.security_code})"
    return intent.security_name or intent.security_code


def _smart_missing_message(intent: IntentResult, missing: list[str]) -> str:
    label = _security_label(intent)
    side = _side_zh(intent.bs)
    if (
        missing == ["價格"]
        and label
        and intent.quantity > 0
        and intent.bs in ("B", "S")
    ):
        return f"請問「{label}」{intent.quantity} 張的委託價格是多少？例如：176"
    if (
        missing == ["張數", "價格"]
        and label
        and intent.bs in ("B", "S")
    ):
        return f"請問您要{side}「{label}」幾張、價格多少？例如：20張@110"
    if (
        missing == ["張數"]
        and label
        and intent.bs in ("B", "S")
        and intent.price > 0
    ):
        return f"請問您要{side}「{label}」幾張？例如：20張"
    return _missing_message(missing)


# ─── P0.3 + P0.6 fuzzy CB confirmation state ─────────────────────────────

CONFIRM_YES_TOKENS = {"是", "對", "沒錯", "對的", "yes", "y", "確認", "確定"}
CONFIRM_NO_TOKENS  = {"否", "不是", "不對", "不要", "不用", "先不要", "no", "n", "取消", "cancel"}


def should_escape_pending_confirmation(text: str) -> bool:
    """Return True when a message is clearly NOT an order confirmation reply.

    UAT round-3 follow-up: a stale pending_confirmation used to swallow every
    future message. Be conservative: keep order-shaped replies (是/否/編號,
    quantities/prices, buy/sell wording) in continue_confirmation, but release
    obvious greetings and explicit topic changes so they can be classified
    normally.
    """
    raw = (text or "").strip()
    if not raw:
        return False
    low = raw.lower()
    if low in CONFIRM_YES_TOKENS or low in CONFIRM_NO_TOKENS:
        return False
    if raw.isdigit():
        return False
    if _parse_isolated_slots(raw, missing=["bs", "quantity", "price"]):
        return False

    # Reuse the existing greeting detector without importing at module load
    # time. `unclear.handler` imports storage repos and line_client, so a local
    # import keeps the dependency one-way for normal order handling.
    try:
        from cbas_linebot.features.unclear.handler import looks_like_greeting
        if looks_like_greeting(raw):
            return True
    except Exception:
        pass

    # Explicit topic changes that should not be interpreted as an order
    # confirmation/correction.
    if "@" in raw and "." in raw:
        return True
    topic_keywords = (
        "額度", "交割", "扣款", "違約", "綁定", "驗證", "email", "mail",
        "cbs", "cbas", "客服", "中台", "系統", "登入", "app", "APP",
        "操作", "問題", "履約", "強贖", "賣回",
    )
    return any(k in raw for k in topic_keywords)


def _ask_confirm_single(name: str, code: str, side: str, qty: int, price: float) -> str:
    side_zh = "買進" if side == "B" else "賣出"
    return (
        f"已為您找到 1 檔對應的可轉債：\n"
        f"請問您是要 {side_zh} 「{name} ({code})」 {qty} 張 @ {price} 嗎？\n"
        f"請回覆「是」確認，或回覆其他完整代號 / 名稱。"
    )


def _ask_confirm_target(name: str, code: str, side: str) -> str:
    side_zh = "買進" if side == "B" else "賣出"
    return (
        f"已為您找到 1 檔對應的可轉債：\n"
        f"請問您是要 {side_zh} 「{name} ({code})」 嗎？\n"
        f"請回覆「是」確認標的，或回覆其他完整代號 / 名稱。"
    )


def _ask_single_resolved_missing(name: str, code: str, side: str, missing: list[str], qty: int = 0, price: float = 0.0) -> str:
    side_zh = "買進" if side == "B" else "賣出"
    label = f"{name} ({code})"
    prefix = f"已為您找到 1 檔對應的可轉債：{label}。\n"
    if missing == ["張數", "價格"]:
        return prefix + f"請問您要{side_zh}「{label}」幾張、價格多少？例如：20張@110"
    if missing == ["價格"] and qty > 0:
        return prefix + f"請問「{label}」{qty} 張的委託價格是多少？例如：176"
    if missing == ["張數"] and price > 0:
        return prefix + f"請問您要{side_zh}「{label}」幾張？例如：20張"
    return prefix + f"請問您要{side_zh}「{label}」幾張、價格多少？例如：20張@110"


def _save_pending_slot_state(intent: IntentResult, missing: list[str], line_message_id: str | None) -> dict:
    return {
        "order": {
            "security_code": intent.security_code,
            "security_name": intent.security_name,
            "bs": intent.bs,
            "quantity": intent.quantity,
            "price": intent.price,
            "missing_fields": missing,
            "pending_slot_fill": True,
            "source_line_message_id": line_message_id,
        }
    }


def _extract_orderish_side_and_query(text: str, default_side: str = "") -> tuple[str, str]:
    raw = (text or "").strip()
    side = default_side
    if _RX_EXPLICIT_SELL.search(raw):
        side = "S"
    elif _RX_EXPLICIT_BUY.search(raw):
        side = "B"
    query = raw
    had_order_prefix = bool(re.match(r"^(?:我想|我要|想要|請幫我|幫我|麻煩)?\s*(?:買進|賣出|買|賣|buy|sell|B|S)\s*", query, flags=re.IGNORECASE))
    query = re.sub(r"^(?:我想|我要|想要|請幫我|幫我|麻煩)?\s*(?:買進|賣出|買|賣|buy|sell|B|S)\s*", "", query, flags=re.IGNORECASE)
    if had_order_prefix:
        query = re.sub(r"\s*(?:可轉債|轉債|公司債|CB)\s*$", "", query, flags=re.IGNORECASE)
    query = query.strip(" ，,。；;：:")
    return side, query or raw



def _ask_choose(candidates: list[dict], side: str, qty: int, price: float) -> str:
    side_zh = "買進" if side == "B" else "賣出"
    listing = "\n".join(
        f"  {i+1}. {c['name']} ({c['code']})"
        for i, c in enumerate(candidates)
    )
    return (
        f"已為您找到 {len(candidates)} 檔可能對應的可轉債，"
        f"請選擇您要 {side_zh} {qty} 張 @ {price} 的標的：\n"
        f"{listing}\n"
        f"請回覆編號 (1-{len(candidates)})，或直接傳完整代號。"
    )


def _ask_choose_target(candidates: list[dict], side: str) -> str:
    side_zh = "買進" if side == "B" else "賣出"
    listing = "\n".join(
        f"  {i+1}. {c['name']} ({c['code']})"
        for i, c in enumerate(candidates)
    )
    return (
        f"已為您找到 {len(candidates)} 檔可能對應的可轉債，"
        f"請先確認您要 {side_zh} 的標的：\n"
        f"{listing}\n"
        f"請回覆編號 (1-{len(candidates)})，或直接傳完整代號。"
    )


def _ask_no_match(query: str) -> str:
    return (
        f"找不到「{query}」對應的可轉債。\n"
        f"請提供完整的證券代號（例如 36913）或上市可轉債的完整名稱。"
    )


async def _save_pending_confirmation(
    *, task_id: int, side: str, qty: int, price: float,
    candidates: list[dict], original_query: str, line_message_id: str | None,
) -> None:
    state = {
        "order": {
            "bs": side,
            "quantity": qty,
            "price": price,
            "fuzzy_query": original_query,
            "fuzzy_candidates": candidates,
            "pending_confirmation": True,
            "source_line_message_id": line_message_id,
        }
    }
    await task_repo.update(task_id, status="waiting_user", state=state,
                           summary=f"order awaiting CB confirmation ({len(candidates)} candidates)")


async def _record_internal_reply(*, line_id: str, cusid: str | None, cusname: str | None,
                                 text: str, task_id: int) -> None:
    """Record an order response for Admin/AI review without pushing to LINE.

    Wayne decision 2026-05-21: while testing, order replies and CSV failures
    stay backend/Admin-only because another middle-office system owns customer
    notification. The bot's job is to generate correct CSV/audit logs.
    """
    await message_log.insert(
        line_id=line_id, cusid=cusid, cusname=cusname,
        role="assistant", content=text, task_id=task_id,
    )
    await task_repo.update(task_id, last_bot_text=text)


async def handle(
    *,
    intent: IntentResult,
    line_id: str,
    text: str,
    cusid: str | None,
    cusname: str | None,
    task_id: int,
    line_message_id: str | None = None,
    confirmed: bool = False,
) -> None:
    intent = normalize_order_intent(intent, text=text)
    await task_repo.update(task_id, task_type="order")

    if not cusid:
        await _record_internal_reply(line_id=line_id, cusid=None, cusname=cusname,
                            text=PROMPT_NOT_BOUND, task_id=task_id)
        await task_repo.update(task_id, status="waiting_user",
                               summary="order: customer not bound — awaiting identity")
        return

    # P0.3: confirmed CB record required before CSV.
    # 1) Exact-match attempt on whichever field the classifier filled.
    code = (intent.security_code or "").strip()
    name = (intent.security_name or "").strip()
    if code:
        cb = await repo.find_by_code(code)
        if cb:
            code, name = cb["code"], cb["name"]
        else:
            code = ""  # exact lookup failed — drop, fall through to fuzzy
    if not code and name:
        cb = await repo.find_by_code(name)
        if cb:
            code, name = cb["code"], cb["name"]

    # 2) If still no exact CB but we have non-id slots (qty/price/side), do fuzzy
    #    search and ask the customer to confirm. NEVER auto-pick a candidate.
    if not code and (intent.security_code or intent.security_name):
        query = intent.security_code or intent.security_name
        if intent.bs and intent.quantity > 0 and intent.price > 0:
            candidates = await repo.fuzzy_search_cb(query, limit=5)
            if len(candidates) == 1:
                msg = _ask_confirm_single(
                    candidates[0]["name"], candidates[0]["code"],
                    intent.bs, intent.quantity, intent.price,
                )
            elif len(candidates) > 1:
                msg = _ask_choose(candidates, intent.bs, intent.quantity, intent.price)
            else:
                msg = _ask_no_match(query)
            await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                                text=msg, task_id=task_id)
            if candidates:
                await _save_pending_confirmation(
                    task_id=task_id, side=intent.bs,
                    qty=intent.quantity, price=intent.price,
                    candidates=candidates, original_query=query,
                    line_message_id=line_message_id,
                )
            else:
                await task_repo.update(
                    task_id, status="waiting_user",
                    summary=f"order: no CB match for {query!r}",
                )
            return

    # UAT round-2 fix (2026-05-06): only overwrite intent slots when the
    # lookup actually resolved a CB. If we clear them here on a failed
    # exact lookup, we lose the customer's original CB hint (e.g.
    # "宇瞻") and the slot-fill state ends up missing 證券代號 — forcing
    # the customer to re-type the CB on the next turn. Keeping the raw
    # hint lets continue_slot_fill re-run handle() once the missing
    # qty/price arrive, and the fuzzy gate then fires with the original
    # hint still intact.
    if code:
        intent.security_code = code
        intent.security_name = name
    # else: lookups failed, leave intent.security_code / intent.security_name
    # exactly as the classifier produced them so they survive into the
    # saved Task.StateJson for the next turn to re-resolve.

    missing = _missing_fields(intent)

    # UAT round-6: if the customer gave only a fuzzy CB name and direction
    # (e.g. "買宇瞻" / "買辛耘") but not the exact listed CB name/code, first
    # resolve and confirm the actual CB target before asking quantity/price.
    # Otherwise the bot asks "買宇瞻幾張" and only later reveals it picked
    # "宇瞻一", which feels like the LLM did not understand the CB master data.
    if (
        missing
        and not code
        and (intent.security_code or intent.security_name)
        and intent.bs in ("B", "S")
    ):
        query = intent.security_code or intent.security_name
        candidates = await repo.fuzzy_search_cb(query, limit=5)
        if candidates:
            if len(candidates) == 1:
                cb = candidates[0]
                intent.security_code = cb["code"]
                intent.security_name = cb["name"]
                msg = _ask_single_resolved_missing(
                    cb["name"], cb["code"], intent.bs, missing,
                    qty=intent.quantity, price=intent.price,
                )
                await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                                    text=msg, task_id=task_id)
                await task_repo.update(
                    task_id, status="waiting_user",
                    state=_save_pending_slot_state(intent, missing, line_message_id),
                    summary=f"order slot fill after single CB resolve: {missing}",
                )
            else:
                msg = _ask_choose_target(candidates, intent.bs)
                await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                                    text=msg, task_id=task_id)
                await _save_pending_confirmation(
                    task_id=task_id, side=intent.bs,
                    qty=intent.quantity, price=intent.price,
                    candidates=candidates, original_query=query,
                    line_message_id=line_message_id,
                )
            return
    if missing:
        await _record_internal_reply(
            line_id=line_id, cusid=cusid, cusname=cusname,
            text=_smart_missing_message(intent, missing), task_id=task_id,
        )
        # Audit fix #3 (2026-05-06 follow-up): persist whatever slots we
        # already have so the next message can complete the order without
        # the customer re-typing them.
        state = {
            "order": {
                "security_code": intent.security_code,
                "security_name": intent.security_name,
                "bs": intent.bs,
                "quantity": intent.quantity,
                "price": intent.price,
                "missing_fields": missing,
                "pending_slot_fill": True,
                "source_line_message_id": line_message_id,
            }
        }
        await task_repo.update(task_id, status="waiting_user", state=state,
                               summary=f"order slot fill: {missing}")
        return

    if code and not confirmed:
        candidates = [{"code": code, "name": name or code}]
        msg = _ask_confirm_single(name or code, code, intent.bs, intent.quantity, intent.price)
        await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                            text=msg, task_id=task_id)
        await _save_pending_confirmation(
            task_id=task_id, side=intent.bs,
            qty=intent.quantity, price=intent.price,
            candidates=candidates, original_query=code,
            line_message_id=line_message_id,
        )
        return

    # P0.1 idempotency: same LINE message ID already produced an OrderLog 'generated'?
    # → no-op (do not write a second CSV, do not push). The customer's middle-office
    # notification flow already handled the original.
    if line_message_id:
        prior = await repo.generated_order_for_message(line_message_id)
        if prior:
            log.info(
                "order dedupe: line_message_id=%s already produced OrderLogID=%s, skip",
                line_message_id, prior.get("OrderLogID"),
            )
            await task_repo.update(
                task_id, summary=f"duplicate order suppressed (OrderLogID={prior['OrderLogID']})",
            )
            await task_repo.close(task_id, status="done")
            return

    # P0.2: atomic, never-overwrite CSV write with collision-safe filename.
    now = datetime.now()
    serial, tail = _build_serial(now)
    out_dir = Path(settings.csv_output_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    body = _build_csv_text(cusid, code, intent.bs, intent.quantity, intent.price, serial)

    write_status = "generated"
    write_err: str | None = None
    final_path: Path | None = None
    try:
        final_path = _atomic_write_with_collision_retry(
            out_dir, cusid, tail, body, settings.csv_encoding,
        )
    except Exception as exc:
        write_status = "write_failed"
        write_err = str(exc)
        log.exception("CSV write failed for cusid=%s tail=%s", cusid, tail)

    await repo.insert_order_log(
        task_id=task_id, line_id=line_id, cusid=cusid, cusname=cusname,
        security_code=code, security_name=name or None,
        bs=intent.bs, quantity=intent.quantity, price=intent.price,
        serial=serial,
        csv_path=str(final_path) if final_path else None,
        status=write_status, error=write_err, source_message=text,
        line_message_id=line_message_id,
    )

    # Wayne decision 2026-05-21: even CSV failures remain Admin-only while the
    # project is in testing. Another middle-office system owns customer-facing
    # order notifications; this bot records the failure for Admin/AI review.
    if write_status != "generated":
        reply = "系統暫時無法處理您的委託，已通知後台同仁協助處理。"
        await _record_internal_reply(
            line_id=line_id, cusid=cusid, cusname=cusname,
            text=reply, task_id=task_id,
        )
        await task_repo.update(
            task_id,
            summary=f"order {code} {intent.bs} {intent.quantity}@{intent.price} CSV-FAIL",
        )
        await task_repo.close(task_id, status="handoff")
        return

    # CSV generated successfully — no customer push, internal-only audit.
    await message_log.insert(
        line_id=line_id, cusid=cusid, cusname=cusname,
        role="system",
        content=(
            f"order CSV generated: {name or code} {intent.bs} "
            f"{intent.quantity}@{intent.price} (serial {serial})"
        ),
        task_id=task_id,
    )
    await task_repo.update(
        task_id,
        summary=f"order {code} {intent.bs} {intent.quantity}@{intent.price}",
        last_bot_text="(CSV generated; customer notification handled by middle-office)",
    )
    await task_repo.close(task_id, status="done")


# ─── P0.6 multi-turn confirmation continuation ──────────────────────────

async def continue_confirmation(
    *,
    text: str,
    line_id: str,
    cusid: str | None,
    cusname: str | None,
    task_id: int,
    state: dict,
    line_message_id: str | None = None,
) -> None:
    """Called by the orchestrator on the NEXT customer message when an order
    Task is in `waiting_user` with `pending_confirmation=True`. The user's
    reply is interpreted as confirmation (是 / 編號 / 完整代號 / 否).
    """
    order = state.get("order") or {}
    candidates: list[dict] = order.get("fuzzy_candidates") or []
    side = order.get("bs", "")
    qty  = int(order.get("quantity") or 0)
    price = float(order.get("price") or 0)

    raw = (text or "").strip()
    low = raw.lower()
    reply_fields = _parse_code_qty_price_reply(raw)

    # 0) Fresh-order pre-gate: a complete/new order-shaped message during an
    # old confirmation supersedes the old pending state. Do this before fuzzy
    # continuation so text like "我要賣辛耘 8張 55" does not inherit the old
    # 宇瞻 quantity/price. Keep bare yes/no/numeric picks and same-candidate
    # compact replies in the normal confirmation path.
    fresh_intent = build_orderish_intent(raw, default_side="")
    candidate_codes = {str(c.get("code") or "") for c in candidates}
    if fresh_intent and (
        fresh_intent.security_name
        or (
            fresh_intent.security_code
            and fresh_intent.security_code not in candidate_codes
            and (fresh_intent.quantity > 0 or fresh_intent.price > 0)
        )
    ):
        await task_repo.update(
            task_id,
            state={},
            summary="old order pending_confirmation superseded by fresh order-shaped message",
        )
        await handle(
            intent=fresh_intent, line_id=line_id, text=text,
            cusid=cusid, cusname=cusname, task_id=task_id,
            line_message_id=line_message_id,
        )
        return

    # 1) explicit cancel
    if low in CONFIRM_NO_TOKENS:
        await _record_internal_reply(
            line_id=line_id, cusid=cusid, cusname=cusname,
            text="已取消這筆委託，需要重新下單請再傳一次完整資訊（例如：買 36913 8張 122.65）。",
            task_id=task_id,
        )
        await task_repo.update(task_id, summary="order cancelled by customer", state={})
        await task_repo.close(task_id, status="cancelled")
        return

    chosen: dict | None = None

    # 2) "是" — accept the single candidate
    if low in CONFIRM_YES_TOKENS and len(candidates) == 1:
        chosen = candidates[0]

    # 3) numeric pick "1"…"5"
    elif raw.isdigit() and 1 <= int(raw) <= len(candidates):
        chosen = candidates[int(raw) - 1]

    # 4) typed a code/name → exact lookup. Also accept compact replies like
    #    "24672 @350" / "24672@350 3張": the code selects the candidate and
    #    any supplied price/qty updates the pending order slots.
    if chosen is None and raw:
        lookup_code = reply_fields.get("security_code") or raw
        cb = await repo.find_by_code(str(lookup_code))
        if cb:
            chosen = {"code": cb["code"], "name": cb["name"]}
    if chosen is not None and reply_fields:
        from cbas_linebot.intents import Intent

        merged_qty = int(reply_fields.get("quantity", qty) or 0)
        merged_price = float(reply_fields.get("price", price) or 0)
        merged_side = str(reply_fields.get("bs", side) or side)
        intent_for_chosen = IntentResult(
            intent=Intent.ORDER,
            confidence="high",
            security_code=chosen["code"],
            security_name=chosen["name"],
            bs=merged_side,
            quantity=merged_qty,
            price=merged_price,
            summary=f"selected CB {chosen['code']} with inline slots",
        )
        missing_now = _missing_fields(intent_for_chosen)
        if missing_now:
            await task_repo.update(task_id, state={})
            await handle(
                intent=intent_for_chosen, line_id=line_id, text=text,
                cusid=cusid, cusname=cusname, task_id=task_id,
                line_message_id=line_message_id, confirmed=True,
            )
            return
        side, qty, price = merged_side, merged_qty, merged_price

    # 5) Audit fix #6 (2026-05-06 follow-up): if exact lookup missed AND the
    #    reply isn't a yes/no/numeric pick, treat it as a fresh fuzzy query
    #    (e.g. customer types a full CB name instead of a code). Refresh the
    #    candidate list and re-ask — exactly the behavior of the first turn.
    if (
        chosen is None and raw
        and low not in CONFIRM_YES_TOKENS
        and not (raw.isdigit() and 1 <= int(raw) <= len(candidates))
    ):
        new_side, new_query = _extract_orderish_side_and_query(raw, default_side=side)
        new_candidates = await repo.fuzzy_search_cb(new_query, limit=5)
        if len(new_candidates) == 1:
            if qty <= 0 or price <= 0:
                missing_now = []
                if qty <= 0:
                    missing_now.append("張數")
                if price <= 0:
                    missing_now.append("價格")
                msg = _ask_single_resolved_missing(
                    new_candidates[0]["name"], new_candidates[0]["code"],
                    new_side, missing_now, qty=qty, price=price,
                )
                await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                                    text=msg, task_id=task_id)
                from cbas_linebot.intents import Intent
                slot_intent = IntentResult(
                    intent=Intent.ORDER, confidence="high",
                    security_code=new_candidates[0]["code"],
                    security_name=new_candidates[0]["name"],
                    bs=new_side, quantity=qty, price=price,
                )
                await task_repo.update(
                    task_id, status="waiting_user",
                    state=_save_pending_slot_state(slot_intent, missing_now, line_message_id),
                    summary=f"order slot fill after switched CB resolve: {missing_now}",
                )
                return
            msg = _ask_confirm_single(
                new_candidates[0]["name"], new_candidates[0]["code"],
                new_side, qty, price,
            )
            await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                                text=msg, task_id=task_id)
            await _save_pending_confirmation(
                task_id=task_id, side=new_side, qty=qty, price=price,
                candidates=new_candidates, original_query=new_query,
                line_message_id=line_message_id,
            )
            return
        if len(new_candidates) > 1:
            msg = _ask_choose_target(new_candidates, new_side) if (qty <= 0 or price <= 0) else _ask_choose(new_candidates, new_side, qty, price)
            await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                                text=msg, task_id=task_id)
            await _save_pending_confirmation(
                task_id=task_id, side=new_side, qty=qty, price=price,
                candidates=new_candidates, original_query=new_query,
                line_message_id=line_message_id,
            )
            return
        # zero matches — fall through to the generic "couldn't interpret"
        # re-ask below, which still preserves the prior candidate list.

    # 6) UAT fix (2026-05-06): allow slot corrections during pending
    # confirmation. If the user's reply doesn't pick a candidate but does
    # contain new bs/qty/price values (e.g. "5張", "@140", "賣出 3張 189"),
    # update the pending state and re-ask the same candidate(s) with the
    # new values — instead of telling the customer "沒讀懂" and locking
    # the conversation.
    if chosen is None and raw and candidates:
        slot_updates = _parse_isolated_slots(
            raw, missing=["bs", "quantity", "price"],
        )
        if slot_updates:
            new_side  = slot_updates.get("bs",       side)
            new_qty   = int(slot_updates.get("quantity", qty))
            new_price = float(slot_updates.get("price",  price))
            if (new_side, new_qty, new_price) != (side, qty, price):
                if len(candidates) == 1:
                    msg = _ask_confirm_single(
                        candidates[0]["name"], candidates[0]["code"],
                        new_side, new_qty, new_price,
                    )
                else:
                    msg = _ask_choose(
                        candidates, new_side, new_qty, new_price,
                    )
                await _record_internal_reply(line_id=line_id, cusid=cusid,
                                    cusname=cusname, text=msg, task_id=task_id)
                await _save_pending_confirmation(
                    task_id=task_id, side=new_side, qty=new_qty,
                    price=new_price, candidates=candidates,
                    original_query=order.get("fuzzy_query") or "",
                    line_message_id=line_message_id,
                )
                return

    if chosen is None:
        # Couldn't interpret — keep the pending state and re-ask.
        if len(candidates) == 1:
            msg = (
                f"沒有讀懂您的回覆。\n"
                f"請回覆「是」確認「{candidates[0]['name']} ({candidates[0]['code']})」，"
                f"或直接傳完整代號 / 名稱。"
            )
        elif candidates:
            listing = "\n".join(
                f"  {i+1}. {c['name']} ({c['code']})"
                for i, c in enumerate(candidates)
            )
            msg = (
                f"沒有讀懂您的回覆。\n請從下列選擇編號 (1-{len(candidates)}) "
                f"或傳完整代號：\n{listing}"
            )
        else:
            msg = "請提供完整的證券代號（例如 36913）以繼續下單。"
        await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                            text=msg, task_id=task_id)
        return

    # Confirmed → resume order flow with the chosen CB. Reuse the regular
    # handle() path by constructing a synthetic IntentResult.
    from cbas_linebot.intents import Intent  # local import avoids cycle
    confirmed_intent = IntentResult(
        intent=Intent.ORDER, confidence="high",
        security_code=chosen["code"],
        security_name=chosen["name"],
        bs=side, quantity=qty, price=price,
        summary=f"confirmed CB {chosen['code']} after fuzzy lookup",
    )
    # clear state — we're past confirmation now
    await task_repo.update(task_id, state={})
    await handle(
        intent=confirmed_intent, line_id=line_id, text=text,
        cusid=cusid, cusname=cusname, task_id=task_id,
        line_message_id=line_message_id, confirmed=True,
    )


# ─── Audit fix #3 (2026-05-06 follow-up) — slot-fill continuation ──────

import re as _re

_RX_QTY     = _re.compile(r"(\d+)\s*張")
_RX_BS_BUY  = _re.compile(r"(?:^|[^\w])(買|買進|buy|B)(?:[^\w]|$)", _re.IGNORECASE)
_RX_BS_SELL = _re.compile(r"(?:^|[^\w])(賣|賣出|sell|S)(?:[^\w]|$)", _re.IGNORECASE)
_RX_CB_CODE = _re.compile(r"\b(\d{4,6})\b")
_RX_AT_PRICE = _re.compile(r"[@＠]\s*(\d+(?:\.\d+)?)")


def _parse_code_qty_price_reply(text: str) -> dict:
    """Parse compact candidate-selection replies during CB confirmation.

    Examples:
      - "24672 @350" -> security_code=24672, price=350
      - "24672@350 3張" -> security_code=24672, price=350, quantity=3
      - "賣 24672 3張 350" -> bs=S, security_code=24672, quantity=3, price=350

    This intentionally does not treat the first 4-6 digit token as price; when
    a code is present, later numeric tokens (or @price) are candidates for the
    price so the bot can preserve the selected CB and ask only for still-missing
    slots.
    """
    s = (text or "").strip()
    out: dict = {}
    if not s:
        return out

    if _RX_BS_BUY.search(s):
        out["bs"] = "B"
    elif _RX_BS_SELL.search(s):
        out["bs"] = "S"

    m_code = _RX_CB_CODE.search(s)
    if m_code:
        out["security_code"] = m_code.group(1)

    m_qty = _RX_QTY.search(s)
    if m_qty:
        out["quantity"] = int(m_qty.group(1))

    m_at = _RX_AT_PRICE.search(s)
    if m_at:
        out["price"] = float(m_at.group(1))
    elif m_code:
        # Remove the selected code and any qty token; the remaining last number
        # is a price in compact order replies like "24672 350".
        rest = s[:m_code.start()] + " " + s[m_code.end():]
        rest = _RX_QTY.sub(" ", rest)
        nums = _re.findall(r"\d+(?:\.\d+)?", rest)
        if nums:
            out["price"] = float(nums[-1])

    return out


def _parse_isolated_slots(text: str, missing: list[str]) -> dict:
    """When the classifier returns nothing useful for an isolated short reply
    like '8張' / '122.65' / '買' / '36913', try a pragmatic regex over the raw
    text using the known `missing` list to disambiguate."""
    s = (text or "").strip()
    out: dict = {}
    if not s:
        return out

    # bs — 買 / 賣
    if "buy_sell" in missing or "買賣別 (買 / 賣)" in missing or "bs" in missing:
        if _RX_BS_BUY.search(s):
            out["bs"] = "B"
        elif _RX_BS_SELL.search(s):
            out["bs"] = "S"

    # quantity
    if "quantity" in missing or "張數" in missing:
        m = _RX_QTY.search(s)
        if m:
            out["quantity"] = int(m.group(1))
        elif s.isdigit() and "price" not in missing:
            # bare integer and we don't expect a price → treat as qty
            out["quantity"] = int(s)

    # price — anything with a decimal point is a price; otherwise context
    if "price" in missing or "價格" in missing:
        # Strip any "N張" tokens before scanning — those digits belong to
        # quantity even when qty wasn't on the missing list.
        s_no_qty = _RX_QTY.sub(" ", s)
        nums = [t for t in _re.findall(r"\d+(?:\.\d+)?", s_no_qty)]
        if nums:
            for n in nums:
                if "." in n:
                    out["price"] = float(n); break
            else:
                # All-integer reply. We only refuse to extract price when
                # the integer is genuinely ambiguous: qty is missing AND
                # the original text had no 張-marker AND qty was not just
                # extracted in this same parse. Otherwise (qty already
                # consumed via 張, or qty wasn't missing in the first
                # place) the leftover integer must be price.
                #
                # Examples:
                #   "10張@145" missing=[qty,price] →
                #       had 張, qty just set → price=145 ✓
                #   "145" missing=[price] →
                #       qty not missing → price=145 ✓
                #   "8張" missing=[price] →
                #       stripping 張 leaves no digits → no price ✓
                #   "8" missing=[qty,price] →
                #       no 張, qty still missing → ambiguous, no price ✓
                had_zhang_marker = bool(_RX_QTY.search(s))
                qty_just_set = "quantity" in out
                ambiguous = (
                    "quantity" in missing
                    and not had_zhang_marker
                    and not qty_just_set
                )
                if not ambiguous:
                    out["price"] = float(nums[-1])

    # security_code (digits only)
    if "security_code" in missing or "證券代號" in missing:
        digits = [t for t in _re.findall(r"\b(\d{4,6})\b", s)]
        if digits and "price" not in out and "quantity" not in out:
            out["security_code"] = digits[0]

    return out


async def continue_slot_fill(
    *,
    text: str,
    line_id: str,
    cusid: str | None,
    cusname: str | None,
    task_id: int,
    state: dict,
    line_message_id: str | None = None,
) -> None:
    """Customer is replying to a slot-fill prompt. Merge prior state with
    whatever the new message gives us (regex first, classifier as backup),
    then re-enter `handle()` if everything is now present, or re-prompt."""
    from cbas_linebot.intents import classify_message  # local — avoids cycle
    from cbas_linebot.intents.classifier import Intent

    order = state.get("order") or {}
    missing = order.get("missing_fields", []) or []

    # 0) Fresh-order pre-gate before slot merging. This prevents a stale
    # pending_slot_fill that is missing price from turning a new CB code in
    # "30882 10張" into the old order's price.
    fresh_intent = build_orderish_intent(text, default_side="")
    if fresh_intent:
        old_code = str(order.get("security_code") or "")
        old_name = str(order.get("security_name") or "")
        new_security = fresh_intent.security_code or fresh_intent.security_name
        if new_security and new_security not in {old_code, old_name}:
            await task_repo.update(
                task_id,
                state={},
                summary="old order pending_slot_fill superseded by fresh order-shaped message",
            )
            await handle(
                intent=fresh_intent, line_id=line_id, text=text,
                cusid=cusid, cusname=cusname, task_id=task_id,
                line_message_id=line_message_id,
            )
            return

    # 1) Cheap regex on the raw reply.
    new_fields = _parse_isolated_slots(text, missing)

    # 2) Classifier as second-source — only adopt order-intent fields.
    if not new_fields:
        cls = await classify_message(
            text=text, bound=True, cusname=cusname,
            active_task={"type": "order", "status": "waiting_user",
                         "summary": "slot fill"},
            line_id=line_id, cusid=cusid,
        )
        if cls.intent == Intent.ORDER:
            if cls.security_code:  new_fields["security_code"]  = cls.security_code
            if cls.security_name:  new_fields["security_name"]  = cls.security_name
            if cls.bs:             new_fields["bs"]             = cls.bs
            if cls.quantity > 0:   new_fields["quantity"]       = cls.quantity
            if cls.price > 0:      new_fields["price"]          = cls.price

    if not new_fields:
        # Couldn't pull anything useful — re-ask with the same missing list.
        await _record_internal_reply(
            line_id=line_id, cusid=cusid, cusname=cusname,
            text=_missing_message(missing), task_id=task_id,
        )
        return

    # 3) Merge: prior wins on absence, new wins on presence.
    merged: dict = {
        "security_code":  order.get("security_code")  or "",
        "security_name":  order.get("security_name")  or "",
        "bs":             order.get("bs")             or "",
        "quantity":       int(order.get("quantity") or 0),
        "price":          float(order.get("price") or 0),
    }
    for k, v in new_fields.items():
        merged[k] = v

    # 4) Re-enter the regular handle() with the merged data; clear the
    #    pending state so handle() re-evaluates from scratch (including
    #    the CB lookup / fuzzy path / final write).
    await task_repo.update(task_id, state={})
    confirmed = IntentResult(
        intent=__import__("cbas_linebot.intents", fromlist=["Intent"]).Intent.ORDER,
        confidence="high",
        security_code=merged["security_code"],
        security_name=merged["security_name"],
        bs=merged["bs"],
        quantity=int(merged["quantity"]),
        price=float(merged["price"]),
        summary="slot-fill continuation",
    )
    await handle(
        intent=confirmed, line_id=line_id, text=text,
        cusid=cusid, cusname=cusname, task_id=task_id,
        line_message_id=line_message_id,
    )
