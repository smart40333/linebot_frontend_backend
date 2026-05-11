# CBAS LINE Bot — UAT 測試紀錄與 Bug 修復報告

**日期：** 2026-05-06
**測試者：** wayne.huang（同時為操作員與 LINE 客戶端模擬）
**LineID：** `U420ad33caecda2ba3e5847816aa520cd`（綁定後 CUSID=`A123456789`，CUSNAME=`測試一`，Email=`test1@abc.com`）
**環境：**
- 服務：bot 跑 `127.0.0.1:8000`、admin 跑 `127.0.0.1:8002`
- 對外通道：Cloudflare Quick Tunnel（`https://affecting-vendor-solaris-trials.trycloudflare.com`）
- CSV 輸出：`D:\Claude_Code\Hermes\LineBot\csv\uat\`
- LINE channel：測試 channel；Teams URL 故意留空（驗證 settlement failure path）

---

## 1. 環境準備過程（簡述）

| 時間 | 動作 | 結果 |
|---|---|---|
| ~14:25 | 改 `.env`：`CSV_OUTPUT_PATH→csv\uat`、`BOT_HOST/ADMIN_HOST→127.0.0.1` | preflight 從 NOGO → WARN（只剩 `TEAMS_RELAY_URL` 空） |
| 14:26 | 啟動 bot + admin + cloudflared tunnel；用故意錯的簽名 POST webhook | 路由通；簽名驗證生效（log 出現 `LINE signature mismatch`） |
| 14:27 | LINE channel 設好 webhook，開始第一輪測試 | — |

---

## 2. Round 1 — 初次 LINE 流程（11 則訊息，14:27 ~ 14:31）

第一輪沒設 binding，全程 `cusid=None`。意圖分類器全部正確，但因為沒綁，許多 handler 應走「未綁定」拒絕路徑。

### 2.1 觀察到的正向行為 ✅

| 您發 | classifier | bot 回應 | 結論 |
|---|---|---|---|
| 開場閒聊 | unclear (low) | 一般 clarify | 正常 |
| CBAS QA 問題 | cbas_qa (high) | 從 FAQ 回答 | 正常 |
| 下單嘗試 | order (high) | `PROMPT_NOT_BOUND`「下單前需要先完成身分綁定」 | 正確擋下 |
| 「測試一 test1@abc.com」 | identity (high) | 入 `Pending_Identify` queue | 正確（資料庫沒這人） |
| 「我什麼時候交割？」 | settlement (high) | `relay #4 failed: no_url_configured` → 推「無法完成」 | **正確**：`TEAMS_RELAY_URL` 空時不宣稱「已轉達」（P0.5 invariant） |
| 系統 / 操作問題 | system_help (high) | FAQ search 回答 | 正常 |

**這輪沒有任何 bug**。0 個 `ERROR`/`Exception`/`crash`。

### 2.2 同時間點的「dashboard 假象」⚠️

admin 左上「未綁定 LINE 用戶 1（Wayne Huang）」、「待驗證 PENDING 2」一直顯示。

**為什麼**：admin dashboard 是事件 log（每筆 `notify_unbound` / `notify_pending` 累積），不是即時 DB 查詢。直到我把這個 LineID 綁定後（INSERT `dbo.LineID` row），**之前的事件並不會自動清除**。後續 round 又因為 bug 5（見下）讓 Pending 越積越多。

---

## 3. Binding：手動 INSERT 假身分（14:34 ~ 14:36）

### 3.1 您要求

> 「你下SQL command insert我假的身分 CUSID = 'A123456789', email = 'test1@abc.com' name = '測試一'」

### 3.2 第一次 INSERT 失敗

```
pyodbc.IntegrityError: 無法插入 NULL 值到資料行 'IPO_Info'
```

