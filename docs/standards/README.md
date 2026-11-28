# Standardy kodu

Zasady pisania kodu w Mosaic. Obowiązują w kodzie produkcyjnym i testowym. Pochodzą ze standardów projektu JobScout, uproszczone pod POC (zasada nadrzędna: prostota ponad uniwersalność, patrz `CLAUDE.md`) i uzupełnione o frontend.

| Dokument | Zawartość |
|----------|-----------|
| [python.md](python.md) | Backend: obiektowo i czysto, typowanie, błędy, testy, narzędzia (uv, ruff, mypy, pytest) |
| [frontend.md](frontend.md) | Frontend: prosty React + TypeScript, komentarze dla właściciela, `data-testid`, Playwright |

Zakres, etapy i scenariusze demo są w [`docs/project/project.md`](../project/project.md), architektura w [`docs/project/architecture.md`](../project/architecture.md). Te dokumenty opisują, **jak** piszemy kod.

Przykłady kodu są poglądowe: pokazują kształt rozwiązania, a nie gotowe API. Nazwy klas i metod Google ADK sprawdzamy w kodzie zainstalowanego pakietu (`backend/.venv/Lib/site-packages/google/adk/`), a nie z pamięci – API ADK zmienia się między wersjami.
