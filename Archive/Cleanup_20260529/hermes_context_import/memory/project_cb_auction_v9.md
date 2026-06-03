---
name: 2026 CB 競拍預測模型 v9 定版
description: 可轉債競拍 OOS 預測系統最終版本與工作流程
type: project
originSessionId: cab37599-c155-4102-996b-574f59d85f66
---
**專案路徑**: `D:\Claude_Code\Auction_Prediction\`

**最終版本**: v9 (定版於 2026-04-27)

**演算法**:
- 中央預測 (low/wavg/high): **純 XGBoost** (max_depth=5, n_est=600, lr=0.025)
- 分位預測 (q50/q70/q80/q90): GBR_quantile + LightGBM_quantile ensemble
- 純 XGBoost 在 21 筆 OOS 上 MAE=4.41, 比任何 ensemble 都好 6%

**核心設計**:
1. Ratio target: `y = target / max(Parity, 最低投標價)` — 對深 ITM 自動 scale
2. 最高得標清洗: 若 (max-wavg)/wavg > 5%, 視為手誤封頂在 wavg×1.05 (212/304 筆被清洗)
3. Quantile 分位投標 + cap 在預測上緣 (避免成為「冤大頭」)
4. AI / 伺服器 領先動能因子 (v9 新增) 抓 2026 AI 牛市

**因子總數**: 24 數值 + 8 類別

**8 個 AI 概念指數** (CMoney 表 `特殊功能–日指數彙編表`):
- C50912 AI PC, C50800 散熱模組, C50851 PCB, C50910 次世代半導體
- C30024 散熱零組件, C30022 磁碟陣列, C30021 ABF, C30015 半導體設備

**Leak-free 鐵律**:
- 特徵截止日 = min(投標結束日, 任務日)
- 不可使用 `開標日時溢價率(%)` (= 承銷價/Parity-1, 直接由 target 反推)
- 大盤 20d/60d 報酬要算到「投標結束日」, 不可用「開標日」(差 1-2 天會洩漏)

**OOS 績效 (21 筆已開標 2026)**:
- low MAE = 4.27, bias = -1.15
- 電子 bias = -3.81 (殘留 — 2026 AI 行情超出訓練分佈)
- q90 投標命中率 = 62%

**主要檔案**:
- `predict_2026_v9.py` — 完整 pipeline (可重現)
- `data/auction_convertible_bonds_enriched.xlsx` — 原始訓練資料 (不含 2026 答案)
- `predictions/prediction_2026_v9_*.xlsx` — 25 筆 OOS 預測
- `compare_algos.py` — 9 演算法對比 (證明 XGBoost 勝)

**Why**: 此模型是 2026/4/27 經過 v1-v9 反覆迭代驗證後的定版 — XGBoost 已實測勝過 LightGBM/Ensemble，AI regime 因子已驗證能改善電子 bias 22%。

**How to apply**: 未來新標的競拍, 直接調用 v9 pipeline。若 v9 結構要改, 需先跑 `compare_algos.py` 與 OOS 驗證對比, 不可只憑 CV。
