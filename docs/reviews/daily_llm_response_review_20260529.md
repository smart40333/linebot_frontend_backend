# CBAS LineBot 每日 LLM 回覆品質 Review — 2026-05-29

## 1. 資料來源與資料限制

- 執行時間：2026-05-29 16:30（Asia/Taipei）
- 模式：STRICTLY READ-ONLY；本次僅產出 review markdown，未 restart/kill process、未寫 production DB、未 POST Teams/Power Automate、未 push LINE、未產生 order CSV、未修改 `.env`、未執行 `start_all.ps1`。
- 資料來源：
  - 前置 10m health/error monitor：silent，無新增異常。
  - 前置 16:00 read-only logic audit：silent，無新增異常。
  - `cbas_linebot_daily_llm_review_context.py` 注入 JSON。
- query_status：
  - MessageLog：OK，250 rows context。
  - LLMRun：OK，110 rows context。
  - Task：OK，100 rows context。
  - OrderLog：OK，1 row context。
  - Quota_Asking：OK，3 rows context。
- 資料限制：
  - 本次未直接查 production DB 補證，僅依注入 JSON 與前置 monitor 輸出審查。
  - MessageLog 可確認「已產生/記錄」的 bot/LLM 回覆；是否實際 push LINE，需另以只讀方式查 LINE push audit 或程式路徑確認。
  - FAQ 回答是否完全來自 approved corpus，本次只能依 `system internal FAQ draft` 與內容合理性判斷，未取得 retrieval top-k/FAQ item id。

## 2. 今日量化摘要

| 指標 | 數量 / 狀態 |
|---|---:|
| MessageLog user | 135 |
| MessageLog assistant | 114 |
| MessageLog system | 19 |
| MessageLog tool_call | 4 |
| LLMRun context | 110 |
| Task context | 100 |
| OrderLog today | 1 generated |
| Quota_Asking today | 3 |
| Bot health | OK；scheduler running；目前 outside monitor window |
| Admin health | OK；AS/400 sync next 17:00；CB_Info sync next 17:10 |
| TCP 8000 / 8002 | OK / OK |
| DB connectivity | OK |
| log error scan | 無 issue |
| logic audit | 無 issue；recent messages/order/quota/monitor notifications ok |

## 3. 回覆品質總評

**判定：Bug found**

健康監控正常，但今日 LLM/機器人回覆品質有明顯生產風險：

1. **P0：OrderLogID 100 疑似產生錯誤下單 CSV**：原始訊息第一筆為 `16095 B*20@101.05`，OrderLog 卻記錄 `16095 / BS=S / Quantity=20 / Price=101.05`，買賣別與來源不一致，屬交易高風險。
2. **P1：額度/保留/可否給額度問題大量誤進 order slot-fill**，要求客戶補價格或買賣別，造成錯誤任務狀態與重複追問。
3. **P1：自然下單格式與取消語意處理仍不穩**，`B*10@108.0` 有時 OK、有時 missing quantity；`不用了謝謝` 未被取消 gate 攔截。
4. **P1：identity strict boundary 仍有 name-only 啟動驗證跡象**，`你好，我叫吳金秀...` 無 email 仍建立 active identity task。
5. **P1：settlement / system-help / FAQ 問題有誤分類與不相關回答**，如轉帳通知被當成 order slot-fill、要求資訊工程師卻回覆基本資料變更地址。

## 4. 驗證明細表

