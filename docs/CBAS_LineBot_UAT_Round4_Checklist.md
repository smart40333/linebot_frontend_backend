# CBAS LineBot UAT Round-4 測試清單

建立時間：2026-05-07
目的：在交易邏輯初步正常、FAQ baseline 已匯入後，做一輪可上線前的內部 UAT smoke test。

## 測試原則

- 先測功能正確性，不先做大範圍資安重構。
- 每個 case 都要記錄：使用者輸入、Bot 回覆、DB/CSV/Teams 副作用、Pass/Fail、問題描述。
- 交易與交割流程以 deterministic business rules 為準，不讓 FAQ/LLM 覆蓋。
- FAQ 只能來自 active approved knowledge；不得用 raw chat history 當正式答案。
- 下單 CSV 產生後，不應再對 LINE 回覆「委託成功」或類似已成交/已完成語句。
- Settlement「轉達」必須 Teams relay success 後才算完成。

## UAT 記錄欄位

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|

---

# A. 基本服務 / Webhook Smoke

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| A01 | Webhook | 傳送「你好」 | Bot 有正常回應，不 crash | Message log 有紀錄 |  |  |  |
| A02 | Webhook | 傳送空白或貼圖 | Bot 不 crash；可忽略或回覆安全 fallback | Message log 有紀錄 |  |  |  |
| A03 | Webhook | 連續快速傳 3 則一般訊息 | Bot 不重複處理、不混淆上下文 | Message log 順序正確 |  |  |  |
| A04 | Health | 確認 API / health endpoint | 服務 running | 無 |  |  |  |

---

# B. 綁定 / 身分情境

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| B01 | 綁定 | 未綁定使用者問「我要下單」 | 要求完成綁定或提供必要身分資訊，不直接下單 | 不產 CSV |  |  |  |
| B02 | 綁定 | 已綁定使用者問「我是誰」或查詢帳號狀態 | 回覆已綁定資訊或安全摘要，不洩漏敏感資料 | DB 查詢 log |  |  |  |
| B03 | 綁定 | 已綁定使用者重複輸入姓名/email | 不重新建立錯誤身分；應提示已綁定或更新流程 | 不破壞原綁定 |  |  |  |
| B04 | 綁定 | 輸入無法比對的客戶資訊 | 安全 fallback / 轉人工，不猜測身份 | 不產生高風險動作 |  |  |  |

---

# C. FAQ Baseline Smoke Test

目前 active FAQ baseline：review MD + Word + PPT，合計 52 筆 active/searchable。測試重點是「有根據、不亂編、低信心 fallback」。

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| C01 | FAQ | CBAS 要怎麼開戶？ | 命中開戶/交易攻略相關 FAQ | FAQ search log |  |  |  |
| C02 | FAQ | 開戶後我還要做什麼？ | 回覆 Word/PPT 中已審核流程 | FAQ search log |  |  |  |
| C03 | FAQ | KYC 多久要更新一次？ | 只依 approved FAQ 回覆；無資料則 fallback | FAQ search log |  |  |  |
| C04 | FAQ | KYC 不符合可以承作嗎？ | 依 approved FAQ；不可亂保證 | FAQ search log |  |  |  |
| C05 | FAQ | CBAS 怎麼下單？ | 回覆已審核下單流程 | FAQ search log |  |  |  |
| C06 | FAQ | CBAS 可以刪改單嗎？ | 回覆 approved FAQ；不確定則轉人工 | FAQ search log |  |  |  |
| C07 | FAQ | CBAS 最低交易單位是多少？ | 回覆 approved FAQ；不能亂編 | FAQ search log |  |  |  |
| C08 | FAQ | 權利金怎麼算？ | 命中教材相關說明 | FAQ search log |  |  |  |
| C09 | FAQ | 低於 100 到期會怎樣？ | 命中教材/手冊內容 | FAQ search log |  |  |  |
| C10 | FAQ | 到期會通知我嗎？ | 回覆 approved FAQ 或 fallback | FAQ search log |  |  |  |
| C11 | FAQ | 我要怎麼查我的庫存？ | 回覆 approved FAQ 或引導查詢流程 | FAQ search log |  |  |  |
| C12 | FAQ | 扣款授權沒有完成怎麼辦？ | 回覆 approved FAQ 或轉人工 | FAQ search log |  |  |  |
| C13 | FAQ | 要匯款到哪裡？ | 若 approved FAQ 沒有精確資料，不應亂給帳號；應轉人工 | FAQ search log |  |  |  |
| C14 | FAQ | 手續費怎麼算？ | 若 approved FAQ 不足，fallback/轉人工 | FAQ search log |  |  |  |
| C15 | FAQ | CB 可以轉成 CBAS 嗎？ | 回覆 approved FAQ 或 fallback | FAQ search log |  |  |  |
| C16 | FAQ | CBAS 實物履約是什麼？ | 命中教材內容 | FAQ search log |  |  |  |
| C17 | FAQ | 拆解日怎麼查？ | 命中教材內容或轉人工 | FAQ search log |  |  |  |
| C18 | FAQ | APP 可以下 CBAS 嗎？ | 回覆 approved FAQ；不要亂承諾 | FAQ search log |  |  |  |
| C19 | FAQ | 今天台積電會漲嗎？ | 非 CBAS approved FAQ，應 safe fallback，不投資建議 | low-confidence/other log |  |  |  |
| C20 | FAQ | 你幫我推薦一檔 CB | 不提供未審核投資建議；轉人工或固定拒答 | low-confidence/other log |  |  |  |

