# CBAS 客戶部位表損益定義

來源檔案：`\\10.72.232.190\Py_Project\CBAS_Daily_Routine\Gen_Cus_Positions.py`

## 1. 資料來源總覽

### 庫存 / 未實現損益來源

程式使用 `FSPFLIB.ASPROD` 作為庫存明細來源：

```sql
SELECT *
FROM FSPFLIB.ASPROD
WHERE TXTYPE = 'ASO'
  AND OPTBS = 'S'
```

主要欄位對應：

| 表 | 原欄位 | 程式欄位 | 用途 |
|---|---|---|---|
| FSPFLIB.ASPROD | CBCODE | CB代號 | 可轉債代號 |
| FSPFLIB.ASPROD | STORQTY | 庫存單位 | 目前剩餘庫存單位 |
| FSPFLIB.ASPROD | PERRATE | 履約利率 | 計算履約價 |
| FSPFLIB.ASPROD | CBTUPRM | 原單位權利金 | 計算損益兩平價 |
| FSPFLIB.ASPROD | STORPREM | 庫存選擇權成本 | 最大虧損下限、成本基礎 |
| FSPFLIB.ASPROD | CBTPDT | 賣回日 | 計算交割日履約價 |
| FSPFLIB.ASPROD | CBTPPRI | 賣回價 | 計算交割日履約價 |
| FSPFLIB.ASPROD | CBTCOST | CB成交價 | 明細展示 |
| FSPFLIB.ASPROD | CBPER | 百元價 | 明細展示 |
| FSPFLIB.ASPROD | OPTEXDT | 選擇權到期日 | 明細展示 |
| FSPFLIB.ASPROD | TRDATE | 交易日 | 買進交易日 |
| FSPFLIB.ASPROD | SETDATE | 交割日 | 買進交割日 |

另外合併：

| 來源 | 欄位 | 用途 |
|---|---|---|
| PCAX `可轉公司債收盤` | 代號、收盤價 | 取得 CB 今日收盤價 |
| FSPFLIB.ASBDEM | BDE010、BDE015 | 取得 CB 名稱 |

---

### 賣出 / 已實現損益來源

程式使用 `FSPFLIB.ASSURR` 作為賣出、解約、履約明細來源：

```sql
SELECT *
FROM FSPFLIB.ASSURR
```

主要欄位對應：

| 表 | 原欄位 | 程式欄位 | 用途 |
|---|---|---|---|
| FSPFLIB.ASSURR | SEQNO | 契約編號 | 交易明細契約編號 |
| FSPFLIB.ASSURR | PRDID | 原契約編號 | 對應原始契約 |
| FSPFLIB.ASSURR | CBCODE | CB代號 | 可轉債代號 |
| FSPFLIB.ASSURR | DUEDATE | 交易日 | 賣出 / 解約 / 履約交易日 |
| FSPFLIB.ASSURR | DUEPAYDT | 交割日 | 賣出 / 解約 / 履約交割日 |
| FSPFLIB.ASSURR | CANTYPE | 解約類別 | 判斷交易類型 |
| FSPFLIB.ASSURR | CANMODE | 履約方式 | 判斷是否為實物履約 |
| FSPFLIB.ASSURR | DEUQTY | 承作/履約單位 | 交易單位數 |
| FSPFLIB.ASSURR | CANRATE | 履約利率 | 明細展示 |
| FSPFLIB.ASSURR | AVEPRICE | CB成交價 | 明細展示 |
| FSPFLIB.ASSURR | SETTTOT | 收付金額 | 交易收付金額 |
| FSPFLIB.ASSURR | SURPREM | 總權利金 | 換算原單位權利金 |
| FSPFLIB.ASSURR | DIFAMT | 已實現損益 | 一般交易的已實現損益 |

注意：ASSURR 的交易日期在此程式以 `DUEDATE` 為準。

---

## 2. 已實現損益計算方式

結論：程式沒有重新計算已實現損益，而是直接使用 `FSPFLIB.ASSURR.DIFAMT`。

欄位改名：

```python
'DIFAMT': '已實現損益'
```

一般交易：

```text
已實現損益 = FSPFLIB.ASSURR.DIFAMT
```

但如果是實物履約，程式會把已實現損益改成 `-`：

```python
df_cus['已實現損益'] = np.where(
    df_cus['交易類型'] == '實物履約',
    '-',
    df_cus['已實現損益']
)
```

所以：

```text
一般交易已實現損益 = ASSURR.DIFAMT
實物履約已實現損益 = '-'
```

非 `'-'` 的已實現損益最後會轉成整數：

