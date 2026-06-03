/* =========================================================
   CBAS LineBot - Initial Schema
   Target server: 10.72.228.139
   Creates database CBAS_LineBot and all bot-owned tables.
   Sources of truth that stay in CBAS (read-only or upsert):
     - CBAS.dbo.LineID         (source for first-time copy)
     - CBAS.dbo.Quota_Asking   (legacy upsert path, untouched)
     - CB list tables          (read-only)
   ========================================================= */

IF DB_ID('CBAS_LineBot') IS NULL
BEGIN
    CREATE DATABASE CBAS_LineBot;
END
GO

USE CBAS_LineBot;
GO

/* ---------- 1. LineID (copied from CBAS, then read locally) ---------- */
IF OBJECT_ID('dbo.LineID', 'U') IS NULL
BEGIN
    SELECT
        CUSID, LineName, LineID, Status, code, CUSNAME,
        OpenAI, OpenAI_Thread, AuctionNofi,
        CAST(RowVer AS BINARY(8)) AS RowVer,
        IPO_Info, ready_to_pay, Email, CELLPHONE,
        BNKNAME, BNKBRH, BNKACTNO, CENTERNO, ADDRESS2
    INTO dbo.LineID
    FROM CBAS.dbo.LineID;

    CREATE INDEX IX_LineID_LineID ON dbo.LineID(LineID);
    CREATE INDEX IX_LineID_CUSID  ON dbo.LineID(CUSID);
END
GO

