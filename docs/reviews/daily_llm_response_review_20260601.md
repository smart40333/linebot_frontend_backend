# CBAS LineBot 每日 LLM 回覆品質 Review

- 日期：2026-06-01（Asia/Taipei）
- 產生時間：2026-06-01 16:30 CST
- 模式：STRICTLY READ-ONLY（未 restart、未 kill process、未寫 DB、未 POST Teams/Power Automate、未 push LINE、未產生 order CSV、未修改 `.env`、未執行 `start_all.ps1`、未自動修程式）

## 1. 資料來源與資料限制

### 資料來源

- 前置 daily review context JSON：`generated_at=2026-06-01T16:30:04`
- 10m health/error monitor：最近輸出 silent，且本次 JSON health/error section 可讀
- 16:00 read-only logic audit：最近輸出 silent，且本次 JSON logic section 可讀
- 今日 MessageLog / LLMRun / Task / OrderLog / Quota_Asking 摘要

### Query status

| 資料源 | 狀態 | 筆數/摘要 |
|---|---:|---:|
| messages | OK | 250 |
| llm_runs | OK | 150 |
| tasks | OK | 100 |
| orders | OK | 0 |
| quota | OK | 10 |

### 資料限制

- `conversation_turns_for_review` 與 `llm_runs_for_review` 為抽樣/近段資料，不代表今日全部 269 則 user 訊息已逐筆完整人工判讀。
- `orders_for_context` 為 0，今日未觀察到 OrderLog；本次無法驗證實際 CSV 產生與 OrderLog 欄位，只能驗證「未見下單 side effect」與對話解析品質。
- LINE 是否實際 push：本報告依 MessageLog `Role`、`LineMessageID` 與既有政策推斷；未呼叫 LINE API 查詢，不做外部 side effect。
- 未查 production DB 以外資料、未補跑 SELECT；本次完全依排程注入資料與 health/logic 摘要判斷。

## 2. 今日量化摘要

### MessageLog role counts

| Role | Count |
|---|---:|
| user | 269 |
| assistant | 237 |
| system | 32 |
| tool_call | 6 |

### 其他摘要

| 項目 | 數量/狀態 |
|---|---:|
| OrderLog | 0 |
| Quota_Asking 今日摘要 | 10 |
| health bot | OK |
| health admin | OK |
| TCP 8000/8002 | OK / OK |
| linebot DB check | OK |
| error_scan issues | 0 |
| logic_audit issues | 0 |
| monitor scheduler | running；目前 outside monitor window |
| order pending cleanup next run | 2026-06-02 14:00 +08:00 |
| admin as400_sync next run | 2026-06-01 17:00 +08:00 |
| admin cb_info_sync next run | 2026-06-01 17:10 +08:00 |

## 3. 回覆品質總評

**判定：Bug found**

系統健康、DB、port、monitor scheduler 均正常，且今日未見 OrderLog/CSV 產生，降低高風險 side effect。但 LLM/規則路由品質存在多個生產問題，主要集中於：

1. **quota / 預約額度 / 保留語意常被轉成 order 缺價格追問**，導致客戶問額度卻被要求下單價格。
2. **order state machine 對取消、感謝、OK、保留、可以等短句處理不足**，舊 pending state 持續追問，形成錯誤任務狀態。
3. **order parser 對常見券商格式與多筆/範圍委託解析不足**，例如 `sell 49674 5@190`、`B*10@110.35`、`36805賣出161-164各10張`、多行 B/S 長效單。
4. **FAQ/system_help/庫存問題有時落到 order/quota path**，產生「補價格/張數」等錯誤回覆。
5. **一般感謝/等待語句過度回覆**，雖多半可能僅後台記錄，但會污染 Task/learning queue 並讓 Admin 看到低價值追問。

## 4. 驗證明細表

