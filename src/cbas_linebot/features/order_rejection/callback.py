"""Order-rejection (105070) callback wiring.

Existing pipeline:
    Order CSV → middle-office system → if rejected, RPT_Monitor.委託狀態 contains [105070]
    → cbas_monitor_105070.py (PSC_Competition/105070) polls and POSTs to Power Automate
    → Teams 105070 group is notified, settlement staff handle the case.

What this module owns (TODO):
  POST /internal/order-rejection/{order_log_id}/resolved
    headers: X-Internal-Token (shared secret with monitor / admin)
    body: { "resolved_text": "...", "resolution": "completed|cancelled" }
    →  push_text(line_id, resolved_text)  using line_id from OrderLog row
       insert into MessageLog as role=assistant
       update OrderLog.Status if appropriate
"""

from __future__ import annotations

# Implementation pending — needs decision on the auth strategy and the table column
# to track 'resolved'.
