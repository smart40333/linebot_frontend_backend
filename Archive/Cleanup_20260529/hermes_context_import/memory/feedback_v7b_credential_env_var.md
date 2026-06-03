---
name: v7b MSSQL credential 必須由環境變數注入, 不可硬編碼
description: momentum_v7b/strategy.py 用 _get_mssql_conn() 讀 DASHBOARD_MSSQL_CONN 或 MSSQL_USER/PASSWORD/HOST/DB; import 階段不連線 (lazy)
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
**規則** (Wayne 2026-05-05 audit P0 Security):

`Dashboard/strategies/momentum_v7b/strategy.py` 不可在 source 寫死 MSSQL connection string.

**Producer**:
```python
def _resolve_mssql_conn() -> str:
    full = os.environ.get("DASHBOARD_MSSQL_CONN")  # 完整 SQLAlchemy URL
    if full: return full
    # 拆分變數: MSSQL_USER / PASSWORD / HOST / DB / DRIVER
    user = os.environ.get("MSSQL_USER")
    ... 缺值 → RuntimeError (錯誤訊息不顯示 connection string)
    return f"mssql+pyodbc://{quote_plus(user)}:{quote_plus(pw)}@{host}/{db}?driver=..."

# 延遲到第一次需要時才解析 (import 階段不 fail)
def _get_mssql_conn() -> str:
    global MSSQL_CONN
    if MSSQL_CONN is None:
        MSSQL_CONN = _resolve_mssql_conn()
    return MSSQL_CONN
```

`create_engine()` 改用 `_get_mssql_conn()` 不再用 module-level 常數.

**設定環境變數** (Wayne 端要做):
```cmd
:: 完整 URL (推薦)
setx DASHBOARD_MSSQL_CONN "mssql+pyodbc://...@.../...?driver=..."

:: 或拆分
setx MSSQL_USER "..."
setx MSSQL_PASSWORD "..."
setx MSSQL_HOST "..."
setx MSSQL_DB "TradeStock"
```
之後新開 terminal 才生效. v7b 跑前要先確認 env var 存在.

**禁止**:
- ❌ 把 connection string 寫進 stats.json / run_info.json / dashboard HTML / git
- ❌ 把錯誤訊息附上 connection string 內容
- ❌ import 階段就 fail (要 lazy resolve, 否則 pytest 等都會壞)

**Why**: Wayne 2026-05-05 followup-7 review 標 P0 — credential 可能已被 commit/分享/備份, dashboard 不能繼續暴露.

**How to apply**: 任何新策略要碰 MSSQL/Postgres/credential, 都用同樣 lazy env var pattern.
