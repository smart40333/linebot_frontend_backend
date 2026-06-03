---
name: cmoney-adox
description: Guide for using CMoneyAdox (CMoney) financial data service Python client. Use when the user mentions CMoney, CMoneyAdox, PCAX, WCFAdox, or needs to query Taiwan stock market data from the CMoney database, including daily closing prices, IFRS financial reports, convertible bonds, mutual funds, futures, or any CMoney table queries.
---

# CMoneyAdox Python Client (WCFAdox)

## Overview

CMoneyAdox is a Python wrapper for querying Taiwan financial market data from the CMoney WCF service. It converts query results into pandas DataFrames.

**Source location:** `C:\Py_Project\CMoneyPython\WCFAdox.py`
**Python environment:** `D:\miniconda3\envs\cbasenv\python.exe` (has requests & pandas installed)

## Setup

```python
import sys
sys.path.append(r"C:\Py_Project\CMoneyPython")
from WCFAdox import PCAX

# Initialize with server IP
PX = PCAX("10.72.241.51")
```

**Dependencies:** `requests`, `json`, `pandas`

## Core Class: PCAX

### Constructor

```python
PX = PCAX(sip)  # sip = server IP address
```

The service endpoint is: `http://{ip}/CMoneyAdox/AdoxcService.svc/QueryTableLight`

---

## Service API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/QueryTableLight` | POST | Main query endpoint (used by PCAX methods) |
| `/GetTableNames` | GET | Returns JSON array of ALL available table names (1,358 tables) |
| `/QueryTable` | POST | Full query endpoint |
| `/QuerySimpleJSON` | POST | Simple JSON query |
| `/Getinformation` | GET | Service information |

### List All Available Tables

```python
import requests, json
url = f"http://{ip}/CMoneyAdox/AdoxcService.svc/GetTableNames"
tables = json.loads(requests.get(url).text)  # Returns list of 1,358 table names
```

---

## Query Methods

### 1. `Mul_Data` - Single Date, Multiple Stocks

Retrieves data for ALL stocks/items on a **specific date**.

```python
PX.Mul_Data(tbname, ptype, date, colist="", isst="Y", ps="")
```

**Parameters:**
| Parameter | Description | Default |
|-----------|-------------|---------|
| `tbname` | Table name (e.g., `"日收盤表排行"`) | required |
| `ptype` | Period type: `"D"` (daily), `"M"` (monthly), `"Q"` (quarterly), `"Y"` (yearly) | required |
| `date` | Date string (format depends on ptype) | required |
| `colist` | Columns, comma-separated (empty = all `*`) | `""` |
| `isst` | Is stock data: `"Y"` uses `股票代號`, other uses `代號` | `"Y"` |
| `ps` | Filter condition (e.g., `"<CM代號,1>"` for TWSE) | `""` |

**Examples:**
```python
# All columns for all stocks on a date
data = PX.Mul_Data("日收盤表排行", "D", "20191001")

# Specific columns
data = PX.Mul_Data("日收盤表排行", "D", "20191001",
                    colist="股票代號,股票名稱,收盤價,本益比")

# TWSE listed stocks only
data = PX.Mul_Data("日收盤表排行", "D", "20191001", ps="<CM代號,1>")

# Non-stock data (e.g., mutual funds)
data = PX.Mul_Data("投信基金日淨值", "D", "20191001")

# No ptype/date needed for some tables
data = PX.Mul_Data("衍生金融–權證標的代號表")
```

---

### 2. `Sil_Data` - Single Stock, Date Range

Retrieves data for a **single stock/item** across a **date range**.

```python
PX.Sil_Data(tbname, ptype, sid, begin, end, colist="", isst="Y")
```

**Parameters:**
| Parameter | Description |
|-----------|-------------|
| `sid` | Stock/item ID (e.g., `"2330"`, `"1101"`) |
| `begin` | Start date |
| `end` | End date |

**Examples:**
```python
# Single stock full data
data = PX.Sil_Data("日收盤表排行", "D", "2330", "20220101", "20221231")

# With specific columns
data = PX.Sil_Data("日收盤表排行", "D", "1101", "20180101", "20181231",
                    colist="股票代號,股票名稱,收盤價,本益比")

# Non-stock (mutual fund by fund ID)
data = PX.Sil_Data("投信基金日淨值", "D", "00965469", "20190101", "20190930", isst="N")
```

---

### 3. `Pal_Data` - Multiple Stocks, Date Range

Retrieves data for **all stocks/items** across a **date range**.

```python
PX.Pal_Data(tbname, ptype, begin, end, colist="", isst="Y", ps="")
```

**Examples:**
```python
# IFRS quarterly financial report
data = PX.Pal_Data("季IFRS財報(損益單季)", "Q", "201801", "201804")

# With columns and EPS
data = PX.Pal_Data("季IFRS財報(損益單季)", "Q", "201801", "201804",
                    colist="年季,股票代號,股票名稱,[每股稅後盈餘(元)]")

# Daily closing for a date range, TWSE only
data = PX.Pal_Data("日收盤表排行", "D", "20190901", "20190930",
                    colist="日期,股票代號,股票名稱,收盤價", ps="<CM代號,1>")

# Convertible bonds
data = PX.Pal_Data("可轉公司債收盤", "D", "20230523", "20230523",
                    colist="日期,名稱,收盤價,標的代號,標的名稱,標的收盤價")

# Join multiple tables
data = PX.Pal_Data("可轉公司債收盤, 可轉公司債基本資料", "M", "202305", "202305",
                    colist="收盤價, 年月, 名稱, 代號, [發行價格(元)]")

# Non-stock data
data = PX.Pal_Data("投信基金日淨值", "D", "20190901", "20190930",
                    isst="N", colist="日期,代號,名稱,淨值")
```

