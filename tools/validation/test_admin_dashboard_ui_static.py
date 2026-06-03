from pathlib import Path

DASHBOARD = Path(__file__).resolve().parents[2] / "src" / "cbas_linebot" / "api" / "templates" / "dashboard.html"


def _html() -> str:
    return DASHBOARD.read_text(encoding="utf-8")


def test_ai_filter_inventory_drawer_hides_json_and_uses_tcri_display():
    html = _html()

    drawer_start = html.index("async function openCustomerInventoryDrawer")
    drawer_end = html.index("async function openBroadcastAiInventory", drawer_start)
    drawer_code = html[drawer_start:drawer_end]

    assert "quota_decision" not in drawer_code
    assert "<pre class=\"log\"" not in drawer_code
    assert "formatTcriDisplay" in html
    assert "formatTcriDisplay(h)" in drawer_code


def test_ai_filter_result_hides_ai_parsed_condition_panel():
    html = _html()

    assert "<label>AI 解析條件</label>" not in html


def test_email_broadcast_is_merged_into_line_broadcast_nav():
    html = _html()

    assert "['broadcast-email','Email群發通知']" not in html
    assert "LINE / Email群發通知" in html
    assert "sendBroadcastLine" in html
    assert "sendBroadcastEmail" in html


def test_pnl_summary_table_is_customer_total_without_cb_columns():
    html = _html()
    start = html.index("function renderPnlAiResults")
    end = html.index("async function openPnlDetail", start)
    code = html[start:end]

    assert "<th>CB名</th>" not in code
    assert "<th>CB代號</th>" not in code
    assert "r.SecurityName" not in code
    assert "r.SecurityCode" not in code
    assert "<th>姓名</th><th>ID</th><th>已實現損益</th>" in code


def test_pnl_detail_drawer_hides_internal_sequence_columns():
    html = _html()
    start = html.index("async function openPnlDetail")
    end = html.index("async function load", start)
    code = html[start:end]

    assert "const cols=['Type','TradeDate','SecurityCode','SecurityName','Qty','Pnl','Warning']" in code
    assert "'SettleDate'" not in code
    assert "'SeqNo'" not in code
    assert "'OriginalSeqNo'" not in code


def test_pnl_detail_drawer_is_wide_colored_formatted_and_sortable():
    html = _html()
    start = html.index("function pnlMoney")
    end = html.index("async function load", start)
    code = html[start:end]

    assert "width:min(980px" in html
    assert "pnl-row-realized" in html
    assert "pnl-row-unrealized" in html
    assert "pnlMoney(v)" in code
    assert "function sortPnlDetail" in code
    assert "class=\"sortable\"" in code
    assert "點欄位標題可排序" in code
    assert "pnl-type.realized{color:#1f9d68" in html
    assert "pnl-type.physical{color:#1d4ed8" in html
    assert "pnl-neg" in html
    assert "min-width:96px" in html
