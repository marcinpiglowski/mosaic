# Mosaic – plan POC-a („POC dla POC-a”)

> Dokument roboczy do przygotowania i prowadzenia projektu. Czytany przez człowieka i przez Claude (Claude Code) przy implementacji.

## 1. Cel

Pokazać **wartość biznesową** pomysłu: użytkownik opisuje w czacie, jakiego okna roboczego potrzebuje, a aplikacja składa je z gotowych klocków (gridy, wykresy, akcje), działające na prawdziwych danych. Widok można zapisać i otworzyć z menu.

**POC jest udany, jeśli** da się przejść scenariusze demo z sekcji 6 od pustej tablicy do zapisanego widoku w menu, bez dotykania kodu.

## 2. Zakres

### W zakresie
- Czat z agentem LLM (Google ADK + Claude przez API Anthropic).
- Katalog klocków: grid, wykresy (słupkowy, liniowy, słupkowo-liniowy, kołowy), układy, źródła danych i akcje oparte na procedurach SQL.
- Generowanie i poprawianie definicji widoku przez agenta (kolejne prośby zmieniają istniejący widok).
- Podgląd na prawdziwych danych, powiązania master-detail (zaznaczenie w gridzie lub kliknięcie w wykres filtruje inny komponent).
- Jedna akcja modyfikująca: usunięcie zamówienia z potwierdzeniem.
- Zapis widoku i dodanie go do górnego menu.

### Poza zakresem (świadomie)
- Ochrona przed prompt injection i inne utwardzanie agenta.
- Logi audytowe („kto o co poprosił”).
- Rozliczanie i limity tokenów.
- Logowanie, wielu użytkowników, role i uprawnienia (POC działa dla jednego użytkownika).
- Udostępnianie widoków, szablony, wersjonowanie, edycja myszką.
- Wdrożenie, wydajność, obsługa dużych wolumenów, dostępność (a11y), wielojęzyczność.
- Rozbudowane testy – tylko testy dymne i walidacji (sekcja 8).

### Zasada, która zostaje mimo uproszczeń
**Agent widzi tylko metadane (strukturę procedur), nigdy danych.** Narzędzia agenta nie wykonują procedur; dane pobiera frontend z osobnego endpointu. To tanie w realizacji i jest częścią pomysłu, który pokazujemy.

## 3. Sposób pracy

Bez rozbudowanego procesu. Pracujemy w Claude Code z pluginem **Compound Engineering** (Every). Ten plik to mapa drogowa; szczegóły każdego etapu powstają w artefaktach pluginu (`docs/brainstorms/`, `docs/plans/`, `docs/solutions/`).

Każdy etap z sekcji 5 przechodzi tę samą pętlę:

| Krok | Komenda | Co robimy |
|---|---|---|
| 1. Brainstorming | `/ce-brainstorm Etap N z docs/project/project.md` | co etap ma pokazać, jakie są opcje |
| 2. Plan | `/ce-plan` | zadania i kryterium „gotowe gdy” z sekcji 5 |
| 3. Implementacja | `/ce-work` | najprostsze rozwiązanie, które działa |
| 4. Testy | w ramach `/ce-work` | testy z sekcji 8, w tym Playwright |
| 5. Przegląd kodu | `/ce-code-review` (opcjonalnie `/ce-simplify-code`) | tylko poprawność i prostota – patrz niżej |
| 6. Przegląd właściciela | ręcznie | co działa, co dodać; wnioski do sekcji 10 |
| 7. Utrwalenie wiedzy | `/ce-compound` | lekcje do `docs/solutions/` |

Przy przeglądach kodu ignorujemy uwagi dotyczące tematów z listy „Poza zakresem” (bezpieczeństwo, audyt, wydajność itd.) – ta zasada trafia też do `CLAUDE.md` repozytorium.

Zasady implementacji:
- Prostota ponad uniwersalność: bez dodatkowej infrastruktury, bez abstrakcji „na zapas”.
- Każdy etap kończy się czymś, co można zobaczyć i kliknąć.
- Sekrety (connection string, klucz API) tylko w `.env`, plik w `.gitignore`.
- Właściciel zna Pythona, nie zna frontendu – kod frontendu ma być prosty i opisany komentarzami.

## 4. Środowisko i stos

