/* =========================================================
   Copy CBAS.dbo.Quota_Asking and CBAS.dbo.CB_Info into
   CBAS_LineBot. After this, the bot reads/writes both
   tables locally; the legacy CBAS DB is no longer touched
   by the bot's runtime path.

   NOTE: This is a one-time copy. Sync (via trigger / job /
   replication) is out of scope for this migration.
   ========================================================= */

USE CBAS_LineBot;
GO

/* ---------- Quota_Asking ---------- */
IF OBJECT_ID('dbo.Quota_Asking', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Quota_Asking (
        Date            DATE          NOT NULL,
        CUSID           NVARCHAR(20)  NOT NULL,
        Name            NVARCHAR(100) NOT NULL,
        Underlying      NVARCHAR(50)  NOT NULL,
        HowMany         INT           NOT NULL,
        Chat            NVARCHAR(500) NULL,
        Comment         NVARCHAR(1000) NULL,
        UnderlyingName  NVARCHAR(255) NULL,
        ProvidedQty     INT           NULL,
        Replied         NVARCHAR(1)   NULL,
        ID              INT IDENTITY(1,1) NOT NULL PRIMARY KEY
    );

    SET IDENTITY_INSERT dbo.Quota_Asking ON;
    INSERT INTO dbo.Quota_Asking
        (ID, Date, CUSID, Name, Underlying, HowMany, Chat, Comment,
         UnderlyingName, ProvidedQty, Replied)
    SELECT
         ID, Date, CUSID, Name, Underlying, HowMany, Chat, Comment,
         UnderlyingName, ProvidedQty, Replied
    FROM CBAS.dbo.Quota_Asking;
    SET IDENTITY_INSERT dbo.Quota_Asking OFF;

    /* Reseed identity to MAX(ID) so the next INSERT continues correctly */
    DECLARE @maxID INT = (SELECT ISNULL(MAX(ID), 0) FROM dbo.Quota_Asking);
    DBCC CHECKIDENT ('dbo.Quota_Asking', RESEED, @maxID);

    CREATE INDEX IX_Quota_Asking_CUSID_Date ON dbo.Quota_Asking(CUSID, Date DESC);
END
GO

/* ---------- CB_Info ---------- */
IF OBJECT_ID('dbo.CB_Info', 'U') IS NULL
BEGIN
    SELECT * INTO dbo.CB_Info FROM CBAS.dbo.CB_Info;
    /* 代號 / 名稱 在來源是 nvarchar(MAX)，不能直接當 key.
       加一個 computed key 欄位 + index 讓 lookup 變快。 */
    ALTER TABLE dbo.CB_Info
        ADD CodeKey AS CAST([代號] AS NVARCHAR(20)) PERSISTED;
    CREATE INDEX IX_CB_Info_CodeKey ON dbo.CB_Info(CodeKey);
END
GO

PRINT 'CBAS_LineBot copy of Quota_Asking + CB_Info finished.';
