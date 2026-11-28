// Wszystkie wywołania backendu w jednym miejscu.
// Adresy zaczynają się od /api – serwer Vite przekazuje je do FastAPI (patrz vite.config.ts).
import type { Aggregate, Catalog, QueryResult, SavedView, SavedViewSummary, Scalar, ViewDefinition } from './types'

const API = '/api'

export type Health = { status: 'ok'; database: string } | { status: 'error'; error: string }

// Pobiera JSON i zamienia odpowiedź z błędem HTTP na wyjątek z komunikatem z backendu.
async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body?.error ?? body?.detail ?? response.statusText
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  return body as T
}

export function fetchHealth(): Promise<Health> {
  // /health zwraca 503 przy braku bazy, ale treść nadal jest poprawnym JSON-em – czytamy ją wprost.
  return fetch(`${API}/health`).then((response) => response.json() as Promise<Health>)
}

export function fetchCatalog(): Promise<Catalog> {
  return requestJson(`${API}/catalog`)
}

// Dane źródła z katalogu; parametry idą w adresie (?CustomerID=5). Wartości null pomijamy.
// Agregacja (jeśli jest) idzie jako JSON w parametrze _aggregate.
export function fetchData(
  source: string,
  params: Record<string, Scalar>,
  aggregate?: Aggregate | null,
): Promise<QueryResult> {
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(params)) {
    if (value !== null) query.set(name, String(value))
  }
  if (aggregate) query.set('_aggregate', JSON.stringify(aggregate))
  const suffix = query.size > 0 ? `?${query}` : ''
  return requestJson(`${API}/data/${encodeURIComponent(source)}${suffix}`)
}

export function executeAction(action: string, params: Record<string, Scalar>): Promise<QueryResult> {
  return requestJson(`${API}/actions/${encodeURIComponent(action)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ params }),
  })
}

export function fetchSavedViews(): Promise<SavedViewSummary[]> {
  return requestJson(`${API}/views`)
}

export function fetchSavedView(id: number): Promise<SavedView> {
  return requestJson(`${API}/views/${id}`)
}

// Zapis pod istniejącą nazwą nadpisuje widok.
export function saveView(name: string, definition: ViewDefinition): Promise<SavedViewSummary> {
  return requestJson(`${API}/views`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, definition }),
  })
}

// Zdarzenie ze strumienia czatu (POST /chat) – odpowiada ChatEvent z backend/app/chat.py.
export type ChatEvent =
  | { type: 'text'; text: string }
  | { type: 'tool'; tool: string }
  | { type: 'view'; view: ViewDefinition }
  | { type: 'saved'; saved: SavedViewSummary }
  | { type: 'error'; text: string }
  | { type: 'done' }

// Wysyła wiadomość do agenta i wywołuje `onEvent` dla każdego zdarzenia strumienia SSE.
// EventSource obsługuje tylko GET, więc strumień czytamy ręcznie z odpowiedzi fetch.
export async function streamChat(
  request: { session_id: string; message: string; view: ViewDefinition | null },
  onEvent: (event: ChatEvent) => void,
  // Pozwala przerwać strumień (np. gdy użytkownik otworzył inny widok).
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal,
  })
  if (!response.ok || !response.body) throw new Error(`chat unavailable (HTTP ${response.status})`)
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    // Zdarzenia SSE są oddzielone pustą linią; ostatni kawałek może być niepełny – czeka w buforze.
    const chunks = buffer.split('\n\n')
    buffer = chunks.pop() ?? ''
    for (const chunk of chunks) {
      if (chunk.startsWith('data: ')) onEvent(JSON.parse(chunk.slice(6)) as ChatEvent)
    }
  }
}