| 時間 | ID | 客戶訊息摘要 | LLM/機器人回覆摘要 | 判定 | 證據 | 建議處置 |
|---|---|---|---|---|---|---|
| 01:47 | OrderLogID 100 / TaskID 1809 | 多筆買賣單，第一筆 `16095 B*20@101.05`，另有 `16095 S*6@106.45` | OrderLog generated：`16095 / S / 20 / 101.05`，已產 CSV | **Bug P0** | BS/Qty/Price 與原始對應行不一致，疑似跨行欄位污染 | 立即只讀追查實際 CSV 與匯入狀態；修正 multi-line order parser，以行為單位解析並加 regression；未確認前避免自動批量 CSV |
| 08:38 | Msg 10173-10174 / Task 1897 | `新應材` | 找到新應材一並詢問買進幾張價格 | Needs review | 單純標的/額度語境可能應登記 quota，不應預設買進 order | 增加 quota/order disambiguation：含「額度/保留/可以給」走 quota；只有明確買賣/價格才 order |
| 08:50-08:52 | Msg 10200/10202/10210 / Task 1897 | `好`、`額度可以保留多久`、`先繼續幫我保留` | 持續要求補張數、價格 | **Bug P1** | LLMRun 7583 已判 quota，但 Task 仍 order slot-fill | fresh intent gate 應在 pending order 前攔截 quota/FAQ；保留期限應走 FAQ/handoff |
| 08:38 | Msg 10175-10176 / Run 7574 | `三集瑞還有辦法找到額度給嗎？` | 要求補價格 | **Bug P1** | intent=quota，但回覆 order missing price | quota handler 不應轉入 order slot-fill；需建立 Quota_Asking 或 admin-only 登記 |
| 08:51 | Msg 10204-10205 | `可以再多一點嗎？` | 要求補價格 | **Bug P1** | 額度上下文未延續 | quota issue state 要保留標的/客戶，follow-up 量詞應更新 quota request |
| 13:16 | Msg 10236-10239 | `汎德一有額度給嗎？`、`若有，我和我太太各20張` | 要求補價格，標的變成 `若有 我和我太太各` | **Bug P1** | quota/follow-up quantity 被解析成 order target | 額度 follow-up parser 應識別「各20張」為 quota requested_qty，不是 order |
| 08:39-08:46 | Msg 10184/10186/10194 | `好的，謝謝` 等 | `您好，請問有需要什麼協助嗎？` | P2 | 多次 ack/thanks 仍建立 waiting_user unclear | ack-only 建議 silent/close task，不要製造學習噪音；確認是否未 push |
| 08:42 | Msg 10190-10191 / Task 1741 | `祝董買進76101～153*20p` | 問「祝董 ～153* p」幾張；price=20 | **Bug P1** | StateJson price=20、quantity missing，`153*20` 未正確解析 | 增加 `code price*qty` 與 trailing p normalization；姓名/備註不要進 security_name |
| 08:46 | Msg 10192-10193 | `慶豐富三還可以拆嗎？` | internal FAQ handoff | OK/Needs review | 高風險拆解問題交專人合理 | 若 approved FAQ 足夠，可提供安全邊界；否則 handoff 正確 |
| 08:48 | Msg 10198-10199 / Task 1860 | `68621 我要在20張額度 可以嗎` | 問三集瑞一KY 20張委託價格 | **Bug P1** | 額度問題被 order slot-fill | quota gate 應優先於 order，尤其出現「額度/可以嗎」 |
| 08:52 | Msg 10208 | unbound `47602有額度嗎？` | 無 responses_after_user | Needs review | 可能因未綁定 deterministic gate 不回覆；資料不足 | 檢查 unbound policy：應記錄/提示綁定或 admin-only，不應完全丟失 |
| 08:54 | Msg 10214-10219 / Task 1219 | `勤凱二有額度嗎`、`五張 OK?`、`價格待會報` | 要求補價格，標的變 `少於 呢?`、後續整句當標的 | **Bug P1** | quota follow-up 被 order parser 污染 | quota issue state 與 order state 分離；不要將自然語句塞進 security_name |
| 08:54 | Msg 10220-10221 / Task 1886 | `五張額度今天一定要買完嗎...` | 要求補證券代號/張數/價格 | **Bug P1** | 明確 FAQ/quota policy 問題誤進 order | 新增「額度保留/期限/是否今日買完」FAQ/handoff gate |
| 08:55 | Msg 10224-10225 / Task 1900 | `32571有額度嗎？` | 登記查詢虹冠電一額度 | OK | Quota_Asking ID 636 有對應 | 持續保留此正確路徑 |
| 08:55 | Msg 10226-10229 / Task 1752 | `好的`、`應該夠了` | 要求補證券代號/價格 | **Bug P1** | ack/額度語境被舊 order pending state 捕捉 | pending order state 應對 ack-only、quota phrases 退出或 silent |
| 13:10 | Msg 10230-10231 | `Test` | 要求補完整委託欄位 | **Bug P2** | 測試訊息不應進 order | test/greeting/emoji deterministic gate：close/silent/admin-only |
| 13:12-13:28 | Msg 10232/10240/10242/10244/10248/10252/10256/10268 / Task 1771 | `55344長虹四 <> B*10@...`、`66702...S*5@118..6`、改價 | 有一筆 13:19 正確確認；多筆問幾張 | **Bug P1** | 同格式不一致；`*10` 未穩定當 quantity；`改價` final price 被放入 security_name | 強化 trader shorthand parser：`B*qty@price`、`S*qty@price`、`改價 final-price`、double-dot typo normalization |
| 13:30 | Msg 10270-10271 / Run 7604 | `抱歉我打錯了，不用了謝謝` | 仍問缺張數 | **Bug P1** | LLM summary 已知「取消之前下單」，handler 未取消 | cancellation gate 必須在 pending_slot_fill 前執行；加入「不用了/打錯了/謝謝」測試 |
| 13:21-13:25 | Msg 10246/10250/10254/10262 / Task 1657 | `47602還有額度嗎`、`沒額度可下單ㄝ` | 要求補證券代號/買賣別 | **Bug P1** | quota/否定額度語境誤進 order | quota route 與 negative quota phrases gate |
| 13:27 | Msg 10266-10267 / Task 1640 | 要求收盤後選擇權庫存表 | 回覆 pending CB confirmation「請確認群翊二」 | **Bug P1** | stale pending confirmation 攔截全新非 order 任務 | fresh non-order intent 必須取代/關閉 stale pending confirmation |
| 13:35 | Msg 10274-10275 / Task 1827 | `新增長效\n33902旭軟二 <> B*1@133` | 問幾張，整段含謝謝週末愉快當標的 | **Bug P1** | 多行 order + 備註未清洗；`*1` 未當 quantity | 行級解析與尾端禮貌詞剔除 |
| 13:43 | Msg 10281-10282 / Task 1827 | `今天賣掉的68621額度可以再設定回去嗎？` | 問賣出幾張；price=68621 | **Bug P1** | 額度重設問題被賣出 order | 「賣掉/額度/設定回去」應 system_help/quota/handoff，不是 order |
| 13:38/13:40 | Msg 10276/10278 | `✅` | 不理解並提示功能 | P2 | emoji ack 可能應 silent | ack/emoji gate；確認未 push |
| 13:52 / 14:21-14:22 | Msg 10290/10312/10314 | 帳號/郵箱/證券帳號問題 | 一次 FAQ draft；後續 unclear prompt | Needs review | context 未延續，帳號寄送問題不穩定 | system_help/開戶帳號郵寄 corpus 補強；同 customer short-window context merge |
| 13:54 | Run 7613 / Task 1904 | `我是...簡小姐`，無 email | LLM identity name=簡小姐；無 response | **Bug P1** | identity strict policy：name-only 不得啟動驗證 | identity deterministic gate 禁止無 real email 進 identity；LLM output 後驗證 |
| 14:06 | Msg 10302 / Task 1908 | 官方表單：姓名+email+answers | 綁定成功 | OK | Summary `Bound CUSID=U121246559` | 保留官方表單抽取邏輯；注意只取 name/email |
| 16:23 | Run 7654 / Task 1934 | `你好，我叫吳金秀...已經辦好了...`，無 email | active identity task，LastBotText 空 | **Bug P1** | name-only 啟動 identity active，違反 Wayne strict boundary | 立刻修 deterministic identity gate：無 real email 且非 pending follow-up 不建立 identity task |
| 14:00-14:02 | Msg 10297-10300 / Task 1905/1906 | 競拍、昇達科三登記 | FAQ internal draft，不 push | Needs review | `無法協助登記` 過於生硬，可能應 handoff/admin 登記查詢 | 補競拍/登記 policy FAQ；需區分 CB競拍 vs CBAS額度登記 |
| 14:30 | Msg 10318-10321 / Task 1420/1912 | 行事曆競拍資訊空白、請資訊工程師 | 先說無法回答；後續回覆基本資料/銀行變更地址 | **Bug P1** | 第二段回答完全不相關且可能含地址 | system_help no-match 應 handoff，不得用相鄰 FAQ 硬答；提高 retrieval threshold/guardrail |
| 14:44-15:25 | Msg 10330/10332/10342 / Task 1916 | 轉帳 370,000、帳號末五碼、請協助處理、謝謝 | 要求補下單欄位 | **Bug P1** | LLMRun 7631 settlement，但 handler 建 order slot-fill | settlement gate 必須優先於 order；金額/銀行/帳號末五碼是交割款，不是 order |
| 14:58 / 15:26 / 15:31 | Msg 10334/10344/10354 | 周末愉快、Email寄出、謝謝 | unclear prompt / greeting | P2 | 禮貌/狀態更新不應反覆要求功能選擇 | ack/status-update gate + human/admin note |
| 15:08 | Msg 10336-10339 / Task 1918/1919 | 光聖轉換成現股、要怎麼做 | 第一則 handoff；第二則提供議價交易拆解 SOP | Needs review | 第二則可能答到拆解 CBAS，不一定等同「轉換成現股」 | 光聖三/轉換現股屬高風險且日期/權利事項需專人確認，建議固定 handoff 或 approved SOP |
| 15:13 | Msg 10340-10341 / Task 1920 | 星期一環友需錄音請先告知 | 不理解提示功能 | **Bug P1** | 明確作業通知/錄音安排未識別 | 新增 operation note/handoff intent；不要 unclear |
| 15:28 | Msg 10346-10349 / Task 1721 | `國精化四我想要15張額度` | 問委託價格，標的含整句 | **Bug P1** | Run 7639 deterministic quota，但 Task 變 order | quota gate output 到 handler 的路由 bug；security_name 清洗不足 |
| 15:42 | Msg 10358-10359 / Task 1924 | `6/16光聖三最後交易日對吧` | handoff | OK | 日期/最後交易日需 authoritative backend/專人確認 | 可補 approved knowledge，但仍需 backend date source |
| 16:22 | Run 7653 / Task 1933 / Quota 637 | `49311有嗎？需要10` | 登記查詢新盛力一額度 | OK/Needs review | Quota_Asking HowMany=0，客戶其實說需要10 | 修 quota quantity extraction，`需要10` 應寫 HowMany=10 |

