"""Settlement-completed callback (TODO).

當結算後台處理完客戶詢問，呼叫這個 endpoint 把回覆 push 回客戶。
之後 cbas_monitor_105070 / 結算部 admin 都可以共用這套 callback。
"""

from __future__ import annotations

# TODO:
# - POST /internal/settlement/{relay_id}/resolved
#     headers: X-Internal-Token (shared secret)
#     body:    { "resolved_text": "您的交割款金額為 NT$xxx" }
#   → 1. settlement_repo.mark resolved
#     2. line_client.push_text(line_id, resolved_text)
#     3. log into MessageLog as role=assistant