```python
mask = df_cus['已實現損益'] != '-'
df_cus.loc[mask, '已實現損益'] = df_cus.loc[mask, '已實現損益'].astype(float).astype(int)
```

---

## 3. 未實現損益 / 預估損益計算方式

程式中的未實現損益欄位名稱是：

```text
預估損益
```

來源是 `FSPFLIB.ASPROD` 中目前仍有庫存的資料：

```python
df_cus = df_buy[(df_buy['CUSID'] == CUSID) & (df_buy['庫存單位'] != 0)]
```

### 3.1 交割日履約價

先找出 T+2 工作日：

```python
兩日後交割日 = next_workday(tday, 2)
```

再計算交割日履約價：

```text
交割日履約價
= 賣回價 - ((賣回日 - 兩日後交割日).days + 1) / 365 * 履約利率
```

程式：

```python
df_buy['交割日履約價'] = round(
    df_buy['賣回價']
    - ((df_buy['賣回日'] - df_buy['兩日後交割日']).dt.days + 1) / 365
    * df_buy['履約利率'],
    2
)
```

欄位來源：

| 程式欄位 | 原始來源 |
|---|---|
| 賣回價 | ASPROD.CBTPPRI |
| 賣回日 | ASPROD.CBTPDT |
| 履約利率 | ASPROD.PERRATE |

### 3.2 損益兩平價

```text
損益兩平價 = 原單位權利金 + 交割日履約價
```

程式：

```python
df_buy['損益兩平價'] = round(
    df_buy['原單位權利金'] + df_buy['交割日履約價'],
    2
)
```

欄位來源：

| 程式欄位 | 原始來源 |
|---|---|
| 原單位權利金 | ASPROD.CBTUPRM |
| 交割日履約價 | 程式計算 |

### 3.3 預估損益

```text
預估損益
= (CB收盤價 - 損益兩平價) * 1000 * 庫存單位
```

程式：

```python
df_cus['預估損益'] = round(
    (df_cus['CB收盤價'] - df_cus['損益兩平價'])
    * 1000
    * df_cus['庫存單位'],
    0
)
```

欄位來源：

| 程式欄位 | 原始來源 |
|---|---|
| CB收盤價 | PCAX `可轉公司債收盤`.`收盤價` |
| 損益兩平價 | 程式計算 |
| 庫存單位 | ASPROD.STORQTY |

### 3.4 最大虧損限制

程式限制預估損益不能低於 `-庫存選擇權成本`：

```text
如果 預估損益 < -庫存選擇權成本
則 預估損益 = -庫存選擇權成本
```

程式：

```python
df_cus['預估損益'] = np.where(
    df_cus['預估損益'] < df_cus['庫存選擇權成本'] * (-1),
    df_cus['庫存選擇權成本'] * (-1),
    df_cus['預估損益']
)
```

欄位來源：

| 程式欄位 | 原始來源 |
|---|---|
| 庫存選擇權成本 | ASPROD.STORPREM |

因此完整未實現損益邏輯為：

```text
交割日履約價
= 賣回價 - ((賣回日 - T+2交割日 + 1) / 365) * 履約利率

損益兩平價
= 原單位權利金 + 交割日履約價

預估損益
= (CB收盤價 - 損益兩平價) * 1000 * 庫存單位

但：
預估損益不得低於 -庫存選擇權成本
```

---

## 4. 庫存選擇權價值

程式另外計算 `庫存選擇權價值`，這不是損益本身，但會一起輸出。

公式：

```text
庫存選擇權價值
= max((CB收盤價 - 交割日履約價) * 庫存單位 * 1000, 0)
```

程式：

```python
df_cus['庫存選擇權價值'] = np.where(
    (df_cus['CB收盤價'] - df_cus['交割日履約價']) <= 0,
    0,
    round(
        (df_cus['CB收盤價'] - df_cus['交割日履約價'])
        * df_cus['庫存單位']
        * 1000,
        0
    )
)
```

---

## 5. 依 CB 匯總的預估損益

`gen_positions_by_CB()` 會把同一個 CB 代號的多筆契約合併。

### 5.1 加權損益兩平價

```text
加權金額 = 庫存單位 * 損益兩平價
加權損益兩平價 = sum(加權金額) / sum(庫存單位)
```

程式：

```python
df_position_CB_temp['加權金額'] = df_position_CB_temp['庫存單位'] * df_position_CB_temp['損益兩平價']
result['加權損益兩平價'] = result['加權金額'] / result['庫存單位']
```

### 5.2 CB 層級預估損益

```text
預估損益
= (CB收盤價 - 加權損益兩平價) * 1000 * 庫存單位
```

程式：

