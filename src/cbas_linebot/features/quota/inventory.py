"""Customer inventory / quota context from AS/400.

Business rule for Phase-1 Admin dashboard:
- Customer holdings are sourced from FSPFLIB.ASPROD.
- Only open/non-zero inventory rows are included: STORQTY <> 0.
- Dashboard groups by CB/security code and includes TCRI/rating context.
- Available-quota suggestion is based on customer's current cumulative TCRI mix:
  * TCRI 1-4 or normal guaranteed securities: unrestricted.
  * TCRI 5-9 combined may be at most 50% of current total STORQTY.
  * TCRI 6-9 combined may be at most 15% of current total STORQTY.
  * Guaranteed securities are treated as TCRI 1-4 unless the guarantee bank is
    板信銀行 or 陽信銀行; those special-bank guarantees are treated as TCRI 5.
"""

from __future__ import annotations

import math
import re
from decimal import Decimal
from typing import Any

from cbas_linebot.storage import db_as400
from cbas_linebot.storage import db_linebot

TCRI5_9_LIMIT_RATIO = 0.50
TCRI6_9_LIMIT_RATIO = 0.15
SPECIAL_GUARANTEE_BANKS = ("板信", "陽信")
GUARANTEE_KEYWORDS = (
    "有擔保",
    "擔保",
    "保證",
    "有保",
    "GUAR",
    "GUARANTEE",
    "GUARANTEED",
    "GTD",
)
SECURITY_CODE_RE = re.compile(r"^[A-Z0-9]{4,10}$")


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    return value


def _to_int(value: Any, default: int = 0) -> int:
    try:
        if value in (None, ""):
            return default
        return int(float(str(value).strip()))
    except Exception:
        return default


def _rows_as_clean_dicts(cursor) -> list[dict]:
    alias = {
        "SECURITYCODE": "SecurityCode",
        "SECURITYNAME": "SecurityName",
        "STORQTY": "StorQty",
        "CONTRACTCOUNT": "ContractCount",
        "FIRSTEFFDATE": "FirstEffDate",
        "LASTSETDATE": "LastSetDate",
        "PUTDATE": "PutDate",
        "PUTPRICE": "PutPrice",
        "EXERCISERATEPCT": "ExerciseRatePct",
        "STORPREMTOTAL": "StorPremTotal",
        "TCRICODE": "TcriCode",
        "CREDITRATING": "CreditRating",
        "RISKRATIO": "RiskRatio",
        "LIMITVALUEWAN": "LimitValueWan",
        "GUARANTEESTATUS": "GuaranteeStatus",
        "CMONEYUPDATEDATE": "CMoneyUpdateDate",
    }
    cols = [alias.get(str(c[0]).upper(), c[0]) for c in cursor.description]
    out: list[dict] = []
    for row in cursor.fetchall():
        d = {col: _clean(val) for col, val in zip(cols, row)}
        if not d.get("SecurityName"):
            d["SecurityName"] = d.get("SecurityCode") or ""
        out.append(d)
    return out


def _parse_tcri_level(tcri_code: Any) -> int | None:
    """Return numeric TCRI level for normal zero-padded codes like 0005."""
    raw = str(tcri_code or "").strip()
    if not raw:
        return None
    if raw.isdigit():
        level = int(raw)
        # ASTCRI generally stores TCRI as 0001..0008. Larger numeric values are
        # non-standard/unmapped; do not let the fallback regex read the last
        # digit of values like 5841 or 2895 as a fake TCRI level.
        return level if 1 <= level <= 10 else None
    m = re.search(r"(?:TCRI)?\s*([1-9]|10)\b", raw, re.IGNORECASE)
    if m:
        return int(m.group(1))
    return None


