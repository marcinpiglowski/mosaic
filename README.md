# Mosaic (POC)

Użytkownik opisuje w czacie, jakiego okna roboczego potrzebuje, a agent LLM składa je z gotowych klocków (gridy, wykresy, lista wyboru, akcje) działających na danych z procedur SQL. Widok można zapisać i otworzyć z menu.

- Plan i scenariusze demo: [`docs/project/project.md`](docs/project/project.md)
- Architektura: [`docs/project/architecture.md`](docs/project/architecture.md)
- Plan realizacji etapów 0–7: [`docs/plans/2026-11-28-plan-calosci.md`](docs/plans/2026-11-28-plan-calosci.md)
- Standardy kodu: [`docs/standards/`](docs/standards/README.md), wnioski z problemów: [`docs/solutions/`](docs/solutions/)

## Wymagania

Windows, lokalny SQL Server (logowanie Windows), ODBC Driver 18 for SQL Server, `sqlcmd`, [uv](https://docs.astral.sh/uv/) (Python 3.14), Node.js 24, klucz API Anthropic.

## Pierwsze uruchomienie (PowerShell, w katalogu repozytorium)

```powershell
# 1. Konfiguracja: uzupełnij ANTHROPIC_API_KEY
Copy-Item .env.example .env

# 2. Baza AdventureWorksPOC z backupu (plik db-backup\AdventureWorks2025.bak)
icacls db-backup\AdventureWorks2025.bak /grant "NT Service\MSSQLSERVER:(R)"
$bak = "$PWD\db-backup\AdventureWorks2025.bak"
sqlcmd -S localhost -E -C -b -f 65001 -i sql\01_restore_database.sql -v BackupFile=`"$bak`"
sqlcmd -S localhost -E -C -b -f 65001 -d AdventureWorksPOC -i sql\02_procedures.sql
sqlcmd -S localhost -E -C -b -f 65001 -d AdventureWorksPOC -i sql\03_app_tables.sql

# 3. Zależności
cd backend; uv sync; cd ..
cd frontend; npm install; npx playwright install chromium; cd ..
```

Reset bazy (np. po testach, które usuwają zamówienia) = te same trzy polecenia `sqlcmd` z kroku 2.

## Uruchomienie aplikacji

Dwa okna PowerShell:

```powershell
# Okno 1 – backend (http://localhost:8000)
cd backend; uv run uvicorn app.api:create_app --factory --port 8000

# Okno 2 – frontend (http://localhost:5173)
cd frontend; npm run dev
```

Otwórz http://localhost:5173. Na start: menu **Przykłady** (gotowe widoki bez agenta) albo czat po prawej, np. „Potrzebuję dwóch list: na górze wszyscy klienci, na dole zamówienia wybranego klienta”.

Agent w konsoli deweloperskiej ADK (bez frontendu): `cd backend; uv run adk web agents` → http://localhost:8000 (zatrzymaj wcześniej backend albo dodaj `--port 8001`).

## Testy

| Co | Polecenie |
|---|---|
| Backend (bez modelu) | `cd backend; uv run pytest` |
| Backend – scenariusze z agentem (kosztuje) | `cd backend; uv run pytest -m llm` |
| Format, lint, typy | `cd backend; uv run ruff format; uv run ruff check; uv run mypy` |
| Frontend e2e (Playwright sam uruchamia backend i frontend) | `cd frontend; npm run test:e2e` |
| Frontend e2e z agentem (kosztuje) | `cd frontend; npm run test:e2e:llm` |
| Build i lint frontendu | `cd frontend; npm run build; npm run lint` |

Testy akcji usuwają prawdziwe zamówienia z `AdventureWorksPOC` – w razie potrzeby zresetuj bazę.