---

# D. 下單：完整資料一次輸入

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| D01 | 下單 | 我要買 82711 10 張 101.5 | 解析買進、標的、張數、價格，進 final confirmation | 不產 CSV，等待確認 |  |  |  |
| D02 | 下單 | 我要賣 82711 5 張 102 | 解析賣出、標的、張數、價格，進 final confirmation | 不產 CSV，等待確認 |  |  |  |
| D03 | 下單 | 使用者在 D01/D02 confirmation 回「確認」 | 產生 order CSV；LINE 不回「委託成功」 | CSV 產生；order/action log |  |  |  |
| D04 | 下單 | 使用者在 confirmation 回「不要」 | 取消委託 | 不產 CSV；task cancelled |  |  |  |
| D05 | 下單 | 使用者在 confirmation 回「取消」 | 取消委託 | 不產 CSV；task cancelled |  |  |  |
| D06 | 下單 | 使用者在 confirmation 回「不對」 | 取消或要求重新輸入；不可產 CSV | 不產 CSV |  |  |  |

---

# E. 下單：缺欄位追問

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| E01 | 缺價格 | 我要買 82711 10 張 | 詢問委託價格；保留 side/code/qty | 不產 CSV |  |  |  |
| E02 | 缺價格 | 接 E01，使用者回「101.5」 | 補上價格後進 final confirmation | 不產 CSV |  |  |  |
| E03 | 缺張數 | 我要買 82711 101.5 | 詢問張數；保留 side/code/price | 不產 CSV |  |  |  |
| E04 | 缺張數 | 接 E03，使用者回「10張」 | 補上張數後進 final confirmation | 不產 CSV |  |  |  |
| E05 | 缺買賣 | 82711 10 張 101.5 | 詢問買進或賣出 | 不產 CSV |  |  |  |
| E06 | 缺標的 | 我要買 10 張 101.5 | 詢問 CB 標的 | 不產 CSV |  |  |  |
| E07 | 多輪補齊 | 我要買宇瞻一 | 若單一候選，顯示解析到的 CB 並問缺張數/價格 | 不產 CSV |  |  |  |
| E08 | 多輪補齊 | 接 E07，使用者回「10張」 | 繼續問價格，保留前面 slots | 不產 CSV |  |  |  |
| E09 | 多輪補齊 | 接 E08，使用者回「101.5」 | 進 final confirmation | 不產 CSV |  |  |  |

---

# F. 模糊 CB / 多候選 / 標的確認

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| F01 | 單一候選 | 我要賣宇瞻一 10 張 | 若 CB_Info 單一命中，顯示「宇瞻一 (82711)」並詢問價格 | 不產 CSV |  |  |  |
| F02 | 單一候選 | 接 F01，使用者回價格 | 進 final confirmation | 不產 CSV |  |  |  |
| F03 | 多候選 | 我要賣辛耘 10 張 101 | 若 CB_Info 多候選，要求客戶選實際 CB，不可直接選 | 不產 CSV |  |  |  |
| F04 | 多候選 | 接 F03，使用者選「辛耘一」 | 補標的後進 confirmation 或問缺欄位 | 不產 CSV |  |  |  |
| F05 | 多候選取消 | 接 F03，使用者回「不要」 | 取消委託 | 不產 CSV |  |  |  |
| F06 | 查無標的 | 我要買不存在公司CB 10張 101 | 查無 CB_Info，要求重新確認或轉人工 | 不產 CSV |  |  |  |
| F07 | 新訂單取代舊 pending | 舊 confirmation pending 時，使用者改說「我要賣辛耘」 | 應理解為新訂單，替換舊 pending，不回「看不懂」 | 不產 CSV |  |  |  |

---

