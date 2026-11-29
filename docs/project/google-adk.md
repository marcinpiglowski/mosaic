# Google ADK w Mosaic

Stan na 2026-11-29, `google-adk 2.15.1`. Informacje o ADK sprawdzone w zainstalowanym pakiecie
(`backend\.venv\Lib\site-packages\google\adk\`); ścieżki do plików ADK poniżej są względem tego katalogu.
Porównanie z MAF (Microsoft Agent Framework) – z ogólnej wiedzy, nie z kodu (MAF nie jest częścią projektu).

Spis treści:
1. [Jak działa Google ADK w Mosaic](#1-jak-działa-google-adk-w-mosaic)
2. [Co jeszcze daje Google ADK](#2-co-jeszcze-daje-google-adk)
3. [Podobieństwa i różnice względem MAF](#3-podobieństwa-i-różnice-względem-maf)

---

## 1. Jak działa Google ADK w Mosaic

ADK (Agent Development Kit) to biblioteka, która **prowadzi rozmowę z modelem LLM i uruchamia narzędzia, o które model prosi**. Mosaic dostarcza instrukcję, model i narzędzia; pętlę „model ↔ narzędzia”, sesję i strumień zdarzeń daje ADK.

### 1.1. Sześć pojęć

| Pojęcie | Co to jest | Gdzie w Mosaic |
|---|---|---|
| **Agent** (`LlmAgent`) | Konfiguracja: nazwa, model, instrukcja systemowa, lista narzędzi. Sam niczego nie uruchamia. | `backend/app/agent.py` – `ViewDesignerAgentFactory.create` |
| **Model** (`AnthropicLlm`) | Adapter: tłumaczy zapytania ADK na Anthropic Messages API i odpowiedzi z powrotem | `backend/app/agent.py` – `ViewDesignerAgentFactory.create` |
| **Narzędzia** (`FunctionTool`) | Zwykłe metody Pythona, które ADK opisuje modelowi i wywołuje na jego prośbę | `backend/app/agent.py` – `ViewDesignTools` |
| **Runner** | Silnik: przyjmuje wiadomość, prowadzi pętlę model ↔ narzędzia, zwraca strumień zdarzeń | `backend/app/chat.py` – `ChatService` |
| **Sesja + SessionService** | Historia rozmowy (zdarzenia) i słownik `state`; `InMemorySessionService` trzyma je w pamięci procesu | `backend/app/chat.py` – `ChatService._ensure_session` |
| **Event** | Jeden krok: kawałek tekstu, wywołanie narzędzia, wynik narzędzia, zmiana stanu | `backend/app/chat.py` – `ChatService._translate` |

Składanie wszystkiego w całość: `backend/app/bootstrap.py` (`Services.create_agent`) – tak samo dla API i dla `adk web`.

### 1.2. Agent i model

```python
client = AsyncAnthropic(api_key=...)
model = AnthropicLlm(model=settings.agent_model, client=client, max_tokens=8192)
return LlmAgent(name="view_designer", model=model, instruction=INSTRUCTION, tools=[...])
```

- Model podajemy jako **obiekt `AnthropicLlm` z jawnym klientem**, nie jako napis `"claude-..."`. ADK zamienia napis na model przez swój rejestr, a napis `claude-...` kieruje tam do Vertex AI (Claude w Google Cloud). Jawny klient idzie prosto do API Anthropic z kluczem z `.env`.
- `INSTRUCTION` (`backend/app/agent.py`) to instrukcja systemowa. ADK dołącza ją do każdego zapytania do modelu.

### 1.3. Narzędzia – jak metoda Pythona staje się narzędziem

`LlmAgent` dostaje listę zwykłych metod (`ViewDesignTools.all()`). ADK opakowuje każdą w `FunctionTool` (`agents/llm_agent.py`) i buduje z niej opis dla modelu:

- **nazwa narzędzia** = nazwa metody (`apply_view_patch`);
- **opis** = docstring – dlatego docstringi narzędzi są po angielsku i piszemy je dla modelu;
- **parametry** = sygnatura z typami. `name: str` daje parametr tekstowy, `patch: ViewPatch` (model Pydantic) daje pełny JSON Schema z opisami z `Field(description=...)`. Opisy pól w `backend/app/models.py` są więc w praktyce dokumentacją dla agenta.

Przy wywołaniu ADK zamienia argumenty z JSON-a na typy Pythona przez `pydantic.TypeAdapter` (`tools/function_tool.py`), więc metoda dostaje gotowy obiekt `ViewPatch`.
Wyjątek opisany w `ViewDesignTools._as_patch`: gdy model wyśle argument w złym kształcie (np. patch jako tekst JSON), ADK przekazuje surową wartość, więc parsujemy ją sami; błąd walidacji wraca do modelu jako wynik narzędzia.

**`tool_context: ToolContext`** to parametr specjalny. ADK go nie pokazuje modelowi, tylko sam go wstrzykuje przy wywołaniu (`tools/function_tool.py`). Daje narzędziu dostęp do sesji – w Mosaic przede wszystkim do `tool_context.state`.

Wynik narzędzia to zwykły `dict`, np. `{"status": "error", "errors": [...]}`. ADK odsyła go modelowi jako odpowiedź narzędzia.

Narzędzia Mosaic:

| Narzędzie | Co robi |
|---|---|
| `list_components` | typy komponentów z JSON Schema (z modeli Pydantic) |
| `search_datasources` | wyszukiwanie źródeł danych i akcji w katalogu |
| `get_datasource_schema` | pełne metadane źródła lub akcji i podpowiedzi powiązań |
| `get_current_view` | bieżący widok z tablicy (ze stanu sesji) |
| `apply_view_patch` | poprawka widoku: sklejenie, walidacja, zapis do stanu |
| `save_view` | zapis widoku pod nazwą (`app.SavedView`) |

Żadne narzędzie nie ma dostępu do odczytu danych: `ViewDesignTools` nie dostaje `Database` ani `ProcedureRunner` (zasada nr 2 z `CLAUDE.md`).

### 1.4. Runner – pętla agenta

Jedno wywołanie `runner.run_async(...)` (`ChatService.send`) obsługuje całą turę rozmowy:

```
wiadomość użytkownika
   ↓
[krok] zapytanie do modelu: instrukcja + historia sesji + opisy narzędzi
   ↓
model odpowiada ── tekst końcowy? ──► koniec tury
   │
   └─ wywołanie narzędzia(-i)
         ↓
      ADK uruchamia metodę Pythona, wynik dopisuje do historii
         ↓
      [kolejny krok] znowu zapytanie do modelu …
```

W kodzie ADK to pętla `while True` w `flows/llm_flows/base_llm_flow.py` (`run_async`). Każdy obieg to jedno zapytanie do modelu (`_run_one_step_async`). Pętla kończy się, gdy ostatnie zdarzenie jest odpowiedzią końcową (`is_final_response()`), czyli tekstem bez wywołań narzędzi.

**Kolejność kroków wybiera model, nie kod.** Nigdzie nie jest zapisane, że `get_datasource_schema` idzie przed `apply_view_patch` – wynika to z instrukcji. Dzięki pętli agent sam wykonuje sekwencję „sprawdź widok → szukaj źródeł → czytaj schemat → zmień widok”, a po błędzie walidacji poprawia patch i próbuje ponownie (wzorzec ReAct: rozumuj, działaj, obserwuj).

### 1.5. Sesja i stan

Sesja (identyfikator `session_id` z frontendu, `frontend/src/chat/ChatPanel.tsx`) przechowuje:

- **historię zdarzeń** – model pamięta wcześniejsze prośby („a teraz dodaj wykres”);
- **`state`** – słownik na dane aplikacji. Mosaic trzyma w nim bieżący widok (`state["view"]`) i informację o zapisie (`state["saved_view"]`).

**Zmiany stanu idą przez `state_delta`.** Narzędzie pisze `tool_context.state["view"] = ...` (`apply_view_patch`), a ADK rejestruje to jako `state_delta` w akcjach zdarzenia (`agents/context.py`). Runner nakłada deltę na sesję przy zapisie zdarzenia.

- **Z agenta do frontendu:** delta jest widoczna w strumieniu zdarzeń. `ChatService._translate` wyłapuje `delta["view"]` i wysyła zdarzenie SSE `view`, więc nowy widok pojawia się na tablicy, zanim agent skończy pisać odpowiedź.
- **Z frontendu do agenta:** `ChatService.send` przekazuje `state_delta={"view": widok z tablicy}` do `run_async`. ADK zapisuje go jako zdarzenie użytkownika (`runners.py`), więc `get_current_view` zawsze widzi to, co użytkownik ma na ekranie (np. widok otwarty z menu). Frontend jest źródłem prawdy o tablicy.

`InMemorySessionService` oznacza, że restart backendu kasuje rozmowy. Widok nie ginie: jest we frontendzie, a zapisany leży w `app.SavedView`.

### 1.6. Zdarzenia i strumieniowanie (SSE)

`run_async` to generator, który oddaje zdarzenia na bieżąco. Z `RunConfig(streaming_mode=StreamingMode.SSE)` tekst modelu przychodzi kawałkami (`event.partial = True`), a na końcu jeszcze raz w całości. `ChatService._translate` zamienia je na proste zdarzenia czatu wysyłane przez `POST /chat` (`backend/app/api.py`):

| Zdarzenie ADK | Zdarzenie czatu | Co robi frontend (`ChatPanel.tsx`) |
|---|---|---|
| kawałek tekstu (`partial`) | `text` | dopisuje tekst do dymku |
| wywołanie narzędzia | `tool` | status „Agent zmienia widok…” |
| `state_delta["view"]` | `view` | nowy widok na tablicy (`App.applyAgentView`) |
| `state_delta["saved_view"]` | `saved` | odświeżenie menu „Widoki” |
| błąd | `error` | czerwony dymek |
| koniec tury | `done` | – |

- Pełną odpowiedź z końca pomijamy, jeśli kawałki już poszły (flaga `streamed_text`) – inaczej tekst pojawiłby się dwa razy.
- `StreamingMode` nie jest publicznie eksportowany przez ADK, stąd import z `google.adk.agents._streaming_mode`.

### 1.7. `adk web` – środowisko testowe

`backend/agents/mosaic/agent.py` udostępnia zmienną `root_agent`, złożoną tym samym kodem co w aplikacji. Polecenie (w `backend\`):

```powershell
uv run adk web agents --port 8001
```

uruchamia przeglądarkowy interfejs ADK, w którym widać każde wywołanie narzędzia, jego argumenty, wynik i stan sesji. Służy do testowania agenta bez frontendu Mosaic.

### 1.8. Jedna wiadomość od początku do końca

1. Użytkownik pisze „Pokaż klientów i ich zamówienia”. Frontend wysyła `POST /chat` z `{session_id, message, view}`.
2. `ChatService.send` w razie potrzeby tworzy sesję i woła `runner.run_async(..., state_delta={"view": bieżący widok})`.
3. **Krok 1:** ADK wysyła do Claude instrukcję, historię i opisy narzędzi. Claude odpowiada wywołaniem `get_current_view`; ADK uruchamia metodę i odsyła wynik.
4. **Kroki 2–4:** `search_datasources("customers")`, `get_datasource_schema("app.GetOrdersByCustomer")` – za każdym razem osobne zapytanie do modelu i osobne wywołanie metody.
5. **Krok 5:** `apply_view_patch(patch=...)`. ADK zamienia JSON na `ViewPatch`; metoda skleja poprawkę z widokiem, waliduje i zapisuje `state["view"]`. Powstaje zdarzenie ze `state_delta`, które jako SSE `view` trafia na tablicę.
6. **Krok 6:** Claude odpowiada tekstem „Dodałem grid klientów…”. To odpowiedź końcowa, więc pętla się kończy i backend wysyła `done`.

---

## 2. Co jeszcze daje Google ADK

Mosaic używa tylko rdzenia: jednego agenta, narzędzi-funkcji, sesji w pamięci i pętli Runnera. Pozostałe możliwości ADK opisane są poniżej, razem z tym, co by znaczyły w Mosaic. **To opis, nie plan** – część z nich jest wprost poza zakresem POC (`CLAUDE.md`).

### 2.1. Grafy przepływu – `Workflow` (`workflow/`)

Nowość w ADK 2.x: przepływ zapisany jako **graf węzłów i krawędzi**.

**Węzły** (`BaseNode`, `workflow/_base_node.py`)
- Węzłem może być prawie wszystko: `BaseAgent` dziedziczy po `BaseNode` (`agents/base_agent.py`), więc cały `LlmAgent` jest jednym węzłem.
- Węzłem może też być zwykła funkcja Pythona (`FunctionNode`, dekorator `@node`), narzędzie albo inny `Workflow` (podgraf).

**Krawędzie** (`Edge`, `workflow/_graph.py`)
- `from_node → to_node`, opcjonalnie z `route`.
- Krótszy zapis: łańcuch w krotce, np. `(START, a, b, c)`.

**Routing warunkowy**
- Węzeł ustawia `ctx.route = "ok"` (`agents/context.py`); trasa może też przyjść w zdarzeniu (`event.actions.route`).
- Silnik idzie krawędzią o pasującej trasie. Zapis skrócony: słownik `{"ok": c, "error": d}` (`RoutingMap`).

**Rozgałęzianie i łączenie**
- Krotka `(a, b)` uruchamia oba węzły równolegle (fan-out).
- `JoinNode` czeka na wszystkich poprzedników i oddaje ich wyniki razem (fan-in).
- `max_concurrency` ogranicza liczbę węzłów działających naraz.

**Pętle** – krawędź może wracać do wcześniejszego węzła; silnik obsługuje cykle.

**Stan** – węzły dzielą `ctx.state`; węzeł-funkcja domyślnie dostaje parametry ze stanu po nazwie. Opcjonalnie `state_schema` (model Pydantic) waliduje stan.

**Punkty kontrolne i wznawianie**
- Status węzłów zapisywany jest jako zdarzenia sesji.
- Po przerwie silnik odtwarza przebieg z historii (replay) i nie powtarza ukończonych węzłów.

**Człowiek w pętli**
- Węzeł może zatrzymać przepływ (*interrupt*), np. `@node(require_confirmation=True)`, i czekać na decyzję użytkownika.
- Po odpowiedzi przepływ rusza dalej (`rerun_on_resume`, `ctx.resume_inputs`).

**Pozostałe**
- `RetryConfig` i `timeout` na węźle.
- Węzły dynamiczne: `ctx.run_node(...)` uruchamia węzeł z kodu, poza zdefiniowanymi krawędziami.

**Uruchamianie** – tak jak agenta: `Runner(node=workflow, ...)` (`runners.py`), z tymi samymi sesjami i strumieniem zdarzeń.

**Agenci równolegle (zamiennik `ParallelAgent`)**
- Gdy węzeł ma kilku następców, silnik uruchamia każdego jako osobne zadanie `asyncio` (`Workflow._schedule_ready_nodes`), czyli naprawdę równolegle.
- Każda gałąź dostaje osobną gałąź historii (`use_sub_branch`, gdy następców jest więcej niż jeden): agent widzi rozmowę sprzed rozgałęzienia i swoje zdarzenia, ale nie zdarzenia agentów z sąsiednich gałęzi – tak samo jak w `ParallelAgent`.
- Stan sesji (`ctx.state`) jest wspólny dla wszystkich gałęzi: przy zapisie tego samego klucza zostaje ostatnia wartość.
- `JoinNode` zbiera wyniki gałęzi w słownik `{nazwa węzła: wynik}` i przekazuje go dalej – w `ParallelAgent` trzeba było zbierać wyniki przez `output_key` w stanie.
- Ponad `ParallelAgent`: limit `max_concurrency`, rozgałęzienie tylko na wybranej trasie (`{"route": (a, b)}`), mieszanie agentów z funkcjami, `retry_config` i `timeout` na gałęzi, wznawianie po przerwie.
- `node(agent, parallel_worker=True)` (`workflow/_parallel_worker.py`) uruchamia jeden węzeł równolegle dla każdego elementu listy wejściowej (np. ten sam agent dla każdego z N tematów); liczbę naraz ogranicza `max_parallel_workers`.

```python
from google.adk.workflow import START, JoinNode, Workflow

flow = Workflow(
    name="research",
    edges=[(START, (agent_a, agent_b, agent_c), JoinNode(name="join"), summarizer)],
)
```

Szkic (nieuruchamiany): trzej agenci działają równolegle, `join` czeka na wszystkich, `summarizer` dostaje `{"agent_a": ..., "agent_b": ..., "agent_c": ...}`.

Szkic kształtu API (ilustracja, nieuruchamiana – Mosaic tego nie potrzebuje):

```python
from google.adk.workflow import START, Workflow, node

@node
def validate(ctx):                      # zwykła funkcja jako węzeł
    errors = validator.validate(...)
    ctx.route = "ok" if not errors else "fix"

flow = Workflow(
    name="design_view",
    edges=[
        (START, designer_agent, validate),                      # łańcuch: agent → walidacja
        (validate, {"ok": save_node, "fix": designer_agent}),   # routing; powrót = pętla
    ],
)
```

Mosaic osiąga to samo prościej: walidacja jest w narzędziu `apply_view_patch`, a model sam ponawia po błędzie. Z punktu widzenia ADK Mosaic to graf z jednym węzłem.

### 2.2. Wielu agentów – starszy model: drzewo

- **Sub-agenci i transfer** (`sub_agents`, `agents/base_agent.py`) – agent główny ma podwładnych; model sam decyduje, że temat należy do innego agenta, i przekazuje mu rozmowę. Ograniczenia: `disallow_transfer_to_parent`, `disallow_transfer_to_peers` (`agents/llm_agent.py`). W Mosaic mogłoby to być: „recepcja” przekazuje prośby o wykresy agentowi „wykresy”.
- **Agenci przepływu** – bez LLM, uruchamiają innych w ustalonym porządku:
  - `SequentialAgent` – po kolei (np. „zaprojektuj → sprawdź → popraw”);
  - `ParallelAgent` – kilku naraz;
  - `LoopAgent` – powtarza, aż agent zawoła `exit_loop` albo minie limit obiegów.
  - **W ADK 2.15.1 wszystkie trzy są oznaczone jako przestarzałe** (`@deprecated` w `agents/sequential_agent.py`, `parallel_agent.py`, `loop_agent.py`): „deprecated in favor of Workflow and will be removed in a future version”. Zastępuje je `Workflow` (2.1): łańcuch węzłów, rozgałęzienie z `JoinNode`, krawędź wracająca do wcześniejszego węzła. Ograniczenie z tego samego komunikatu: `Workflow` nie może być jeszcze sub-agentem `LlmAgent` (nie da się do niego przekazać rozmowy transferem).
- **`AgentTool`** (`tools/agent_tool.py`) – inny agent jako narzędzie: agent główny woła go jak funkcję, dostaje wynik i sam prowadzi rozmowę dalej (w przeciwieństwie do transferu).
- **`RemoteA2aAgent`** (`agents/remote_a2a_agent.py`, `a2a/`) – agent na innym serwerze, z którym rozmawia się protokołem A2A (Agent-to-Agent).
- **`LangGraphAgent`** – agent z frameworka LangGraph wpięty jako agent ADK.

Agenci przepływu się zagnieżdżają, więc powstaje drzewo, a nie dowolny graf: bez krawędzi warunkowych, łączenia gałęzi i wznawiania – to daje dopiero `Workflow` (2.1).

### 2.3. Pamięć długoterminowa – `MemoryService` (`memory/`)

- **Sesja** = jedna rozmowa. **Pamięć** = wiedza zebrana z wielu zakończonych rozmów.
- Aplikacja zapisuje sesję do pamięci; w kolejnych rozmowach agent przeszukuje ją narzędziem `load_memory` (`tools/load_memory_tool.py`).
- Implementacje: w pamięci, SQLite, Vertex AI Memory Bank, Vertex AI RAG.
- W Mosaic: np. zapamiętanie preferencji użytkownika. Nie używamy – jeden użytkownik, rozmowa = jeden widok; stałe reguły są w instrukcji agenta.

### 2.4. Trwałe sesje (`sessions/`)

- `DatabaseSessionService` (SQL przez SQLAlchemy), `SqliteSessionService`, `VertexAiSessionService` – zamienniki `InMemorySessionService`.
- Rozmowa przetrwa restart i działa przy kilku instancjach backendu.
- W Mosaic niepotrzebne: widok żyje we frontendzie i w `app.SavedView`, a frontend odsyła go przy każdej wiadomości.

### 2.5. Artefakty – `ArtifactService` (`artifacts/`)

- Pliki związane z sesją (PDF, obraz, CSV) z wersjami; narzędzia zapisują i czytają je przez `tool_context`.
- Implementacje: w pamięci, pliki lokalne, Google Cloud Storage.
- W Mosaic niepotrzebne: agent operuje tylko na metadanych i JSON-ie widoku. Wgrywanie danych do agenta łamałoby zasadę nr 2.

### 2.6. Callbacki i pluginy

**Callbacki** (`agents/llm_agent.py`, `agents/base_agent.py`) – funkcje wywoływane w określonych momentach pętli:

| Callback | Kiedy | Typowe użycie |
|---|---|---|
| `before_agent_callback` / `after_agent_callback` | przed i po turze agenta | przygotowanie stanu, sprzątanie |
| `before_model_callback` | przed zapytaniem do LLM | modyfikacja promptu, cache, zablokowanie zapytania |
| `after_model_callback` | po odpowiedzi LLM | poprawienie lub odfiltrowanie odpowiedzi |
| `before_tool_callback` | przed narzędziem | sprawdzenie argumentów, podmiana wyniku |
| `after_tool_callback` | po narzędziu | modyfikacja wyniku |
| `on_model_error_callback` / `on_tool_error_callback` | przy błędzie | ponowienie, zamiana błędu na komunikat |

Callback może zwrócić wartość zamiast oryginalnego kroku (np. `before_tool_callback` zwraca gotowy wynik i narzędzie się nie wykona).

**Pluginy** (`plugins/`) – callbacki podpięte globalnie do Runnera, działające dla wszystkich agentów. Gotowe: logowanie (`logging_plugin.py`, `debug_logging_plugin.py`), ponawianie po błędzie narzędzia (`reflect_retry_tool_plugin.py`), przycinanie historii (`context_filter_plugin.py`), wspólna instrukcja (`global_instruction_plugin.py`), analityka w BigQuery.

W Mosaic walidacja jest w samym narzędziu; typowe zastosowania callbacków (logi, audyt, limity, filtrowanie) są poza zakresem POC.

### 2.7. Gotowe narzędzia i integracje (`tools/`)

- **Narzędzia Google:** wyszukiwanie (`google_search_tool.py`), Mapy, Enterprise Search, BigQuery, Bigtable, dowolne API Google (`google_api_tool/`).
- **MCP** (`mcp_tool/`) – `McpToolset` podłącza serwer MCP (Model Context Protocol); jego narzędzia stają się narzędziami agenta.
- **OpenAPI** (`openapi_tool/`) – z opisu OpenAPI dowolnego REST API powstaje komplet narzędzi.
- **Adaptery:** `langchain_tool.py`, `crewai_tool.py`.
- **Uwierzytelnianie** (`auth/`) – OAuth i klucze API dla narzędzi logujących się w cudzych usługach.
- **Wykonywanie kodu** (`code_executors/`, opcja `code_executor`) – model pisze kod Pythona, ADK uruchamia go w sandboxie, kontenerze, Vertex AI albo lokalnie. W Mosaic wprost sprzeczne z zasadą nr 1 (LLM nie pisze kodu w runtime).

### 2.8. Opcje `LlmAgent`, których nie ustawiamy (`agents/llm_agent.py`)

- **`output_schema`** – końcowa odpowiedź agenta musi być JSON-em zgodnym z modelem Pydantic. U nas widok powstaje przez narzędzie z walidacją, a odpowiedź to tekst dla użytkownika.
- **`output_key`** – automatyczny zapis końcowej odpowiedzi do `state[output_key]`; typowo do przekazywania wyniku między agentami w przepływie.
- **`input_schema`** – wymagany format wejścia, gdy agent jest wołany jako `AgentTool`.
- **`include_contents='none'`** – agent nie dostaje historii rozmowy. U nas historia jest potrzebna.
- **`planner`** (`planners/`) – `BuiltInPlanner` (wbudowane „myślenie” modelu), `PlanReActPlanner` (plan → działanie → podsumowanie).
- **`generate_content_config`** – temperatura i inne parametry generowania. My ustawiamy tylko `max_tokens` w `AnthropicLlm`.

### 2.9. Rozmowa na żywo (`live/`)

Dwukierunkowy strumień audio i wideo (`run_live`, `LiveRequestQueue`): rozmowa głosowa z możliwością przerwania agenta. Głównie z modelami Gemini Live. Mosaic ma czat tekstowy.

### 2.10. Ewaluacja (`evaluation/`)

- Zestawy testowe (*eval sets*) z oczekiwanym przebiegiem rozmowy.
- Metryki: trajektoria wywołań narzędzi, zgodność odpowiedzi, ocena przez drugi model (*LLM as judge*), wykrywanie halucynacji.
- Uruchamianie: `adk eval` albo zakładka Eval w `adk web`.

W Mosaic tę rolę pełnią testy `@llm` (`backend/tests/test_agent_llm.py`) i e2e z agentem (`frontend/e2e/chat.llm.spec.ts`), sprawdzające wynik – poprawny widok.

### 2.11. Wdrożenie i obserwowalność

- `adk deploy` – Cloud Run, GKE, Vertex AI Agent Engine.
- `adk api_server` – gotowy serwer REST dla agenta. Mosaic ma własny FastAPI z SSE, bo czat przekazuje widok i stan tablicy.
- `telemetry/` – śledzenie kroków w standardzie OpenTelemetry.

Wdrożenie jest poza zakresem POC.

### 2.12. Podsumowanie

| Obszar | Do czego służy | Dlaczego nie w Mosaic |
|---|---|---|
| `Workflow` (grafy) | przepływ z węzłów, tras, równoległości, wznawiania | jeden krok – „zaprojektuj widok” |
| Sub-agenci, A2A (agenci przepływu – przestarzali) | podział pracy między agentów | jeden agent wystarcza |
| `MemoryService` | wiedza z wielu rozmów | jeden użytkownik, rozmowa = jeden widok |
| Trwałe sesje | rozmowa przetrwa restart | widok żyje we frontendzie i w `app.SavedView` |
| Artefakty | pliki w sesji | agent nie dotyka plików ani danych |
| Callbacki, pluginy | wpięcie się w każdy krok pętli | walidacja w narzędziu; logi i audyt poza zakresem |
| Gotowe narzędzia, MCP, OpenAPI, kod | dostęp do zewnętrznych usług | narzędzia tylko do katalogu; kod sprzeczny z zasadą nr 1 |
| `output_schema`, `planner` itd. | odpowiedź strukturalna, planowanie | widok idzie przez narzędzie, odpowiedź to tekst |
| Live | głos i wideo | czat tekstowy |
| Ewaluacja | automatyczna ocena agenta | testy `@llm` w pytest i Playwright |
| Deploy, telemetria | produkcja | poza zakresem POC |

---

## 3. Podobieństwa i różnice względem MAF

**Wspólna idea:** oba frameworki rozdzielają dwa poziomy.

- **Agent** – pętla model ↔ narzędzia; kolejne kroki wybiera model.
- **Workflow** – graf o kolejności ustalonej w kodzie; gałęzie wybiera kod albo agent w węźle.

MAF od początku stawiał na grafy. W ADK grafy (`Workflow`) doszły w 2.x i zastępują starsze drzewo agentów przepływu (oznaczone jako przestarzałe); używają pod spodem tego samego Runnera, sesji i zdarzeń.

| | MAF | Google ADK 2.x |
|---|---|---|
| Pojedynczy agent | `ChatAgent`: pętla model ↔ narzędzia | `LlmAgent`: pętla model ↔ narzędzia |
| Graf | Workflow z *executorów* połączonych krawędziami | `Workflow` z *węzłów* (`BaseNode`) połączonych krawędziami |
| Agent w grafie | agent opakowany jako executor | agent **jest** węzłem (dziedziczy po `BaseNode`) |
| Warunki | krawędzie warunkowe, switch-case | `route` na krawędzi, słownik tras (`RoutingMap`) |
| Równoległość | fan-out i fan-in | krotka (fan-out), `JoinNode` (fan-in) |
| Przekazywanie danych | głównie typowane komunikaty między executorami | wyjście węzła do następcy plus wspólny `ctx.state` |
| Wznawianie | checkpointy | checkpointy w zdarzeniach sesji i replay |
| Człowiek w pętli | żądanie i odpowiedź (request/response) | interrupt i resume, `require_confirmation` |
| Proste wzorce | gotowe orkiestracje (sekwencyjna, współbieżna, …) | łańcuch, rozgałęzienie i pętla w `Workflow`; dawne `SequentialAgent`, `ParallelAgent`, `LoopAgent` są przestarzałe |
| Ten sam krok dla N elementów | – (budowane z fan-out) | `parallel_worker=True` na węźle |
| Wielu agentów sterowanych przez model | orkiestracje typu handoff / group chat | sub-agenci z transferem, `AgentTool` |
| Środowisko testowe | DevUI | `adk web` |

**Mosaic względem tego podziału:** jeden `LlmAgent`, czyli w terminologii obu frameworków sam poziom agenta, bez workflow. Proces ma jeden krok sterowany przez model („zaprojektuj widok”), a reszta to deterministyczny kod poza agentem: walidator (`backend/app/validator.py`) i renderer (`frontend/src/renderer/`). Gdyby zastąpić ADK przez MAF, zmieniłyby się `backend/app/agent.py` (fabryka agenta, wstrzykiwanie stanu do narzędzi) i `backend/app/chat.py` (sesje, tłumaczenie zdarzeń na SSE); katalog, walidator, modele widoku i frontend zostałyby bez zmian.