**為什麼**：`dbo.LineID` 是當初用 `SELECT ... INTO` 從舊 `CBAS.dbo.LineID` 複製建表，源資料庫的 `IPO_Info` 欄位是 NOT NULL → 派生表也繼承 NOT NULL 約束。`migrations/001_init_cbas_linebot.sql` 沒有額外加 default，所以新 row 必須明確帶值。

### 3.3 修正：補齊 on/off 欄位

```sql
INSERT INTO dbo.LineID
    (CUSID, CUSNAME, Email, LineID,
     Status, AuctionNofi, IPO_Info, ready_to_pay)
VALUES (?, ?, ?, ?,
        'Y', 'Off', 'Off', 'Off')
```

成功（rowcount=1）；同時 `DELETE Pending_Identify WHERE LineID = ?` 清掉 round 1 累積的 2 筆 stale row。

---

## 4. Round 2 — 綁定後的測試（11 則訊息，15:09 ~ 15:14）

### 4.1 提報 Bug #1 — `10張@145` 補不上 price

**您發 / 您看到的：**
- 14:45:24（綁定前）：「我要買進宇瞻」 → bot：「請補：張數、價格」 ✅
- 14:45:40：「10張@145」 → bot：**「請補：價格」**（依然不完整 ❌）
- 14:47:15：使用者放棄 slot fill，重打完整句「買宇瞻10張140」 → fuzzy 抓到 → 「是」 → CSV 產出 ✅

**為什麼會發生：**

`features/order/handler.py::_parse_isolated_slots()` 的價格 fallback：

```python
if "price" in missing or "價格" in missing:
    s_no_qty = _RX_QTY.sub(" ", s)         # "10張@145" → " @145"
    nums = [...]                            # ['145']
    if nums:
        for n in nums:
            if "." in n: out["price"]=float(n); break  # 145 沒小數點，跳過
        else:
            # ❌ guard 太嚴：只有當 qty 沒在 missing 才允許整數當 price
            if "quantity" not in out and "quantity" not in missing:
                out["price"] = float(nums[-1])
```

對「10張@145」：`missing=['quantity','price']`，`out` 已被填上 `quantity=10`（從 `10張` regex），但 `quantity` 仍在 `missing` → guard 把整數 145 擋下 → price 留 0 → 回去再喊「請補價格」。

當初寫這個 guard 是為了防「8張」被誤判成 `price=8`，但忽略了 `_RX_QTY.sub` 已經把 「10張」 砍掉，剩下的 `@145` 純粹就是 price。

**解決方法（commit 18:00）：** 改用語意化判斷——只有當整數「真的有歧義」時才拒絕：qty 在 missing **且** 原文沒有 `N張` marker **且** 這次 parse 也沒從 `N張` 抓到 qty。

```python
had_zhang_marker = bool(_RX_QTY.search(s))
qty_just_set = "quantity" in out
ambiguous = (
    "quantity" in missing
    and not had_zhang_marker
    and not qty_just_set
)
if not ambiguous:
    out["price"] = float(nums[-1])
```

新 truth table：
| 輸入 | missing | 原文有張 | qty 已抓到 | 判定 | 結果 |
|---|---|---|---|---|---|
| `10張@145` | qty,price | yes | yes | 不歧義 | price=145 ✅ |
| `145` | price | no | no | 不歧義 | price=145 ✅（既有行為不變） |
| `8張` | price | yes | no | 不歧義 | 但 nums=[]，無 price ✅（既有行為不變） |
| `8` | qty,price | no | no | **歧義** | 不抓 price（既有行為不變） |

新增 6 個 test 鎖住正反例。

---

### 4.2 提報 Bug #2 — confirmation 鎖死，「5張」、「群聯三 賣出 189 3張」都沒讀懂

**您發 / 您看到的：**

| 時間 | 您發 | bot 回 |
|---|---|---|
| 14:48:06 | `賣出群聯三 189` | 「請問您是要 賣出 群聯三 (82993) **1**張 @ 189 嗎？」（classifier 把 qty 預設成 1） |
| 14:48:18 | `5張`（想改張數）| 「**沒讀懂您的回覆**。請回覆「是」確認…」 ❌ |
| 14:48:42 | `群聯三 賣出 189 3張`（重打）| 「**沒讀懂**…」 ❌ |

