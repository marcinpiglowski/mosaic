// Hook pobierający dane źródła komponentu z backendu (/data/{source}).
// Pobiera ponownie, gdy zmieni się źródło, wartość parametru (np. inny klient)
// albo `refreshKey` (np. po usunięciu zamówienia).
import { useEffect, useState } from 'react'
import { fetchData } from '../api'
import { resolveParams, type Selections } from '../renderer/params'
import type { QueryResult, SourceRef } from '../types'

export type DataState =
  | { status: 'waiting'; waitingFor: string }
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; result: QueryResult }

// Odpowiedź z backendu razem z kluczem zapytania, którego dotyczy.
type Response = { requestKey: string; state: DataState }

export function useSourceData(source: SourceRef, selections: Selections, refreshKey = 0): DataState {
  const resolved = resolveParams(source.params, selections)
  // Klucz zapytania jako tekst: efekt uruchamia się tylko przy faktycznej zmianie parametrów,
  // a nie przy każdym rysowaniu (obiekty w JS są za każdym razem nowe).
  const requestKey = resolved.ready ? JSON.stringify([source.name, resolved.params, refreshKey]) : null
  const [response, setResponse] = useState<Response | null>(null)

  useEffect(() => {
    if (requestKey === null) return
    const [name, params] = JSON.parse(requestKey)
    // `ignore` chroni przed wyścigiem: odpowiedź na stare zapytanie nie nadpisze nowszej.
    let ignore = false
    fetchData(name, params)
      .then((result) => !ignore && setResponse({ requestKey, state: { status: 'ready', result } }))
      .catch((error: Error) => !ignore && setResponse({ requestKey, state: { status: 'error', message: error.message } }))
    return () => {
      ignore = true
    }
  }, [requestKey])

  if (!resolved.ready) return { status: 'waiting', waitingFor: resolved.waitingFor }
  // Odpowiedź dotyczy starszego zapytania (albo jeszcze jej nie ma) – trwa ładowanie.
  if (response?.requestKey !== requestKey) return { status: 'loading' }
  return response.state
}
