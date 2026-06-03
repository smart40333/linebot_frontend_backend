---
name: MC PowerLanguage 回測的幾個坑
description: MultiCharts 5-min bar 對齊、setstoploss 語意、成本算法，Python 複製 MC 時必須注意
type: feedback
originSessionId: 2337d3d1-1527-42c1-83d6-9454541d50a7
---
在 Python 複製 MC 回測時踩過的坑，下次做 MC 策略時要記得檢查：

1. **MC 5-min bar 是右標 (right-label)**：bar timestamp = 該 bar 的收盤時間。Pandas `resample` 預設左標，差一根 bar。正確寫法：`.resample('5min', label='right', closed='right')`

2. **MC `setstoploss(X)` 是 PerPosition 不是 per 口**：對 2 口的部位，setstoploss(X) 代表整個部位最多虧 X 元，實際每口停損 = X/(口數 × 200)。若要讓 input 直接等於每口點數，要乘上 `AbsValue(currentcontracts)`

3. **MC 手續費設定 500/口 是單邊**：一口來回成本 = 500×2 = 1000。Python 端算：`cost = 500 * 2 * num_contracts`（bullShort 2 口 = 2000、bearShort 1 口 = 1000）

4. **MC 淨利 = 毛利 + 毛損**（已扣成本），不用再額外扣。可從 `手續費的扣` 欄位驗證

**Why:** WH_ExpectedHL_AI 策略優化時，光是 bar 對齊這個坑就讓 Python 跟 MC 差 30 萬以上；setstoploss 語意讓 bullShort 實際停損只有一半

**How to apply:**
- 任何要跟 MC 對數字的 Python 回測，第一件事就是用 `label='right', closed='right'`
- 看 setstoploss 有沒有乘 currentcontracts；沒有的話 input 值要自己除以口數才是實際點數
- 對數字前先看 MC report 的 `手續費的扣` 反推成本公式對不對