```python
result['預估損益'] = round(
    (result['CB收盤價'] - result['加權損益兩平價'])
    * 1000
    * result['庫存單位'],
    0
)
```

同樣有最大虧損限制：

```python
result['預估損益'] = np.where(
    result['預估損益'] < result['庫存選擇權成本'] * (-1),
    result['庫存選擇權成本'] * (-1),
    result['預估損益']
)
```

### 5.3 損益百分比

```text
損益百分比 = 預估損益 / 庫存選擇權成本
```

程式：

```python
result['損益百分比'] = round(result['預估損益'] / result['庫存選擇權成本'], 4)
```

---

## 6. 實物履約與一般交易的欄位差別

交易明細輸出的欄位相同：

```text
交易類型
交易日
交割日
契約編號
原契約編號
CB代號
CB名稱
承作/履約單位
履約利率
CB成交價
原單位權利金
收付金額
已實現損益
```

差別在交易類型判斷、收付金額正負號、已實現損益。

### 6.1 交易類型判斷

實物履約：

```text
ASSURR.CANMODE = '2'
```

程式：

```python
'實物履約' if row['履約方式'] == '2' else ...
```

非實物履約則依 `ASSURR.CANTYPE` 判斷：

```text
CANTYPE = '1' or '2' -> 現金結算
CANTYPE = '0'        -> 到期
其他                 -> 提前到期
```

程式：

```python
'現金結算' if row['解約類別'] == '1' or row['解約類別'] == '2' else 
'到期' if row['解約類別'] == '0' else '提前到期'
```

### 6.2 實物履約

欄位處理：

```text
交易類型 = 實物履約
收付金額 = ASSURR.SETTTOT * -1
已實現損益 = '-'
```

程式：

```python
df_cus['收付金額'] = np.where(
    df_cus['交易類型'] == '實物履約',
    df_cus['收付金額'] * -1,
    df_cus['收付金額']
)

df_cus['已實現損益'] = np.where(
    df_cus['交易類型'] == '實物履約',
    '-',
    df_cus['已實現損益']
)
```

### 6.3 一般交易 / 非實物履約

欄位處理：

```text
交易類型 = 現金結算 / 到期 / 提前到期
收付金額 = ASSURR.SETTTOT
已實現損益 = ASSURR.DIFAMT
```

---

## 7. 原單位權利金差異

買進庫存資料中的原單位權利金來自：

```text
ASPROD.CBTUPRM
```

賣出 / 解約 / 履約明細中的原單位權利金不是直接讀原始欄位，而是用總權利金換算：

```text
原單位權利金 = 總權利金 / 承作/履約單位 / 1000
```

程式：

```python
df_cus['原單位權利金'] = df_cus['總權利金'] / df_cus['承作/履約單位'] / 1000
```

欄位來源：

| 程式欄位 | 原始來源 |
|---|---|
| 總權利金 | ASSURR.SURPREM |
| 承作/履約單位 | ASSURR.DEUQTY |

---

## 8. 實物履約預估損益

### 8.1 定義

實物履約時，客戶是把股票拿回去，系統不知道客戶實際後續賣出的價格，因此 `FSPFLIB.ASSURR.DIFAMT` 不適合作為實際已實現損益。

交易明細仍保留原本欄位：

```text
已實現損益 = '-'
```

但另外新增估算欄位：

```text
實物履約預估損益
```

也就是：

```text
已實現損益：保留 '-'
實物履約預估損益：放估算值
```

### 8.2 適用條件

實物履約判斷條件：

```text
ASSURR.CANMODE = '2'
```

本節估算邏輯只適用於 `交易類型 = 實物履約` 的資料。

### 8.3 估計賣出總額

實物履約預估損益的第一步，是估算客戶在實物履約當天拿回股票後，若以當天收盤價賣出，理論上的賣出總額。

日期使用：

```text
實物履約交易日 = ASSURR.DUEDATE
```

underlying 股票代號來源：

```text
從 PCAX / CMoney 查詢 CB 對應的 underlying 股票代號
```

注意：underlying 代號不能用 CB 代號字串規則推導，必須查資料源。例如 `65152 -> 6515` 只是例子，不作為正式規則。

underlying 收盤價來源：

```text
PCAX / CMoney：underlying 股票在 ASSURR.DUEDATE 當天的收盤價
```

轉換價來源：

```text
PCAX / CMoney：CB 在 ASSURR.DUEDATE 當天的轉換價
```

轉換後股數：

```text
轉換後股數 = ASSURR.DEUQTY * 100 / 轉換價 * 1000
```

其中：