## 5. Bugs / 異常清單

### P0 — 必須優先確認

1. **OrderLogID 100 疑似錯誤 CSV 已 generated**
   - 證據：SourceMessage 第一筆 `16095 B*20@101.05`，OrderLog 卻為 `SecurityCode=16095, BS=S, Quantity=20, Price=101.05`。
   - 風險：交易買賣別錯誤，且 CSV path 已生成。
   - 建議：只讀確認 CSV 內容與是否已被後端匯入；修正 multi-line parser 前暫停/人工覆核同類批量單。

### P1 — 生產品質/流程風險

1. 額度詢問大量誤入 order slot-fill：三集瑞、勤凱二、汎德一、47602、68621、國精化四等。
2. Pending order state 污染新訊息：選擇權庫存表、轉帳通知、感謝/ack、取消語意都被舊 order task 攔截。
3. Trader shorthand parser 不穩：`B*10@108.0`、`S*5@118..6`、`改價110.5`、多行下單、備註/姓名混入標的。
4. 取消語意未生效：`抱歉我打錯了，不用了謝謝` 仍要求補欄位。
5. Settlement 轉帳通知誤分類為 order：金額、銀行、帳號末五碼應走 settlement/handoff。
6. Identity strict gate 破口：無 email 的 name-only 訊息仍進 identity active task。
7. FAQ/system_help retrieval guardrail 不足：要求資訊工程師卻回覆基本資料/銀行變更地址。
8. Quota quantity extraction 不完整：`需要10` 登記為 HowMany=0。