| Element | Wybór |
|---|---|
| System | Windows, lokalnie |
| Baza | Lokalny SQL Server, baza **AdventureWorksPOC** (kopia AdventureWorks2025 odtworzona z backupu; pełna wersja: schematy `Sales`, `Person`, `Production`) |
| Procedury POC | schemat `app` w AdventureWorksPOC |
| Reset bazy | ponowne odtworzenie backupu z opcją Overwrite (`sql/01_restore_database.sql`) |
| Backend | Python, FastAPI, Pydantic, `pyodbc` (ODBC Driver 18) |
| Agent | Google ADK, `LlmAgent` z `AnthropicLlm(model="claude-sonnet-5-5")`, `ANTHROPIC_API_KEY` w `.env`; sesje: `Runner` + `InMemorySessionService` |
| Frontend | React + TypeScript + Vite, Mantine (AppShell: menu u góry, czat z boku), AG Grid Community, Apache ECharts (własna cienka obudowa `EChart.tsx`) |
| Komunikacja | REST + SSE (strumień odpowiedzi czatu) |
| Testy | `pytest` (backend), **Playwright** (frontend, end-to-end) |
| Proces | Claude Code + plugin Compound Engineering |
| Zapis widoków | tabela `app.SavedView` w AdventureWorksPOC |

Uwaga ADK: w Pythonie goły napis `model="claude-..."` kieruje do Vertex AI – trzeba przekazać instancję `AnthropicLlm`.

Struktura repozytorium:
```
backend/
  pyproject.toml      # uv, Python 3.14
  catalog/            # components.yaml, datasources.yaml, actions.yaml
  agents/mosaic/      # root_agent dla `adk web`
  app/
    settings.py       # konfiguracja z .env
    errors.py         # wyjątki aplikacji
    models.py         # Pydantic: ViewDefinition i elementy, ViewPatch
    catalog.py        # ładowanie i wyszukiwanie w katalogu
    validator.py      # reguły katalogu dla definicji widoku
    data.py           # wywołanie procedury z katalogu (jedyny moduł z pyodbc)
    views.py          # zapisane widoki (app.SavedView)
    agent.py          # ADK LlmAgent + narzędzia
    chat.py           # sesje ADK i zdarzenia czatu (SSE)
    bootstrap.py      # składanie obiektów (API i adk web)
    api.py            # FastAPI
  tests/
sql/
  01_restore_database.sql
  02_procedures.sql
  03_app_tables.sql
frontend/
  src/
    renderer/         # ViewRenderer: typ komponentu → komponent React
    components/       # GridBlock, ChartBlock, ...
    chat/
  e2e/                # testy Playwright
docs/
  project/            # plan (ten plik) i architektura
  standards/          # standardy kodu: python.md, frontend.md
db-backup/            # AdventureWorks2025.bak (poza gitem)
.env.example
```

## 5. Etapy

### Etap 0 – Szkielet
- Repozytorium, `.env.example`, `.gitignore`, `CLAUDE.md` (kontekst, zasady z sekcji 2–3).
- Instalacja pluginu Compound Engineering w Claude Code.
- Playwright zainstalowany, jeden test „strona się otwiera”.
- Backend FastAPI z endpointem `/health`, który łączy się z AdventureWorksPOC.
- Pusty frontend: AppShell z menu u góry, pustą tablicą i panelem czatu (bez logiki).

**Gotowe gdy:** `/health` zwraca OK z bazy, frontend pokazuje układ ekranu, test Playwright przechodzi.

### Etap 1 – Procedury i katalog
- Procedury w `sql/02_procedures.sql` (sekcja 7).
- Katalog YAML: opis biznesowy, parametry, kolumny wyniku z rolą (wymiar/miara), jednostką, informacją, czy miarę można sumować; relacje między encjami.
- Endpoint `/data/{source}` – wywołuje tylko źródła z katalogu, tylko z zadeklarowanymi parametrami.

**Gotowe gdy:** każda procedura zwraca dane przez `/data/...`, test dymny przechodzi.

### Etap 2 – Renderer bez agenta (pierwsza widoczna wartość)
- Model definicji widoku (Pydantic) + jego odpowiednik w TypeScript.
- `ViewRenderer` składa ekran z definicji: układy, GridBlock (AG Grid: sortowanie, filtrowanie, zaznaczanie), ChartBlock (ECharts: 4 typy).
- Powiązania: zaznaczenie w komponencie A → parametr źródła komponentu B.
- 2–3 ręcznie napisane definicje w plikach JSON jako przykłady.

**Gotowe gdy:** ręczna definicja master-detail (klienci → zamówienia → pozycje) i dashboard sprzedaży działają w przeglądarce.

### Etap 3 – Agent
- `LlmAgent` w ADK z instrukcją systemową i narzędziami: `list_components`, `search_datasources`, `get_datasource_schema`, `get_current_view`, `apply_view_patch`.
- `apply_view_patch` waliduje definicję (Pydantic + reguły katalogu) i zwraca błędy agentowi.
- Testowanie najpierw w `adk web`.

**Gotowe gdy:** w `adk web` prośby ze scenariuszy demo dają poprawne definicje widoku.