def _guarantee_kind(row: dict) -> str | None:
    """Return guarantee classification from CMoney CB_Info.

    Normal guaranteed securities are treated like TCRI 1-4.  If the guarantee
    bank is 板信銀行 or 陽信銀行, the security is treated as TCRI 5 per owner rule.
    """
    guarantee_status = str(row.get("GuaranteeStatus") or "").strip()
    status_upper = guarantee_status.upper()
    if guarantee_status:
        if any(word in guarantee_status for word in ("無", "未", "不")):
            return None
        if any(bank in guarantee_status for bank in SPECIAL_GUARANTEE_BANKS):
            return "special_bank_tcri5"
        if any(word in status_upper for word in GUARANTEE_KEYWORDS):
            return "guaranteed"
        # CMoney [債券擔保情形] may contain only the guarantor bank/name
        # (for example 華南商業銀行...) without the literal word 擔保.
        # A non-empty, non-negative value means the CB is guaranteed.
        return "guaranteed"
    text = " ".join(
        str(row.get(k) or "")
        for k in ("CreditRating", "TcriCode", "SecurityName")
    ).upper()
    if any(keyword.upper() in text for keyword in GUARANTEE_KEYWORDS):
        return "guaranteed"
    return None


def _is_guaranteed(row: dict) -> bool:
    return _guarantee_kind(row) in {"guaranteed", "special_bank_tcri5"}


def _display_tcri(row: dict) -> str:
    """Operator-facing TCRI label with guarantee policy annotation."""
    level = _parse_tcri_level(row.get("TcriCode"))
    level_text = str(level) if level is not None else ""
    guarantee_status = str(row.get("GuaranteeStatus") or "")
    guarantee_kind = _guarantee_kind(row)
    if guarantee_kind == "special_bank_tcri5":
        bank = "板信" if "板信" in guarantee_status else ("陽信" if "陽信" in guarantee_status else "板信/陽信")
        return f"5({bank}有擔)"
    if guarantee_kind == "guaranteed":
        return f"{level_text}(有擔)" if level_text else "1-4(有擔)"
    return level_text


def _quota_bucket(row: dict) -> tuple[str, str]:
    """Classify one security into an exclusive risk bucket.

    Exclusive buckets are used for raw holding distribution.  Formula policy
    groups are cumulative:
    - tcri5_9 = tcri5 + tcri6_9, cap 50% of total STORQTY.
    - tcri6_9 = tcri6_9, cap 15% of total STORQTY.
    """
    guarantee_kind = _guarantee_kind(row)
    if guarantee_kind == "special_bank_tcri5":
        return "tcri5", "有擔保但擔保銀行為板信/陽信，依規則視為 TCRI 5"
    if guarantee_kind == "guaranteed":
        return "unrestricted", "有擔保，視為 TCRI 1-4"
    level = _parse_tcri_level(row.get("TcriCode"))
    if level is None:
        return "unknown", "TCRI 未辨識"
    if 1 <= level <= 4:
        return "unrestricted", f"TCRI {level}"
    if level == 5:
        return "tcri5", "TCRI 5"
    if 6 <= level <= 9:
        return "tcri6_9", f"TCRI {level}"
    return "outside_policy", f"TCRI {level}"


def _bucket_label(bucket: str) -> str:
    return {
        "unrestricted": "TCRI 1-4 / 一般有擔保（不限制）",
        "tcri5": "TCRI 5（含板信/陽信擔保）",
        "tcri6_9": "TCRI 6-9",
        "tcri5_9_policy": "TCRI 5-9 合計（上限 50%）",
        "tcri6_9_policy": "TCRI 6-9 合計（上限 15%）",
        "outside_policy": "TCRI 10 以上 / 公式未定",
        "unknown": "TCRI 未辨識",
    }.get(bucket, bucket)


def _policy_limit(total_qty: int, policy_key: str) -> int | None:
    if policy_key == "tcri5_9_policy":
        return math.floor(total_qty * TCRI5_9_LIMIT_RATIO)
    if policy_key == "tcri6_9_policy":
        return math.floor(total_qty * TCRI6_9_LIMIT_RATIO)
    return None


def _policy_remaining(policy: dict) -> int:
    limit_qty = policy.get("LimitQty")
    if limit_qty is None:
        return 0
    return max(0, _to_int(limit_qty) - _to_int(policy.get("StorQty")))


def _is_security_code(value: str) -> bool:
    return bool(SECURITY_CODE_RE.fullmatch((value or "").strip().upper()))