### P2 — 噪音/體驗問題

1. 感謝、好的、emoji、週末愉快等 ack-only 訊息持續產生 `您好，請問有需要什麼協助嗎？` 或 unclear prompt，增加 Admin/learning 噪音。
2. `Test` 訊息被要求補完整下單欄位。
3. Unbound quota inquiry 無 visible response in injected context，需確認是否有合理綁定提示或 admin note。

## 6. 改進建議

### Prompt / classifier

- 不要只靠 `intent_classifier_v1` 判斷 order/quota；對「額度、有嗎、可以給、保留、登記、需要 N」建立 deterministic quota gate。
- 對 `感謝/好的/ok/✅/週末愉快/Test` 建立 ack/no-op gate，避免進 LLM 或 order state。
- 對 settlement 關鍵詞（金額、轉帳、銀行、帳號末五碼、交割款、扣款）建立 deterministic settlement gate。

### Deterministic gate

- identity：無 real email 且非既有 pending identity follow-up，不得建立 identity task；LLM identity output 後再做 post-validation。
- quota：`需要10/想要15張/各20張` 應抽取 quantity 並寫入 Quota_Asking.HowMany。
- system_help：行事曆空白、報價單、郵箱/帳號寄送、資訊工程師、錄音安排應可進 handoff/admin note，不要硬回 FAQ。

