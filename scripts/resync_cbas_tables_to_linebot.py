from __future__ import annotations
import os, json
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import pyodbc

ROOT = Path(r'D:\Claude_Code\Hermes\LineBot')
load_dotenv(ROOT / '.env')
DRIVER = os.getenv('LINEBOT_DB_DRIVER') or 'ODBC Driver 18 for SQL Server'
SERVER = os.getenv('LINEBOT_DB_SERVER') or os.getenv('CBAS_DB_SERVER')
USER = os.getenv('LINEBOT_DB_USER') or os.getenv('CBAS_DB_USER')
PWD = os.getenv('LINEBOT_DB_PASSWORD') or os.getenv('CBAS_DB_PASSWORD')
SRC_DB = 'CBAS'
DST_DB = 'CBAS_LineBot'
TABLES = ['LineID', 'Quota_Asking', 'CB_Info']
STAMP = datetime.now().strftime('%Y%m%d_%H%M%S')


def q(name: str) -> str:
    return '[' + name.replace(']', ']]') + ']'


def connect():
    return pyodbc.connect(driver=DRIVER, server=SERVER, database=DST_DB, user=USER, password=PWD, TrustServerCertificate='yes', autocommit=False)


def columns(cur, db: str, table: str) -> list[dict]:
    cur.execute(f"""
        SELECT c.name, ty.name AS type_name, c.is_identity, c.is_computed, c.column_id
        FROM {q(db)}.sys.columns c
        JOIN {q(db)}.sys.types ty ON c.user_type_id=ty.user_type_id
        WHERE c.object_id = OBJECT_ID(?)
        ORDER BY c.column_id
    """, f'{db}.dbo.{table}')
    return [{'name': r[0], 'type': r[1], 'identity': bool(r[2]), 'computed': bool(r[3]), 'column_id': r[4]} for r in cur.fetchall()]


def count(cur, db: str, table: str) -> int:
    cur.execute(f"SELECT COUNT(*) FROM {q(db)}.dbo.{q(table)}")
    return int(cur.fetchone()[0])


def object_exists(cur, db: str, table: str) -> bool:
    cur.execute(f"SELECT CASE WHEN OBJECT_ID(?) IS NULL THEN 0 ELSE 1 END", f'{db}.dbo.{table}')
    return bool(cur.fetchone()[0])


def backup_target(cur, table: str) -> str:
    backup = f'Backup_{table}_before_resync_{STAMP}'
    cur.execute(f"SELECT * INTO {q(DST_DB)}.dbo.{q(backup)} FROM {q(DST_DB)}.dbo.{q(table)}")
    return backup


def sync_table(cur, table: str) -> dict:
    if not object_exists(cur, SRC_DB, table):
        raise RuntimeError(f'missing source table {SRC_DB}.dbo.{table}')
    if not object_exists(cur, DST_DB, table):
        raise RuntimeError(f'missing target table {DST_DB}.dbo.{table}')
    src_count = count(cur, SRC_DB, table)
    old_dst_count = count(cur, DST_DB, table)
    backup = backup_target(cur, table)

    src_cols = {c['name']: c for c in columns(cur, SRC_DB, table)}
    dst_cols_all = columns(cur, DST_DB, table)
    # Insert target real columns only; computed columns (CB_Info.CodeKey) regenerate automatically.
    dst_cols = [c for c in dst_cols_all if not c['computed'] and c['name'] in src_cols]
    if not dst_cols:
        raise RuntimeError(f'no compatible columns for {table}')
    col_list = ', '.join(q(c['name']) for c in dst_cols)
    identity_cols = [c for c in dst_cols if c['identity']]

    cur.execute(f"DELETE FROM {q(DST_DB)}.dbo.{q(table)}")
    if identity_cols:
        cur.execute(f"SET IDENTITY_INSERT {q(DST_DB)}.dbo.{q(table)} ON")
    cur.execute(f"INSERT INTO {q(DST_DB)}.dbo.{q(table)} ({col_list}) SELECT {col_list} FROM {q(SRC_DB)}.dbo.{q(table)}")
    inserted = cur.rowcount
    if identity_cols:
        cur.execute(f"SET IDENTITY_INSERT {q(DST_DB)}.dbo.{q(table)} OFF")
        ident_col = identity_cols[0]['name']
        cur.execute(f"DECLARE @maxid int = (SELECT ISNULL(MAX({q(ident_col)}), 0) FROM {q(DST_DB)}.dbo.{q(table)}); DBCC CHECKIDENT ('{DST_DB}.dbo.{table}', RESEED, @maxid) WITH NO_INFOMSGS;")
    new_dst_count = count(cur, DST_DB, table)
    return {
        'table': table,
        'source_rows': src_count,
        'target_rows_before': old_dst_count,
        'target_rows_after': new_dst_count,
        'inserted': inserted,
        'backup_table': f'{DST_DB}.dbo.{backup}',
        'column_count_inserted': len(dst_cols),
    }


def main():
    result = {'ok': False, 'tables': []}
    with connect() as conn:
        cur = conn.cursor()
        try:
            for t in TABLES:
                result['tables'].append(sync_table(cur, t))
            conn.commit()
            result['ok'] = True
        except Exception as e:
            conn.rollback()
            result['error'] = str(e)
            raise
        finally:
            cur.close()
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