def _search_security_candidates_from_linebot(raw: str) -> list[dict]:
    """Resolve admin-entered code/name using local CB_Info before AS/400 calls.

    AS/400 ASTCRI lookup expects a security code. Passing Chinese names like
    ``凌航二`` into the parameterized SUBSTR(...)=? predicate can trigger IBM i
    ODBC conversion errors, so names must be resolved against SQL Server first.
    Partial names can match multiple CBs, so callers must not silently pick one.
    """
    q = (raw or "").strip()
    if not q:
        return []
    pat = f"%{q}%"
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TOP 10 CodeKey AS SecurityCode,
                   CAST([名稱] AS NVARCHAR(200)) AS SecurityName
            FROM dbo.CB_Info
            WHERE CodeKey = ? OR CAST([名稱] AS NVARCHAR(200)) = ?
            ORDER BY CodeKey
            """,
            (q, q),
        )
        rows = cur.fetchall()
        if not rows:
            cur.execute(
                """
                SELECT TOP 10 CodeKey AS SecurityCode,
                       CAST([名稱] AS NVARCHAR(200)) AS SecurityName
                FROM dbo.CB_Info
                WHERE CodeKey LIKE ? OR CAST([名稱] AS NVARCHAR(200)) LIKE ?
                ORDER BY
                    CASE WHEN CodeKey LIKE ? THEN 0 ELSE 1 END,
                    CodeKey
                """,
                (pat, pat, f"{q}%"),
            )
            rows = cur.fetchall()
    return [
        {
            "code": str(row[0] or "").strip().upper(),
            "name": str(row[1] or "").strip(),
        }
        for row in rows
        if str(row[0] or "").strip()
    ]


def _resolve_security_code_from_linebot(raw: str) -> dict | None:
    candidates = _search_security_candidates_from_linebot(raw)
    return candidates[0] if len(candidates) == 1 else None


def _resolve_requested_security_code(security_code: str) -> dict:
    raw = (security_code or "").strip()
    normalized = raw.upper()
    if not raw:
        return {"code": "", "name": "", "input": "", "resolved": False, "ambiguous": False, "candidates": []}
    if _is_security_code(normalized):
        return {"code": normalized, "name": "", "input": raw, "resolved": True, "ambiguous": False, "candidates": []}
    candidates = _search_security_candidates_from_linebot(raw)
    if len(candidates) == 1 and candidates[0].get("code"):
        return {
            "code": str(candidates[0].get("code") or "").strip().upper(),
            "name": str(candidates[0].get("name") or "").strip(),
            "input": raw,
            "resolved": True,
            "ambiguous": False,
            "candidates": candidates,
        }
    return {
        "code": "",
        "name": "",
        "input": raw,
        "resolved": False,
        "ambiguous": len(candidates) > 1,
        "candidates": candidates,
    }


def _fetch_cmoney_guarantee_map(codes: list[str]) -> dict[str, dict]:
    clean_codes = sorted({str(c or "").strip().upper() for c in codes if str(c or "").strip()})
    if not clean_codes:
        return {}
    placeholders = ",".join("?" for _ in clean_codes)
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT [代號] AS SecurityCode,
                   [債券擔保情形] AS GuaranteeStatus,
                   [UpdateDate] AS CMoneyUpdateDate
            FROM dbo.CB_Info
            WHERE [代號] IN ({placeholders})
            """,
            tuple(clean_codes),
        )
        return {str(r.get("SecurityCode") or "").strip().upper(): r for r in db_linebot.rows_as_dicts(cur)}


def _merge_cmoney_guarantee(holdings: list[dict], target: dict | None = None) -> None:
    codes = [h.get("SecurityCode") for h in holdings]
    if target:
        codes.append(target.get("SecurityCode"))
    info_by_code = _fetch_cmoney_guarantee_map(codes)
    for row in holdings + ([target] if target else []):
        if not row:
            continue
        info = info_by_code.get(str(row.get("SecurityCode") or "").strip().upper())
        if info:
            row["GuaranteeStatus"] = info.get("GuaranteeStatus") or ""
            row["CMoneyUpdateDate"] = info.get("CMoneyUpdateDate")
        else:
            row["GuaranteeStatus"] = row.get("GuaranteeStatus") or ""


