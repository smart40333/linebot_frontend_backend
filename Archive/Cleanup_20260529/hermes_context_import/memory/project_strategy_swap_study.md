---
name: 換股策略測試結案
description: laowang_e1e21 和 momentum_v7b 的換股/頻率優化測試結論 — 兩者都保留原版
type: project
originSessionId: 6638f9a7-ace9-43c2-a831-9db982b568d1
---
2026-04 完成兩個策略的換股邏輯測試，結論都是保留原版。

## laowang_e1e21
- 測試了 z-score 閾值換股、+100% 獲利了結、衰退替換、+100%後切MA10/MA20停利
- 結論：hold_until 慣性持有已是最佳，換股無正期望值
- 原因：entry 的 big_vol 是脈衝式條件，候選池天然小，策略 alpha 來自「抱住不動」

**Why:** entry 條件（爆量+營收）是脈衝式的，不適合做輪動。動能持續性強的台股市場，抱緊 > 換強。

## momentum_v7b
- 測試了 1W/2W/4W rebalance 頻率 + 慣性加分(0%~30%)
- 1W 全期 CAGR/MDD/Sharpe 都贏 2W，但 2023+2024 連續輸共 -15.3%
- 慣性加分效果接近零（avg_kick 只從 4.0→3.9）
- 結論：統計不顯著(p≈0.35)，近兩年 OOS 表現差，保留 2W

**Why:** 回測 subagent 指出 7 年度樣本不足、Sharpe 差異 0.15 未達顯著、最近兩年連續輸代表時間序列不穩定。

**How to apply:** 這兩個策略不要再花時間在換股/頻率優化上。測試檔已歸檔到 `Strategy/archive/Online_research_2026-04-29/Under_Improvement/`。

## 2026-04-24 補充: FCB 換股是不同的事, 已採用

後來實作的 "FCB 換股" 跟上面的 swap 測試不是同一回事:
- 上面測的: 動能 / z-score 閾值 / 頻率輪動 (策略本質的優化)
- FCB 換股: 候補名單裡如果有股期/CB 標的, 換掉最弱持倉 (portfolio 屬性的優化)

3 個策略 (7branch / v2 / laowang) 都加了, 每天最多 2 檔, 條件 = 候補 ranking > 最弱持倉 ranking. CAGR 都微幅提升 +0.3% ~ +0.7%. 詳見 `project_strategy_system.md` 與 `Strategy/Online/CLAUDE.md`.