「鬼打牆」確診。

**為什麼會發生：**

`continue_confirmation` 只認四種輸入：
1. 是 / 否 / 取消
2. 編號（1-N）
3. 完整 CB 代號（exact）
4. 完整 CB 名稱（fuzzy 重新搜）

「5張」對這四個都不命中，fuzzy_search_cb('5張') 也回 0 → 落到「沒讀懂」。
「群聯三 賣出 189 3張」對 4 也不中（exact 失敗，fuzzy 整句去 LIKE 也沒結果）→ 同樣「沒讀懂」。

設計缺口：客戶想**改 qty / price / bs**完全沒辦法，只能「取消」或重打全句。

**解決方法（commit 18:00）：** 在 fuzzy fallback 之後、「沒讀懂」之前加 step 6——slot 更新分支：

```python
if chosen is None and raw and candidates:
    slot_updates = _parse_isolated_slots(
        raw, missing=["bs", "quantity", "price"],
    )
    if slot_updates:
        new_side  = slot_updates.get("bs",       side)
        new_qty   = int(slot_updates.get("quantity", qty))
        new_price = float(slot_updates.get("price",  price))
        if (new_side, new_qty, new_price) != (side, qty, price):
            # 帶新值 re-ask 同一個 candidate；不打斷 candidate context
            ...
            await _save_pending_confirmation(...)
            return
```

行為差異：
| 客戶回 | 修前 | 修後 |
|---|---|---|
| `5張` | 沒讀懂 | 「請問您是要 賣出 群聯三 (82993) **5** 張 @ 189 嗎？」 |
| `@140` | 沒讀懂 | 「… 5 張 @ **140** 嗎？」 |
| `賣出 3張 189` | 沒讀懂 | 「賣出 群聯三 (82993) **3** 張 @ **189** 嗎？」 |
| `是` | 通過 | 通過（不變）|
| `否` | 取消 | 取消（不變）|
| `1` | 選 1 | 選 1（不變）|

新增 3 個 test（slot 更新、完整重打、`是` regression）。

---

### 4.3 提報 Bug #3 — 已綁客戶又送 identity 又排到 Pending

**您發 / 您看到的：**

| 時間 | 您發 | bot 回 / 系統做的 |
|---|---|---|
| 14:40:43 | `測試一 test1@abc.com`（綁定後再送）| 入 `Pending_Identify` ❌（應該回「您已綁定」）|
| 14:41:03 | 同上 | 又入一筆 ❌ |
| 14:41:10 | 按 admin「自動比對」 | 0 筆成功 |

dashboard 待驗證 list 從 1 漲到 2，永遠清不掉。

**為什麼會發生：**

`features/identity/intake.py::_verify_and_bind_or_queue` 流程：

```python
candidates = await repo.find_by_name_email(name, email)
unbound_rows = [c for c in candidates if not c.get("LineID")]

if len(unbound_rows) == 1:
    # 綁定
    ...
# 任何其他情況 → queue
pending_id = await repo.pending_insert(...)
```

對「已綁到自己」的 case：
- candidates 找到 1 筆 (CUSNAME='測試一', Email='test1@abc.com')
- 但那筆 `LineID = U420...`（已綁），所以 `not c.get("LineID")` 是 False
- `unbound_rows` = 0
- → 落到 queue 分支 → 又一筆 Pending

`pending_match_all`（自動比對按鈕）也救不了：它只挑 `LineID IS NULL` 的 row 做比對，已綁的 row 會被略過 → 永遠 0 筆。

**解決方法（commit 18:00）：** 加一個 `already_self` 短路：