def _build_quota_distribution(holdings: list[dict]) -> dict:
    total_qty = sum(_to_int(h.get("StorQty")) for h in holdings)
    buckets: dict[str, dict] = {}
    for key in ("unrestricted", "tcri5", "tcri6_9", "outside_policy", "unknown"):
        buckets[key] = {
            "Bucket": key,
            "BucketLabel": _bucket_label(key),
            "StorQty": 0,
            "HoldingCount": 0,
            "RatioPct": 0.0,
            "RatioDisplay": "0.00%",
            "LimitRatioPct": None,
            "TotalStorQty": total_qty,
            "LimitQty": None,
            "RemainingQty": None,
            "IsOverLimit": False,
            "Securities": [],
        }
    for h in holdings:
        bucket, reason = _quota_bucket(h)
        qty = _to_int(h.get("StorQty"))
        item = buckets[bucket]
        item["StorQty"] += qty
        item["HoldingCount"] += 1
        item["Securities"].append({
            "SecurityCode": h.get("SecurityCode"),
            "SecurityName": h.get("SecurityName"),
            "StorQty": qty,
            "TcriCode": h.get("TcriCode"),
            "TcriDisplay": _display_tcri(h),
            "CreditRating": h.get("CreditRating"),
            "GuaranteeStatus": h.get("GuaranteeStatus"),
            "BucketReason": reason,
        })
    for item in buckets.values():
        item["RatioPct"] = round(item["StorQty"] / total_qty * 100, 2) if total_qty else 0.0
        item["RatioDisplay"] = f"{item['RatioPct']:.2f}%"
        item["TotalStorQty"] = total_qty

    policy_groups: dict[str, dict] = {}
    tcri5_9_qty = buckets["tcri5"]["StorQty"] + buckets["tcri6_9"]["StorQty"]
    tcri6_9_qty = buckets["tcri6_9"]["StorQty"]
    for key, qty, ratio in (
        ("tcri5_9_policy", tcri5_9_qty, TCRI5_9_LIMIT_RATIO),
        ("tcri6_9_policy", tcri6_9_qty, TCRI6_9_LIMIT_RATIO),
    ):
        limit_qty = _policy_limit(total_qty, key)
        policy_groups[key] = {
            "Bucket": key,
            "BucketLabel": _bucket_label(key),
            "StorQty": qty,
            "HoldingCount": None,
            "RatioPct": round(qty / total_qty * 100, 2) if total_qty else 0.0,
            "RatioDisplay": f"{(round(qty / total_qty * 100, 2) if total_qty else 0.0):.2f}%",
            "LimitRatioPct": round(ratio * 100),
            "TotalStorQty": total_qty,
            "LimitQty": limit_qty,
            "RemainingQty": max(0, limit_qty - qty) if limit_qty is not None else None,
            "IsOverLimit": qty > limit_qty if limit_qty is not None else False,
        }
    return {
        "TotalStorQty": total_qty,
        "Rule": "一般有擔保視為 TCRI 1-4；板信/陽信擔保視為 TCRI 5；TCRI 5-9 合計 <= 50%；TCRI 6-9 合計 <= 15%。",
        "Buckets": buckets,
        "PolicyGroups": policy_groups,
    }


def _fetch_security_tcri(cur, security_code: str) -> dict | None:
    code = (security_code or "").strip().upper()
    if not code or not _is_security_code(code):
        return None
    sql = """
        SELECT
            SUBSTR(t.BDE010, 1, 6) AS SecurityCode,
            MAX(b.BDE015) AS SecurityName,
            MAX(t.TCRICD) AS TcriCode,
            MAX(t.CREDITR) AS CreditRating,
            MAX(t.RISK) AS RiskRatio,
            MAX(t.LIMIVAL) AS LimitValueWan
        FROM FSPFLIB.ASTCRI t
        LEFT JOIN FSPFLIB.ASBDEM b
            ON SUBSTR(t.BDE010, 1, 6) = SUBSTR(b.BDE010, 1, 6)
        WHERE SUBSTR(t.BDE010, 1, 6) = ?
        GROUP BY SUBSTR(t.BDE010, 1, 6)
        FETCH FIRST 1 ROW ONLY
    """
    cur.execute(sql, code)
    rows = _rows_as_clean_dicts(cur)
    return rows[0] if rows else None


