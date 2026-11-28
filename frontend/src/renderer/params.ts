// Rozwiązywanie parametrów źródła: zamiana powiązań ({from, field}) na wartości
// z bieżących zaznaczeń innych komponentów.
import { isRowBinding, isSelectionBinding, type ActionParamValue, type Row, type Scalar } from '../types'

// Zaznaczenia wszystkich komponentów widoku: id komponentu → zaznaczony wiersz (albo brak).
export type Selections = Record<string, Row | null | undefined>

export type ResolvedParams =
  // emptyBinding: zaznaczony wiersz nie ma wartości w powiązanym polu (NULL, np. produkt bez
  // kategorii) – nic do niego nie pasuje, więc komponent pokazuje „Brak danych” bez pytania
  // backendu (pominięty filtr oznaczałby całą, niezawężoną płachtę).
  | { ready: true; params: Record<string, Scalar>; emptyBinding: boolean }
  // Brak zaznaczenia w komponencie nadrzędnym – komponent czeka (np. „wybierz klienta”).
  | { ready: false; waitingFor: string }

export function resolveParams(
  params: Record<string, ActionParamValue>,
  selections: Selections,
  row?: Row,
): ResolvedParams {
  const resolved: Record<string, Scalar> = {}
  let emptyBinding = false
  for (const [name, value] of Object.entries(params)) {
    if (isSelectionBinding(value)) {
      const selected = selections[value.from]
      if (!selected) return { ready: false, waitingFor: value.from }
      resolved[name] = (selected[value.field] ?? null) as Scalar
      if (resolved[name] === null) emptyBinding = true
    } else if (isRowBinding(value)) {
      resolved[name] = (row?.[value.row] ?? null) as Scalar
    } else {
      resolved[name] = value
    }
  }
  return { ready: true, params: resolved, emptyBinding }
}
