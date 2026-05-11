# CBAS LINE Bot — UAT Round 3 Retest Checklist

日期：2026-05-06
目的：針對 live UAT findings 中的 7 個已修 bug，加上 round-3 新增的 pending-confirmation escape hatch，做人工 LINE 端回歸測試。

測試前提：
- Bot / Admin 使用 UAT `.env`。
- `CSV_OUTPUT_PATH` 指向 `D:\Claude_Code\Hermes\LineBot\csv\uat`。
- `BOT_HOST=127.0.0.1`、`ADMIN_HOST=127.0.0.1`。
- `LINE_VERIFY_SIGNATURE=true`。
- 測試 LINE channel，不使用 production channel。
- `TEAMS_RELAY_URL` 可留空；若留空，交割款測試預期走 failure path。
- 測試帳號使用 UAT marker / 假客戶，不使用真實客戶聊天內容。

Preflight：

```bat
cd /d D:\Claude_Code\Hermes\LineBot
set PYTHONPATH=D:\Claude_Code\Hermes\LineBot\src
D:\miniconda3\envs\cbasenv\python.exe scripts\env_check.py
D:\miniconda3\envs\cbasenv\python.exe scripts\uat_preflight.py
D:\miniconda3\envs\cbasenv\python.exe -m pytest -q
```

Go criteria：
- `pytest` 0 failed；latest known at this revision: 136 passed。
- `env_check.py` all OK。
- `uat_preflight.py` verdict is GO or WARN。
- WARN only acceptable when Teams URL is intentionally empty for settlement failure-path testing.

---

## Retest Matrix

### Case 1 — Bug #1: `10張@145` 補 price

Steps：
1. 送：`我要買進宇瞻`
2. 預期 bot 要求補張數 / 價格。
3. 送：`10張@145`

Expected：
- 不可再次只喊「請補：價格」。
- 應進入宇瞻 fuzzy confirmation，詢問是否買進宇瞻對應 CB，10 張 @ 145。
- 未回「是」前不可產 CSV。

### Case 2 — Bug #2: confirmation 中可修正張數 / 價格 / 買賣別

Steps：
1. 送：`賣出群聯三 189`
2. 若 bot 預設 / 抓到 1 張，送：`5張`
3. 再送：`@178`
4. 最後送：`是`

Expected：
- `5張` 不可回「沒有讀懂」。
- bot 應重新詢問群聯三，張數改為 5。
- `@178` 後價格應更新為 178。
- 只有最後 `是` 才產 CSV。
- CSV 成功後 bot 不主動對客戶宣稱「下單成功」。

### Case 3 — Bug #3: 已綁定客戶重送身份資料

Steps：
1. 已綁定測試 LineID。
2. 送：`測試一 test1@abc.com`

Expected：
- 不新增 Pending_Identify。
- bot 回「您之前已經完成身分綁定」類訊息。
- Task 關閉為 done。

### Case 4 — Bug #4: greeting 不再回長 clarify

Steps：
逐一送：
- `Hi`
- `午安`
- `有人嗎`
- `聯絡我們`

Expected：
- 回短訊息：`您好，請問有需要什麼協助嗎？`
- 不應回整段「不好意思，目前不太理解您的問題...下單、查詢額度...」。

### Case 5 — Bug #5: identity typo pending stale row 清理

Steps：
1. 送錯名：`測試二 test1@abc.com`
2. 確認 admin pending 有一筆。
3. 送正確名：`測試一 test1@abc.com`

Expected：
- 舊的 `測試二` pending row 被清掉。
- 每個 LineID 最多保留一筆 Pending_Identify。
- 正確名若已綁到同一 LineID，走 already-bound 短路。

### Case 6 — Bug #6: `宇瞻買進10張` 後續補價不丟 CB hint

Steps：
1. 送：`宇瞻買進10張`
2. 預期只缺價格，不應要求補證券代號。
3. 送：`158`

Expected：
- bot 不可再喊「請補：證券代號」。
- 應用保留下來的「宇瞻」做 fuzzy search。
- 應詢問是否買進宇瞻對應 CB，10 張 @ 158。

### Case 7 — Bug #7: fuzzy confirmation wording 不誤導

Steps：
1. 送：`群聯三 S 7張@178`

Expected：
- 若 fuzzy 找到群聯三，不可在第一行寫「找不到完全相符」。
- 應以「已為您找到 1 檔對應的可轉債」或多候選版本開頭。
- 0 筆真的沒找到時，才可以使用「找不到」。

### Case 8 — New follow-up: pending confirmation escape hatch

目的：避免 Task 38 類 stale order confirmation 把後續所有訊息都吞掉。

Setup：
1. 先建立一個 order fuzzy confirmation，例如：`群聯三 S 7張@178`。
2. 不回 `是` / `否` / 編號，保持 pending confirmation。

Subcase A — greeting escape：
1. 送：`hi`

Expected：
- 不可回「沒有讀懂您的回覆。請回覆『是』確認...」。
- stale order draft 應被取消 / 清 state。
- 當前 `hi` 應走正常分類，回 greeting。

Subcase B — topic change escape：
1. 再建立 pending confirmation。
2. 送：`我要查額度`

Expected：
- 不可被 order confirmation 吞掉。
- stale order draft 應取消 / 清 state。
- 當前訊息應走 quota intent。

Subcase C — order correction still works：
1. 再建立 pending confirmation。
2. 送：`5張`

Expected：
- 不應 escape。
- 應留在 confirmation flow，更新張數後重新詢問。

Subcase D — normal confirmation still works：
1. 再建立 pending confirmation。
2. 送：`是`

Expected：
- 不應 escape。
- 應確認該候選並產 CSV。

---

## Must-not-break invariants

- 下單仍只產 CSV，不直接送交易 API / AS400 / broker。
- CSV 寫入仍不得覆寫既有檔案。
- 同一 `LineMessageID` 不得產生重複 generated order。
- 產 CSV 成功後 bot 不對客戶推「下單成功」。
- FAQ 不可用未審核 chat history 回答。
- Teams relay failure 不可推「已轉達」。
- Secret / token / DB password 不得寫入測試報告。

## Tester notes template

```text
Tester:
Time window:
LINE channel:
Bot version / work log entry:
pytest result:
env_check result:
uat_preflight result:
Teams mode: empty failure-path / test webhook success-path

Case 1:
Case 2:
Case 3:
Case 4:
Case 5:
Case 6:
Case 7:
Case 8:

Unexpected behavior:
CSV files generated under csv\uat:
DB rows checked, if any:
Go / No-Go recommendation:
```
