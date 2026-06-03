from cbas_linebot.storage.db_linebot import connect, rows_as_dicts

schema_sql = r'''
IF OBJECT_ID('dbo.FAQ', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.FAQ (
        FaqID          BIGINT IDENTITY(1,1) PRIMARY KEY,
        CorpusID       NVARCHAR(100) NOT NULL,
        Category       NVARCHAR(100) NULL,
        Question       NVARCHAR(MAX) NOT NULL,
        Answer         NVARCHAR(MAX) NOT NULL,
        AliasesJson    NVARCHAR(MAX) NULL,
        KeywordsJson   NVARCHAR(MAX) NULL,
        MergedFromJson NVARCHAR(MAX) NULL,
        EmbeddingText  NVARCHAR(MAX) NOT NULL,
        SourceFile     NVARCHAR(500) NULL,
        EmbeddingJson  NVARCHAR(MAX) NULL,
        EmbeddingModel VARCHAR(100) NULL,
        Status         VARCHAR(20) NOT NULL DEFAULT 'active',
        CreatedAt      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
        UpdatedAt      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    );
    CREATE UNIQUE INDEX UX_FAQ_CorpusID ON dbo.FAQ(CorpusID);
    CREATE INDEX IX_FAQ_Status_UpdatedAt ON dbo.FAQ(Status, UpdatedAt DESC);
    CREATE INDEX IX_FAQ_Category ON dbo.FAQ(Category);
END
'''
with connect() as conn:
    cur = conn.cursor()
    cur.execute(schema_sql)
    conn.commit()
    cur.execute("""
    SELECT c.column_id, c.name, ty.name AS type_name, c.max_length, c.is_nullable
    FROM sys.columns c
    JOIN sys.types ty ON ty.user_type_id = c.user_type_id
    WHERE c.object_id = OBJECT_ID('dbo.FAQ','U')
    ORDER BY c.column_id;
    """)
    for r in rows_as_dicts(cur):
        print(f"{r['column_id']:02d} {r['name']} {r['type_name']} nullable={r['is_nullable']}")