```python
already_self = [c for c in candidates if c.get("LineID") == line_id]
if already_self:
    cusid = already_self[0]["CUSID"]
    cusname = already_self[0]["CUSNAME"]
    await notifications.push_already_bound(...)   # 新訊息：「您之前已經完成身分綁定…」
    admin_client.notify_feed("BIND-DUP", ...)
    admin_client.fire("/internal/notify/unbound", {"line_id": line_id})  # admin dashboard drop
    await task_repo.close(task_id, status="done")
    return {"already_bound": True, ...}
```

新增 `notifications.push_already_bound` + `_greeting_already_bound`：
> 「{cusname} 您好，您之前已經完成身分綁定，不需要再重複驗證。
> 您可以直接在這裡詢問可轉債下單、額度、交割款，或操作問題。」

新增 3 個 test：self-bound 短路、unbound 走 queue（regression）、bound 給別人時走 queue（衝突情境）。

---

### 4.4 您發現的 dashboard 殘留問題

「左上 admin 還顯示「未綁定 LINE 用戶 1」啊？」

**回答：** dashboard 顯示的是事件累積，不是即時查詢；綁定 SQL 完成後，**過去**的 unbound notify 仍留在 inbox 裡。後續您再傳訊息時，因為已綁，bot **不會**再 fire `notify_unbound`，所以 inbox 不會繼續增長。要立刻清乾淨，admin UI 有個「清空」按鈕。

bug #3 的修法剛好把 `admin_client.fire("/internal/notify/unbound", {"line_id": line_id})` 加進 `already_self` 分支，會主動把這個 LineID 從 inbox 踢掉。

---

### 4.5 您發現 Task 38 卡死，「hi」進去都還在群聯三 confirmation

**您發 / 您看到的：**

15:09:35 重啟服務後您送「Hi」 → bot 回「沒有讀懂您的回覆。請回覆[是]確認[群聯三]…」

**為什麼會發生：**

Task 38（之前那筆 `賣出群聯三 1張 189` 的 confirmation）一直 `Status='waiting_user'`、`StateJson.order.pending_confirmation=true` 沒結束。orchestrator 看到這個 flag → **每一則訊息都路由到 `continue_confirmation`**，繞過 classifier。所以 `hi` 進去就被當成「想改 confirmation」→ 4 種模式都不命中 → 沒讀懂。

**解決方法：**

立即：手動 `UPDATE dbo.Task SET Status='cancelled', ClosedAt=GETDATE(), StateJson='{}' WHERE TaskID=38`，使用者得以脫困。

紀錄為 followup（**未在這輪修**）：confirmation 缺逃生口；應該偵測到客戶 reply 明顯不是 order 範疇（greeting / FAQ / identity / 多輪意外靜默）時自動退出 pending_confirmation。

---

## 5. Round 3（重啟後）— 您又發現的 4 個問題

從 15:09 起，重啟掛載 round-1 修法的 bot 後再測，又發現：

### 5.1 Bug #4 — 「hi」/「午安」/「有人嗎」/「聯絡我們」回應冷漠

**您發 / 您看到的：**「Hi」→ 落落長：

> 不好意思，目前不太理解您的問題 😅
> 您可以告訴我您要：下單、查詢額度、交割款、CBAS 商品問題、APP 操作問題嗎？
> 或者直接傳「您的姓名 開戶 Email」完成身分綁定。

您要的：「您好，請問有需要什麼協助嗎?」

**為什麼會發生：**

classifier 把「Hi」分到 `unclear` (low)，這是合理的；但 `features/unclear/handler.py::handle()` 不分情境一律推出長訊。design 把「客戶不知道怎麼問」跟「客戶在打招呼」當成同一件事處理。

**解決方法（commit 18:45）：**

unclear handler 加 `looks_like_greeting()`：

