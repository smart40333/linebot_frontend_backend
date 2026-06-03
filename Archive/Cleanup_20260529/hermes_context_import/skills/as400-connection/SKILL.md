---
name: as400-connection
description: Internal AS/400 (IBM i / DB2 for i) connection details and table reference. Use when the user mentions AS400, AS/400, IBM i, DB2 for i, FSPFLIB, ASPROD, ASSURR, FSPCS0M, ASBDEM, CBASPROD, or needs to query CBAS/CB/CBAS option contracts/customer master data from the internal AS/400 system.
---

# Internal AS/400 (IBM i) Connection

## Connection Info

- **DSN:** `PSCDB`
- **User:** `FSP631`
- **Password:** `FSP631`
- **Library (schema):** `FSPFLIB`

## Python Connection (pyodbc)

```python
import pyodbc

conn = pyodbc.connect('DSN=PSCDB', UID='FSP631', PWD='FSP631')
```

The DSN is pre-configured on the local machine via System i Access ODBC driver.

## With pandas

```python
import pyodbc
import pandas as pd

conn = pyodbc.connect('DSN=PSCDB', UID='FSP631', PWD='FSP631')
df = pd.read_sql("SELECT * FROM FSPFLIB.ASPROD WHERE TXTYPE = 'ASO'", conn)
conn.close()
```

pandas will issue a `UserWarning` about non-SQLAlchemy connection — harmless, ignore.

## Helper: strip whitespace from CHAR columns

DB2 CHAR columns are space-padded. Always strip after read:

```python
def strip_whitespace(df):
    return df.apply(lambda x: x.map(lambda v: v.strip() if isinstance(v, str) else v) if x.dtype == "object" else x)

df = strip_whitespace(pd.read_sql(sql, conn))
```

## ⚠️ DB2 SQL gotchas

1. **No Chinese column aliases.** DB2 for i rejects non-ASCII identifiers:
   ```sql
   SELECT BDE010 AS CB代號 FROM FSPFLIB.ASBDEM   -- ❌ SQL0113 error
   SELECT BDE010 AS CBCODE FROM FSPFLIB.ASBDEM   -- ✓ then df.rename in pandas
   ```

2. **`LIMIT n` not supported.** Use `FETCH FIRST n ROWS ONLY`:
   ```sql
   SELECT * FROM FSPFLIB.ASPROD ORDER BY PRDID DESC FETCH FIRST 10 ROWS ONLY
   ```

3. **System catalog for column metadata:** `QSYS2.SYSCOLUMNS`
   ```sql
   SELECT COLUMN_NAME, DATA_TYPE, LENGTH, NUMERIC_SCALE, COLUMN_TEXT
   FROM QSYS2.SYSCOLUMNS
   WHERE TABLE_SCHEMA = 'FSPFLIB' AND TABLE_NAME = 'ASPROD'
   ORDER BY ORDINAL_POSITION
   ```

4. **Date columns are `CHAR(8)` `YYYYMMDD` strings**, not DATE type. Convert in pandas:
   ```python
   df['TRDATE'] = pd.to_datetime(df['TRDATE'], format='%Y%m%d', errors='coerce')
   ```

## Common Tables (FSPFLIB)

| Table | Description | Key columns |
|---|---|---|
| **ASPROD** | ASO 契約主檔 (客戶買進開倉) | PRDID(契約編號), CUSID, CBCODE, TXTYPE, OPTBS, TRDATE, CBTPDT(賣回日), CBTPPRI(賣回價), CBTQTY(成交張數), STORQTY(剩餘庫存), CBTUPRM(單位權利金), PREMTOT(權利金總額), STORPREM(目前權利金總額), PERRATE(履約利率%) |
| **ASSURR** | ASC 到期/解約檔 (客戶結案) | SEQNO(解約編號), PRDID(對應ASPROD), CUSID, CBCODE, DUEDATE, CANTYPE(0到期/1部分/2全部/3提前), CANMODE(1現金/2實物), DEUQTY(履約張數), PERPRICE(履約價), AVEPRICE(CB成交均價), OPTUNIT(交割單價), SETTTOT(交割總金額), SURPREM(到期權利金), DIFAMT(損益) |
| **FSPCS0M** | 金融商品客戶大主檔 | CUSID, CUSNAME, EMAIL, CELLPHONE, CBASCODE='Y'(CBAS客戶) |
| **ASBDEM** | CB 主檔 (含已下市歷史CB) | BDE010(CB代號), BDE015(CB名稱) |
| **CBASPROD** | CBAS 庫存主檔 (133008 監控用) | STKID |

## CBAS 業務術語對照

- **TXTYPE='ASO'** = Asset Swap Option (資產交換選擇權), 一般客戶買賣
- **TXTYPE='ASW'** = Asset Swap (純資產交換, 通常證券子公司)
- **OPTBS='S'** = 客戶買進選擇權 (公司賣出)
- **CANMODE='1'** = 現金結算; **CANMODE='2'** = 實物履約
- **CANTYPE='0'** = 到期; **'1'** = 部分解約; **'2'** = 全部解約; **'3'** = 提前到期

## 履約價 / 損益兩平價公式 (CBAS)

對應 `Gen_Cus_Positions.py / position_ASOP`:

```python
# T+2 業務日 (用 CBAS database 的 HolidayList 跳過六日+台股假日)
PERPRICE_T2 = round(CBTPPRI - (CBTPDT - T2 + 1) / 365 * PERRATE, 2)
損益兩平價 = round(CBTUPRM + PERPRICE_T2, 2)
預估未實現損益 = (CB市價 - 損益兩平價) * STORQTY * 1000
                 # 下限 = -STORPREM (最大虧損 = 已付權利金)
報酬% = 預估未實現 / STORPREM
已實現損益 = ASSURR.DIFAMT (排除 CANMODE='2')
已實現報酬% = DIFAMT / SURPREM
```

CB 即時市價從 CMoney `可轉公司債收盤` 表取得 (見 cmoney-adox skill)。

## 取得最新契約編號 (避免重複)

```python
df = strip_whitespace(pd.read_sql(
    "SELECT * FROM FSPFLIB.ASPROD ORDER BY PRDID DESC FETCH FIRST 10 ROWS ONLY", conn
))
last_seq = int(str(df.iloc[0]['PRDID'])[-4:])
# 新編號: ASOP{yy}{mm}{last_seq+1:04d}
```

`ASSURR.SEQNO` 同樣規則 (`ASCP{yy}{mm}{NNNN}`).

## Python 環境

`D:\miniconda3\envs\cbasenv\python.exe` (已安裝 pyodbc, pandas)
