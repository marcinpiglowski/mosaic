// Rozwiązywanie parametrów źródła: zamiana powiązań ({from, field}) na wartości
// z bieżących zaznaczeń innych komponentów.
import { isRowBinding, isSelectionBinding, type ActionParamValue, type Row, type Scalar } from '../types'

// Zaznaczenia wszystkich komponentów widoku: id komponentu → zaznaczony wiersz (albo brak).
export type Selections = Record<string, Row | null | undefined>

export type ResolvedParams =
  | { ready: true; params: Record<string, Scalar> }
  // Brak zaznaczenia w komponencie nadrzędnym – komponent czeka (np. „wybierz klienta”).
  | { ready: false; waitingFor: string }

export function resolveParams(
  params: Record<string, ActionParamValue>,
  selections: Selections,
  row?: Row,
): ResolvedParams {
  const resolved: Record<string, Scalar> = {}
  for (const [name, value] of Object.entries(params)) {
    if (isSelectionBinding(value)) {
      const selected = selections[value.from]
      if (!selected) return { ready: false, waitingFor: value.from }
      resolved[name] = selected[value.field] as Scalar
    } else if (isRowBinding(value)) {
      resolved[name] = (row?.[value.row] ?? null) as Scalar
    } else {
      resolved[name] = value
    }
  }
  return { ready: true, params: resolved }
}
