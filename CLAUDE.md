# Mosaic – instrukcje dla Claude Code

Mosaic to POC aplikacji, w której użytkownik opisuje w czacie, jakiego okna roboczego potrzebuje, a agent LLM składa je z gotowych klocków (gridy, wykresy, akcje) działających na danych z procedur SQL. Widok można zapisać i otworzyć z menu.

- Plan, zakres, etapy, scenariusze demo: **`docs\project\project.md`** (czytaj przed każdym etapem).
- Architektura i decyzje projektowe: **`docs\project\architecture.md`**.
- Standardy kodu: **`docs\standards\`** – [`python.md`](docs/standards/python.md) (backend), [`frontend.md`](docs/standards/frontend.md).

## Język
- Rozmowa, komentarze i docstringi w kodzie (dla właściciela), dokumentacja: po polsku. Dotyczy też dokumentów tworzonych przez skille Compound Engineering (`docs/brainstorms/`, `docs/plans/`, `docs/solutions/`), nawet jeśli skill domyślnie pisze po angielsku.
- Nazwy w kodzie (zmienne, funkcje, pliki, API, `data-testid`): po angielsku.
- Po angielsku także: komunikaty wyjątków i logów, nazwy testów, commity, instrukcja systemowa agenta i opisy jego narzędzi.

## Zasady nadrzędne
1. **LLM nie pisze kodu ani SQL w runtime.** Agent tworzy tylko deklaratywną definicję widoku z klocków zarejestrowanych w katalogu. Definicję uruchamia deterministyczny renderer.
2. **Agent widzi tylko metadane, nigdy danych.** Żadne narzędzie agenta nie wykonuje procedur ani nie zwraca wierszy z bazy. Dane pobiera frontend z `/data/{source}`. Błędy z bazy przekazywane agentowi tylko jako kod/kategoria.
3. **Dane tylko przez procedury z katalogu** (schemat `app` w bazie `AdventureWorksPOC`). Endpointy przyjmują wyłącznie źródła i parametry zadeklarowane w katalogu – nigdy SQL z zewnątrz.
4. **Prostota ponad uniwersalność.** Najprostsze rozwiązanie, które działa; bez abstrakcji i infrastruktury „na zapas”. Każdy etap kończy się czymś, co można zobaczyć i kliknąć.

## Poza zakresem – nie proponuj, nie implementuj, ignoruj w code review
Ochrona przed prompt injection i utwardzanie agenta, logi audytowe, rozliczanie/limity tokenów, logowanie użytkowników, wielu użytkowników, role i uprawnienia, wdrożenie, wydajność i duże wolumeny, a11y, i18n, wersjonowanie widoków, udostępnianie. Jeśli coś z tej listy wydaje się naprawdę blokujące, zgłoś to jednym zdaniem, nie naprawiaj.

## Proces (plugin Compound Engineering)
Dla każdego etapu z `docs\project\project.md` (sekcja 5): `/ce-brainstorm Etap N z docs/project/project.md` → `/ce-plan` → `/ce-work` → `/ce-code-review` → przegląd właściciela → `/ce-compound`. Po przeglądzie właściciela dopisz wnioski do „Dziennika przeglądów” (sekcja 10 w `docs\project\project.md`). `ce-code-review` nie wysyła kodu do modeli innych dostawców (`cross_model_review_mode: off` w `.compound-engineering/config.yaml`). Nie commitujemy bez prośby właściciela.

## Właściciel
Zna Pythona, **nie zna frontendu**. Kod frontendu: prosty, popularne wzorce, krótkie komentarze po polsku wyjaśniające, co robi dany fragment. Przy instrukcjach podawaj gotowe komendy dla Windows (PowerShell).

## Stos
- Baza: lokalny SQL Server, `AdventureWorksPOC` (kopia pełnej AdventureWorks2025: schematy `Sales`, `Person`, `Production`). Procedury i tabele POC w schemacie `app`. Reset bazy = odtworzenie backupu z Overwrite (robi właściciel).
- Backend: Python, FastAPI, Pydantic, `pyodbc` (ODBC Driver 18 for SQL Server).
- Agent: Google ADK, `LlmAgent` z `AnthropicLlm(model="claude-sonnet-5-5")` – **nie** goły napis `"claude-..."` (ten kieruje do Vertex AI). Sesje: `Runner` + `InMemorySessionService`. Testy agenta najpierw w `adk web`.
- Frontend: React + TypeScript + Vite, Mantine (AppShell), AG Grid Community, Apache ECharts (własna obudowa `EChart.tsx` – `echarts-for-react` nie przekazywał kliknięć przy ECharts 6 / React 19).
- Komunikacja: REST + SSE dla czatu.
- Testy: `pytest` (backend), Playwright (frontend e2e). Testy z prawdziwym agentem oznaczone `@llm`, uruchamiane tylko ręcznie. Komponenty mają atrybuty `data-testid`.

## Polecenia (PowerShell)
| Co | Gdzie | Polecenie |
|---|---|---|
| Środowisko backendu | `backend\` | `uv sync` |
| Testy backendu | `backend\` | `uv run pytest` (z modelem: `uv run pytest -m llm`) |
| Format, lint, typy | `backend\` | `uv run ruff format; uv run ruff check --fix; uv run mypy` |
| Zależności frontendu | `frontend\` | `npm install` |
| Frontend (dev) | `frontend\` | `npm run dev` → http://localhost:5173 |
| Build i lint frontendu | `frontend\` | `npm run build; npm run lint` |
| Testy e2e | `frontend\` | `npm run test:e2e` (z agentem: `npm run test:e2e:llm`) |
| Backend (dev) | `backend\` | `uv run uvicorn app.api:create_app --factory --port 8000` |
| Agent w `adk web` | `backend\` | `uv run adk web agents --port 8001` |
| Reset bazy | katalog główny | `README.md` → „Pierwsze uruchomienie”, krok 2 (`sql\01…03`, zawsze `sqlcmd -f 65001`) |

Python 3.14 (`backend\.python-version`); zależności tylko przez `uv add` / `uv add --dev`, nigdy `pip install`. Pakiety npm przez `npm install`. API Google ADK sprawdzamy w zainstalowanym pakiecie (`backend\.venv\Lib\site-packages\google\adk\`), nie z pamięci.

## Sekrety
Connection string i `ANTHROPIC_API_KEY` tylko w `.env` (w `.gitignore`); w repo `.env.example`. Nie czytaj i nie wypisuj zawartości `.env`.