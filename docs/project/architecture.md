# Mosaic – architektura

Tablica (Whiteboard): https://claude.ai/artifact/RNScpSWC8rYkNK3J2gQD6f

**Myśl przewodnia:** LLM projektuje definicję widoku, silnik ją uruchamia bez LLM.

## 1. Projektowanie widoku (z LLM)
- **Czat** – użytkownik opisuje, czego potrzebuje.
- **Agent LLM** – przeszukuje katalog, dobiera klocki, proponuje *poprawki* (patche) do definicji widoku zamiast generować całość od nowa. Przy niejednoznaczności dopytuje. **Widzi tylko metadane, nigdy danych** (sekcja 4).
  - Narzędzia agenta: wyszukaj komponenty, wyszukaj źródła danych/akcje, pobierz schemat, pobierz bieżący widok, zastosuj poprawkę (z walidacją). Żadne narzędzie nie zwraca wierszy z bazy.
- **Walidator** – sprawdza schemat, istnienie klocków, typy parametrów, powiązania. Błędy wracają do agenta, który sam je poprawia.
- **Podgląd na tablicy** – widok działa na prawdziwych danych, ale tylko po stronie użytkownika; użytkownik zgłasza kolejne poprawki w czacie.
- **Zapis** – definicja widoku trafia do repozytorium widoków.

## 2. Codzienna praca (bez LLM)
- **Repozytorium widoków** – zapisane definicje (w POC: tabela `app.SavedView`).
- **Menu górne** – wpis wskazuje zapisany widok.
- **Silnik renderujący** – czyta definicję i składa komponenty.
- **Ekran użytkownika** – gridy, wykresy, filtry, menu kontekstowe.
- **Warstwa wywołań** – wywołuje wyłącznie procedury z katalogu z zadeklarowanymi parametrami.
- **Baza danych** – procedury SQL.

## 3. Katalog klocków
- **Komponenty** – grid, combobox, układy, wykresy (sekcja 5). Manifest: właściwości, zdarzenia (np. zmiana zaznaczenia), wejścia.
- **Źródła danych** – procedury odczytu: opis biznesowy, parametry, schemat wyniku, klucz.
- **Akcje** – procedury modyfikujące/usuwające: typ operacji, wymagane potwierdzenie.
- **Encje i relacje** – np. Klient → Zamówienia; znaczenie parametrów (CustomerID = Klient.CustomerID). Dzięki temu agent sam składa master-detail.

- **Płachty i filtry** – płachta (`sheet: true`) to szerokie źródło z całą encją (np. wszystkie zamówienia z klientem i rokiem). Filtry (`filter: true`) to parametry, które nie trafiają do procedury: warstwa wywołań zawęża nimi wiersze w pamięci (równość po kolumnie o tej samej nazwie). Dla agenta i renderera filtr wygląda jak parametr – wiąże się z zaznaczeniem albo stałą. Płachty są trzymane w pamięci backendu (czyszczone po każdej akcji i po 5 minutach). Dedykowana procedura ma pierwszeństwo; płachta jest dla powiązań, dla których nie warto pisać osobnej procedury.
- **Agregacja** – źródło komponentu może mieć deklaratywne `aggregate` (grupowanie + `sum`/`count`/`min`/`max`). Warstwa wywołań liczy ją w pamięci po filtrach i zwraca opis kolumn wyniku (`column_info`); walidator sprawdza kolumny komponentu względem wyniku agregacji. Słownik jest celowo wąski – wskaźniki i wyrażenia zostają w procedurach, żeby definicja widoku nie stała się językiem zapytań.

Jakość metadanych katalogu (opisy biznesowe, relacje, role kolumn) to główny czynnik sukcesu – agent nie może „podejrzeć” danych, żeby się domyślić, co oznacza kolumna.

## 4. Izolacja danych od LLM
Agent zna tylko strukturę danych z procedur, samych danych nie widzi.
- **Dwa osobne kanały:** projektowy (czat ↔ agent ↔ definicja widoku, metadane) i danych (renderer ↔ warstwa wywołań ↔ baza ↔ ekran). Kanał danych nigdy nie łączy się z LLM.
- **Podgląd:** wyniki renderowane wyłącznie u użytkownika. Do agenta wraca najwyżej status techniczny (sukces / kod błędu).
- **Błędy z bazy** przed przekazaniem agentowi sprowadzane do kodu i kategorii (mogą zawierać wartości).
- **Kontekst z tablicy:** agent dostaje definicję widoku i stan UI (np. który komponent zaznaczony), nigdy zawartości gridów czy wykresów.
- **Opisy w katalogu** zamiast próbek danych: znaczenie kolumny, format, słowniki wartości (np. statusy zamówień), ewentualnie wymyślone przykłady.
- **Filtry z wartościami:** agent preferuje filtr/parametr do uzupełnienia w UI zamiast wpisywania wartości na stałe.

## 5. Wykresy
Typy: **słupkowy**, **liniowy**, **słupkowo-liniowy** (słupki + linia, opcjonalnie druga oś Y), **kołowy**.

Mapowanie kolumn źródła:
- kategoria / oś X (np. miesiąc, kategoria produktu),
- jedna lub więcej miar (serie); w combo dla każdej serii: słupek czy linia, oś lewa czy prawa,
- kołowy: kategoria + dokładnie jedna miara.

Metadane kolumn wymagane przez wykresy: **rola** (wymiar/miara), **jednostka** (zł, szt., %), **czy miarę wolno sumować**, dla dat **ziarnistość**.

Zabezpieczenia w komponencie (agent nie zna liczności danych): kołowy – maks. N wycinków + „Inne”; słupkowy – top N lub przewijanie; czytelny pusty stan.

Zachowanie: kliknięcie słupka/wycinka wysyła zdarzenie zaznaczenia jak grid (wykres może być masterem dla grida – drill-down). Agent dobiera typ według prostych reguł (czas → liniowy, porównanie → słupkowy, udział → kołowy).

**Decyzja (POC):** agregacje robią procedury (`app.GetSalesByMonth`, `app.GetSalesByCategory`).

## 6. Szkic definicji widoku
Master-detail z akcją:
```
layout: split-vertical
  grid "customers"
     source: app.GetCustomers
     features: sort, filter
  grid "orders"
     source: app.GetOrdersByCustomer(CustomerID = customers.selected.CustomerID)
     features: sort, filter
     contextMenu:
        "Usuń zamówienie" → app.DeleteOrder(SalesOrderID = row.SalesOrderID), confirm: true
```
Wykres:
```
chart "sales"
   type: bar-line
   source: app.GetSalesByMonth(Year = yearPicker.value)
   category: Month
   series:
      - Revenue   as bar,  axis: left
      - MarginPct as line, axis: right
```
Trzy elementy: układ, powiązania (zaznaczenie → parametr), akcje. Definicja zawiera tylko odwołania (`customers.selected.CustomerID`, `row.SalesOrderID`), nigdy wartości z danych. Dokładny kształt (JSON/Pydantic) ustalany w etapie 2 planu.
