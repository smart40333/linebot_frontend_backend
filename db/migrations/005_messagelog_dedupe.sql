/* =========================================================
   Atomic webhook dedupe: at most ONE Role='user' MessageLog
   row per LineMessageID. The orchestrator inserts first and
   relies on the unique-violation to detect a duplicate webhook
   retry — so duplicates are stopped BEFORE any handler runs.

   Audit fix #2 (2026-05-06 follow-up).
   ========================================================= */

USE CBAS_LineBot;
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = 'UX_MessageLog_LineMessageID_User'
      AND object_id = OBJECT_ID('dbo.MessageLog')
)
BEGIN
    CREATE UNIQUE INDEX UX_MessageLog_LineMessageID_User
        ON dbo.MessageLog(LineMessageID)
        WHERE LineMessageID IS NOT NULL AND Role = 'user';
END
GO

PRINT 'MessageLog filtered unique index ready.';