| 時間 | ID | 客戶訊息摘要 | LLM/機器人回覆摘要 | 判定 | 證據 | 建議處置 |
|---|---|---|---|---|---|---|
| 09:12 | Msg10613 / Task1991 | `sell 49674 5@190` | 問「幾張」 | Bug | 訊息已含 code=49674、side=sell、qty=5、price=190；回覆漏解析 qty | deterministic parser 支援 `qty@price` 英文 sell 格式 |
| 09:03 | Msg10592 / Task1993 | `兩張好了 謝謝` | 要求補證券代號、價格 | Needs review | 可能為上一輪額度/預約脈絡，但抽樣缺前文；若無 active issue，應低干擾 | 對純數量短句需依 active quota/order issue 判斷；無脈絡則 handoff/ignore |
| 09:03 | Msg10594 / Task1855 | `64422實物履約35張` | 問價格 | Needs review | 實物履約不是一般買賣下單；系統當 B order | 將「實物履約/處所議價」獨立 workflow 或 handoff，不走一般 order price prompt |
| 09:05 | Msg10598 / Task1990 | email + 了解/清楚/權力金歸零 | 無回覆 | OK | 符合 identity gate：含真 email 但未把答題詞誤抽為 name；未亂回 | 持續監控 pending identity 後續是否正確補名/綁定 |
| 09:08 | Msg10601 / Task1728 | `36805賣出161-164各10張` | 問價格 | Bug | 客戶提供價格範圍與各 10 張；系統只取 quantity=10、漏 price range/multi-price | order parser 支援「A-B各N張」拆成多筆或 handoff |
| 10:55 | Msg10750 / Task1728 | `29231出10@128.5` | 卻確認「家登五 (36805)」 | Bug | 新訊息 code 29231，回覆沿用舊 pending target 36805 | fresh-order pre-gate 必須在 pending_slot_fill 前覆蓋舊 state |
| 09:09 | Msg10603 / Task1955 | `汎德一有額度給嗎？...各20張` | 問價格 | Bug | quota intent 被 order slot-fill 污染；額度查詢不應問委託價格 | quota gate 優先於 order；「有額度/各N張」建立 Quota_Asking |
| 09:19 | Run7767 / Msg10632 | `汎德二也沒有嗎？` | 要補價格 | Bug | LLMRun 已判 deterministic quota high，但 Task/回覆走 order price prompt | router bug：quota classifier output 不應落入 order pending state |
| 09:11 | Msg10607 / Task1994 | `今天系統有問題嗎` | system internal FAQ draft/handoff | OK | 非 order/identity；未 push，轉專人合理 | 可補 approved FAQ「系統異常/網站問題」標準 handoff 話術 |
| 09:11 | Msg10609 / Task1995 | 問賣掉後能否買回 | 要補下單欄位 | Bug | 客戶是商品/規則問題，不是要立即下單 | FAQ/system_help gate：問句 + 可否/之後能否 不進 order |
| 09:12 | Msg10611 / Task1996 | `謝謝` | 「請問需要什麼協助」 | Needs review | 感謝語過度回覆，可能污染 Task | 對 thanks/ack default silent/log-only，尤其非 active issue |
| 09:36 | Msg10644-10649 / Task1996 | 處所議價 + 實物履約、多標的流程 | 多次 order 缺欄位/找不到「兩個分別都是」 | Bug | multi-workflow 被錯誤抽成一般 order；後續代詞「兩個」污染 security_name | 實物履約/處所議價獨立 handoff；多標的 state 不應用單一 order slot |
| 09:12 | Msg10617 / Task1997 | `台郡五有額度嗎` | 要提供代號或名稱 | Bug | 客戶已提供名稱「台郡五」；系統未解析名稱 | quota 名稱解析應查 CB_Info，不能要求重複提供 |
| 09:44 | Msg10664 / Task2007 | `霖宏二...沒額度了？` | 要提供代號或名稱 | Bug | 客戶已提供名稱 | 同上，quota name resolver |
| 10:36 | Msg10736 / Task336 | `大亞五 目前有額度嗎` | 要提供代號或名稱 | Bug | 客戶已提供名稱 | 同上，quota name resolver |
| 09:14 | Msg10621-10624 | 交易網站/IP 被擋 | system internal draft/handoff | OK | 非 production truth，未猜測，handoff | 可新增 approved FAQ/系統狀態模板，保持不查實況時 handoff |
| 09:15 | Msg10625 | `了解` | unclear 引導 | P2 | ack 語被引導式回覆 | ack/thanks silent/log-only |
| 09:17 | Msg10627 / Task2000 | `80212 sell 1@230\nsell 1 @235` | 只確認第一筆 1@230 | Needs review | 可能漏第二筆 `1@235`；無 OrderLog | 多行 order 應拆多筆或明確回覆「目前只辨識第一筆」 |
| 09:50 | Msg10690 / Task1674 | 兩筆 `64145 ... S*2@133.9`、`S*2@134.9` | 只確認第一筆 | Needs review | 多行長效/多價格漏第二筆 | 支援多筆 order array，或在未支援時 handoff |
| 10:04 / 10:31 | Msg10702、10722 / Task2015 | `55344長虹四 <> B*10@110.35` | 問「幾張」且 security_name=`55344長虹四 <> *10` | Bug | LLM/parser 漏 `B*10` quantity，污染標的字串 | trader shorthand parser 支援 `CODE NAME <> B*Q@P` |
| 10:04 | Msg10704 / Task2016 | 展延機會問題 | system FAQ draft 指稱依條件/市場/公司提供下一期 | Needs review | 屬商品規則/投資判斷；若非 approved FAQ grounded，易被視為推測 | 回覆應改為「需專人確認/依公告文件」；禁止未 grounded 判斷展延機率 |
| 10:15 | Msg10708 / Task2017 | 庫存 19 張但可用 0 | 要補 order 欄位 | Bug | 客戶問系統/庫存異常，不是下單 | system_help/settlement/inventory issue gate，高優先於 order |
| 10:29 | Msg10720 / Task2019 | `預約 47491*1 47224*1` | 只問 47491 價格 | Bug | 預約額度/多標的，被當 order 且漏 47224 | quota reservation parser 支援 `code*qty` list |
| 10:32 | Msg10724 / Task1921 | `47491 可以幫我預留8張嗎` | 問價格 | Bug | 預留/保留額度不是委託下單 | quota/pre-reserve gate，不問價格 |
| 10:32 | Msg10726-10735 / Task1497 | `811210`→`可以開額度嗎`→`10` | 最後確認 10 張 @ 10.0 | Bug | 純數字 10 在 quota context 應為張數，不是 price；且「開額度」非 order | quota state should preserve security and quantity; numeric reply not price unless order price prompt explicitly active |
| 10:33 | Msg10730 / Task1238 | 開戶審核何時通過 | handoff | OK | 個案進度需專人查詢；未亂答 | 可保留 handoff |
| 10:40 | Msg10744 / Task1922 | `68621有額度嗎` | 登記 Quota_Asking | OK | code 68621 解析為三集瑞一KY，已登記 | OK |
| 10:57 | Msg10754 / Task1641 | `77131 有嗎` | 登記額度 | OK | code 77131 解析為威力德生醫一 | OK |
| 10:57-10:58 | Msg10756-10760 / Task2022 | `7張`、`不用`、`被敲掉了` | 持續要求補 code/price | Bug | 取消語 `不用` 未終止；「被敲掉」不應繼續 slot-fill | pending state 加取消/放棄/沒了語意，關閉或 handoff |
| 11:03 | Msg10762 / Task2023 | 庫存 5 張變 4 張 | 要補買賣/張數/價格 | Bug | 庫存查詢/異常被當 order/quota | inventory/system_help gate；不可問下單欄位 |
| 11:18 | Run7840 / Task2030 | `今日買賣交割金額多少可以給我嗎` | 被 deterministic quota + order prompt | Bug | 「額度」關鍵字誤擊中「金額多少可以給我嗎」 | quota regex 避免「交割金額/買賣交割金額」；settlement 優先 |
| 12:19 | Task2038 | `我想預約47224 5張的額度` | 找不到「預約 的額度」 | Bug | code 47224/qty5 明確，被抽錯 fuzzy_query | quota reservation deterministic parser |
| 15:58 | Task2053 | 官方表單 name/email + 答題詞 | 綁定成功 | OK | name/email 正確，未把「本金加百元報價」當 name | OK |
| 15:24 | Task2048 | `廖健佑 想預約開戶` | identity active, LastBotText 空 | Needs review | name-only/開戶預約不應直接完成身份；但 active 空回覆可能合理等待 email | 確認 identity active timeout/提示策略，不要無限 active |
| 16:19 | Task2056 | `我可以在這 問我的開戶進度嗎？` | 個案進度需專人查詢 | OK | grounded/handoff 方向合理 | OK |

