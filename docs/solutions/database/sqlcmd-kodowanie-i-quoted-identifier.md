---
module: sql
tags: [sqlcmd, sql-server, powershell, encoding, quoted-identifier]
problem_type: konfiguracja narzędzia
date: 2026-11-28
---

# sqlcmd: polskie znaki, QUOTED_IDENTIFIER i ścieżki w PowerShell

## 1. Zepsute polskie znaki w procedurach

**Objaw:** procedura zwracała `PaĹş` zamiast `Paź`, `WysĹ‚ane` zamiast `Wysłane` – także przez pyodbc, więc to nie był problem konsoli.

**Przyczyna:** `sqlcmd -i plik.sql` czyta plik w stronie kodowej Windows (cp1250), a nasze skrypty są w UTF-8. Literały `N'…'` trafiają do procedury już zepsute.

**Rozwiązanie:** zawsze `sqlcmd … -f 65001 -i plik.sql`. Instrukcja jest w nagłówku każdego skryptu w `sql\`.

## 2. DELETE failed because … 'QUOTED_IDENTIFIER'

**Objaw:** `app.DeleteOrder` kończyła się błędem 1934 (`SET options have incorrect settings: 'QUOTED_IDENTIFIER'`).

**Przyczyna:** `sqlcmd` domyślnie ma `QUOTED_IDENTIFIER OFF`, a SQL Server zapamiętuje to ustawienie w momencie `CREATE PROCEDURE`. Modyfikacja tabel z kolumnami wyliczanymi lub indeksami filtrowanymi (`Sales.SalesOrderHeader`) wymaga `ON`.

**Rozwiązanie:** na początku skryptu z procedurami `SET QUOTED_IDENTIFIER ON; SET ANSI_NULLS ON;` przed pierwszym `GO` (albo `sqlcmd -I`).

## 3. RESTORE: „Operating system error 5 (Odmowa dostępu)”

Usługa SQL Server (`NT Service\MSSQLSERVER`) nie ma prawa czytać plików z profilu użytkownika. Wystarczy prawo odczytu do samego pliku:
`icacls db-backup\AdventureWorks2025.bak /grant "NT Service\MSSQLSERVER:(R)"`.

## 4. `-v Zmienna="C:\…"` ucina ścieżkę

W Windows PowerShell 5.1 `sqlcmd -v BackupFile="$PWD\plik.bak"` kończy się błędem `':\Users\…': Invalid argument` – cudzysłowy giną przy przekazaniu do programu, a sqlcmd dzieli wartość na dwukropku. Działa ``-v BackupFile=`"$bak`"`` (cudzysłowy poprzedzone odwrotnym apostrofem).
