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

// Odpowiedź z backendu razem z kluczem zapytania, którego dotyczy, oraz kluczem samych
// danych (źródło + parametry, bez licznika odświeżeń).
type Response = { requestKey: string; dataKey: string; state: DataState }

// Stały pusty wynik (ten sam obiekt przy każdym rysowaniu – grid nie kasuje przez to zaznaczenia).
const EMPTY: DataState = { status: 'ready', result: { columns: [], rows: [], total_rows: 0 } }

export function useSourceData(source: SourceRef, selections: Selections, refreshKey = 0): DataState {
  const resolved = resolveParams(source.params, selections)
  // Klucz zapytania jako tekst: efekt uruchamia się tylko przy faktycznej zmianie parametrów,
  // a nie przy każdym rysowaniu (obiekty w JS są za każdym razem nowe).
  const dataKey =
    resolved.ready && !resolved.emptyBinding
      ? JSON.stringify([source.name, resolved.params, source.aggregate ?? null])
      : null
  const requestKey = dataKey === null ? null : JSON.stringify([dataKey, refreshKey])
  const [response, setResponse] = useState<Response | null>(null)

  useEffect(() => {
    if (requestKey === null) return
    const [currentDataKey] = JSON.parse(requestKey) as [string, number]
    const [name, params, aggregate] = JSON.parse(currentDataKey)
    // `ignore` chroni przed wyścigiem: odpowiedź na stare zapytanie nie nadpisze nowszej.
    let ignore = false
    fetchData(name, params, aggregate)
      .then((result) => !ignore && setResponse({ requestKey, dataKey: currentDataKey, state: { status: 'ready', result } }))
      .catch(
        (error: Error) =>
          !ignore &&
          setResponse({ requestKey, dataKey: currentDataKey, state: { status: 'error', message: error.message } }),
      )
    return () => {
      ignore = true
    }
  }, [requestKey])

  if (!resolved.ready) return { status: 'waiting', waitingFor: resolved.waitingFor }
  if (resolved.emptyBinding) return EMPTY
  if (response?.requestKey === requestKey) return response.state
  // Samo odświeżenie tych samych danych (np. po usunięciu zamówienia): pokazujemy poprzednie
  // dane do czasu nadejścia nowych – grid nie znika i zachowuje sortowanie oraz filtry.
  if (response?.dataKey === dataKey && response.state.status === 'ready') return response.state
  // Nowe dane (inne źródło lub parametry) albo pierwsze pobranie – trwa ładowanie.
  return { status: 'loading' }
}
