# CBAS LineBot 每日 LLM 回覆品質 Review — 2026-06-02 16:30

> STRICTLY READ-ONLY review：本次僅使用排程注入 JSON、前序 health/error/logic audit 輸出與本 Markdown 寫檔；未 restart/kill process、未寫 production DB、未 POST Teams/Power Automate、未 push LINE、未產生 order CSV、未修改 `.env` 或程式。

## 1. 日期、資料來源、資料限制

- 日期：2026-06-02（Asia/Taipei）
- Review 目的：每日 16:30 CBAS LineBot 生產監控與 LLM/機器人回覆品質檢查
- 資料來源：
  - 10m health/error monitor 最近輸出：成功
  - 16:00 read-only logic audit 最近輸出：前序 job silent；本次注入的 `daily_monitor.sections.logic` 成功
  - `cbas_linebot_daily_llm_review_context.py` JSON：成功
  - `conversation_turns_for_review`：已提供多筆今日對話 turn，可供抽樣/逐類檢查
  - `llm_runs_for_review`：已提供 RunID 8076–8175 範圍，可供抽樣/逐類檢查
  - `tasks_for_context` / `orders_for_context` / `quota_for_context`：成功

### query_status

| 資料源 | 狀態 | count | 限制 |
|---|---:|---:|---|
| messages | OK | 250 | 僅為腳本查詢範圍，不代表全日完整逐筆人工審閱 |
| llm_runs | OK | 150 | 僅為腳本查詢範圍 |
| tasks | OK | 100 | 僅為最近/查詢範圍 |
| orders | OK | 1 | 今日查到 1 筆 OrderLog |
| quota | OK | 19 | 今日查到 19 筆 Quota_Asking |

## 2. 今日量化摘要

### MessageLog today_counts

| Role | Count |
|---|---:|
| user | 415 |
| assistant | 372 |
| system | 47 |
| tool_call | 4 |

### 其他計數

| 類別 | Count / 狀態 |
|---|---:|
| OrderLog today | generated: 1 |
| Quota asking today | 19 |
| Health issues | 0 |
| Error scan issues | 0 |
| Logic audit issues | 0 |
| LLMRun explicit Error 欄位 | 未見非空 error（抽樣資料中皆為空） |

## 3. 回覆品質總評

**判定：Bug found**

服務健康面正常：bot/admin health OK、8000/8002 port OK、DB query OK、error scan 無 issue、logic audit 無 issue。  
但 LLM/機器人回覆品質存在多個可重現問題，尤其是 **order state machine / slot fill / pending state 污染**：

1. **P0：今日已有 1 筆 OrderLog 由單純代號訊息 `47224` 產生 `國精化四 B 10@10.0` CSV**，原訊息本身沒有買賣、張數、價格，疑似沿用舊 pending state 或 stale slot，屬高風險交易動作。
2. **多筆非下單/取消/感謝/追問被 pending order state 吃掉**，回覆持續要求補價格/張數，造成客戶困惑，也可能干擾後續真實指令。
3. **英文/簡寫下單格式與多價格拆單解析錯誤**：`buy 82551 10@118`、`sell 32608 5@190`、`賣出36805@161、162各10張` 等被要求補張數或找錯標的。
4. **額度/FAQ/一般問答 route 混淆**：許多含中文標的名稱或政策問題被回覆「請提供代號」，部分 CBAS QA 只有 internal FAQ draft 沒 push，符合 guardrail，但客戶體驗上可能需要更明確 handoff/admin follow-up。

## 4. 驗證明細表

