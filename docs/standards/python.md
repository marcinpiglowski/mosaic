# Backend (Python): obiektowo, czysto, prosto

## 1. Język w kodzie

- Nazwy (moduły, klasy, funkcje, zmienne, pola modeli, endpointy): po angielsku.
- Komentarze i docstringi: po polsku – czyta je właściciel.
- Po angielsku: komunikaty wyjątków i logów, nazwy testów, commity, instrukcja systemowa agenta i opisy narzędzi agenta (czyta je model). Opisy biznesowe w katalogu YAML – po polsku, jeśli rozmowa z użytkownikiem jest po polsku; decyzja w etapie 1.

## 2. Struktura

Układ katalogów jest w `project.md` (sekcja 4): płaski pakiet `backend/app/` z plikami według odpowiedzialności (`models.py`, `catalog.py`, `agent.py`, `data.py`, `api.py`). Nie wprowadzamy osobnych warstw controller/service/repository w osobnych pakietach – w POC to byłaby infrastruktura na zapas. Zostaje sama zasada kierunku zależności:

- `api.py` (endpointy FastAPI) i narzędzia agenta są **cienkie**: przyjmują wejście, wołają klasę z logiką, zamieniają błąd na odpowiedź HTTP albo komunikat dla modelu.
- Logika (walidacja definicji widoku, wyszukiwanie w katalogu) żyje w klasach, które nie znają FastAPI ani ADK – dzięki temu testujemy je bez serwera i bez modelu.
- Dostęp do bazy jest w jednym miejscu (`data.py`); nic poza nim nie importuje `pyodbc`.
- Obiekty składamy w jednym miejscu (fabryka aplikacji FastAPI / `lifespan`). Konfigurację (`Settings`) wczytujemy raz i przekazujemy dalej.

Gdy plik urośnie, zamieniamy go na pakiet (`catalog/`) bez zmiany zasad. Nowy plik lub moduł powstaje dopiero w etapie, który go potrzebuje.

## 3. Obiektowość

- **Jedna klasa, jedna odpowiedzialność.** `Catalog` ładuje i przeszukuje katalog, ale nie woła bazy.
- **Zależności przez konstruktor.** Klasa nie tworzy sama połączeń z bazą ani klienta modelu – dostaje je w `__init__`. W testach podstawiamy atrapy bez patchowania.
- **Interfejs jako `typing.Protocol`** tylko tam, gdzie w testach podstawiamy atrapę (np. wykonawca procedur w testach walidatora). Bez interfejsów „na zapas”.
- **Kompozycja zamiast dziedziczenia.** Wyjątek: klasy bazowe narzucone przez bibliotekę (Pydantic `BaseModel`, `BaseSettings`).
- **Niemutowalne modele danych.** Definicja widoku, elementy katalogu, konfiguracja: Pydantic z `frozen=True`. Zmiana = nowy obiekt.
- **Brak stanu globalnego.** Żadnych modułowych singletonów z połączeniem do bazy czy agentem.
- **Funkcje modułowe** tylko tam, gdzie kształt narzuca biblioteka (endpointy FastAPI, narzędzia ADK, punkt wejścia) albo gdy żadna klasa nie jest właścicielem pojęcia. Logika, którą woła jedna klasa, to jej metoda.

```python
class Catalog:
    """Katalog klocków: komponenty, źródła danych i akcje wczytane z YAML."""

    def __init__(self, datasources: list[DataSource]) -> None:
        self._datasources = {source.name: source for source in datasources}

    def get_datasource(self, name: str) -> DataSource: ...
```

## 4. Czysty kod

- **Nazwy mówią, co rzecz robi.** Metody to czasowniki (`load`, `validate`, `call`), fabryki to `from_…` (`Catalog.from_directory`), klasy to rzeczowniki. Wartości logiczne: `is_`, `has_`, `can_`.
- **Małe funkcje na jednym poziomie abstrakcji.** Sekcje oddzielone komentarzami to kandydaci na osobne metody.
- **Mało argumentów.** Więcej niż 3–4 to sygnał, że brakuje modelu Pydantic.
- **Wczesny powrót zamiast zagnieżdżeń.**
- **Brak magicznych wartości.** Nazwa modelu, connection string, limity: w `Settings` albo stałych z nazwą.
- **Komentarze wyjaśniają „dlaczego”, nie „co”.** Docstring publicznej klasy lub metody: jedno zdanie o odpowiedzialności.
- **Bez martwego kodu** i bez parametrów „na przyszłość”.