## 5. Bugs / 異常清單

### P0（立即阻斷生產風險）

- **0 件。**
- 今日未見 OrderLog/CSV 產生；未見 hard side effect 被錯誤執行的證據。

### P1（會造成錯誤任務狀態、錯誤回覆或高頻客服干擾）

1. **Quota/預約額度被錯誤導入 order slot-fill。**
   - 例：汎德一/二、國精化四、47491 預留、811210 開額度、今日交割金額。
2. **Order pending state 未被 fresh order / quota / cancellation 正確覆蓋。**
   - 例：29231 新單仍確認 36805；`不用`/`麻煩取消`仍追問價格。
3. **常見 trader order shorthand 解析不足。**
   - 例：`sell 49674 5@190`、`B*10@110.35`、`S*2@134.9`。
4. **庫存/系統/FAQ 問題落入 order path。**
   - 例：庫存 19 顯示 0、康普四庫存 5 變 4、賣掉後能否買回。
5. **多標的/多筆/價格範圍未支援且未安全 handoff。**
   - 例：`36805賣出161-164各10張`、多行 `B/S` 長效單、`47491*1 47224*1`。

### P2（體驗/資料品質問題）

1. 感謝、OK、稍等、了解等短句過度產生 unclear/greeting 回覆與 waiting_user task。
2. quota 名稱解析不足，已提供「台郡五/霖宏二/大亞五」仍要求提供代號或名稱。
3. FAQ/system_help coverage 不足；部分可標準化問題只能 handoff 或產生泛化 FAQ draft。
4. Task Summary 有殘留錯誤摘要（例如 cbas_qa task summary 顯示 order no CB match），會影響後續學習/營運判讀。