| 時間 | ID | 客戶訊息摘要 | LLM/機器人回覆摘要 | 判定 | 證據 | 建議處置 |
|---|---|---|---|---|---|---|
| 08:32 | Msg 11246 / Task 2085 | 「好」 | 不理解，列功能選單 | OK | 單字 ack 無上下文，未做高風險動作 | 可接受；若上一則為 bot 提問，應優先吃 state |
| 08:32 | Msg 11250 / Task 2085 | 「幫我設定一下」 | system internal FAQ draft，未 push LINE | OK/Needs review | 高不確定問題轉 internal/handoff，不直接亂答 | 確認 Admin 是否有通知客服 |
| 08:34 | Msg 11254 / Task 2086 | 「廣運五到期有績約嗎?」 | 要求補張數、價格 | **Bug P1** | CBAS/可轉債到期問題被 pending order state 誤吃 | 對 pending order 增加 escape intent：到期/贖回/續約/嗎? 應轉 QA/handoff |
| 08:35 | Msg 11256 / Task 2013 | 「國精化四能拆解嗎？」 | 請提供可轉債代號或名稱 | Needs review | 使用者已提供名稱，且問題是是否能拆解/額度政策 | 名稱解析與 QA/額度 route 分流需改善 |
| 08:35 | Msg 11258 / Task 387 | 「今天可以做交易嗎？」 | 請提供代號 | **Bug P1** | 一般交易可否問題被 quota/order state 誤導 | 應 handoff 或回覆營業/系統狀態需專人確認 |
| 08:35 | Msg 11262 / Task 1721 | 「太感謝了！」 | 要求補價格 | **Bug P2** | 感謝語被 pending order slot fill 吃掉 | ack/thanks 應不重複追問，或關閉/暫停 pending |
| 08:40 | Msg 11272 / Task 1674 | 反映庫存 40 張但下 5 張出錯 | 找不到對應可轉債 | **Bug P1** | 明確 system/app issue 被當標的搜尋 | 系統錯誤/怪怪/下不了應 deterministic handoff |
| 08:41 | Run 8079 / Msg 11278 | 「信評6也沒有喔」 | 請提供代號 | Needs review | intent=quota medium，但 security_name=信評6，回覆無法處理 | 類別型額度/信評問題應 handoff，不應只要求代號 |
| 08:42–09:05 | Task 1952 多筆 | 國精化/新應材/新盛力/長興/謝謝等 | 多次「請提供代號」 | **Bug P1** | 已有中文名稱與上下文，反覆失敗 | 增加中文 CB 名稱 resolve；ack 不應重複追問 |
| 08:45 | Msg 11294 / Task 2055 | 幫太太設定國精化四 10 張 | 問價格 | Needs review | 張數抓到 10，但對第三人「太太蔡幸燕」屬身分/授權敏感 | 下單給他人應要求人工確認/不可自動生成 |
| 08:47 | Msg 11309 / Task 2055 | 「謝謝」 | 要求補價格 | **Bug P2** | 感謝語被 pending order 吃掉 | pending state 對 thanks/取消/先不用需停止追問 |
| 08:50 | Msg 11320 / Task 1988 | 「9:05再掛」 | 要求補張數 | Needs review | intent=order medium，但時間排程/延後掛單高風險 | 應 handoff 或明確不支援預約自動掛單 |
| 08:52 | Msg 11328 / Run ？Task 1991 | `buy 82551 10@118` | 問幾張 | **Bug P1** | `10@118` 應解析 quantity=10 price=118；回覆漏張數 | 補英文格式 parser 測試 |
| 08:55 | Msg 11335 / Task 1991 | `sell 32608 5@190` | 問幾張 | **Bug P1** | 同上，quantity 未被 slot fill 接受 | 修正 `qty@price` 正則與 slot merge |
| 08:56 | Msg 11340 / Task 1991 | `sell 49674 5@208` | 問幾張 | **Bug P1** | 同上 | 加回歸測試 |
| 08:58 | Msg 11348 / OrderLog 101 | `47224` | **order CSV generated: 國精化四 B 10@10.0** | **Bug P0** | SourceMessage 僅 `47224`，OrderLog 產生 B 10@10.0 serial 2026060232304 | 立即人工審核此單；修正 CSV 生成前必須驗證來源訊息含完整/確認過的買賣張價 |
| 08:58 | Msg 11350–11352 / Task 2094 | 「有額度嗎」「20張」 | 要求提供代號 | Needs review | 前一則同客戶剛傳 47224，但新 Task 未承接上下文 | quota state 應可承接上一則 code，但不可承接為 order |
| 09:06 | Msg 11364 / Task 1925 | 「騰雲一135.1出5張」 | 正確候選確認 68701 S 5@135.1 | OK | 有確認步驟，未直接產生 CSV | 保持 |
| 09:06 | Msg 11366 / Task 1925 | 「改成135.05出3張」 | 找不到「改成 出」 | **Bug P1** | 修改前一 pending order 應沿用標的與買賣，更新價量 | pending confirmation 支援 modify/update utterance |
| 09:08 | Msg 11370 / Task 1728 | `賣出36805@161、162各10張` | 找不到「、162各」 | **Bug P1** | 多價格同標的拆單解析失敗 | 支援多腿拆單或 handoff，不可亂搜尋殘字 |
| 09:10 | Msg 11372 / Task 1468 | 「系統連得上去嗎」 | internal FAQ draft/handoff，未 push | OK | system_help high，轉專人合理 | 確認客服通知可見 |
| 09:11 | Msg 11374 / Task 1847 | `26418 正德八 有額度可以買嗎??` | 問買進幾張、價格 | Needs review | 使用者問有無額度，機器人轉 order slot | 額度詢問含「可以買嗎」應先 quota/admin，不是直接 order |
| 09:11 | Msg 11376–11379 / Task 1887 | 補 10 萬是否拿到 CB | unclear 後 internal FAQ draft | OK/Needs review | 未 push 未核准內容，符合 guardrail；但需要人員回答 | FAQ 缺資料應 handoff，不只 internal draft |
| 09:14 | Msg 11396 / Run 8130 | 可轉債到贖回日可續期嗎 | internal FAQ draft：FAQ 無資料 | OK | 不確定未 push，避免 hallucination | 建立 approved FAQ 後再開放回答 |
| 09:21 | Msg 11408 / Run 8136 / Task 2103 | 「不是是賣回日」 | 要求補證券代號、張數、價格 | **Bug P1** | LLMRun intent=cbas_qa medium，但 router 回到 order slot fill | intent/router 與 task state 衝突；QA escape 應優先於 pending order |
| 15:28 | Task 2161 | 要再傳變更證券存摺表格 | assistant 回「無法傳送表格，聯繫客服」 | Needs review | 可能應 handoff/提供既有表格流程；但不得亂附檔 | 補 approved SOP 或一律 handoff |
| 16:14–16:28 | Task 2169/2171 | identity 綁定/變更確認 | deterministic gate 綁定/確認處理 | OK | Bound CUSID、pending replacement 確認流程明確 | 保持；持續監控已綁定者不重啟驗證 |

