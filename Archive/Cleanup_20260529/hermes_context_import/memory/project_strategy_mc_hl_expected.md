---
name: HL_Expected 策略定版
description: WH_ExpectedHL_AI MC 空單策略優化完成，2020-2026 每年正報酬，+1.57M 淨利
type: project
originSessionId: 2337d3d1-1527-42c1-83d6-9454541d50a7
---
MC 策略 `WH_ExpectedHL_AI` 已於 2026-04-24 定版，全部檔案放在 `d:/Claude_Code/Strategy/MC/HL_Expected/`。

**最終參數**：BullShortStop=100、BearShortStop=100、WideRangeStop=150（皆為每口實際點數）
**預期績效**（已扣 1000/口成本）：7 年 +1,569,800、WR 50.5%、PF 1.43、MDD -246,800、每年正報酬

**Why:** 用戶要把這個策略的相關內容歸檔，接著做下一個策略

**How to apply:**
- 未來改此策略或參考時，先看 `MC/HL_Expected/README.md` 和 `code/WH_ExpectedHL_AI_v2_final.txt`
- 資料夾結構：`code/`(MC PowerLanguage)、`backtest/`(Python v1-v7)、`reports/`(MC xlsx)、`charts/`(png)
- 如果用戶提到「HL_Expected 策略」、「WH_ExpectedHL_AI」直接查這個資料夾
