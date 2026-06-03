---
name: Strategy/Online + Hermes A/B 一律用 cbasenv 絕對路徑
description: 跑任何 Strategy/Online 相關 python (策略本體、A/B、診斷腳本) 要用 D:\miniconda3\envs\cbasenv\python.exe, 不要用 PowerShell 預設的 python
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
## 規則

跑任何 `D:\Claude_Code\Strategy\Online\` 或 `D:\Claude_Code\Hermes\online_six_strategy_*` 下的 python 腳本（策略本體、A/B test、診斷腳本、回測 sweep 等），**一律**用：

```
D:\miniconda3\envs\cbasenv\python.exe path\to\script.py
```

**不要**直接用 `python script.py`（會解析到系統 Python 3.14.3）。

## Why

- **Production 用 cbasenv**: `Strategy/Online/TX/Boll_30m/run_once.bat` / `Strategy/Online/TX/RSI_Hedge/run_monitor.bat` 都寫死 `D:\miniconda3\envs\cbasenv\python.exe`. Task Scheduler 跟 monitor 全在 cbasenv 跑.
- **A/B 必須跟 production 一致**: 不一致則 A/B 數字無意義.
- **Claude Code 的 PowerShell tool 是 fresh shell**: 每次都是 fresh process, 不繼承用戶日常 `conda activate cbasenv` 狀態. 系統 PATH 又沒包含 conda → fresh shell 下的 `python` 會解析到系統 Python (`C:\Users\wayne.huang\AppData\Local\Python\pythoncore-3.14-64\python.exe`).
- **2026-05-04 用戶確認**: 一次性整理過 cbasenv finlab 1.5.13 → 2.0.5 跟系統同版, 之後 A/B 全用 cbasenv.

## How to apply

跑 python 腳本時:

```powershell
# ✅ 正解
& "D:\miniconda3\envs\cbasenv\python.exe" D:\Claude_Code\Hermes\xxx\my_script.py

# ❌ 錯
python D:\Claude_Code\Hermes\xxx\my_script.py  # 解析到系統 python
```

寫新 .bat 排程腳本時也用絕對路徑:

```bat
"D:\miniconda3\envs\cbasenv\python.exe" "%~dp0my_script.py"
```

`pip install` 也要對 cbasenv 做:

```powershell
& "D:\miniconda3\envs\cbasenv\python.exe" -m pip install <pkg> --upgrade
```

## 環境版本快照 (2026-05-04)

| | cbasenv (production) | system python (避免用) |
|---|---|---|
| python | 3.14.0 | 3.14.3 |
| finlab | 2.0.5 ✓ | 2.0.5 |
| pandas | 2.3.3 | 3.0.1 |
| numpy | 2.3.4 | 2.4.4 |

cbasenv pandas/numpy 仍跟系統差版本 (用戶選擇不升級, 因為 production 穩定優先). finlab 已對齊.

## 反例

只在以下情境 OK 用系統 python:
- 跟 Strategy/Online 完全無關的 utility script (e.g. 一次性的 PDF 解析, 文字處理)
- 探索性 REPL (`python -c "..."`) 跑簡單檢查不涉及 finlab/Strategy

但對量化策略 / FinLab / 回測 / dashboard 任何一條沾邊就**強制 cbasenv**.