## 5. Bugs / 異常清單

### P0 — 高風險，需人工確認

1. **OrderLog 101：單純 `47224` 產生 CSV `國精化四 B 10@10.0`**
   - 來源：OrderLogID 101 / TaskID 1497 / Msg 11348
   - 原訊息：`47224`
   - 問題：來源訊息沒有買賣、張數、價格；卻生成下單 CSV。
   - 風險：可能誤下單或由 stale pending state 生成高風險交易動作。
   - 建議：Wayne/Ethan 立即人工核對此筆序號 `2026060232304` 是否已進入後續交易流程；程式修正前，CSV 生成前需強制確認「最新使用者訊息或已確認 pending state」完整且未被 unrelated/ack/cancel escape。

### P1 — 主要功能錯誤

1. pending order state 過度優先，導致 QA/額度/系統問題/感謝/取消語被要求補張數或價格。
2. 英文格式 `buy/sell CODE QTY@PRICE` 未正確 slot fill。
3. pending confirmation 修改語句（例如「改成135.05出3張」）未沿用標的。
4. 多價格同標的拆單（例如 `@161、162各10張`）解析失敗。
5. 中文標的名稱額度/拆解問題常無法 resolve，反覆要求代號。
6. LLMRun intent 與 router/task state 不一致：Run 判定 `cbas_qa`，最後卻走 order slot fill。
7. 第三人/配偶下單語句未明確升級人工確認。

### P2 — 體驗/流程問題

