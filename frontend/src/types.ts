// Typy definicji widoku – odpowiednik modeli Pydantic z backend/app/models.py.
// Zmiana po jednej stronie wymaga zmiany po drugiej.

// Wartość z zaznaczenia innego komponentu: { from: 'customers', field: 'CustomerID' }
export type SelectionBinding = { from: string; field: string }
// Wartość z wiersza, na którym otwarto menu kontekstowe (tylko w akcjach): { row: 'SalesOrderID' }
export type RowBinding = { row: string }
export type Scalar = number | string | boolean | null

export type ParamValue = SelectionBinding | Scalar
export type ActionParamValue = RowBinding | SelectionBinding | Scalar

// Agregacja w backendzie: grupowanie i sum/count/min/max w każdej grupie.
// Kolumny wyniku: grupowania, sum → nazwa pola, count → RowCount, min/max → MinPole/MaxPole.
export type AggregateMeasure = { function: 'sum' | 'count' | 'min' | 'max'; field?: string | null }
export type Aggregate = { group_by: string[]; measures: AggregateMeasure[] }

export type SourceRef = { name: string; params: Record<string, ParamValue>; aggregate?: Aggregate | null }

export type GridAction = {
  action: string
  label: string
  params: Record<string, ActionParamValue>
}

type BaseComponent = { id: string; title?: string | null; source: SourceRef }

export type GridComponent = BaseComponent & {
  type: 'grid'
  columns?: string[] | null
  actions?: GridAction[]
}

export type ChartSeries = { field: string; kind?: 'bar' | 'line' | null; axis?: 'left' | 'right' }

export type ChartComponent = BaseComponent & {
  type: 'chart'
  chart_type: 'bar' | 'line' | 'bar-line' | 'pie'
  category: string
  series: ChartSeries[]
}

export type SelectComponent = BaseComponent & {
  type: 'select'
  value_field: string
  label_field?: string | null
}

export type Component = GridComponent | ChartComponent | SelectComponent

export type Layout = { direction: 'column' | 'row'; items: (string | Layout)[] }

export type ViewDefinition = { title: string; layout: Layout; components: Component[] }

// Wiersz danych z procedury (kolumna → wartość) i wynik /data/{source}.
// `total_rows` – ile wierszy pasowało przed przycięciem do limitu (większe niż rows.length,
// gdy backend zwrócił tylko początek listy, np. płachtę bez filtrów).
// `column_info` – opis kolumn wyniku agregacji (etykiety, jednostki); bez agregacji brak.
export type Row = Record<string, unknown>
export type QueryResult = { columns: string[]; rows: Row[]; total_rows: number; column_info?: CatalogColumn[] | null }

// Katalog (GET /catalog) – frontend używa go do etykiet kolumn, formatowania i potwierdzeń akcji.
export type CatalogColumn = {
  name: string
  type: 'int' | 'decimal' | 'string' | 'date' | 'bool'
  label: string
  role: 'key' | 'dimension' | 'measure' | 'attribute'
  unit?: string | null
  // Encja.Pole, którą wskazuje wartość (np. Order.SalesOrderID) – kolumna z identyfikatorem.
  refers_to?: string | null
}
export type CatalogDataSource = { name: string; description: string; columns: CatalogColumn[] }
export type CatalogAction = { name: string; confirm: boolean; confirm_message: string }
export type Catalog = { datasources: CatalogDataSource[]; actions: CatalogAction[] }

// Zapisany widok (GET /views, GET /views/{id}).
export type SavedViewSummary = { id: number; name: string }
export type SavedView = SavedViewSummary & { definition: ViewDefinition }

export function isSelectionBinding(value: unknown): value is SelectionBinding {
  return typeof value === 'object' && value !== null && 'from' in value && 'field' in value
}

export function isRowBinding(value: unknown): value is RowBinding {
  return typeof value === 'object' && value !== null && 'row' in value
}
