/* =========================================================
   Pending_Identify  — queue of LINE messages that look like
   identity verification (姓名 + Email) but did not match an
   unbound LineID row.  Admin reviews + manually binds.
   ========================================================= */

USE CBAS_LineBot;
GO

IF OBJECT_ID('dbo.Pending_Identify', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Pending_Identify (
        PendingID     BIGINT IDENTITY(1,1) PRIMARY KEY,
        LineID        VARCHAR(100)  NOT NULL,
        Name          NVARCHAR(100) NOT NULL,
        Email         NVARCHAR(255) NOT NULL,
        OriginalText  NVARCHAR(MAX) NULL,
        CreatedAt     DATETIME      NOT NULL DEFAULT GETDATE()
    );
    CREATE INDEX IX_Pending_Identify_LineID ON dbo.Pending_Identify(LineID);
END
GO

PRINT 'Pending_Identify table ready.';