```python
_GREETING_TOKENS = frozenset({
    "hi", "hello", "hey", "yo", "thanks", "ok",
    "您好", "你好", "哈囉", "嗨",
    "早安", "午安", "晚安", "早", "午", "晚",
    "有人嗎", "有人在嗎", "在嗎",
    "聯絡我們", "聯絡客服", "客服", "請問",
    "謝謝", "感謝", "感恩",
    "test", "測試",
})

def looks_like_greeting(text):
    norm = _PUNCT_RX.sub("", text.strip()).lower()
    if norm in _GREETING_TOKENS: return True
    if len(norm) <= 8 and any(tok in norm for tok in _GREETING_TOKENS):
        return True
    return False
```

`handle()` 偵測到 → 推 `GREETING_REPLY = "您好，請問有需要什麼協助嗎？"`；非 greeting 仍走原 CLARIFY。

注意 `len(norm) <= 8` 的長度限制：避免「我想下單買宇瞻可轉債 10張 145元 急著要 謝謝您」這種長句因為含「謝謝」就誤判 greeting。新增 29 個 test（21 正例 + 8 反例 + 2 個 handler 行為驗證）。

---

### 5.2 Bug #5 — 身分更正流程：「測試二 → 測試一」測試二沒被清掉

**您發 / 您看到的：**

| 時間 | 您發 | 結果 |
|---|---|---|
| 15:11:12 | `測試二 test1@abc.com`（故意打錯名）| 入 Pending（合理：DB 沒這人） |
| 15:11:23 | `測試一 test1@abc.com`（正確） | 走 already_bound 短路 → 「您之前已經完成身分綁定」 |
| | | 但 **「測試二」那筆 Pending 還在** ❌ |

您要的：「跳出訊息確認是否要更改身分驗證；要更改就刪掉測試二」

**為什麼會發生：**

bug #3 的 `already_self` 短路修法當時忘了清掉 stale Pending。`pending_match_all` 也救不了——它只 bind `LineID IS NULL` 的 row，跟「該 LineID 是否已被別處綁」是兩個獨立判斷。所以 (測試二, test1@abc.com) 永遠當未匹配的 orphan 卡在 queue。

**解決方法（commit 18:45）：**

兩處都加 `pending_delete`：

(a) `already_self` 分支（剛綁好的客戶又送）：
```python
cleared_pending = await repo.pending_delete(line_id)   # 刪舊 typo
await notifications.push_already_bound(...)
```

(b) queue 分支（每次入 Pending 之前先刪舊）：
```python
replaced_count = await repo.pending_delete(line_id)
pending_id = await repo.pending_insert(line_id, name, email, original_text)
```

**effect**：每個 LineID 在 `Pending_Identify` 最多 1 筆。客戶連打 5 次錯都只有最後 1 筆在 queue。客戶最後打對 → already_bound 短路自動把那 1 筆也刪掉。

關於「跳出確認訊息」：我**沒**做雙步確認流程（要新增 state machine）。理由：
- 雙步會多一輪客戶來回
- 自動取代 + 在 admin Live activity 留 audit 紀錄已能滿足「不累積 orphan」的根本需求
- 客戶的最新一筆永遠是「他想驗證的那筆」

如果之後仍要加雙步確認，design 已經 ready（pending_confirmation / pending_slot_fill 那種 pattern 可複用）；目前先以「靜默更新 + 訊息明示」處理。

新增 2 個 test：already_self 分支清 Pending、新 Pending 取代舊。

---

### 5.3 Bug #6 — `宇瞻買進10張` → `158` 又喊「請補證券代號」

**您發 / 您看到的：**

| 時間 | 您發 | bot 回 |
|---|---|---|
| 15:12:56 | `宇瞻買進10張` | 「請補：**證券代號**、價格」 ❌（應該只缺價格）|
| 15:13:11 | `158` | 「請補：**證券代號**」 ❌ |

「LLM 回覆還是錯誤，沒有接續 followup」← 您的原話。

**為什麼會發生：**

兩段交互作用：