## 5. DRY, ale rozsądnie

- **Jedno źródło prawdy.** Kształt definicji widoku żyje w modelach Pydantic (`models.py`); z nich powstaje walidacja i JSON Schema. Typy TypeScript na frontendzie są jego odpowiednikiem – przy zmianie modelu zmieniamy oba w tym samym kroku.
- **Katalog w YAML jest jedynym opisem procedur.** Nie powtarzamy listy parametrów ani kolumn w kodzie Pythona.
- **Instrukcja agenta w jednym miejscu** (stała w module agenta), opisy narzędzi w docstringach narzędzi.
- **Reguła trzech.** Przy trzecim podobnym fragmencie wydzielamy wspólny kod, nie wcześniej.

## 6. Typowanie

- Pełne type hints w sygnaturach. Kod przechodzi `mypy --strict`.
- Składnia Pythona 3.14: `list[str]`, `X | None`, `type Alias = ...`, generyki PEP 695, `@override`. Adnotacje są wyliczane leniwie (PEP 649) – bez `from __future__ import annotations` i bez typów w cudzysłowach.
- Bez `Any` i `dict[str, Any]` w logice. Dane z zewnątrz (YAML katalogu, żądanie HTTP, odpowiedź modelu) zamieniamy na modele Pydantic na granicy. Wyjątek: wiersze z procedur (`/data/{source}`) – przechodzą przez backend bez znajomości kolumn, więc to `list[dict[str, object]]`.
- Kwoty z bazy (`money`, `decimal`) jako `Decimal`; do JSON-a serializujemy jako liczbę.

## 7. Błędy

- Własna klasa bazowa wyjątków i kilka podklas według przyczyny (np. nieznane źródło, zły parametr, błąd bazy).
- Komunikat ma pozwolić się poprawić: błąd walidacji wraca do agenta („unknown column `Revenu` in source `app.GetSalesByMonth`; available: …”).
- **Błędy z bazy do agenta trafiają tylko jako kod/kategoria** (zasada z `CLAUDE.md`) – treść błędu SQL może zawierać wartości z danych.
- `except Exception` tylko w cienkiej warstwie (endpoint, narzędzie agenta). Nie połykamy wyjątków; przy przepakowaniu `raise ... from exc`.

## 8. Testy

- Logika deterministyczna (walidator definicji, katalog) ma testy jednostkowe bez bazy i bez modelu.
- Testy dymne procedur przez `/data/...` działają na prawdziwej bazie `AdventureWorksPOC`.
- Testy z prawdziwym modelem mają marker `llm` i nie działają w domyślnym przebiegu.
- Nazwy testów opisują zachowanie: `test_view_with_unknown_source_is_rejected`.
- Struktura `backend/tests/` odzwierciedla pliki w `backend/app/`.

## 9. Narzędzia

Wszystkie polecenia uruchamiamy w katalogu `backend\`.

| Cel | Narzędzie | Uruchomienie |
|-----|-----------|--------------|
| Wersja Pythona | 3.14 (`.python-version`) | `uv python pin 3.14` |
| Zależności i środowisko | uv | `uv sync`, `uv add <pakiet>`, `uv add --dev <pakiet>`, `uv remove <pakiet>` |
| Formatowanie i lint | ruff | `uv run ruff format`, `uv run ruff check --fix` |
| Typy | mypy (strict, wtyczka Pydantic) | `uv run mypy` |
| Testy | pytest | `uv run pytest` (bez `llm`), `uv run pytest -m llm` (z modelem, kosztuje) |

- Nie używamy `pip install` ani ręcznych virtualenvów. `pyproject.toml` i `uv.lock` są w repozytorium.
- Konfiguracja narzędzi tylko w `pyproject.toml`.
- Przed commitem kod przechodzi `ruff format`, `ruff check`, `mypy` i `pytest`.
- Nie wyłączamy reguł w kodzie (`# noqa`, `# type: ignore`) bez komentarza, dlaczego.
- Konfiguracja: `pydantic-settings`, zmienne z prefiksem `MOSAIC_` w `.env` (wzór: `.env.example`), klucz w standardowej zmiennej `ANTHROPIC_API_KEY`.
