---
name: Monitor Dashboard
description: Self-built process/scheduler monitoring dashboard across two Windows machines (190 & 121)
type: project
originSessionId: a95d5b66-59c5-4cb9-a160-0cf99f72bb68
---
Monitor Dashboard 部署在兩台 Windows 電腦（同網段）：

- **10.72.228.121 (Trading-121)**: 跑 Server (port 9100) + Agent。監控 cbas_monitor.py、cbas_monitor_105070.py、CBAS_Detector/CBAS_Restriction 排程
- **10.72.232.190 (Server-190)**: 只跑 Agent。監控 LineBot Server、Dashboard、n8n Server、File Reader 常駐服務 + 11 個 CBAS 排程

架構：Agent → heartbeat POST → Server (FastAPI + SQLite) → Web Dashboard + Line Bot Message API 告警

程式碼位置：
- 121: `C:\Py_Project\Process_Monitor\deploy_121\`
- 190: `\\10.72.232.190\Py_Project\Process_Monitor\deploy_190\`
- 原始開發: `d:\Claude_Code\Consolidated\monitor\`

**Why:** 原本排程錯誤通知分散在各 script 裡用 Line 個別通知，已統一移除改由 Dashboard 集中告警。

**How to apply:** 新增排程時不需要在 script 裡寫 Line 錯誤通知，只需在對應的 agent config yaml 加入排程名稱和 process keyword。

Trading strategies output to `Strategy/Signal/` as CSV. 統一入口為 `Strategy/Online/combined_performance.py`，產出 `combined_dashboard.html`：
- **momentum_v7b_live.py**: Daily 13:15, MSSQL real-time + FinLab historical
- **broker_7branch_strategy.py**: Daily ~22:00, FinLab broker data
- **broker_branch_v2.py**: Daily ~22:00, FinLab broker data (永豐金-內湖 + 00632R避險)
- **laowang_e1e21.py**: Daily ~22:00, 營收飆股 + 量滾量 + MA40 出場