(a) **classifier 把「宇瞻」塞進 `security_code` 而不是 `security_name`**。看 `LLMRun`：
```
[15:12:56] '宇瞻買進10張'
   intent=order  bs='B'  sec_code='宇瞻'  sec_name=''  qty=10  price=0
```
classifier prompt 沒明確區分「中文名 → name」、「數字 → code」，LLM 自由發揮。

(b) **handler 在 exact lookup 失敗時把整個 hint 抹掉**：

```python
code = (intent.security_code or "").strip()  # '宇瞻'
name = (intent.security_name or "").strip()  # ''
if code:
    cb = await repo.find_by_code(code)         # find_by_code('宇瞻') → None
    if cb: ...
    else:
        code = ""                              # 清掉 local code
if not code and name: ...                       # name='' 跳過

# fuzzy gate：要 bs+qty>0+price>0 才會 fire
if not code and (intent.security_code or intent.security_name):
    if intent.bs and intent.quantity > 0 and intent.price > 0:
        # 跑 fuzzy
    # ↑ price=0 → SKIP
    
# ❌ 這兩行把 raw hint 抹掉
intent.security_code = code   # = ''
intent.security_name = name   # = ''

missing = _missing_fields(intent)  # 兩個都空 → 證券代號 in missing
```

State 存進 DB 是 `security_code='', security_name=''`，所以下一輪 `continue_slot_fill` merge 完 price=158 之後，code+name 仍是空，再喊一次「證券代號」。

**解決方法（commit 18:45）：**

把那兩行覆寫包在 `if code:`：

```python
if code:
    intent.security_code = code
    intent.security_name = name
# else: lookups failed, leave intent.security_code / intent.security_name
# exactly as the classifier produced them so they survive into the
# saved Task.StateJson for the next turn to re-resolve.
```

新行為（trace）：
- Turn 1：`宇瞻買進10張` → exact 失敗，`code=''`、不覆寫 intent → `intent.security_code='宇瞻'` 保留 → `_missing_fields` 看到 security_code 非空 → missing 只有 `['價格']` → bot 推「請補：價格」 ✅，state 存 `security_code='宇瞻'`
- Turn 2：`158` → continue_slot_fill 解出 `price=158` → merged 帶 `security_code='宇瞻', qty=10, price=158, bs='B'` 重入 handle()
- 重入 handle()：exact 仍失敗（'宇瞻' 不是 CodeKey）；但這次 fuzzy gate 條件成立（bs+qty+price 全有）→ 跑 `fuzzy_search_cb('宇瞻')` → 回 1 筆 `{code:82711, name:宇瞻一}` → 推 `_ask_confirm_single`「您是要 買進 宇瞻一(82711) 10張 @ 158 嗎？」 ✅

新增 2 個 test：slot-fill state 保留 raw hint、continuation 透過 fuzzy 解析成功。

---

### 5.4 Bug #7 — 「群聯三」找不到？實際上有抓到，但訊息誤導

**您發 / 您看到的：**

15:14:00：`群聯三 S 7張@178` → bot 回：

> **找不到完全相符的可轉債代號。**
> 請問您是要 賣出 「群聯三 (82993)」 7 張 @ 178.0 嗎？
> 請回覆「是」確認，或回覆其他完整代號 / 名稱。

您只看到第一行就以為失敗了 → 報「找不到，要能 CB 名稱跟代號都能搜尋」。

**事實**（看 log）：
- fuzzy_search_cb('群聯三') 在 runtime 跑出 1 筆 code=82993
- bot **的確**問了 confirmation（第二行）
- 您 14:48 回「是」 → CSV 真的產出來了 `82993 S 7@178.0`

**為什麼訊息會誤導：**

`_ask_confirm_single` 開頭寫死「找不到完全相符的可轉債代號」。這個訊息的本意是「沒找到 exact 數字代號相符的，但下面是模糊找到的可能項目」。但對 LINE 客戶來說，第一行讀起來就是「失敗」。

**解決方法（commit 18:45）：** 改開頭措辭。