def _build_quota_decision(distribution: dict, target: dict | None, requested_security_code: str) -> dict | None:
    code = (requested_security_code or "").strip().upper()
    if not code:
        return None
    if not target:
        return {
            "SecurityCode": code,
            "Status": "target_not_found",
            "Message": "查不到詢問標的的 TCRI/評等資料，需人工確認後再給額度。",
            "SuggestedQty": 0,
        }
    bucket, reason = _quota_bucket(target)
    buckets = distribution.get("Buckets", {})
    policies = distribution.get("PolicyGroups", {})
    total_qty = distribution.get("TotalStorQty", 0)
    base = {
        "SecurityCode": target.get("SecurityCode") or code,
        "SecurityName": target.get("SecurityName") or "",
        "TcriCode": target.get("TcriCode"),
        "TcriDisplay": _display_tcri(target),
        "CreditRating": target.get("CreditRating"),
        "GuaranteeStatus": target.get("GuaranteeStatus"),
        "CMoneyUpdateDate": target.get("CMoneyUpdateDate"),
        "Bucket": bucket,
        "BucketLabel": _bucket_label(bucket),
        "BucketReason": reason,
        "TotalStorQty": total_qty,
    }
    if bucket == "unrestricted":
        return {
            **base,
            "Status": "unrestricted",
            "SuggestedQty": None,
            "SuggestedQtyDisplay": "不限制",
            "CurrentBucketQty": buckets.get("unrestricted", {}).get("StorQty", 0),
            "LimitQty": None,
            "PolicyGroupLabel": "TCRI 1-4 / 一般有擔保",
            "Message": "詢問標的屬 TCRI 1-4 或一般有擔保，視為不受 50%/15% 比例限制。",
        }
    if bucket == "tcri5":
        policy = policies.get("tcri5_9_policy", {})
        remaining = _policy_remaining(policy)
        status = "available" if remaining > 0 else "over_limit"
        return {
            **base,
            "Status": status,
            "SuggestedQty": remaining,
            "SuggestedQtyDisplay": f"{remaining} 張",
            "CurrentBucketQty": policy.get("StorQty", 0),
            "LimitQty": policy.get("LimitQty"),
            "PolicyGroup": "tcri5_9_policy",
            "PolicyGroupLabel": policy.get("BucketLabel"),
            "Message": (
                f"此標的按 {reason} 歸入 TCRI 5-9 合計群組；目前群組庫存 {policy.get('StorQty', 0)} 張，"
                f"上限 {policy.get('LimitQty')} 張，建議可給 {remaining} 張。"
            ),
        }
    if bucket == "tcri6_9":
        p59 = policies.get("tcri5_9_policy", {})
        p69 = policies.get("tcri6_9_policy", {})
        rem59 = _policy_remaining(p59)
        rem69 = _policy_remaining(p69)
        remaining = min(rem59, rem69)
        binding = p69 if rem69 <= rem59 else p59
        status = "available" if remaining > 0 else "over_limit"
        return {
            **base,
            "Status": status,
            "SuggestedQty": remaining,
            "SuggestedQtyDisplay": f"{remaining} 張",
            "CurrentBucketQty": binding.get("StorQty", 0),
            "LimitQty": binding.get("LimitQty"),
            "PolicyGroup": binding.get("Bucket"),
            "PolicyGroupLabel": binding.get("BucketLabel"),
            "Tcri5To9CurrentQty": p59.get("StorQty", 0),
            "Tcri5To9LimitQty": p59.get("LimitQty"),
            "Tcri5To9RemainingQty": rem59,
            "Tcri6To9CurrentQty": p69.get("StorQty", 0),
            "Tcri6To9LimitQty": p69.get("LimitQty"),
            "Tcri6To9RemainingQty": rem69,
            "Message": (
                f"此標的按 {reason} 歸入 TCRI 6-9；需同時通過 TCRI 5-9<=50% 與 TCRI 6-9<=15%。"
                f"目前 5-9 剩餘 {rem59} 張、6-9 剩餘 {rem69} 張，建議可給 {remaining} 張。"
            ),
        }
    return {
        **base,
        "Status": "manual_review",
        "SuggestedQty": 0,
        "SuggestedQtyDisplay": "需人工確認",
        "CurrentBucketQty": buckets.get(bucket, {}).get("StorQty", 0),
        "LimitQty": None,
        "Message": "詢問標的的 TCRI 不在目前公式涵蓋範圍內，需人工確認。",
    }