## 6. 改進建議

### Prompt / intent classifier

- 降低 GPT-4o 對 order 的自由推論權重；要求「沒有明確買/賣/委託/價格語意」不得輸出 order。
- 對 `預約/保留/額度/開額度/可給幾張` 明確輸出 quota/reservation，不輸出 order。
- FAQ/system_help 問句（可否、為什麼、是否、怎麼辦、庫存不符、網站/IP/系統）不得因出現標的名或數字就進 order。

### Deterministic gate

- 新增/調整 quota reservation gate：支援 `名稱有額度嗎`、`代號*張數`、`可以預留N張嗎`、`開額度`。
- 新增 settlement gate 排除：`交割金額`、`今日買賣交割款/金額` 不得被 quota `額度/多少可以給我` 規則誤擊。
- 新增 ack/thanks/waiting silent gate：`OK/好/了解/謝謝/稍等/再麻煩` 在無明確 active workflow 時只記錄，不建立追問。

### Retrieval / FAQ

- 對「系統有問題嗎」「人在國外 IP 被擋」「網頁版手機安裝」「開戶進度」「KYC 第二次」建立 approved FAQ 或 handoff template。
- 商品/規則問題（展延機會、賣掉是否買回、實物履約是否需簽表）不可由 LLM 推測；若無 approved FAQ，固定 handoff/needs_more_context。

### State machine

- fresh-order/fresh-quota/fresh-system-help pre-gate 必須在 pending_slot_fill / pending_confirmation 前執行。
- pending order 中支援取消語：`不用/不要/取消/被敲掉/價位沒了/麻煩取消/先不用`，並關閉或取消 task。
- pending quota 中數字短句應視為張數，不得自動當價格。
- 多筆 order 尚未完整支援時，不要只處理第一筆；應回覆內部 handoff 或明確拆單草稿供 Admin 審核。

### 測試 / monitoring

- 加 regression tests：
  - `sell 49674 5@190`
  - `55344長虹四 <> B*10@110.35`
  - `36805賣出161-164各10張`
  - `47491 可以幫我預留8張嗎`
  - `請問台郡五有額度嗎`
  - `今日買賣交割金額多少可以給我嗎`
  - pending 狀態下 `不用/麻煩取消/被敲掉/價位沒了`
  - pending 36805 後新訊息 `29231出10@128.5` 必須取代舊標的。
- daily monitor 加 rule-based counters：order prompt 出現在 quota/system_help keywords 後、security_name 含整句、price=10.0 from pure quantity、pending task age/污染摘要。

## 7. 待 Wayne 確認是否修改清單

1. 是否同意把 `預約/保留/開額度/可給幾張` 全部優先導到 quota/reservation，不再問價格？
2. 是否同意暫時將「實物履約/處所議價/多筆長效單/價格範圍」全部改為 Admin-only handoff，直到多筆 order model 完成？
3. 是否同意 ack/thanks/waiting 類短句在無 active workflow 時改為 silent/log-only？
4. 是否同意新增 quota 名稱解析（CB_Info name lookup）並把未解析名稱的 case 列入 Admin review，而不是要求客戶重複提供代號？
5. 是否同意把庫存不符、網站/IP、KYC/開戶進度、展延機會等 FAQ/system_help 問題先以 approved FAQ/handoff template 處理，不讓 LLM 自行推測？

---

本 review 僅寫入本 Markdown 檔，未對 production runtime 或 DB 執行任何修改。
