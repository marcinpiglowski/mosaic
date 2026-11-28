---
title: Plan całości POC Mosaic (etapy 0–7)
date: 2026-11-28
status: w realizacji
---

# Plan całości POC Mosaic

Właściciel zdecydował, że nie przegląda każdego etapu osobno: ten plan obejmuje etapy 0–7 z [`project.md`](../project/project.md), a przegląd właściciela odbywa się raz, na końcu. Każdy etap kończy się sprawdzeniem jego kryterium „gotowe gdy” i commitem na gałęzi `feature/poc-build`; właściciel scala ją po przeglądzie.

## 1. Decyzje projektowe (wynik „brainstormu”)

### 1.1. Definicja widoku

Płaska lista komponentów + osobne drzewo układu. Komponenty odwołują się do siebie tylko przez `id`, nigdy przez wartości z danych.

```json
{
  "title": "Klienci i zamówienia",
  "layout": { "direction": "column", "items": ["customers", "orders"] },
  "components": [
    { "id": "customers", "type": "grid", "title": "Klienci",
      "source": { "name": "app.GetCustomers", "params": {} } },
    { "id": "orders", "type": "grid", "title": "Zamówienia klienta",
      "source": { "name": "app.GetOrdersByCustomer",
                  "params": { "CustomerID": { "from": "customers", "field": "CustomerID" } } },
      "actions": [ { "action": "app.DeleteOrder", "label": "Usuń zamówienie",
                     "params": { "SalesOrderID": { "row": "SalesOrderID" } } } ] }
  ]
}
```

- **Typy komponentów:** `grid` (AG Grid: sortowanie, filtrowanie, zaznaczenie wiersza, menu kontekstowe z akcjami), `chart` (`bar`, `line`, `bar-line`, `pie`), `select` (lista wyboru, np. rok).
- **Układ:** `{direction: "column" | "row", items: [id | układ]}`, zagnieżdżany. Komponent, którego nie ma w układzie, trafia na koniec głównej kolumny – dzięki temu prośba „dodaj pod spodem” nie wymaga od agenta przebudowy układu.
- **Wartość parametru:** stała (`2024`, `null`), powiązanie z zaznaczeniem innego komponentu (`{"from": id, "field": kolumna}`) albo – tylko w akcjach – kolumna klikniętego wiersza (`{"row": kolumna}`).
- **Zaznaczenie** każdego komponentu to jeden wiersz jego źródła: zaznaczony wiersz grida, kliknięty słupek/wycinek wykresu (wiersz kategorii), wybrana pozycja listy. Dzięki temu master-detail i drill-down działają tak samo.
- **Brak zaznaczenia** w komponencie nadrzędnym = komponent zależny pokazuje komunikat „Wybierz … w »…«” zamiast danych. `select` domyślnie wybiera pierwszą pozycję (lata są malejąco, więc najnowszy rok).
- **Wykres:** `category` (kolumna osi X / wycinków) + `series` (`field`, w `bar-line` także `kind: bar | line` i `axis: left | right`). Kołowy: dokładnie jedna seria, maks. 8 wycinków + „Inne”.

### 1.2. Katalog (`backend/catalog/`)

- `components.yaml` – opis biznesowy każdego typu komponentu: kiedy go używać, co jest jego zaznaczeniem. Właściwości (schemat) pochodzą z modeli Pydantic – jedno źródło prawdy.
- `datasources.yaml` – encje i relacje oraz procedury odczytu: opis, parametry (typ, wymagalność, `refers_to: Encja.Pole`), kolumny (typ, etykieta, rola `key | dimension | measure | attribute`, jednostka, czy sumowalna, ziarnistość dat, `refers_to`).
- `actions.yaml` – procedury modyfikujące: typ operacji, parametry, wymagane potwierdzenie i jego treść.
- Relacje opisane przez `refers_to` (np. kolumna `GetCustomers.CustomerID` i parametr `GetOrdersByCustomer.CustomerID` wskazują `Customer.CustomerID`) – z tego agent sam składa master-detail.

