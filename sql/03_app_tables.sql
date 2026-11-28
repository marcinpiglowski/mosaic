/*
  Tabele POC Mosaic w schemacie app (baza AdventureWorksPOC). Skrypt jest idempotentny:

    sqlcmd -S localhost -E -C -b -f 65001 -d AdventureWorksPOC -i sql\03_app_tables.sql
*/
SET NOCOUNT ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
GO

IF SCHEMA_ID(N'app') IS NULL
    EXEC (N'CREATE SCHEMA app');
GO

-- Zapisane widoki: nazwa w menu i definicja widoku (JSON, ten sam kształt co ViewDefinition).
IF OBJECT_ID(N'app.SavedView', N'U') IS NULL
BEGIN
    CREATE TABLE app.SavedView (
        Id int IDENTITY(1, 1) NOT NULL CONSTRAINT PK_SavedView PRIMARY KEY,
        Name nvarchar(100) NOT NULL CONSTRAINT UQ_SavedView_Name UNIQUE,
        Definition nvarchar(max) NOT NULL CONSTRAINT CK_SavedView_Definition CHECK (ISJSON(Definition) = 1),
        CreatedAt datetime2(0) NOT NULL CONSTRAINT DF_SavedView_CreatedAt DEFAULT SYSDATETIME(),
        UpdatedAt datetime2(0) NOT NULL CONSTRAINT DF_SavedView_UpdatedAt DEFAULT SYSDATETIME()
    );
END;
GO