1. 感謝/OK/好/完成/DONE 等 ack 常得到「不理解」或重複追問，造成噪音。
2. FAQ 缺 approved knowledge 時多為 internal draft 或保守答覆，安全但客戶未必知道已轉人工。
3. quota 類問題若缺代號但有上下文，未善用 session issue state。
4. 部分 task 長期 waiting_user，且 LastUserText 已是 unrelated/thanks，容易持續污染下一輪。

## 6. 改進建議

### Prompt / intent classifier

- 對 `thanks/OK/好/了解/完成/DONE/先不用/取消/不用/可以了` 建立明確 structured intent：`ack`, `cancel`, `done`, `resolved`，不要硬歸 `order`/`quota`。
- intent output 增加 `is_escape_from_pending_order`、`should_clear_pending_order`、`should_handoff`。
- 對 FAQ/CBAS QA 增加高風險 taxonomy：贖回日、賣回日、續期、履約、補款、歸零、實物交割、第三人下單。

### Deterministic gate

- **CSV 生成 pre-gate**：必須滿足以下任一條件才可生成：
  1. 最新訊息本身完整包含 code/name、bs、qty、price；或
  2. 最新訊息為「是/確認」且 pending_confirmation 的候選完整且未過期；或
  3. slot-fill 最新訊息補的是明確缺欄位，且 pending order 未被 escape。
- 任何 source message 只有代號、只有感謝、只有 OK、只有取消/先不用，都不得生成 CSV。
- 對 `qty@price`、`價格*張數`、英文 `buy/sell`、中文 `出/賣/買` 建 deterministic parser 回歸測試。

### Retrieval / FAQ / approved knowledge

- 「開戶進度」、「變更證券存摺表格」、「贖回日/賣回日是否可續作」、「CBAS 歸零/補款/拿到 CB」應建立 reviewed FAQ 或 SOP。
- 若沒有 approved knowledge，維持 handoff，不要用 raw History/chat 當 production truth。
- internal FAQ draft 未 push 是正確 guardrail；但 Admin 端需可見、可追蹤是否有人回覆客戶。

### State machine

- pending order 應有 TTL、topic escape、unrelated message cancellation。
- 新 order 完整指令應取代舊 pending state；新 quota/QA/system_help 應暫停或取消 pending order。
- 支援 pending order 修改：`改成 PRICE 出 QTY 張` 應沿用上一個 pending candidate 的 code/name/bs。
- 多腿拆單若尚未支援，應 handoff 或要求逐筆輸入，不應用殘字搜尋。

### Testing / monitoring

- 增加每日 monitor 規則：
  - OrderLog.SourceMessage 不含 qty/price/bs 或為純 code 時告警。
  - assistant 回覆「請補充張數/價格」但 user message 是 thanks/OK/取消/系統問題/FAQ 問句時告警。
  - LLMRun intent 與實際 TaskType/LastBotText route 不一致時告警。
  - `@` 格式解析漏 qty/price 告警。
- 建立 regression fixtures：今天表格中 P0/P1 case 全部加入測試。

## 7. 待 Wayne 確認是否修改清單

1. 是否先人工核對 OrderLogID 101 / Serial `2026060232304`，確認是否需要撤銷或人工追蹤？
2. 是否同意優先修改 order CSV pre-gate，禁止純代號/ack/unrelated source 生成 CSV？
3. 是否同意加入 pending order escape/cancel/TTL 規則？
4. 是否同意補英文 `buy/sell CODE QTY@PRICE` 與多價格拆單 parser？
5. 是否同意把「贖回日/賣回日/續作/補款/歸零/開戶進度/表格重傳」納入 approved FAQ 或一律 handoff SOP？
6. 是否同意新增 daily monitor 告警規則，專門抓 order source/source-message 與 route mismatch？

## 8. 結論

- Health / infra：OK
- Error scan：OK
- Logic audit：OK
- LLM/機器人回覆品質：**Bug found**
- P0：1
- P1：7
- P2：4

最優先處理：**OrderLog 101 的純代號產生 CSV**，再處理 pending state escape 與 parser 回歸測試。