### Retrieval / FAQ

- system_help no-match 時應 handoff；不要用低相似度 FAQ 產生不相關地址/基本資料回答。
- 補 approved FAQ/KB：額度保留多久、是否今天一定買完、報價單/周報、開戶帳號/郵箱寄送、競拍資訊空白、CB轉換現股/最後交易日。
- FAQ answer log 應保留 FAQ item id / retrieval score，方便 daily review 判斷 grounding。

### State machine / order parser

- Fresh intent pre-gate 必須在 pending order continuation 前執行：新 quota、settlement、system_help、cancel、ack 應取代/關閉舊 order pending。
- Multi-line order 必須逐行解析，不可跨行混用 side/qty/price/security_code。
- 支援 trader shorthand：`CODE NAME <> B*QTY@PRICE`、`S*QTY@PRICE`、`price*qty`、`改價 final-price`、double-dot typo。
- 取消語意 `不用了/打錯了/先不要/取消/謝謝` 在 pending_slot_fill/pending_confirmation 都要 terminal cancel，且不得產 CSV。

### 測試 / monitoring

- 新增 regression：OrderLogID 100 類 multi-line parser；quota vs order gate；settlement transfer；identity name-only；cancel gate；ack no-op；quota quantity extraction。
- daily monitor 增加 patterns：order task 的 `security_name` 含「額度/謝謝/可以/今天/資訊工程師/轉帳」即告警；OrderLog 與 SourceMessage 行級欄位不一致即 P0。

## 7. 待 Wayne 確認是否修改

1. 是否先處理 **P0 multi-line OrderLog/CSV parser**，並加只讀 CSV/OrderLog 一致性 audit？
2. 是否把 **額度 gate 優先權提升到 order gate 前**，避免所有「額度/有嗎/需要 N」進 order？
3. 是否把 **order customer push 維持 Admin-only review mode**，直到 parser/state machine regression 全過？
4. 是否同意新增 **ack/no-op silent policy**，讓「謝謝/好的/✅/週末愉快/Test」只記錄或關閉，不再產生追問？
5. 是否同意修 **identity 無 email 禁止啟動驗證 task**，並清查今日 Task 1934 是否需人工處理？
6. 是否補 approved FAQ/KB：額度保留期限、報價單/周報、帳號/郵箱寄送、行事曆競拍空白、CB轉現股/最後交易日。
