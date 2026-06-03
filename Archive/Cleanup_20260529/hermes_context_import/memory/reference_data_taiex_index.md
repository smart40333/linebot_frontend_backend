---
name: TAIEX index data in FinLab
description: Use taiex_total_index for Taiwan stock market index (OHLC), not benchmark_return which is a return index
type: reference
---

When needing Taiwan stock market index (大盤指數) data in FinLab, use:

- `taiex_total_index:收盤指數` — 大盤收盤指數
- `taiex_total_index:最高指數` — 大盤最高指數
- `taiex_total_index:最低指數` — 大盤最低指數
- `taiex_total_index:開盤指數` — 大盤開盤指數

**Do NOT use** `benchmark_return:發行量加權股價報酬指數` for index price — that is a cumulative return index (報酬指數), not the actual price index. It includes dividends reinvested and is not suitable for technical analysis like control lines or moving averages.

**Why:** The user corrected this during broker branch strategy development (2026-04). Using the return index gives wrong values for 月高控/月低控 calculations.

**How to apply:** Whenever computing technical indicators (MA, control lines, etc.) on the market index, always use `taiex_total_index`.
