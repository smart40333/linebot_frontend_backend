---
name: Broker 分點策略 TOP N 邏輯 bug
description: 狀態機追蹤 holdings 時, TOP N 限制不可在狀態機外做全局截斷, 否則會有幽靈持倉和遺失 SELL 紀錄
type: feedback
---

在 broker_branch_v2.py 開發時發現的 bug:

**問題**: 狀態機跑完產生 `pos` 矩陣後, 在狀態機外用 TOP N 邏輯截斷每天超額的持股 (把 pos 設 0)。這導致兩個嚴重問題:

1. **幽靈持倉**: 狀態機內的 `holdings` dict 沒有同步更新, 被截斷的股票 pos=0 但 holdings 還保留, 導致 dashboard CSV 顯示錯誤的持有名單
2. **遺失 SELL 紀錄**: TOP N 截斷不算「出場」, 不寫入 trade_log, 所以被踢掉的股票不會產生 SELL 訊號, 使用者在 dashboard 看不到這些股票的離場紀錄
3. **使用者症狀**: 昨天跑回測看到某檔 HOLD, 今天跑就消失, 但 trade_log 裡也沒有 SELL 紀錄

**Why**: 狀態機內追蹤持倉明細 (`HoldingInfo` class with entry_date, entry_price) 時, 任何影響持倉的操作都必須在狀態機內同步, 不能事後批次處理。

**正確做法**:
- TOP N 限制應該整合到主迴圈, 且**只在進場時檢查**: 如果已持有 >= TOP_N, 新訊號直接拒絕進場, 既有持倉保留
- 不應該每天重新排序踢掉持倉最小的 — 這會產生大量 top_n_overflow 誤出場, 績效大降 (實測 CAGR 從 38% 掉到 29%)
- 任何出場 (MA 出場/停損/TOP N 拒絕) 都要: (a) 從 holdings 刪除 (b) 寫 trade_log (c) 重置 cum/held/weight/entry_day

**How to apply**: 當策略有 TOP N / 持股上限限制時, 優先考慮「進場時限制」而非「事後踢掉」。事後截斷只會在狀態機外修改 pos, 造成資料不一致。
