// Wszystkie wywołania backendu w jednym miejscu.
// Adresy zaczynają się od /api – serwer Vite przekazuje je do FastAPI (patrz vite.config.ts).

const API = '/api'

export type Health = { status: 'ok'; database: string } | { status: 'error'; error: string }

// Pobiera JSON i zamienia odpowiedź z błędem HTTP na wyjątek z czytelnym komunikatem.
async function getJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body?.detail ?? body?.error ?? response.statusText
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  return body as T
}

export function fetchHealth(): Promise<Health> {
  // /health zwraca 503 przy braku bazy, ale treść nadal jest poprawnym JSON-em – czytamy ją wprost.
  return fetch(`${API}/health`).then((response) => response.json() as Promise<Health>)
}

export { getJson }
