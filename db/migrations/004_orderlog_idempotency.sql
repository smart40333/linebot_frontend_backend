/* =========================================================
   Add LineMessageID column + uniqueness contract to OrderLog
   so duplicate LINE webhook retries cannot produce duplicate
   CSV rows (audit P0.1 / P0.2 / 2026-05-06).
   ========================================================= */

USE CBAS_LineBot;
GO

IF COL_LENGTH('dbo.OrderLog', 'LineMessageID') IS NULL
BEGIN
    ALTER TABLE dbo.OrderLog ADD LineMessageID VARCHAR(100) NULL;
END
GO

-- Filtered unique index: at most one OrderLog per (LineMessageID + 'generated' status).
-- Allows multiple "skipped_error" / "write_failed" rows for the same message
-- (since the customer might retry intentionally), but blocks producing two
-- CSVs for one accepted message.
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = 'UX_OrderLog_LineMessageID_Generated' AND object_id = OBJECT_ID('dbo.OrderLog')
)
BEGIN
    CREATE UNIQUE INDEX UX_OrderLog_LineMessageID_Generated
        ON dbo.OrderLog(LineMessageID)
        WHERE LineMessageID IS NOT NULL AND Status = 'generated';
END
GO

PRINT 'OrderLog idempotency column + unique index ready.';
