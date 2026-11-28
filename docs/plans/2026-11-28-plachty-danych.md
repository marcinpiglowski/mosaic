# Plan: płachty danych i filtry w pamięci

**Gałąź:** `feature/data-sheets` · **Ustalenia:** [`docs/brainstorms/2026-11-28-plachty-danych.md`](../brainstorms/2026-11-28-plachty-danych.md)
**Status:** zrealizowany – czeka na przegląd właściciela

## Nowe scenariusze demo
- **H. Zamówienia roku:** „Potrzebuję widoku master-detail: na górze combobox z latami, pod
  nim zamówienia z wybranego roku, a na dole pozycje klikniętego zamówienia.” → select z
  `GetOrderYears`, grid `GetOrdersSheet` z filtrem `OrderYear`, grid `GetOrderLines`
  (dedykowana procedura dla pozycji).
- **I. Produkt → zamówienia:** „Pokaż listę produktów, a pod nią zamówienia, na których
  występuje zaznaczony produkt.” → grid `GetProducts`, grid `GetOrderLinesSheet` z filtrem
  `ProductID`.
- **J. Filtr stały i pierwszeństwo dedykowanej procedury:** „Pokaż klientów z Francji, a pod
  spodem zamówienia zaznaczonego klienta.” → `GetCustomers` z filtrem `CountryCode = "FR"`,
  zamówienia z `GetOrdersByCustomer` (nie z płachty).

## Kroki
1. **SQL** (`sql/02_procedures.sql`): `app.GetOrdersSheet`, `app.GetOrderLinesSheet`
   (kolumny `OrderYear`, nazwy klienta, produktu, kategorii, terytorium).
2. **Katalog** (`catalog.py`, `datasources.yaml`): `Parameter.filter`, `DataSource.sheet`;
   sprawdzenie przy wczytaniu, że filtr ma kolumnę o tej samej nazwie i typie, jest opcjonalny
   i nie jest kwotą; akcje nie mają filtrów; płachty na końcu wyników wyszukiwania. Filtry dla
   płacht oraz `GetCustomers` i `GetProducts`.
3. **Warstwa danych** (`data.py`, `settings.py`): `ProcedureRunner.read` rozdziela parametry
   procedury i filtry, filtruje wiersze, przycina do `max_rows` i zwraca `total_rows`; pamięć
   podręczna płacht (TTL, czyszczona w `execute`).
4. **Agent** (`agent.py`): reguły „dedykowane przed płachtą”, „filtry = równość, opcjonalne,
   łączone”, „bez agregacji z płacht”; flaga `sheet` w wynikach wyszukiwania.
5. **Frontend**: `total_rows` w `QueryResult`, nagłówek grida „pokazano X z Y wierszy”; dwa
   nowe przykłady (`orders-by-year`, `product-orders`).
6. **Testy**: pytest (katalog, filtry w API, limit, pamięć podręczna z atrapą bazy, walidator,
   narzędzia agenta), scenariusze H–J z agentem (pytest `llm` i Playwright `@llm`), Playwright
   na nowych przykładach.
7. **Dokumenty**: `project.md` (scenariusze H–J, procedury), `architecture.md` (płachty),
   README, wnioski w `docs/solutions/`, przegląd kodu.

## Przegląd kodu (6 uwag)
Poprawione:
- Zaznaczony wiersz z pustą wartością w powiązanym polu (np. produkt bez kategorii) pokazywał
  całą płachtę bez filtra → teraz „Brak danych” bez pytania backendu.
- Odczyt płachty trwający w chwili akcji mógł zapisać do pamięci dane sprzed usunięcia →
  licznik akcji blokuje taki zapis.
- Limit wierszy obejmował też źródła dedykowane (selecty, wykresy bez ostrzeżenia) → tylko płachty.
- Porównanie tekstu pomija spacje na brzegach także po stronie danych.

Bez zmian (świadomie):
- Pusty tekst w filtrze oznacza „kolumna pusta”, a nie „brak filtra” – ta sama zasada co wyżej.
- Pamięć podręczna płacht zostaje mimo „wydajność poza zakresem”: właściciel ją zaakceptował,
  a bez niej każde kliknięcie produktu czyta 121 tys. wierszy z bazy (ok. 2 s).

## Wynik
- Backend: 84 testy (bez modelu), 5 scenariuszy z agentem (A–J), ruff i mypy czyste.
- Frontend: 16 testów Playwright bez agenta, 3 z agentem (A–B, D–G, H–I); build i lint czyste.

## Kryteria gotowości
- Wszystkie dotychczasowe testy przechodzą bez zmian zachowania (A–G).
- Scenariusze H–J przechodzą z prawdziwym agentem.
- Płachta bez filtra zwraca 20 000 wierszy i `total_rows` > 20 000; UI to pokazuje.
