# Płachty i filtry – wnioski z realizacji

**Data:** 2026-11-28 · **Gałąź:** `feature/data-sheets`

## Słowo „lista” w prośbie = grid, nie combobox
Prośba „na górze lista lat” dała raz `select`, a raz grid z `GetOrderYears`. Obie wersje są
poprawne, bo grid też może być masterem. Test zakładał combobox i był niestabilny.
**Wniosek:** w scenariuszach testowych nazywamy klocek wprost („combobox z latami”), tak jak
robi to użytkownik. Asercje sprawdzają tylko to, co wynika jednoznacznie z prośby.

## Polskie liczby: 1691, ale 19 820
`toLocaleString('pl-PL')` nie wstawia spacji w liczbach czterocyfrowych (polska norma:
grupowanie od 10 000). W testach Playwright oczekujemy więc `1691 wierszy`, ale
`19 820 wierszy`. Spacja to twarda spacja (U+00A0); `toHaveText` traktuje ją jak zwykłą.

## Dedykowane źródło przed płachtą – trzy zabezpieczenia
Agent wybiera dobrze, gdy ta sama informacja pada w trzech miejscach: w opisie płachty w
katalogu („używaj tylko, gdy żadne dedykowane nie pasuje”), w regule instrukcji i w kolejności
wyników `search_datasources` (płachty na końcu, z flagą `sheet`). Scenariusz J pilnuje tego
w testach z prawdziwym agentem.

## Ścieżki względne w .NET z PowerShella
`[IO.File]::ReadAllText('frontend\...')` liczy ścieżkę względem katalogu procesu, a nie
bieżącej lokalizacji PowerShella po `cd`. Do edycji plików używamy narzędzi edytora albo
pełnych ścieżek.
