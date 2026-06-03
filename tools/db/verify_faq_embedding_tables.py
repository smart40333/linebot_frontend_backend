from cbas_linebot.storage.db_linebot import connect, rows_as_dicts

sql = r'''
SELECT
  s.name AS schema_name,
  t.name AS table_name,
  SUM(p.rows) AS row_count
FROM sys.tables t
JOIN sys.schemas s ON t.schema_id=s.schema_id
LEFT JOIN sys.partitions p ON p.object_id=t.object_id AND p.index_id IN (0,1)
WHERE t.name LIKE '%FAQ%'
   OR t.name LIKE '%Embedding%'
   OR t.name LIKE '%Knowledge%'
   OR EXISTS (
      SELECT 1 FROM sys.columns c
      WHERE c.object_id=t.object_id
        AND (c.name LIKE '%Embedding%' OR c.name LIKE '%FAQ%' OR c.name LIKE '%Knowledge%')
   )
GROUP BY s.name,t.name
ORDER BY t.name;
'''
with connect() as conn:
    cur = conn.cursor(); cur.execute(sql)
    rows = rows_as_dicts(cur)
    if not rows:
        print('NO_RELATED_TABLES_FOUND')
    for r in rows:
        print(f"{r['schema_name']}.{r['table_name']}\trows={r['row_count']}")
