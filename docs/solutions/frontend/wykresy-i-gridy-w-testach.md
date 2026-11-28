---
module: frontend
tags: [echarts, echarts-for-react, ag-grid, playwright, react-19]
problem_type: integracja bibliotek
date: 2026-11-28
---

# ECharts i AG Grid: kliknięcia, kolejność wierszy i stabilne testy Playwright

## 1. echarts-for-react nie przekazywał kliknięć

**Objaw:** kliknięcie wycinka wykresu kołowego nie wywoływało `onEvents.click` (sprawdzone logiem w handlerze), także bez `StrictMode`.

**Rozwiązanie:** własna obudowa `frontend/src/components/EChart.tsx` (~40 linii): `echarts.init` w `useEffect`, `chart.on('click')` z handlerem trzymanym w `useRef` (zawsze najnowsza wersja bez ponownego tworzenia wykresu), `setOption(option, { notMerge: true })` przy zmianie konfiguracji, `ResizeObserver` z `requestAnimationFrame`. Zależność `echarts-for-react` usunięta (wersje: ECharts 6.1, React 19.3).

## 2. Kliknięcie w wykres w teście

Renderer SVG nie tworzy elementów, w które da się trafić lokatorem (zdarzenia obsługuje zrender na poziomie całego `svg`). Test klika współrzędnymi: środek koła to `center: ['50%', '55%']` z konfiguracji, a „Bikes” (>80% przychodu) zajmuje lewą połowę – `page.mouse.click(x - 40, y)` od środka.

## 3. AG Grid: kolejność wierszy po sortowaniu

AG Grid przesuwa wiersze tylko wizualnie (transform), więc `getByRole('row').nth(2)` po sortowaniu wskazywał przypadkowy wiersz. Opcja `ensureDomOrder` utrzymuje kolejność w HTML zgodną z ekranem.

## 4. AG Grid: pułapki lokatorów

- Wiersz filtrów (floating filter) to też `row` z `gridcell`; komórka filtra ma nazwę równą wpisanemu tekstowi. Po wpisaniu „Aaron Adams” lokator `getByRole('gridcell', { name: 'Aaron Adams' })` trafiał w filtr. Pomocnik `cell()` używa `exact: true`.
- Filtr działa z opóźnieniem (debounce). Przed kliknięciem wiersza czekamy, aż zniknie inny wiersz (`toBeHidden()`), inaczej klik trafia w wiersz, który właśnie się przesuwa.
- Pole filtra ma etykietę `"<nagłówek> Filter Input"` – `getByRole('textbox', { name: 'Klient Filter Input' })`.

## 5. AG Grid: obiekty w propsach

`defaultColDef`, `rowSelection` i domyślne puste tablice są stałymi poza komponentem. Nowy obiekt przy każdym rysowaniu powodował przeliczenie definicji kolumn (a z nim ryzyko utraty sortowania i filtrów).
