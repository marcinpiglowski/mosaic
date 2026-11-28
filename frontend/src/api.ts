// Wszystkie wywołania backendu w jednym miejscu.
// Adresy zaczynają się od /api – serwer Vite przekazuje je do FastAPI (patrz vite.config.ts).
import type { Catalog, QueryResult, Scalar } from './types'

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
export function fetchData(source: string, params: Record<string, Scalar>): Promise<QueryResult> {
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(params)) {
    if (value !== null) query.set(name, String(value))
  }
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
