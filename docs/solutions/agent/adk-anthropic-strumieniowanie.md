---
module: backend/app/agent.py, backend/app/chat.py
tags: [google-adk, anthropic, sse, streaming, tools]
problem_type: integracja frameworka
date: 2026-11-28
---

# Google ADK z Claude: klucz API, narzędzia jako metody i strumieniowanie zdarzeń

Wersje: `google-adk` 2.15.1, `anthropic` 2.14.

## 1. Klucz API z `.env`

`pydantic-settings` czyta `.env`, ale nie wpisuje wartości do zmiennych środowiskowych procesu, a `AnthropicLlm` bez klienta tworzy `AsyncAnthropic()` z `ANTHROPIC_API_KEY` ze środowiska. Rozwiązanie: `AnthropicLlm(model=…, client=AsyncAnthropic(api_key=settings.anthropic_api_key.get_secret_value()))`. Goły napis `model="claude-…"` w `LlmAgent` kieruje do Vertex AI.

## 2. Narzędzia jako metody klasy z parametrami Pydantic

- `FunctionTool` przyjmuje metody związane z obiektem (`self.apply_view_patch`) – zależności (katalog, walidator) idą przez konstruktor klasy narzędzi, bez stanu globalnego.
- Parametr typu modelu Pydantic (`patch: ViewPatch`) jest walidowany przez ADK (`TypeAdapter`); błąd walidacji wraca do modelu jako wynik narzędzia, więc agent sam się poprawia.
- Schemat narzędzia dla Claude zachowuje `$defs`/`$ref` (unie z dyskryminatorem, rekurencyjny `Layout` działają).
- Parametr `tool_context: ToolContext` jest wstrzykiwany i pomijany w schemacie; stan sesji: `tool_context.state[...]`. Zmiana stanu w narzędziu pojawia się w `event.actions.state_delta` zdarzenia z odpowiedzią narzędzia – z tego backend wysyła frontendowi nowy widok.

## 3. Strumieniowanie (`StreamingMode.SSE`)

- Tekst przychodzi we fragmentach (`event.partial = True`), a na końcu odpowiedzi modelu raz jeszcze w całości (`partial` puste). Pełny tekst pomijamy, jeśli fragmenty już poszły do frontendu – inaczej każda wypowiedź byłaby podwójna.
- Wywołanie narzędzia także pojawia się w wielu zdarzeniach `partial` – status „Agent zmienia widok…” wysyłamy tylko ze zdarzeń pełnych, inaczej jedno wywołanie dawało kilkanaście zdarzeń `tool`.
- `StreamingMode` nie jest re-eksportowany publicznie (`google.adk.agents.run_config` – mypy zgłasza `attr-defined`); import z `google.adk.agents._streaming_mode`.
- Widok z frontendu trafia do sesji przez `runner.run_async(..., state_delta={"view": …})` przy każdej wiadomości – frontend jest źródłem prawdy o tablicy (widok mógł zostać otwarty z menu).

## 4. `adk web`

`uv run adk web agents` w `backend\` – pakiet `agents/mosaic` z `root_agent`; `adk web` znajduje `.env` w katalogach nadrzędnych. Tworzy lokalną bazę sesji `agents/mosaic/.adk/` (w `.gitignore`). Proces uruchomiony przez `uv` w tle trzeba zatrzymać po PID nasłuchującym na porcie (zatrzymanie samego `uv` go nie kończy).