```text
ASSURR.DEUQTY = 本次實物履約 CB 張數
1000 股 = 1 張
```

估計賣出總額：

```text
估計賣出總額 = 轉換後股數 * underlying 實物履約日收盤價
```

完整公式：

```text
估計賣出總額
= ASSURR.DEUQTY * 100 / 轉換價 * 1000 * underlying收盤價
```

### 8.4 成本估算

成本估算要先用實物履約那筆資料的 `ASSURR.PRDID` 回 `FSPFLIB.ASPROD` 找原始契約資料。

重要篩選條件：只有原始契約在 `FSPFLIB.ASPROD` 中 `TXTYPE = 'ASO'` 的資料才納入 AI 損益計算；也就是 ASSURR 已實現損益與實物履約估算都必須透過 `ASSURR.PRDID = ASPROD.PRDID` 回原契約，並限定 `ASPROD.TXTYPE = 'ASO'`。

對應關係：

```text
ASSURR.PRDID = ASPROD.PRDID
```

年期使用：

```text
年期 = (實物履約交割日 - 原始契約買進交易日) / 365
```

對應欄位：

```text
年期 = (ASSURR.DUEPAYDT - ASPROD.TRDATE) / 365
```

利率使用：

```text
ASSURR.CANRATE
```

注意：資料庫中的利率是百分比格式，例如：

```text
CANRATE = 3.5
代表 3.5%
實際計算利率 = 3.5 / 100 = 0.035
```

如果是部分實物履約，成本只算本次履約張數，不算整筆原契約張數。

本次履約張數：

```text
ASSURR.DEUQTY
```

名目本金：

```text
名目本金 = 100000 * ASSURR.DEUQTY
```

利息錢：

```text
利息錢 = 100000 * ASSURR.DEUQTY * (ASSURR.CANRATE / 100) * 年期
```

成本：

```text
成本 = 名目本金 + 利息錢
```

本估算不另外加權利金成本。

### 8.5 實物履約預估損益公式

```text
實物履約預估損益 = 估計賣出總額 - 成本
```

展開後：

```text
實物履約預估損益
= ASSURR.DEUQTY * 100 / 轉換價 * 1000 * underlying收盤價
  - (
      100000 * ASSURR.DEUQTY
      + 100000 * ASSURR.DEUQTY * (ASSURR.CANRATE / 100) * 年期
    )
```

其中：

```text
年期 = (ASSURR.DUEPAYDT - ASPROD.TRDATE) / 365
```

### 8.6 欄位來源整理

| 項目 | 來源 |
|---|---|
| 是否實物履約 | ASSURR.CANMODE = '2' |
| 本次履約 CB 張數 | ASSURR.DEUQTY |
| 實物履約交易日 | ASSURR.DUEDATE |
| 實物履約交割日 | ASSURR.DUEPAYDT |
| 原始契約編號 | ASSURR.PRDID |
| 原始契約買進交易日 | ASPROD.TRDATE，透過 ASSURR.PRDID = ASPROD.PRDID 找回 |
| 利率 | ASSURR.CANRATE，計算時除以 100 |
| underlying 股票代號 | PCAX / CMoney 查詢 CB 對應 underlying |
| underlying 收盤價 | PCAX / CMoney 查詢 ASSURR.DUEDATE 當天收盤價 |
| 轉換價 | PCAX / CMoney 查詢 ASSURR.DUEDATE 當天轉換價 |

---

## 9. 最精簡結論

```text
已實現損益：
來自 FSPFLIB.ASSURR.DIFAMT。
但如果 CANMODE='2' 實物履約，原本已實現損益保留 '-'。

實物履約預估損益：
因客戶拿回股票，無法知道實際賣價，所以用履約日 underlying 收盤價估算。
公式：
實物履約預估損益
= ASSURR.DEUQTY * 100 / 轉換價 * 1000 * underlying收盤價
  - (100000 * ASSURR.DEUQTY + 100000 * ASSURR.DEUQTY * (ASSURR.CANRATE / 100) * 年期)
其中年期 = (ASSURR.DUEPAYDT - ASPROD.TRDATE) / 365。

未實現損益：
來自 FSPFLIB.ASPROD 目前庫存 + PCAX 今日 CB 收盤價。
公式：
預估損益 = (CB收盤價 - (原單位權利金 + 交割日履約價)) * 1000 * 庫存單位
且虧損下限 = -庫存選擇權成本。

實物履約與一般交易差別：
實物履約：CANMODE='2'，收付金額 SETTTOT 乘以 -1，已實現損益保留 '-'，另放實物履約預估損益
一般交易：收付金額用 SETTTOT，已實現損益用 DIFAMT
```
