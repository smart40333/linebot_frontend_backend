# CBAS LineBot 啟動文件

最後更新：2026-05-29

## 固定網址與 LINE Webhook

正式測試用 cloudflared domain：

```text
https://bot.psccbas.com
```

LINE Developers Console 的 Webhook URL 請設定為：

```text
https://bot.psccbas.com/webhook/line-bot
```

本專案 Bot 端已支援兩種路徑：

```text
/webhook/line-bot
/webhook/line-bot/
```

LINE 後台建議填這個固定版本：

```text
https://bot.psccbas.com/webhook/line-bot
```

## 服務與 Port

| 服務 | Port | 用途 |
|---|---:|---|
| Bot | 8000 | LINE webhook、客戶對話、下單、綁定、額度詢問、FAQ、133008/105070 scheduler |
| Admin | 8002 | Admin Dashboard、FAQ Learning、客戶庫存/額度、Orders、Monitors 手動檢查；已設定可由內網連線 |
| cloudflared | n/a | 對外 expose Bot webhook 到 `https://bot.psccbas.com` |

## 一鍵啟動

Wayne 的一般一鍵啟動入口：

```bat
D:\Claude_Code\Hermes\LineBot\start_cbas_linebot_and_admin.bat
```

這會啟動或略過已在執行中的完整正式 runtime：

1. `CBAS LineBot :8000` — 內含 133008 / 105070 integrated monitor scheduler
2. `CBAS Admin :8002` — direct canonical Admin runtime
3. `CBAS Tunnel bot.psccbas.com` — formal Cloudflare tunnel，讓 LINE Developers webhook `https://bot.psccbas.com/webhook/line-bot` 可以打到本機 Bot

注意：133008 / 105070 不再由專案根目錄的 `ON_THE_WAY_*` legacy folders 啟動；這些監控由 Bot runtime 內的 `src\cbas_linebot\features\monitors\scheduler.py` 執行。

`start_cbas_linebot_and_admin.bat` 會先檢查 `https://bot.psccbas.com/health`；若已正常就略過 tunnel，若不通才會開啟 `scripts\start_tunnel.py --port 8000 --hostname bot.psccbas.com`。

啟動後確認：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8002/health
Invoke-RestMethod https://bot.psccbas.com/health
```

Admin Dashboard：

```text
http://127.0.0.1:8002/
```

其他內網電腦請用這台主機的內網 IP：

```text
http://10.72.228.120:8002/
```

LINE Webhook URL：

```text
https://bot.psccbas.com/webhook/line-bot
```

## 一鍵停止

在 Windows PowerShell 執行：

```powershell
cd D:\Claude_Code\Hermes\LineBot
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop_all.ps1
```

這會停止：

- `cloudflared.exe`
- 佔用 port 8000 的 Bot process
- 佔用 port 8002 的 Admin process

## 分別啟動 / 重啟

### 1. 只啟動或重啟 Bot

```powershell
cd D:\Claude_Code\Hermes\LineBot
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\restart_bot_only.ps1
```

驗證：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

成功時應看到：

- `status = ok`
- `service = cbas-linebot`
- `monitor_scheduler.running = True`

注意：Bot 啟動時會一起啟動 133008 / 105070 scheduler。Scheduler 只在 08:35–13:30 時間窗內執行正式監控。

### 2. 只啟動或重啟 Admin

```powershell
cd D:\Claude_Code\Hermes\LineBot
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\restart_admin_only.ps1
```

驗證：

```powershell
Invoke-RestMethod http://127.0.0.1:8002/health
```

Admin Dashboard：

```text
http://127.0.0.1:8002/
```

其他內網電腦請用這台主機的內網 IP：

```text
http://10.72.228.120:8002/
```

### 3. 只啟動 cloudflared tunnel

```powershell
cd D:\Claude_Code\Hermes\LineBot
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_cloudflared_only.ps1
```

這會把本機 Bot：

```text
http://localhost:8000
```

對外 expose 成：

```text
https://bot.psccbas.com
```

LINE Developers Console Webhook URL 固定填：

```text
https://bot.psccbas.com/webhook/line-bot
```

### 4. 臨時 quick tunnel 測試

只有在固定 domain 無法使用時才使用臨時 quick tunnel：

```powershell
cd D:\Claude_Code\Hermes\LineBot
D:\miniconda3\envs\cbasenv\python.exe .\scripts\start_tunnel.py --port 8000 --hostname ""
```

此模式會產生 `https://<random>.trycloudflare.com`，不作為正式測試 URL。

## 正式 UAT 前快速檢查

執行：

```powershell
cd D:\Claude_Code\Hermes\LineBot
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\uat_preflight.ps1
```

成功標準：最後看到：

```text
[uat_preflight] OK
```

此檢查包含：

- Bot health
- Bot monitor scheduler
- Admin health
- Dashboard modules
- Orders API
- Quota recent / summary API
- Monitors status API
- 133008 dry-run
- 105070 dry-run
- Messages API

## 常見注意事項

1. `.env` 內的 LINE、DB、OpenAI、Teams / Power Automate URL 都是 secret，不要貼到聊天、文件或 git。
2. `CSV_OUTPUT_PATH` 已設定到正式指定目錄，但仍需正式 Windows 執行帳號確認可寫入該 UNC path。
3. 如果 LINE webhook 驗證失敗，先檢查三件事：
   - Bot port 8000 health 是否 OK。
   - cloudflared 視窗是否仍在執行。
   - LINE Developers Console Webhook URL 是否為 `https://bot.psccbas.com/webhook/line-bot`。
4. 如果其他內網電腦連不到 Admin，先在主機上確認：
   - `Invoke-RestMethod http://127.0.0.1:8002/health`
   - `Invoke-RestMethod http://10.72.228.120:8002/health`
   - `Get-NetTCPConnection -State Listen -LocalPort 8002` 應顯示 `LocalAddress = 0.0.0.0`。
   - Windows 防火牆規則 `CBAS LineBot Admin 8002` 應允許 TCP 8002 inbound。
5. 如果 Admin 可以開但 LINE 沒反應，通常是 Bot 或 cloudflared 問題，不是 Admin 問題。
6. 如果 Teams 133008 / 105070 沒通知，先到 Admin 的 `133008 / 105070` tab 做 dry-run，再做 formal-send；Power Automate URL 不要輸出到畫面或文件。