### Etap 4 – Czat w aplikacji
- Endpoint `/chat` (SSE), panel czatu na frontendzie.
- Po każdej zmianie definicji tablica od razu się przerysowuje.
- Kolejne prośby modyfikują bieżący widok.

**Gotowe gdy:** scenariusze A i B z sekcji 6 da się przejść z poziomu aplikacji.

### Etap 5 – Akcja usuwania
- Akcja `DeleteOrder` w katalogu, menu kontekstowe w gridzie, okno potwierdzenia, odświeżenie danych po wykonaniu.

**Gotowe gdy:** scenariusz C działa, zamówienie znika z grida i z bazy.

### Etap 6 – Zapis i menu
- Tabela `app.SavedView` (`sql/03_app_tables.sql`), endpointy `/views` (lista, zapis, odczyt).
- Przycisk „Zapisz widok” z nazwą, wpis w górnym menu, otwieranie zapisanego widoku.

**Gotowe gdy:** zapisany widok otwiera się z menu po odświeżeniu strony.

### Etap 7 – Szlif pod demo
- Przejście wszystkich scenariuszy, poprawki instrukcji agenta i opisów w katalogu.
- Czytelne komunikaty: brak danych, brak klocka („tego nie umiem jeszcze zrobić”).

**Gotowe gdy:** właściciel przechodzi scenariusze demo bez pomocy.

## 6. Scenariusze demo (kryteria akceptacji)

- **A. Master-detail:** „Potrzebuję dwóch list: na górze wszyscy klienci, na dole zamówienia wybranego klienta. Chcę sortować i filtrować.” → dwa gridy z powiązaniem.
- **B. Iteracja:** „Dodaj pod spodem pozycje zaznaczonego zamówienia z nazwą produktu.” → trzeci grid, istniejące komponenty bez zmian.
- **C. Akcja:** „Chcę móc usuwać zamówienia.” → menu kontekstowe „Usuń zamówienie” z potwierdzeniem.
- **D. Wykresy:** „Pokaż sprzedaż miesięczną w wybranym roku jako słupki z linią marży, a obok udział kategorii produktów na wykresie kołowym.” → combo z dwiema osiami + kołowy.
- **E. Drill-down:** „Po kliknięciu kategorii na wykresie pokaż produkty z tej kategorii.” → wykres jako master dla grida.
- **F. Zapis:** „Zapisz to jako »Sprzedaż roczna«.” → wpis w menu.
- **G. Brak klocka:** prośba o coś spoza katalogu (np. mapa) → agent uczciwie mówi, czego nie ma.

Płachty danych i filtry w pamięci (gałąź `feature/data-sheets`, plan: `docs/plans/2026-11-28-plachty-danych.md`):
- **H. Zamówienia roku:** „Potrzebuję widoku master-detail: na górze combobox z latami, pod nim zamówienia z wybranego roku, a na dole pozycje klikniętego zamówienia.” → select z latami, zamówienia z płachty `GetOrdersSheet` z filtrem `OrderYear`, pozycje z `GetOrderLines`.
- **I. Produkt → zamówienia:** „Pokaż listę produktów, a pod nią zamówienia, na których występuje zaznaczony produkt.” → produkty, pod nimi płachta `GetOrderLinesSheet` z filtrem `ProductID`.
- **J. Filtr stały, dedykowane przed płachtą:** „Pokaż klientów z Francji, a pod spodem zamówienia zaznaczonego klienta.” → klienci z filtrem kraju (`CountryName` albo `CountryCode`), zamówienia z dedykowanej `GetOrdersByCustomer`.

Agregacja w backendzie (gałąź `feature/aggregation`, plan: `docs/plans/2026-11-28-agregacja.md`):
- **K. Sprzedaż per kraj (agregacja):** „Potrzebuję raport, gdzie będę widzieć, jaka jest sprzedaż w każdym kraju.” → płachta zamówień zgrupowana po `CountryName` z sumą `SubTotal` (grid i/lub wykres), ze wszystkich lat.
- **L. Min/max:** „Pokaż dla każdego klienta liczbę zamówień oraz datę pierwszego i ostatniego zamówienia.” → grupowanie po kliencie, `count`, `min`/`max` z `OrderDate`.
- **M. Brak funkcji:** „Dodaj średnią wartość zamówienia w każdym kraju.” → agent mówi, że średniej nie ma.

## 7. Procedury (pełna AdventureWorks, schemat `app`)

