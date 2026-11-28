# Agregacja – wnioski z realizacji

**Data:** 2026-11-28 · **Gałąź:** `feature/aggregation`

## Reguła „zawsze filtruj płachtę” zepsuła raport zbiorczy
Instrukcja agenta z gałęzi płacht mówiła: „bind at least one filter on a sheet”. Przy prośbie
o sprzedaż per kraj agent dodał więc wybór roku i odpowiedział nieprawdę: „sum za wszystkie
lata razem nie ma w tej wersji”. Tymczasem limit wierszy dotyczy wyniku, a agregacja liczy
z całej płachty.
**Wniosek:** reguła dotyczy tylko płachty pokazywanej jako lista; agregacja nie potrzebuje
filtra. Poprawione w instrukcji i w opisach płacht w katalogu; scenariusz K sprawdza, że
raport bez prośby o rok nie ma filtrów.

## Nowa kolumna w katalogu zmienia wybory agenta
Po dodaniu `CountryName` agent w scenariuszu J zaczął filtrować klientów po pełnej nazwie
kraju zamiast po kodzie. To poprawne – test sprawdzał zbyt wąsko.
**Wniosek:** asercje w testach z agentem dopuszczają każdą poprawną kolumnę, nie jedną.

## Polskie cudzysłowy w PowerShellu
PowerShell traktuje „ i ” jak zwykłe cudzysłowy, więc napis z nimi w skrypcie się „urywa”.
Masowe zamiany w plikach z polskim tekstem robimy krótkim skryptem w Pythonie
(`uv run python skrypt.py plik`) albo edytorem.
