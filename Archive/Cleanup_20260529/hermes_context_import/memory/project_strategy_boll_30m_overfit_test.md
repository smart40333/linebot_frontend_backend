---
name: Boll_30m bb_n=20 過擬合三重檢測結論
description: bb_n=20 sweet spot 不是過擬合，permutation + 真實 OOS 全面勝出 walk-forward
type: project
originSessionId: fed265cd-bd98-4b15-a976-c59799e44c84
---
針對 Codex adversarial review 對 Boll_30m_LO_MTF_SL2 的 bb_n=20 sweet spot 過擬合疑慮，做了三份檢測：

**1. Permutation test (50 perms, shuffle 30m + daily close-to-close returns)**
   - bb_n=20 actual R/MDD=10.35 vs perm max=6.76 → p=0.000（50/50 沒洗到）
   - bb_n=20 在洗牌資料的勝出比率 16%，跟 1/7 random 接近 → 不是結構偏好
   - 結論：bb_n=20 統計顯著，不是雜訊

**2. Walk-forward IS optimization**
   - 8 年 IS 窗口只有 2020 一年選 bb_n=20，其他選 12 或 18
   - 看起來像 overfit，但⋯⋯

**3. 4 方案逐年實際 OOS 比較（決勝關鍵）**
   - Fixed bb_n=20: P&L 2.35M, 8/8 正年, avg yr R/MDD 2.62, 最差 MDD 226k ✓
   - Walk-forward: P&L 648k, 7/8 正年, avg yr R/MDD 1.19, 最差 MDD 344k ❌
   - Fixed bb_n=18: P&L 1.28M, 7/8 正年（2026 虧）
   - Fixed bb_n=12: P&L 1.05M, 8/8 正年但 R/MDD 低
   - **固定 bb_n=20 全方位勝出 walk-forward 自適應**

關鍵 insight：「IS 最佳」≠「下一年最佳」。Walk-forward 的「策略選擇」本身就是過擬合。固定簡單規則更耐打。

bb_n=20 結構性原因推測：20 期 ≈ 一個交易月，市場參與者最常用的 BB/MA 週期 → 訂單聚集在 BB 上下軌 → 突破有自我實現效應。

Why: 用戶問如何改善 bb_n=20 sweet spot，三重檢測證明不需改善（固定就是最佳）。
How to apply: 維持 bb_n=20 部署。要再驗時跑 `Strategy/TWF_TA_Backtest/Online/validate_robustness.py` + `compare_walkforward_vs_fixed.py`。建議每季度重跑確認 p-value 仍顯著。
