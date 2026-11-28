# Płachty danych i filtry w pamięci – ustalenia

**Data:** 2026-11-28 · **Status:** zaakceptowane przez właściciela („zrób jak proponujesz”)

## Problem
Parametr źródła to dziś zawsze parametr procedury. Każde nowe powiązanie (zamówienia z roku,
zamówienia z danym produktem) wymaga nowej procedury – często używanej w jednym widoku.
Agent poprawnie odmawia: „nie ma źródła, które zwraca zamówienia dla wybranego roku”.

## Decyzje
1. **Płachty** – kilka szerokich procedur zwracających całą encję z kolumnami złączonych
   tabel: `app.GetOrdersSheet` (nagłówki zamówień z klientem, rokiem, terytorium) i
   `app.GetOrderLinesSheet` (pozycje z produktem, kategorią, zamówieniem i klientem).
   W katalogu oznaczone `sheet: true`.
2. **Filtry** – w katalogu parametr z `filter: true`: nie trafia do procedury, tylko zawęża
   wiersze po kolumnie o tej samej nazwie (równość). Filtry są zawsze opcjonalne. Dla agenta,
   walidatora i renderera wyglądają jak parametry: wiążą się z wyborem (`{from, field}`) albo
   stałą. Filtry może mieć każde źródło – także `GetCustomers` (terytorium, kraj, typ) i
   `GetProducts` (kolor, podkategoria).
3. **Filtrowanie w backendzie** (Python, w pamięci), nie w przeglądarce – frontend dostaje tylko
   pasujące wiersze, model „parametr powiązany z wyborem” zostaje bez zmian.
4. **Pamięć podręczna płacht** w backendzie, czyszczona po każdej akcji (np. `DeleteOrder`) i
   po 5 minutach.
5. **Limit wierszy** 20 000 na odpowiedź (z informacją „pokazano X z Y” w nagłówku grida) – żeby
   płachta bez filtra nie zadławiła przeglądarki.
6. **Dedykowana procedura ma pierwszeństwo**: opisy płacht w katalogu, reguła w instrukcji
   agenta, płachty na końcu wyników wyszukiwania i scenariusz testowy z prawdziwym agentem.

## Świadomie nie teraz
- Filtry inne niż równość (zakresy dat i kwot, „zawiera”) – sortowanie i filtry kolumn AG Grid
  i tak są w każdym gridzie.
- Wiele zaznaczonych wierszy naraz (lista produktów → zamówienia z dowolnym z nich).
- Agregacje w pamięci – agregaty zostają w dedykowanych procedurach; płachty tylko filtrują.

## Odrzucona alternatywa
Jedna procedura na encję z opcjonalnymi parametrami (`@Year = NULL, @CustomerID = NULL`):
każdy nowy filtr = zmiana procedury, czyli to, czego chcemy uniknąć.
