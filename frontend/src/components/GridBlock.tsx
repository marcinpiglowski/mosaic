// Grid (tabela AG Grid) na danych ze źródła. Sortowanie i filtrowanie są zawsze włączone,
// kliknięcie wiersza zaznacza go – zaznaczenie mogą wykorzystać inne komponenty (master-detail).
import { Text } from '@mantine/core'
import type { CellContextMenuEvent, ColDef, SelectionChangedEvent } from 'ag-grid-community'
import { AgGridReact } from 'ag-grid-react'
import { useEffect, useMemo, useState } from 'react'
import { useColumns } from '../CatalogContext'
import type { Selections } from '../renderer/params'
import type { CatalogColumn, GridAction, GridComponent, Row } from '../types'
import BlockFrame from './BlockFrame'
import RowActions, { type ContextMenuTarget } from './RowActions'
import { formatRowCount, formatValue, isNumericColumn } from './format'
import { useSourceData } from './useSourceData'

// Stałe poza komponentem: AG Grid porównuje propsy i nowy obiekt przy każdym rysowaniu
// mógłby skasować stan grida (sortowanie, filtry).
const DEFAULT_COLUMN: ColDef<Row> = {
  sortable: true,
  filter: true,
  floatingFilter: true,
  resizable: true,
  flex: 1,
  minWidth: 110,
}
const ROW_SELECTION = { mode: 'singleRow', checkboxes: false, enableClickSelection: true } as const
const NO_ACTIONS: GridAction[] = []

type GridBlockProps = {
  component: GridComponent
  selections: Selections
  // Stała funkcja z renderera (ta sama przy każdym rysowaniu) – zapisuje zaznaczenie komponentu.
  onSelect: (componentId: string, row: Row | null) => void
  titleOf: (componentId: string) => string
}

export default function GridBlock({ component, selections, onSelect, titleOf }: GridBlockProps) {
  // Zwiększenie licznika wymusza ponowne pobranie danych (np. po wykonaniu akcji).
  const [refreshKey, setRefreshKey] = useState(0)
  const [menuTarget, setMenuTarget] = useState<ContextMenuTarget | null>(null)
  const actions = component.actions ?? NO_ACTIONS
  const data = useSourceData(component.source, selections, refreshKey)
  // Opis kolumn: z katalogu albo – przy agregacji – z odpowiedzi backendu.
  const catalogColumns = useColumns(component.source.name, data.status === 'ready' ? data.result : null)
  const rows = data.status === 'ready' ? data.result.rows : null
  const totalRows = data.status === 'ready' ? data.result.total_rows : 0

  // Nowe dane (np. zamówienia innego klienta) = stare zaznaczenie jest nieaktualne.
  useEffect(() => {
    onSelect(component.id, null)
  }, [rows, onSelect, component.id])

  const columnDefs = useMemo(
    () => buildColumnDefs(component.columns ?? catalogColumns.map((column) => column.name), catalogColumns),
    [component.columns, catalogColumns],
  )
  // Kolumna-klucz (np. CustomerID) daje AG Gridowi stabilne id wierszy.
  const keyColumn = catalogColumns.find((column) => column.role === 'key')?.name

  return (
    <BlockFrame
      testId={`grid-${component.id}`}
      title={component.title}
      data={data}
      titleOf={titleOf}
      footer={
        rows &&
        (totalRows > rows.length ? (
          // Backend przyciął listę do limitu – informujemy, że to nie wszystko.
          <Text size="xs" c="orange" data-testid={`grid-${component.id}-count`} title="Zawęź filtry, aby zobaczyć resztę">
            pokazano {rows.length.toLocaleString('pl-PL')} z {formatRowCount(totalRows)}
          </Text>
        ) : (
          <Text size="xs" c="dimmed" data-testid={`grid-${component.id}-count`}>
            {formatRowCount(rows.length)}
          </Text>
        ))
      }
    >
      {(result) => (
        <>
          <AgGridReact<Row>
          rowData={result.rows}
          columnDefs={columnDefs}
          defaultColDef={DEFAULT_COLUMN}
          rowSelection={ROW_SELECTION}
          // Kolejność wierszy w HTML taka jak na ekranie (także po sortowaniu) – dla testów.
          ensureDomOrder
          getRowId={keyColumn ? (params) => String(params.data[keyColumn]) : undefined}
          onSelectionChanged={(event: SelectionChangedEvent<Row>) =>
            onSelect(component.id, event.api.getSelectedRows()[0] ?? null)
          }
          // Prawy przycisk na wierszu otwiera menu akcji (tylko gdy grid ma akcje).
          preventDefaultOnContextMenu={actions.length > 0}
          onCellContextMenu={(event: CellContextMenuEvent<Row>) => {
            const mouse = event.event as MouseEvent | null
            if (actions.length === 0 || !event.data || !mouse) return
            setMenuTarget({ x: mouse.clientX, y: mouse.clientY, row: event.data })
          }}
        />
          <RowActions
            gridId={component.id}
            actions={actions}
            target={menuTarget}
            selections={selections}
            onClose={() => setMenuTarget(null)}
            onDone={() => setRefreshKey((key) => key + 1)}
          />
        </>
      )}
    </BlockFrame>
  )
}

// Definicje kolumn AG Grid: etykieta z katalogu, filtr liczbowy lub tekstowy, formatowanie jednostek.
function buildColumnDefs(names: string[], catalogColumns: CatalogColumn[]): ColDef<Row>[] {
  return names.map((name) => {
    const column = catalogColumns.find((candidate) => candidate.name === name)
    const numeric = isNumericColumn(column)
    return {
      field: name,
      colId: name,
      headerName: column?.label ?? name,
      filter: numeric ? 'agNumberColumnFilter' : 'agTextColumnFilter',
      type: numeric ? 'rightAligned' : undefined,
      valueFormatter: (params) => formatValue(params.value, column),
    }
  })
}
