---
name: Hermes-Agent 安裝
description: 公司電腦 WSL2 + Ubuntu + hermes-agent + Telegram bot，完整筆記在 d:\Claude_Code\Hermes\SETUP_NOTES.md
type: project
originSessionId: a41751f1-d38f-4d56-8aed-ae3cd58a6a39
---
公司電腦 W228120x1（10.72.228.120）裝了 NousResearch/hermes-agent，跑在 WSL2 Ubuntu 內，透過 Telegram bot 互動。

**Why:** 用戶想體驗 AI agent，選擇 Telegram 作為訊息平台（最簡單設定）。

**How to apply:**
- 完整安裝/操作筆記在 `d:\Claude_Code\Hermes\SETUP_NOTES.md`，遇到 hermes 問題先去那邊查
- 目前狀態：手動模式（開 Ubuntu 視窗 → bot 才上線），未啟用 Windows 排程做全自動，筆記裡有「未來想做全自動」的步驟可參考
- 公司網路擋 `raw.githubusercontent.com` 的 DNS，已用 hosts 加 GitHub Fastly CDN IP（185.199.108.133）解決，Windows 和 WSL 兩邊都加了
- 公司透過 FortiClient + Citrix 遠端，重開機需先用 Sysinternals AutoLogon 設一次性自動登入，否則 Citrix 連不回（要 Windows 已登入才能連）
- Telegram User ID：1010859691，Bot Token 存在 WSL 的 `~/.hermes/.env`
- **第一個 use case：台股族群輪動盤中即時監測**
  - 程式碼：`d:\Claude_Code\Hermes\sector_rotation_monitor\`
  - 兩個 Hermes cron jobs（已上線）：
    - `sector_rotation_intraday`（盤中每 15 分鐘，TWSE 即時 API + 動態族群）
    - `update_sector_constituents_weekly`（每週日 22:00 自動更新 sectors.yaml）
  - Hermes script 規定要放在 `~/.hermes/scripts/` 並用純檔名給 `--script`
  - Hermes cron run 要用 job ID（如 e7fca1748923）不是 name