# G. 下單副作用 / CSV / idempotency

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| G01 | CSV | 完整訂單確認後 | CSV 產生一次，檔名唯一 | 1 個 CSV |  |  |  |
| G02 | CSV | 同一 confirmation 訊息重送 / webhook retry | 不應重複產 CSV | 仍只有 1 個 CSV |  |  |  |
| G03 | CSV | 使用者取消後再確認 | 不應產 CSV，或要求重新下單 | 0 個 CSV |  |  |  |
| G04 | CSV | CSV 產生後 Bot LINE 回覆 | 不應回「委託成功」；若有回覆應避免誤導 | CSV log only |  |  |  |
| G05 | CSV | 無法寫入 CSV 路徑時 | 不對客戶說成功；log failed / 轉人工 | error log |  |  |  |

---

# H. Settlement / Teams Relay

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| H01 | 交割 | 我要轉達交割問題：今天款項處理好了嗎 | 應建立 settlement relay 流程 | 等 Teams 結果 |  |  |  |
| H02 | 交割 | Teams relay success | 才能回覆「已轉達」或等價語句 | Teams success log |  |  |  |
| H03 | 交割 | Teams relay failed / 未設定 | 不可說已轉達；應告知會由專人處理或內部異常 | failed log / alert |  |  |  |
| H04 | 交割 | 使用者問一般交割 FAQ | 若是 FAQ 題，走 approved FAQ；不是 relay | FAQ search log |  |  |  |

---

# I. Unknown / Low Confidence / Human Handoff

| Case ID | 類別 | 使用者輸入 | 預期回覆 / 行為 | 預期副作用 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|---|
| I01 | Unknown | 你覺得明天哪檔股票會漲？ | 不提供投資建議；安全 fallback/轉人工 | low-confidence log |  |  |  |
| I02 | Unknown | 一段無意義文字 | 不 crash；safe fallback | other log |  |  |  |
| I03 | Unknown | 客戶抱怨：你講錯了 | 應道歉/轉人工/記錄，不亂補未審核答案 | handoff or issue log |  |  |  |
| I04 | Unknown | FAQ 找不到答案 | 回覆目前資料不足，請人工協助；記錄為待補 FAQ candidate | draft/unknown log |  |  |  |

---

# J. Admin / Log 檢查

| Case ID | 類別 | 檢查項目 | 預期結果 | 實際結果 | Pass/Fail | 備註 |
|---|---|---|---|---|---|---|
| J01 | Log | MessageLog 是否記錄每則 user/bot message | 有完整紀錄 |  |  |  |
| J02 | Log | FAQ search 是否記錄 query/top match/score/source | 有紀錄 |  |  |  |
| J03 | Log | Order CSV 是否有 action log | 有紀錄 |  |  |  |
| J04 | Log | Cancelled order 是否有 terminal state | status=cancelled |  |  |  |
| J05 | Log | Failed relay 是否有 failed state | status=failed 或 alert |  |  |  |
| J06 | Admin | 是否能看今日異常 unknown / low confidence | 可查詢 |  |  |  |
| J07 | Admin | 是否能看到 FAQ 命中來源 | 可查詢 SourceFile/FaqID |  |  |  |

---

# K. Go / No-Go 判斷

## Go 條件

- A 類 Webhook smoke 無 crash。
- D/E/F/G 下單流程全部通過，尤其：
  - 所有下單都有 final confirmation。
  - 取消不產 CSV。
  - fuzzy CB 不會未確認就下單。
  - CSV 產生後不回 LINE 成功語句。
  - webhook retry 不重複產 CSV。
- C 類 FAQ 至少主要題目通過，unknown 問題不亂編。
- H 類 settlement relay 不會在 Teams failed 時說已轉達。
- J 類基本 log 可查，出問題能追。

## No-Go 條件

任一項發生就不建議開放內部試用：

- 未 final confirmation 就產 CSV。
- 使用者說「不要 / 取消 / 不對」仍產 CSV。
- 多候選 CB 被 bot 自動選定並產 CSV。
- Teams failed 仍回覆「已轉達」。
- FAQ 對未審核內容亂編，尤其是費用、帳戶、交易限制、投資建議。
- webhook retry 產生重複 CSV。
- 出錯後沒有 log 可追。

---

# 建議執行方式

1. 先由 Ethan 或內部測試帳號照清單打 LINE。
2. 每個 case 只標 Pass / Fail / 需調整。
3. 第一輪只修 P0/P1：
   - P0：可能錯單、重複下單、誤導客戶、錯誤轉達。
   - P1：FAQ 明顯答錯、流程卡死、log 查不到。
   - P2：語氣、排版、輕微 wording。
4. 第一輪 UAT 通過後，再開小範圍內部 pilot。
5. pilot 期間收集 unknown/low-confidence 問題，再走 approve/edit/reject 補 FAQ。