### 1.3. Backend (`backend/app/`)

| Plik | Odpowiedzialność |
|---|---|
| `settings.py` | `Settings` (pydantic-settings, `.env` w katalogu głównym, prefiks `MOSAIC_`) |
| `errors.py` | hierarchia wyjątków `MosaicError` |
| `models.py` | definicja widoku (Pydantic) |
| `catalog.py` | modele katalogu, ładowanie YAML, wyszukiwanie |
| `validator.py` | `ViewValidator`: reguły katalogu ponad schematem Pydantic, lista czytelnych błędów |
| `data.py` | `Database`: jedyne miejsce z `pyodbc` – wywołanie procedury z katalogu, health check, zapis widoków |
| `views.py` | `SavedViewRepository` (tabela `app.SavedView`) |
| `agent.py` | `ViewDesignTools` (narzędzia agenta jako metody), budowa `LlmAgent` z `AnthropicLlm` |
| `chat.py` | `ChatService`: `Runner` + `InMemorySessionService`, zamiana zdarzeń ADK na zdarzenia czatu |
| `api.py` | FastAPI: składanie obiektów i cienkie endpointy |

Endpointy: `GET /health`, `GET /catalog`, `GET /data/{source}?param=…`, `POST /actions/{action}`, `POST /chat` (SSE), `GET/POST /views`, `GET/DELETE /views/{id}`.

Frontend woła backend przez proxy Vite (`/api/*` → `http://localhost:8000/*`), więc nie ma konfiguracji CORS.

### 1.4. Agent

- `LlmAgent` z `AnthropicLlm(model=settings.agent_model, client=AsyncAnthropic(api_key=…))` – klucz przekazany jawnie z `Settings`.
- Narzędzia: `list_components`, `search_datasources`, `get_datasource_schema`, `get_current_view`, `apply_view_patch`, `save_view`.
- **Bieżący widok żyje w stanie sesji ADK** (`state["view"]`). Frontend wysyła go z każdą wiadomością (`state_delta`), bo widok mógł zostać otwarty z menu – frontend jest źródłem prawdy o tym, co jest na tablicy.
- `apply_view_patch(title, upsert_components, remove_components, layout)` – scala poprawkę z bieżącym widokiem, waliduje (Pydantic + `ViewValidator`), przy błędach zwraca listę błędów i nie zmienia widoku.
- `save_view(name)` zapisuje bieżący widok (scenariusz F z czatu). To zapis metadanych, nie odczyt danych.
- **Żadne narzędzie nie dostaje `Database` do odczytu danych** – `ViewDesignTools` zależy tylko od katalogu, walidatora i repozytorium widoków. Test to sprawdza.
- Do `adk web`: `backend/agents/mosaic/agent.py` udostępnia `root_agent`.

### 1.5. Czat (SSE)

`POST /chat` z `{session_id, message, view}` zwraca strumień zdarzeń: `text` (fragment odpowiedzi), `tool` (nazwa wywoływanego narzędzia – status w UI), `view` (nowa definicja po udanym `apply_view_patch`), `saved` (po `save_view` – odśwież menu), `error`, `done`. Frontend czyta strumień przez `fetch` (EventSource obsługuje tylko GET).

### 1.6. Frontend

- `App.tsx`: `AppShell` – nagłówek (logo, menu „Widoki” z zapisanymi widokami, „Przykłady”, „Nowy widok”, „Zapisz widok”), tablica (`ViewRenderer`), panel czatu po prawej.
- `renderer/ViewRenderer.tsx` – trzyma zaznaczenia komponentów, rozwiązuje parametry, rysuje układ; `renderer/params.ts` – rozwiązywanie powiązań.
- `components/`: `GridBlock`, `ChartBlock`, `SelectBlock`, `BlockFrame` (tytuł, ładowanie, błąd, pusty stan), `RowContextMenu`, `useSourceData` (pobieranie danych).
- AG Grid Community nie ma menu kontekstowego (to funkcja Enterprise) – własne małe menu na zdarzeniu `cellContextMenu`.
- Wykresy ECharts z rendererem SVG (klikalne elementy, łatwiejsze testy).
- Przykładowe definicje w `frontend/src/examples/*.json`; backend ma test, że każdy przykład przechodzi walidator.

