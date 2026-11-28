/*
  Odtworzenie (reset) bazy AdventureWorksPOC z backupu AdventureWorks2025.bak.
  Nadpisuje bazę (REPLACE) – wszystkie zmiany w danych i w schemacie app znikają.
  Po odtworzeniu trzeba ponownie uruchomić kolejne skrypty (02_procedures.sql, 03_app_tables.sql).

  Uruchomienie (PowerShell, z katalogu repozytorium):

    $bak = "$PWD\db-backup\AdventureWorks2025.bak"
    sqlcmd -S localhost -E -C -b -f 65001 -i sql\01_restore_database.sql -v BackupFile=`"$bak`"

  (cudzysłowy z odwrotnym apostrofem są potrzebne: bez nich PowerShell 5.1
  przekazuje ścieżkę tak, że sqlcmd ucina ją na dwukropku po literze dysku)

  Jednorazowo: usługa SQL Server musi mieć prawo odczytu pliku backupu
  (inaczej błąd „Operating system error 5 / Odmowa dostępu”):

    icacls db-backup\AdventureWorks2025.bak /grant "NT Service\MSSQLSERVER:(R)"
*/
SET NOCOUNT ON;

DECLARE @BackupFile nvarchar(400) = N'$(BackupFile)';
DECLARE @DataPath nvarchar(400) = CAST(SERVERPROPERTY('InstanceDefaultDataPath') AS nvarchar(400));
DECLARE @LogPath nvarchar(400) = CAST(SERVERPROPERTY('InstanceDefaultLogPath') AS nvarchar(400));
DECLARE @DataFile nvarchar(400) = @DataPath + N'AdventureWorksPOC.mdf';
DECLARE @LogFile nvarchar(400) = @LogPath + N'AdventureWorksPOC_log.ldf';

-- Rozłącz otwarte sesje (np. działający backend), żeby restore nie czekał na blokadę.
IF DB_ID(N'AdventureWorksPOC') IS NOT NULL
    ALTER DATABASE AdventureWorksPOC SET SINGLE_USER WITH ROLLBACK IMMEDIATE;

-- Pliki dostają nowe nazwy, bo oryginalne mogą być zajęte przez bazę AdventureWorks2025.
RESTORE DATABASE AdventureWorksPOC
    FROM DISK = @BackupFile
    WITH MOVE N'AdventureWorks' TO @DataFile,
         MOVE N'AdventureWorks_log' TO @LogFile,
         REPLACE,
         STATS = 25;

ALTER DATABASE AdventureWorksPOC SET MULTI_USER;

PRINT N'AdventureWorksPOC odtworzona z ' + @BackupFile;
