---
name: 看到 finlab 新版提示就直接 pip 升級, 並回報新舊差異
description: 跑 finlab 時 console 出現 "Your version is X, please install a newer version" 直接升級, 不用問
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
## 規則

跑 finlab 相關腳本時, 若 console 顯示類似:
```
Your version is 1.5.13, please install a newer version.
Use "pip install finlab==2.0.5" to update the latest version.
```

**直接** `pip install finlab --upgrade` 升級, 不需要先問用戶。升級完成後, 告訴用戶**舊版 vs 新版的差異**:
- 主要新功能 / breaking changes
- 對現有腳本的影響評估 (是否需要改 code, 例如 sim 行為改變、API rename)
- 升級後第一次跑的策略結果是否跟之前一致 (有的話帶數字)

**Why:**
- 用戶 2026-05-03 明確授權: 「以後如果跑的時候 finlab api 有更新, 就直接更新, 並告訴我新版跟舊版的差異」
- 用戶不想被「要升級嗎」這種小事打斷; 但要確保升級後行為變化被告知, 避免靜默改變策略結果

**How to apply:**
- 偵測訊號: stdout 出現 "please install a newer version" 或類似 finlab 升級提示
- 升級指令: `pip install finlab --upgrade` (如果是 uv 環境用 `uv pip install --system finlab --upgrade`)
- 升級後查 changelog: 用 `pip show finlab` 拿到版本號, 再 WebFetch finlab github releases / changelog 抓兩版差異
- 重跑剛剛跑過的策略 (尤其有 sim() 的) 確認結果一致, 報數字差異
- 如果差異顯著 (e.g. CAGR 差 >0.5pp), 跟用戶 highlight 並等回應再 commit / 改原檔
- 如果零差異, 一句話帶過即可

**例外:**
- 如果是 BREAKING CHANGE (e.g. major version bump 1.x → 2.x, 用戶提示 "1.5.13 → 2.0.5" 這種), 升級前先告訴用戶可能要改 code, 等 OK 才升
- 升級後若任何現有腳本壞掉 (import error / API 改 rename), 要告訴用戶, 不要默默 patch 過去