/* ---------- 2. Task: multi-turn conversation state ---------- */
IF OBJECT_ID('dbo.Task', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.Task (
        TaskID         BIGINT IDENTITY(1,1) PRIMARY KEY,
        LineID         VARCHAR(100) NOT NULL,
        CUSID          VARCHAR(50)  NULL,
        TaskType       VARCHAR(50)  NOT NULL,   -- order / credit_inquiry / settlement / faq / unknown
        Status         VARCHAR(30)  NOT NULL,   -- active / waiting_user / done / handoff / cancelled
        Summary        NVARCHAR(MAX) NULL,
        StateJson      NVARCHAR(MAX) NULL,      -- accumulated slot values
        LastUserText   NVARCHAR(MAX) NULL,
        LastBotText    NVARCHAR(MAX) NULL,
        CreatedAt      DATETIME NOT NULL DEFAULT GETDATE(),
        UpdatedAt      DATETIME NOT NULL DEFAULT GETDATE(),
        ClosedAt       DATETIME NULL
    );
    CREATE INDEX IX_Task_LineID_Status_UpdatedAt
        ON dbo.Task(LineID, Status, UpdatedAt DESC);
END
GO

/* ---------- 3. MessageLog: every turn ---------- */
IF OBJECT_ID('dbo.MessageLog', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.MessageLog (
        MessageID      BIGINT IDENTITY(1,1) PRIMARY KEY,
        LineID         VARCHAR(100) NOT NULL,
        CUSID          VARCHAR(50)  NULL,
        CUSNAME        NVARCHAR(100) NULL,
        Role           VARCHAR(20)  NOT NULL,   -- user / assistant / tool_call / tool_result / system
        Content        NVARCHAR(MAX) NULL,
        ToolName       VARCHAR(100) NULL,
        ToolArgsJson   NVARCHAR(MAX) NULL,
        ToolResultJson NVARCHAR(MAX) NULL,
        TaskID         BIGINT NULL,
        LineMessageID  VARCHAR(100) NULL,
        CreatedAt      DATETIME NOT NULL DEFAULT GETDATE()
    );
    CREATE INDEX IX_MessageLog_LineID_CreatedAt
        ON dbo.MessageLog(LineID, CreatedAt DESC);
    CREATE INDEX IX_MessageLog_TaskID
        ON dbo.MessageLog(TaskID);
END
GO

/* ---------- 4. LLMRun: every chat-completion call ---------- */
IF OBJECT_ID('dbo.LLMRun', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.LLMRun (
        RunID          BIGINT IDENTITY(1,1) PRIMARY KEY,
        Purpose        VARCHAR(50) NOT NULL,    -- agent_step / qa_draft / embedding / etc.
        LineID         VARCHAR(100) NULL,
        CUSID          VARCHAR(50)  NULL,
        TaskID         BIGINT NULL,
        Model          VARCHAR(100) NULL,
        PromptVersion  VARCHAR(50)  NULL,
        InputJson      NVARCHAR(MAX) NULL,
        OutputJson     NVARCHAR(MAX) NULL,
        ToolCallsJson  NVARCHAR(MAX) NULL,
        TokensIn       INT NULL,
        TokensOut      INT NULL,
        LatencyMs      INT NULL,
        Error          NVARCHAR(MAX) NULL,
        CreatedAt      DATETIME NOT NULL DEFAULT GETDATE()
    );
    CREATE INDEX IX_LLMRun_LineID_CreatedAt
        ON dbo.LLMRun(LineID, CreatedAt DESC);
    CREATE INDEX IX_LLMRun_TaskID
        ON dbo.LLMRun(TaskID);
END
GO

/* ---------- 5. ToolCallLog: every tool execution ---------- */
IF OBJECT_ID('dbo.ToolCallLog', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.ToolCallLog (
        ToolCallID     BIGINT IDENTITY(1,1) PRIMARY KEY,
        LineID         VARCHAR(100) NULL,
        CUSID          VARCHAR(50)  NULL,
        TaskID         BIGINT NULL,
        ToolName       VARCHAR(100) NOT NULL,
        ArgsJson       NVARCHAR(MAX) NULL,
        ResultJson     NVARCHAR(MAX) NULL,
        Ok             BIT NOT NULL DEFAULT 1,
        Error          NVARCHAR(MAX) NULL,
        LatencyMs      INT NULL,
        CreatedAt      DATETIME NOT NULL DEFAULT GETDATE()
    );
    CREATE INDEX IX_ToolCallLog_LineID_CreatedAt
        ON dbo.ToolCallLog(LineID, CreatedAt DESC);
    CREATE INDEX IX_ToolCallLog_ToolName
        ON dbo.ToolCallLog(ToolName);
END
GO

/* ---------- 6. OrderLog: CSV produced ---------- */
IF OBJECT_ID('dbo.OrderLog', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.OrderLog (
        OrderLogID     BIGINT IDENTITY(1,1) PRIMARY KEY,
        TaskID         BIGINT NULL,
        LineID         VARCHAR(100) NULL,
        CUSID          VARCHAR(50)  NULL,
        CUSNAME        NVARCHAR(100) NULL,
        SecurityCode   VARCHAR(20)  NULL,
        SecurityName   NVARCHAR(100) NULL,
        BS             VARCHAR(2)   NULL,
        Quantity       INT NULL,
        Price          DECIMAL(18,4) NULL,
        Serial         VARCHAR(50)  NULL,
        CsvPath        NVARCHAR(500) NULL,
        Status         VARCHAR(30)  NOT NULL,   -- generated / write_failed / validation_failed
        Error          NVARCHAR(MAX) NULL,
        SourceMessage  NVARCHAR(MAX) NULL,
        CreatedAt      DATETIME NOT NULL DEFAULT GETDATE()
    );
    CREATE INDEX IX_OrderLog_CUSID_CreatedAt
        ON dbo.OrderLog(CUSID, CreatedAt DESC);
END
GO

/* ---------- 7. QuotaInquiryLog: bot-internal credit log ---------- */
IF OBJECT_ID('dbo.QuotaInquiryLog', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.QuotaInquiryLog (
        QuotaLogID     BIGINT IDENTITY(1,1) PRIMARY KEY,
        TaskID         BIGINT NULL,
        LineID         VARCHAR(100) NULL,
        CUSID          VARCHAR(50)  NULL,
        SecurityCode   VARCHAR(20)  NULL,
        SecurityName   NVARCHAR(100) NULL,
        Quantity       INT NULL,
        Status         VARCHAR(30) NOT NULL,    -- registered / failed
        Error          NVARCHAR(MAX) NULL,
        CreatedAt      DATETIME NOT NULL DEFAULT GETDATE()
    );
    CREATE INDEX IX_QuotaInquiryLog_CUSID_CreatedAt
        ON dbo.QuotaInquiryLog(CUSID, CreatedAt DESC);
END
GO

/* ---------- 8. SettlementRelay: questions relayed to Teams ---------- */
IF OBJECT_ID('dbo.SettlementRelay', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.SettlementRelay (
        RelayID        BIGINT IDENTITY(1,1) PRIMARY KEY,
        TaskID         BIGINT NULL,
        LineID         VARCHAR(100) NULL,
        CUSID          VARCHAR(50)  NULL,
        CUSNAME        NVARCHAR(100) NULL,
        Category       VARCHAR(50)  NOT NULL,   -- settlement / other_handoff
        Summary        NVARCHAR(MAX) NULL,
        OriginalText   NVARCHAR(MAX) NULL,
        TeamsStatus    VARCHAR(30) NOT NULL DEFAULT 'pending',  -- pending / sent / failed
        TeamsResponse  NVARCHAR(MAX) NULL,
        CreatedAt      DATETIME NOT NULL DEFAULT GETDATE(),
        SentAt         DATETIME NULL
    );
    CREATE INDEX IX_SettlementRelay_TeamsStatus
        ON dbo.SettlementRelay(TeamsStatus, CreatedAt DESC);
END
GO

/* ---------- 9. HandoffLog: human takeover ---------- */
IF OBJECT_ID('dbo.HandoffLog', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.HandoffLog (
        HandoffID      BIGINT IDENTITY(1,1) PRIMARY KEY,
        TaskID         BIGINT NULL,
        LineID         VARCHAR(100) NULL,
        CUSID          VARCHAR(50)  NULL,
        Reason         NVARCHAR(MAX) NULL,
        ResolvedBy     NVARCHAR(100) NULL,
        ResolvedAt     DATETIME NULL,
        CreatedAt      DATETIME NOT NULL DEFAULT GETDATE()
    );
    CREATE INDEX IX_HandoffLog_CUSID_CreatedAt
        ON dbo.HandoffLog(CUSID, CreatedAt DESC);
END
GO

/* ---------- 10. FAQ: approved fixed-format embedding corpus ---------- */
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
GO

/* ---------- 11. Reserved: raw chat learning tables intentionally removed ----------
   Raw chat tables are not part of the active schema. Approved customer-facing
   FAQ retrieval uses dbo.FAQ only.
*/

PRINT 'CBAS_LineBot init migration finished.';
