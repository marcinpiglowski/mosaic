# Frontend (React + TypeScript): prosto i czytelnie dla osoby spoza frontendu

Właściciel zna Pythona, nie zna frontendu. Kod ma dać się przeczytać i zmienić bez znajomości ekosystemu React. Gdy jest wybór między sprytnym a oczywistym rozwiązaniem – wybieramy oczywiste.

## 1. Język

- Nazwy (komponenty, pliki, zmienne, propsy, `data-testid`): po angielsku.
- Komentarze: po polsku, krótkie. Każdy komponent ma na górze 1–2 zdania, co pokazuje i skąd bierze dane. Nieoczywiste fragmenty (efekty, powiązania między komponentami, konfiguracja AG Grid / ECharts) dostają komentarz „co i dlaczego”.
- Teksty widoczne dla użytkownika: po polsku.

## 2. Stos i czego nie dodajemy

- React + TypeScript + Vite, Mantine (layout `AppShell`, przyciski, modale, powiadomienia), AG Grid Community (gridy), Apache ECharts przez własną obudowę `components/EChart.tsx` (wykresy).
- **Nie dodajemy** bibliotek do stanu globalnego (Redux, Zustand), routera, bibliotek do pobierania danych (React Query, axios) ani CSS-in-JS. Wystarczą `useState`, `useEffect`, `fetch` i komponenty Mantine. Nowa biblioteka tylko wtedy, gdy rozwiązuje konkretny problem etapu – z jednym zdaniem uzasadnienia w planie.

## 3. Struktura

Układ z `project.md` (sekcja 4):

```
frontend/src/
  renderer/     # ViewRenderer: typ komponentu z definicji → komponent React
  components/   # GridBlock, ChartBlock, ...
  chat/         # panel czatu
  api.ts        # wszystkie wywołania backendu w jednym pliku
  types.ts      # typy definicji widoku (odpowiednik modeli Pydantic)
e2e/            # testy Playwright
```

- Jeden komponent = jeden plik, nazwa pliku = nazwa komponentu (`GridBlock.tsx`).
- Komponenty funkcyjne z hookami; bez komponentów klasowych.
- **Wywołania backendu tylko w `api.ts`** – komponenty nie wołają `fetch` bezpośrednio. Łatwo wtedy zobaczyć, z jakich endpointów korzysta frontend.
- **Typy definicji widoku w `types.ts`** odpowiadają modelom Pydantic z `backend/app/models.py`. Zmiana modelu = zmiana typu w tym samym kroku.

## 4. Zasady pisania

- Pełne typy TypeScript, bez `any` (dla wierszy z `/data/...`: `Record<string, unknown>`).
- Propsy jako `type ...Props = { ... }` nad komponentem.
- Stan trzymamy jak najbliżej miejsca użycia; wspólny stan (zaznaczenia, bieżąca definicja widoku) w najbliższym wspólnym rodzicu, przekazywany propsami.
- `useEffect` tylko do synchronizacji ze światem zewnętrznym (pobranie danych, SSE). Każdy efekt ma komentarz, kiedy się uruchamia.
- Stany ładowania, błędu i pustych danych są widoczne (Mantine `Loader`, `Alert`) – nigdy pusty ekran bez wyjaśnienia.
- Renderer nie zawiera logiki biznesowej: tylko mapuje definicję widoku na komponenty. Wszystko, co zależy od danych, robi backend (procedury).
- Lint: `npm run lint` (oxlint), typy i build: `npm run build`.

## 5. Testy (Playwright)

- Każdy element, którego dotyka test, ma stabilny `data-testid` w stylu kebab-case: `app-menu`, `chat-panel`, `grid-customers`, `chart-sales`. Dla klocków z definicji widoku `data-testid` pochodzi z ich `id` w definicji.
- Testy w `frontend/e2e/*.spec.ts`. Lokatory: najpierw `getByTestId`, potem `getByRole`; bez selektorów CSS i XPath.
- Testy z prawdziwym agentem mają tag `@llm` w nazwie i nie działają w domyślnym przebiegu.
- Sprawdzamy strukturę i zachowanie (jest grid, zaznaczenie odświeża drugi grid), nie wygląd piksel po pikselu.

| Cel | Uruchomienie (w `frontend\`) |
|-----|------------------------------|
| Serwer deweloperski | `npm run dev` (http://localhost:5173) |
| Testy e2e | `npm run test:e2e` (Playwright sam uruchamia `npm run dev`) |
| Testy e2e z agentem | `npm run test:e2e:llm` (kosztuje) |
| Raport z ostatniego przebiegu | `npx playwright show-report` |