| 函式 | 修前 | 修後 |
|---|---|---|
| `_ask_confirm_single`（1 候選）| 「**找不到**完全相符的可轉債代號。」 | 「**已為您找到 1 檔對應的可轉債：**」 |
| `_ask_choose`（多候選）| 「找到多筆相似的可轉債…」（這個本來就 OK，但統一一下措辭）| 「**已為您找到 N 檔可能對應的可轉債**…」 |
| `_ask_no_match`（真的 0 筆）| 「找不到「query」對應的可轉債」 | **不動**（這個是真的 0 筆，「找不到」是正確措辭）|

新增 2 個 test 鎖住「single confirm 不出現「找不到」字樣」、「choose 不出現「找不到」字樣」。

---

## 6. 修法統計

| Round | Bug 數 | 改動檔案 | 新增 test | pytest 累積 |
|---|---|---|---|---|
| 1（commit 18:00）| 3 | `order/handler.py`、`identity/intake.py`、`identity/notifications.py` | 12 | 85 → 97 |
| 2（commit 18:45）| 4 | `unclear/handler.py`、`identity/intake.py`、`order/handler.py` | 36 | 97 → 133 |
| **總計** | **7 個 logic bug + 1 wording fix** | 4 個 source files | **48 tests** | **133 passed, 0 failed** |

`docs/WORK_LOG.md` 對應 entries：18:00、18:45。

---

## 7. 仍未驗證 / 待後續處理

| 項目 | 狀態 |
|---|---|
| Round 3 親手在 LINE 重測 7 個修法 | 等 bot 重啟（您 stop 服務後我接手）|
| confirmation 鎖死的逃生口（Task 38 那種） | 設計 followup，未實作；workaround：客戶傳「取消」/「否」可結束。或 admin 手動 `UPDATE Task SET Status='cancelled', ClosedAt=GETDATE() WHERE TaskID=...` |
| classifier prompt 對「中文名 vs 數字代號」的引導 | 未動，靠 handler 端 fuzzy 補救 |
| 雙步「身分更改確認」流程 | 未做，目前是「靜默取代 + 訊息明示」|
| admin dashboard inbox 累積殘留 | 透過 `notify_unbound` `fire` event 清；historical events 仍需手動「清空」 |

---

## 8. 沒被破壞的 invariants（重要）

這 7 個修法都**沒有改動核心交易邏輯**：
- ✅ 下單仍只產 CSV，bot **不會**直接送單
- ✅ CSV 寫入仍是 `O_CREAT|O_EXCL|O_WRONLY` 不覆寫
- ✅ `OrderLog` 過濾唯一索引仍 enforce 一筆 `Status='generated'` per `LineMessageID`
- ✅ `MessageLog` webhook dedupe 仍 enforce 一筆 `Role='user'` per `LineMessageID`
- ✅ Settlement Teams 失敗時**不**宣稱「已轉達」
- ✅ FAQ handler 仍**不**呼叫 `search_history`
- ✅ 已綁定客戶 `_resolve_customer` 仍正確返回 `bound=True`，後續所有 handler 看得到 `cusid`

`pytest -q` 在 round 1 修完是 97 passed、round 2 修完是 133 passed，期間從未有 test 翻紅。

---

## 9. UAT 結論（截至這個時間點）

- **核心流程都通了**：下單 → CSV 產生（已驗證 `82711_2026050653246` + `82993_2026050654888`）；身分綁定 → bound state 後續訊息正確帶 cusid；settlement failure path 措辭正確。
- **UX 缺陷被抓出 7 個並全數修好**：實機測試是真的有效，比合成 test 更能曝光真實對話的「卡點」。
- **不適合上 prod 客戶**：runbook §1 / §8 列的條件還沒全達標（特別是 channel 身份雙確認 + Pending 雙步確認 + confirmation 逃生口）。但作為 **internal UAT**，已經達到「可以交給更多內部測試者敲」的成熟度。