| Procedura | Opis | Uwagi |
|---|---|---|
| `app.GetCustomers` | Klienci z gotową nazwą, typem (osoba/sklep), terytorium | nazwa z `Person.Person` lub `Sales.Store`; ok. 19 tys. wierszy |
| `app.GetOrdersByCustomer @CustomerID` | Zamówienia klienta | `Sales.SalesOrderHeader` |
| `app.GetOrderLines @SalesOrderID` | Pozycje zamówienia z nazwą produktu | `Sales.SalesOrderDetail` + `Production.Product` |
| `app.GetProducts @CategoryID = NULL` | Produkty, opcjonalnie z kategorii | przez `ProductSubcategory` → `ProductCategory` |
| `app.GetSalesByMonth @Year` | Sprzedaż i marża per miesiąc (zagregowane) | dla wykresu słupkowo-liniowego |
| `app.GetSalesByCategory @Year` | Sprzedaż per kategoria (zagregowane) | dla wykresu słupkowego i kołowego |
| `app.GetOrderYears` | Lata, w których są zamówienia | do wyboru roku (combobox) |
| `app.DeleteOrder @SalesOrderID` | Usuwa zamówienie w transakcji | najpierw `Sales.SalesOrderHeaderSalesReason` i `Sales.SalesOrderDetail`, potem nagłówek |
| `app.GetOrdersSheet` | Płachta: wszystkie zamówienia z klientem, rokiem, terytorium | ok. 31 tys. wierszy; filtry w pamięci backendu |
| `app.GetOrderLinesSheet` | Płachta: wszystkie pozycje z produktem, kategorią, zamówieniem, klientem | ok. 121 tys. wierszy; filtry w pamięci backendu |

Agregacje ze wskaźnikami (np. marża %) robią dedykowane procedury. Proste raporty zbiorcze (`sum`, `count`, `min`, `max` w grupach) liczy backend z płacht – patrz „Agregacja” niżej.

**Płachty i filtry.** Zamiast dokładać procedurę dla każdego powiązania używanego w jednym widoku, płachta zwraca całą encję, a filtry z katalogu (`filter: true`) zawężają wiersze w pamięci backendu (równość, można łączyć). Filtry ma też `GetCustomers` (terytorium, kraj, typ) i `GetProducts` (podkategoria, kolor). Dedykowana procedura ma pierwszeństwo przed płachtą. Odpowiedź `/data` ma limit 20 000 wierszy (`MOSAIC_MAX_ROWS`); grid pokazuje wtedy „pokazano X z Y wierszy”. Szczegóły: `docs/brainstorms/2026-11-28-plachty-danych.md`.

**Agregacja.** Komponent może zgrupować wiersze źródła (`source.aggregate`) i policzyć w każdej grupie `sum` (tylko miary `summable`), `count`, `min` i `max` (liczby, daty). Backend liczy ją po filtrach, z całej płachty (limit wierszy dotyczy wyniku). Kolumny wyniku: grupowania, `sum` → nazwa pola, `count` → `RowCount` (etykieta z `count_label` źródła), `min`/`max` → `Min<Pole>`/`Max<Pole>`. Bez średnich, wskaźników i wyrażeń. Szczegóły: `docs/plans/2026-11-28-agregacja.md`.

## 8. Testy (minimum)

Backend (`pytest`):
- Test dymny każdej procedury przez `/data/...` (zwraca wiersze, kolumny zgodne z katalogiem).
- Testy walidatora: poprawna definicja przechodzi, błędna (nieznane źródło, zły parametr, zła kolumna) zwraca zrozumiały błąd.
- Test, że żadne narzędzie agenta nie zwraca danych z bazy.

Frontend (**Playwright**, testy end-to-end w przeglądarce):
- **Deterministyczne (zawsze uruchamiane):** renderer na stałych definicjach JSON z etapu 2 – gridy się ładują, sortowanie i filtrowanie działa, zaznaczenie wiersza odświeża powiązany grid, kliknięcie w wykres filtruje grid, usuwanie z potwierdzeniem, zapis widoku i otwarcie z menu.
- **Z agentem (oznaczone `@llm`, uruchamiane ręcznie):** scenariusze z sekcji 6 przez czat. Sprawdzają strukturę wyniku (np. „są dwa gridy i powiązanie”), nie dokładny wygląd, bo odpowiedzi modelu nie są w 100% powtarzalne, a każde uruchomienie kosztuje.
- Playwright służy też Claude Code do samodzielnego sprawdzania UI w trakcie `/ce-work` (zrzuty ekranu, klikanie).

Do testów Playwright komponenty dostają stabilne atrybuty `data-testid`.

## 9. Otwarte decyzje

- Czy agent może dostać liczbę wierszy z podglądu (żeby odróżnić pusty wynik od błędu)? Domyślnie: nie, tylko status.
- Model: Claude Sonnet 5.5 na start; ewentualnie porównać z Haiku 5.5 (szybkość, koszt).
- Dokładny kształt definicji widoku – ustalany w etapie 2.

## 10. Dziennik przeglądów

| Data | Etap | Co działa | Co dodać / zmienić |
|---|---|---|---|
| | | | |