def fetch_customer_inventory(cusid: str, security_code: str = "") -> dict:
    """Fetch grouped ASPROD holdings for one customer from AS/400.

    Returns a JSON-ready contract used directly by the Admin dashboard.
    If security_code is provided, also returns quota_decision for that target.
    """
    cusid = (cusid or "").strip().upper()
    requested_security = _resolve_requested_security_code(security_code)
    security_code = requested_security["code"]
    if not cusid:
        return {
            "cusid": "",
            "source_status": "missing_cusid",
            "message": "請先輸入客戶 CUSID。",
            "holdings": [],
            "quota_context": [],
            "quota_distribution": _build_quota_distribution([]),
            "quota_decision": None,
        }

    sql = """
        SELECT
            a.CBCODE AS SecurityCode,
            MAX(b.BDE015) AS SecurityName,
            SUM(a.STORQTY) AS StorQty,
            COUNT(*) AS ContractCount,
            MIN(a.EFFDATE) AS FirstEffDate,
            MAX(a.SETDATE) AS LastSetDate,
            MAX(a.CBTPDT) AS PutDate,
            MAX(a.CBTPPRI) AS PutPrice,
            MAX(a.PERRATE) AS ExerciseRatePct,
            SUM(a.STORPREM) AS StorPremTotal,
            MAX(t.TCRICD) AS TcriCode,
            MAX(t.CREDITR) AS CreditRating,
            MAX(t.RISK) AS RiskRatio,
            MAX(t.LIMIVAL) AS LimitValueWan
        FROM FSPFLIB.ASPROD a
        LEFT JOIN FSPFLIB.ASBDEM b
            ON a.CBCODE = SUBSTR(b.BDE010, 1, 6)
        LEFT JOIN FSPFLIB.ASTCRI t
            ON a.CBCODE = SUBSTR(t.BDE010, 1, 6)
        WHERE a.CUSID = ?
          AND a.STORQTY <> 0
        GROUP BY a.CBCODE
        ORDER BY a.CBCODE
    """
    target = None
    with db_as400.connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, cusid)
        holdings = _rows_as_clean_dicts(cur)
        if security_code:
            target = _fetch_security_tcri(cur, security_code)

    _merge_cmoney_guarantee(holdings, target)
    distribution = _build_quota_distribution(holdings)
    decision = _build_quota_decision(distribution, target, security_code)
    quota_context = []
    for h in holdings:
        bucket, reason = _quota_bucket(h)
        quota_context.append({
            "SecurityCode": h.get("SecurityCode"),
            "SecurityName": h.get("SecurityName"),
            "StorQty": h.get("StorQty"),
            "TcriCode": h.get("TcriCode"),
            "TcriDisplay": _display_tcri(h),
            "CreditRating": h.get("CreditRating"),
            "RiskRatio": h.get("RiskRatio"),
            "LimitValueWan": h.get("LimitValueWan"),
            "GuaranteeStatus": h.get("GuaranteeStatus"),
            "CMoneyUpdateDate": h.get("CMoneyUpdateDate"),
            "QuotaBucket": bucket,
            "QuotaBucketLabel": _bucket_label(bucket),
            "BucketReason": reason,
        })
    return {
        "cusid": cusid,
        "requested_security_code": security_code,
        "requested_security_input": requested_security["input"],
        "requested_security_name": requested_security["name"],
        "requested_security_resolved": requested_security["resolved"],
        "requested_security_ambiguous": requested_security["ambiguous"],
        "requested_security_candidates": requested_security["candidates"],
        "source_status": "connected",
        "source_table": "FSPFLIB.ASPROD",
        "formula_status": "implemented_tcri_cumulative_mix_v2",
        "rule": "STORQTY <> 0, grouped by CBCODE, joined with ASBDEM and ASTCRI for name/TCRI. Available quota v2: normal guaranteed treated as TCRI 1-4; 板信/陽信 guarantee treated as TCRI 5; TCRI 5-9 combined max 50%; TCRI 6-9 combined max 15% of current total STORQTY.",
        "message": "已從 AS/400 ASPROD 查詢客戶未結庫存，並依 TCRI 分布計算可給額度建議。",
        "holding_count": len(holdings),
        "total_stor_qty": distribution["TotalStorQty"],
        "holdings": holdings,
        "quota_context": quota_context,
        "quota_distribution": distribution,
        "quota_decision": decision,
    }


async def get_customer_inventory(cusid: str, security_code: str = "") -> dict:
    return await db_as400.run_blocking(fetch_customer_inventory, cusid, security_code)