### 1.7. Procedury (`sql/02_procedures.sql`)

Zgodnie z sekcją 7 `project.md`. Ustalenia:
- Typ klienta po polsku (`Osoba` / `Sklep`), status zamówienia jako tekst (słownik AdventureWorks).
- `GetSalesByMonth`: przychód = suma `LineTotal`, koszt = `OrderQty × Product.StandardCost`, marża i marża % (niesumowalna), nazwa miesiąca po polsku.
- `DeleteOrder`: transakcja, `SET XACT_ABORT ON`, zwraca liczbę usuniętych nagłówków.
- Skrypty są idempotentne (`CREATE OR ALTER`, `IF OBJECT_ID … IS NULL`), więc można je uruchomić ponownie po resecie bazy.

## 2. Etapy i kryteria

| Etap | Zakres | Gotowe gdy (sprawdzenie) |
|---|---|---|
| 0 | `Settings`, `/health`, proxy Vite, `AppShell` z menu, pustą tablicą i panelem czatu, pierwszy test Playwright | `/health` zwraca OK z bazy; test Playwright „układ się otwiera” przechodzi |
| 1 | procedury, katalog YAML, `/data/{source}`, `/catalog` | test dymny każdej procedury przez `/data/...` przechodzi |
| 2 | modele widoku (Py + TS), walidator, renderer, gridy, wykresy, select, powiązania, przykłady | Playwright: master-detail (klienci → zamówienia → pozycje) i dashboard (rok → wykresy → drill-down do produktów) |
| 3 | narzędzia agenta, `LlmAgent`, `adk web` | testy `llm`: scenariusze A, B, D, E, G dają poprawne definicje |
| 4 | `ChatService`, `/chat` SSE, panel czatu | test Playwright `@llm`: scenariusze A i B z aplikacji |
| 5 | akcja `DeleteOrder`, menu kontekstowe, potwierdzenie, odświeżenie | Playwright: zamówienie znika z grida; pytest: znika z bazy; test `llm` scenariusza C |
| 6 | `app.SavedView`, `/views`, „Zapisz widok”, menu, `save_view` | Playwright: zapisany widok otwiera się z menu po odświeżeniu; test `llm` scenariusza F |
| 7 | przejście scenariuszy A–G, poprawki instrukcji i katalogu, komunikaty | wszystkie testy (także `llm`) przechodzą; przegląd kodu; wnioski w `docs/solutions/` |

## 3. Testy

- `uv run pytest` – katalog, walidator, narzędzia agenta (bez danych z bazy), API na prawdziwej bazie (`/health`, `/data`, `/actions`, `/views`).
- `uv run pytest -m llm` – scenariusze przez prawdziwego agenta, sprawdzana struktura wyniku.
- `npm run test:e2e` – Playwright uruchamia backend (port 8000) i frontend (5173), testy na przykładach JSON.
- `npm run test:e2e:llm` – scenariusze przez czat w aplikacji.

Testy usuwania kasują prawdziwe zamówienia z `AdventureWorksPOC` – po testach można zresetować bazę (`sql/01_restore_database.sql`, potem `02_procedures.sql` i `03_app_tables.sql`).

## 4. Poza planem

Zgodnie z `CLAUDE.md`: bez zabezpieczeń przed prompt injection, audytu, limitów tokenów, logowania, uprawnień, wydajności, a11y, i18n, wersjonowania.