---

### 4. `Sql_data` - Direct SQL Query

Execute raw SQL queries directly.

```python
PX.Sql_data(sqlcmds, sqltables)
```

**Examples:**
```python
sqlcmd = "SELECT top 10 股票代號,日期,收盤價 FROM 日收盤表排行 WHERE 日期='20191001'"
data = PX.Sql_data(sqlcmd, "日收盤表排行")

# Multiple tables
data = PX.Sql_data(sqlcmd, "table1,table2")
```

---

## Date Format Rules

| Period Type (`ptype`) | Format | Example | Period Name |
|----------------------|--------|---------|-------------|
| `"D"` (Daily/Weekly) | 8 digits `YYYYMMDD` | `"20230524"` | 日期 |
| `"M"` (Monthly) | 6 digits `YYYYMM` | `"202305"` | 年月 |
| `"Q"` (Quarterly) | 6 digits `YYYYQQ` | `"201804"` | 年季 |
| `"Y"` (Yearly) | 4 digits `YYYY` | `"2023"` | 年度 |

---

## Filter Conditions (`ps` parameter)

- `"<CM代號,1>"` - TWSE listed stocks (上市)
- `"<CM代號,2>"` - OTC stocks (上櫃)
- When `isst="Y"`: filters on `股票代號`
- When `isst="N"`: filters on `代號`

---

## Common Tables

### Stock & Market Data
| Table Name | Period | Description |
|------------|--------|-------------|
| `日收盤表排行` | D | Daily closing prices, volume, PE ratio, etc. |
| `季IFRS財報(損益單季)` | Q | Quarterly IFRS income statement |
| `上市櫃股票代號表含下市不含權證` | - | All stock codes (incl. delisted, excl. warrants) |
| `上市櫃股票代號表含權證大盤` | - | All stock codes (incl. warrants & indices) |

### Convertible Bonds (CB)
| Table Name | Period | Description |
|------------|--------|-------------|
| `可轉公司債收盤` | D | CB daily closing (has 標的代號, 標的名稱) |
| `可轉公司債週收盤` | W | CB weekly closing |
| `可轉公司債月收盤` | M | CB monthly closing |
| `可轉公司債基本資料` | - | CB basic info |
| `可轉公司債轉換價格變動` | - | CB conversion price changes |
| `可轉公司債交易概況` | - | CB trading overview |

### Futures (期貨)
| Table Name | Period | Description |
|------------|--------|-------------|
| `期貨商品基本資料` | Y | Futures product info (has 商品類型, 標的代號) |
| `期貨交易行情表` | D | Futures daily trading data |
| `期貨基本資料表` | Y | Futures basic info |
| `股票期貨次分類` | - | Stock futures sub-categories |
| `衍生金融–期貨代號表` | - | Futures code table (has 股票期貨標的代號) |
| `衍生金融–期貨商品代號表` | - | Futures product code table |

### Derivatives & Others
| Table Name | Period | Description |
|------------|--------|-------------|
| `衍生金融–權證標的代號表` | - | Warrant underlying securities (769 stocks) |
| `投信基金日淨值` | D | Mutual fund daily NAV |

---

## Key Query Patterns

### Get all TWSE + OTC stocks for a date
```python
twse = PX.Pal_Data("日收盤表排行", "D", "20221226", "20221226",
                    colist="日期, 股票代號", ps="<CM代號,1>")
otc = PX.Pal_Data("日收盤表排行", "D", "20221226", "20221226",
                   colist="日期, 股票代號", ps="<CM代號,2>")
all_stocks = pd.concat([twse, otc])
```

### Get CB (convertible bond) underlying targets
```python
# Query latest CB closing data to find all current CB targets
cb = PX.Pal_Data("可轉公司債收盤", "D", today, today, isst="N")
cb_targets = cb[["標的代號", "標的名稱"]].drop_duplicates()
```

### Get stock futures underlying targets
```python
# Use 期貨商品基本資料 filtered by 商品類型='股票期貨'
sql = "SELECT 標的代號,交易標的 FROM 期貨商品基本資料 WHERE 商品類型='股票期貨'"
futures = PX.Sql_data(sql, "期貨商品基本資料")
futures_targets = futures[["標的代號", "交易標的"]].drop_duplicates()
```

### Bulk export individual stock CSVs
```python
stock_list = list(all_stocks["股票代號"])
for sid in stock_list:
    single = PX.Sil_Data("日收盤表排行", "D", sid, "20220101", "20221231")
    single.to_csv(f'D:/StockRawData/{sid}.csv', index=False)
```

### Export to CSV with Chinese encoding
```python
data.to_csv("output.csv", encoding="cp950")  # or encoding="big5"
```

---

## Notes

- All return values are `pandas.DataFrame` (or empty string `""` on error)
- Column names with special characters need brackets: `[每股稅後盈餘(元)]`, `[發行價格(元)]`
- Multiple tables can be joined by comma-separating in `tbname`
- Request timeout is 600 seconds (10 minutes)
- Server IP `10.72.241.51` is the default internal network address
- System tables (sys.tables, INFORMATION_SCHEMA) are blocked; use `/GetTableNames` endpoint instead
- Table names containing `–` (en-dash) may cause SQL syntax errors in some query methods; use `Sql_data` with the exact character
