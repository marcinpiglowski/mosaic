# Plan: agregacja w backendzie (sum, count, min, max)

**Gałąź:** `feature/aggregation` (na bazie `feature/data-sheets`)
**Status:** zrealizowany – czeka na przegląd właściciela

## Ustalenia z właścicielem
- Agregacja deklaratywna w źródle komponentu, liczona w pamięci backendu po filtrach:
  `"aggregate": {"group_by": [...], "measures": [{"function": "sum", "field": "SubTotal"}, {"function": "count"}]}`.
- Funkcje: `sum` (tylko miary z `summable: true`), `count` (liczba wierszy), `min` i `max`
  (liczby i daty). Bez średnich, wyrażeń, wskaźników i warunków na wynik – te raporty zostają
  w dedykowanych procedurach (np. marża % w `GetSalesByMonth`).
- Grupowanie jednopoziomowe po kolumnach, które nie są miarami (wymiar, atrybut, klucz).
- Dedykowana procedura ma pierwszeństwo, jak przy płachtach.

## Kolumny wyniku
- Kolumny grupowania – jak w źródle (klucz traci rolę klucza, bo w wyniku może się powtarzać).
- `sum` → ta sama nazwa co pole (`SubTotal`); `min`/`max` → `MinOrderDate`, `MaxSubTotal`;
  `count` → `RowCount` z etykietą ze źródła (`count_label`, np. „Liczba zamówień”).
- `/data` zwraca dla agregacji opis kolumn wyniku (`column_info`) – frontend bierze z niego
  etykiety i jednostki.
- Kolejność: grupy czasowe (kolumna z `granularity`) rosnąco, pozostałe malejąco po pierwszej
  mierze (np. kraje od największej sprzedaży).

## Przy okazji w katalogu
- Kolumna `CountryName` (pełna nazwa kraju) w płachtach i `GetCustomers`, z filtrem.
- Opisy: „sprzedaż” = `SubTotal` (zamówienia) / `LineTotal` (pozycje) – spójnie z wykresami.

## Nowe scenariusze demo
- **K. Sprzedaż per kraj:** „Potrzebuję raport, gdzie będę widzieć, jaka jest sprzedaż w każdym
  kraju.” → płachta zamówień zgrupowana po kraju z sumą `SubTotal`.
- **L. Min/max:** „Pokaż dla każdego klienta liczbę zamówień oraz datę pierwszego i ostatniego
  zamówienia.” → grupowanie po kliencie, `count`, `min`/`max` z `OrderDate`.
- **M. Brak funkcji:** „Dodaj średnią wartość zamówienia.” → agent mówi, że średniej nie ma.

## Przegląd kodu (5 uwag, wszystkie drobne)
Poprawione:
- Grupowanie po ID pokazywało je ze spacjami tysięcy („43 659”) → ID zostaje identyfikatorem
  (klucz przy jednej kolumnie grupy, inaczej atrybut z `refers_to`; frontend nie formatuje
  kolumn z `refers_to`).
- Reguła „wykres na płachcie musi być zagregowany” była tylko w instrukcji → pilnuje jej walidator.
- Grid z agregacją mógł mieć akcje wierszy (usunięcie przypadkowego zamówienia z grupy) →
  walidator je odrzuca.

Bez zmian: przycięcie wyniku agregacji powyżej 20 000 grup bez ostrzeżenia na wykresie (mało
realne) oraz pomijanie dalszych sprawdzeń komponentu z błędną agregacją (najwyżej jedna
dodatkowa poprawka agenta).

## Wynik
- Backend: 103 testy bez modelu, 7 testów scenariuszy z agentem (A–M) – wszystkie przechodzą;
  ruff i mypy czyste.
- Frontend: 18 testów Playwright bez agenta; build i lint czyste. Scenariusz K przez czat
  w przeglądarce przechodzi. Ostatni pełny przebieg testów czatu w przeglądarce przerwał brak
  środków na koncie API Anthropic („credit balance is too low”) – do powtórzenia po doładowaniu
  (`npm run test:e2e:llm`).

## Kroki
1. SQL i katalog: `CountryName`, `count_label`, opisy sprzedaży.
2. `models.py`: `Aggregate`, `AggregateMeasure`, pole `SourceRef.aggregate`.
3. `aggregation.py`: sprawdzenie agregacji względem źródła, kolumny wyniku, obliczenie.
4. `data.py` / `api.py`: `/data/{source}?_aggregate=<json>`, `column_info` w wyniku.
5. Walidator: kolumny gridów, wykresów, selectów i powiązań sprawdzane względem wyniku agregacji.
6. Agent: reguły i opis pola w schemacie.
7. Frontend: typy, przekazanie agregacji, etykiety z `column_info`; przykład „Sprzedaż wg krajów”.
8. Testy: jednostkowe agregacji, API, walidator, scenariusze K–M (pytest i Playwright), e2e
   na przykładzie; przegląd kodu; dokumenty.
