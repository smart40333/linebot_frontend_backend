# Power Automate Teams 通知失敗修復筆記 — 2026-05-15

事故：133008 monitor 觸發後 email 有送到，但 Teams 群組沒收到通知。  
Flow：`CBAS_133008_Teams_Notify`（同一個 flow 同時處理 133008 / 105070）。

不含 secrets / webhook URL。

---

## 故障現象

| 觀測點 | 狀態 |
|--------|------|
| LineBot DB `MonitorNotification` | `NotifyStatus=success`、`ErrorText` 空（11:17 與 11:52 兩筆）|
| Outlook email（CLN/ASW 在途庫存附件）| 正常送達 |
| Teams 群組訊息 | 完全沒收到 |
| Power Automate run history | 全部 **Failed** |

DB 寫 success 是**正確但誤導**：`notifier.py` 只看 HTTP 2xx，Power Automate webhook 是非同步、收到請求就回 202，後續 flow 失敗不會回傳到 LineBot。

## Power Automate 端錯誤訊息

flow 結構：
```
manual trigger
  └─ Condition (empty(items) == true)
       ├─ True  → 1 Action（無資料時的訊息）
       └─ False → Switch (monitor_code)
                    ├─ Case      133008 → Post adaptive card 133008 → Post message in 結算
                    ├─ Case 2    105070 → Post adaptive card 105070 → Post message in 風控
                    └─ Default            → Terminate
```

run history 顯示：
- Condition：`ActionFailed — An action failed. No dependent actions succeeded.`（容器級訊息，因為下游全炸）
- Switch：同上
- Post_adaptive_card_133008 / 105070 / Terminate：**全部** `ActionConditionFailed`：
  > The execution of template action 'Post_adaptive_card_133008' failed: an unexpected exception encountered when evaluating branching condition.

三個 branch（含 Default 的 Terminate）同時失敗 → 不是某張卡片內容的問題，而是 **Switch 本身在做 case 比對時拋例外**。

## 根因

**Switch 的 On 表達式回傳型別跟 Case literal 不一致。**

- LineBot 送出的 payload：`"monitor_code": "133008"`（字串）
- Switch 的 Case Equals 欄位若直接打 `133008` → Power Automate 儲存成**整數**（Case 欄位只接受 string / integer literal，不接受 expression）
- 若 Switch On 設成 `triggerBody()?['monitor_code']` 或 `string(...)` → 回傳**字串**
- 字串 vs 整數比對 → Switch 整體炸 → 三個 branch 全部 `ActionConditionFailed`

附帶第二個雷（這次有先預防、未來改卡片內容要注意）：

**Adaptive Card TextBlock 不能直接塞 `transfer_text` chip**。  
`transfer_text` 內含真正的換行字元（[repo.py:357](../../src/cbas_linebot/features/monitors/repo.py#L357) 用 `"\n\n".join(...)`），直接插入 Adaptive Card JSON 會破壞 JSON 解析（JSON 字串不允許 raw newline），導致 card render 失敗。

## 最終修法

### 1. Switch — On 改成 int

打開 Switch 節點：

- **On** 欄位填 expression：`int(triggerBody()?['monitor_code'])`
- **Case** Equals：純數字 `133008`（不加引號、不加 expression）
- **Case 2** Equals：純數字 `105070`

兩邊都是 int，比對才能通過。

> **不要** 把 Case 改成 `@string('133008')` — Switch case 不接受 expression，存檔會噴：  
> `InvalidTemplate ... contains expressions that are not supported. Only a literal of type string or integer or a '@parameters()' expression can be specified for the 'case' property.`

### 2. Adaptive Card — TextBlock 的 `transfer_text` 用 replace 包起來

兩張卡片（`Post adaptive card 133008` / `Post adaptive card 105070`）的 Message 內容都改成：

```json
{
  "type": "AdaptiveCard",
  "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
  "version": "1.4",
  "body": [
    {
      "type": "TextBlock",
      "text": "@{replace(triggerBody()?['transfer_text'], decodeUriComponent('%0A'), '\n')}",
      "wrap": true,
      "fontType": "Monospace",
      "size": "Medium"
    }
  ],
  "actions": [
    {
      "type": "Action.Submit",
      "title": "確認已處理",
      "data": {
        "action": "confirm",
        "monitor_code": "@{triggerBody()?['monitor_code']}",
        "event_key": "@{triggerBody()?['event_key']}",
        "trade_date": "@{triggerBody()?['trade_date']}"
      }
    }
  ]
}
```

關鍵差異是 `text` 欄位的 expression：  
`replace(triggerBody()?['transfer_text'], decodeUriComponent('%0A'), '\n')`

- `decodeUriComponent('%0A')` → 真正的換行字元 `\n`
- `'\n'`（PA expression 內單引號）→ 字面兩字元 `\` + `n`（JSON 合法）
- 替換後產出的字串放進 Adaptive Card JSON 不會破解析，TextBlock 仍會渲染斷行

`monitor_code` / `event_key` / `trade_date` 是純數字／冒號／日期字串，安全，不用 replace。

### 3. 105070 卡片同理

105070 的 `transfer_text` 也含 `\n\n` 跟 `\n\n\n`（[repo.py:230-240](../../src/cbas_linebot/features/monitors/repo.py#L230-L240)），同樣套上面那段卡片 JSON 即可。

## 驗證方法（不碰 production DB / 不影響去重）

兩支 stand-alone 腳本，直接 POST 假 payload 到 webhook：

```powershell
& "D:\miniconda3\envs\cbasenv\python.exe" "d:\Claude_Code\Hermes\LineBot\tools\_test_133008_teams.py"
& "D:\miniconda3\envs\cbasenv\python.exe" "d:\Claude_Code\Hermes\LineBot\tools\_test_105070_teams.py"
```

- 不寫 `MonitorNotification` 表
- `event_key` 用 `YYYYMMDD:TEST_RUN`，不會擋到真實去重
- payload 標題加 `[TEST]` 前綴方便辨識

跑完去 Power Automate run history 確認該筆是綠勾 Succeeded，並到 Teams 群看到含 `[TEST]` 的卡片即可。

## 殘留風險 / 後續可做

1. **DB success ≠ Teams 真的送達**  
   `notifier.py` 只看 HTTP 2xx，flow 後續非同步失敗不會反映到 dashboard。要修可選：  
   - 在 Power Automate flow 最後加 callback 回打 LineBot 一個 endpoint 更新狀態  
   - 或 flow 失敗時觸發另一個 webhook 通知

2. **這次同樣機制如果反向發生會更難察覺**  
   例如 email 端壞掉但 Teams 正常，現在 [repo.py:397-407](../../src/cbas_linebot/features/monitors/repo.py#L397-L407) 有把 email 失敗 merge 進 `NotifyResult`，但若 Teams 真送達失敗（HTTP 層 2xx 之後）DB 仍是 success——同樣的盲區。

3. **Switch case 型別這個雷之後若要新增 monitor code（例如 200001）要記得**  
   On 用 `int(...)`，Case 填純數字；payload 端 LineBot 送字串 PA 端轉 int 即可。
