---
name: mssql-connection
description: Internal MSSQL Server connection details and usage patterns. Use when the user mentions SQL Server, MSSQL, database, pyodbc, or needs to store/query data from the internal database server.
---

# Internal MSSQL Server Connection

## Connection Info

- **Server:** `10.72.228.139`
- **Driver:** `ODBC Driver 18 for SQL Server`
- **User:** `sa`
- **Password:** `Self@pscnet`
- **TrustServerCertificate:** `yes`

## Python Connection (pyodbc)

```python
import pyodbc

conn = pyodbc.connect(
    driver='ODBC Driver 18 for SQL Server',
    server='10.72.228.139',
    user='sa',
    password='Self@pscnet',
    database='',       # specify database name here
    TrustServerCertificate='yes'
)
```

## With pandas

```python
import pyodbc
import pandas as pd

conn = pyodbc.connect(
    driver='ODBC Driver 18 for SQL Server',
    server='10.72.228.139',
    user='sa',
    password='Self@pscnet',
    database='MyDB',
    TrustServerCertificate='yes'
)

# Read
df = pd.read_sql("SELECT * FROM table_name", conn)

# Write DataFrame to SQL
df.to_sql("table_name", conn, if_exists="replace", index=False)
```

## With SQLAlchemy (for df.to_sql)

pyodbc `conn` object alone does not support `df.to_sql()` directly. Use SQLAlchemy engine:

```python
from sqlalchemy import create_engine
import urllib

params = urllib.parse.quote_plus(
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=10.72.228.139;"
    "DATABASE=MyDB;"
    "UID=sa;"
    "PWD=Self@pscnet;"
    "TrustServerCertificate=yes;"
)
engine = create_engine(f"mssql+pyodbc:///?odbc_connect={params}")

# Write
df.to_sql("table_name", engine, if_exists="replace", index=False)

# Read
df = pd.read_sql("SELECT * FROM table_name", engine)
```

## Dependencies

- `pyodbc` - ODBC driver interface
- `sqlalchemy` - ORM / engine for pandas integration
- System: ODBC Driver 18 for SQL Server must be installed

## Notes

- `database` parameter should be set to the target database name
- Use `if_exists="replace"` to overwrite, `"append"` to add rows, `"fail"` to error if exists
- Python environment: `D:\miniconda3\envs\cbasenv\python.exe`
