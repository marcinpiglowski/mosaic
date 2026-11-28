// Wykres (ECharts) na danych zagregowanych przez procedurę albo przez backend (aggregate). Kliknięcie słupka, punktu
// albo wycinka zaznacza wiersz źródła – inne komponenty mogą od niego zależeć (drill-down).
import { useEffect, useMemo } from 'react'
import { useColumns } from '../CatalogContext'
import type { Selections } from '../renderer/params'
import type { ChartComponent, Row } from '../types'
import BlockFrame from './BlockFrame'
import EChart from './EChart'
import { buildChartModel } from './chartOptions'
import { useSourceData } from './useSourceData'

type ChartBlockProps = {
  component: ChartComponent
  selections: Selections
  onSelect: (componentId: string, row: Row | null) => void
  titleOf: (componentId: string) => string
}

export default function ChartBlock({ component, selections, onSelect, titleOf }: ChartBlockProps) {
  const data = useSourceData(component.source, selections)
  // Opis kolumn (etykiety serii, jednostki osi): z katalogu albo z wyniku agregacji.
  const columns = useColumns(component.source.name, data.status === 'ready' ? data.result : null)
  const rows = data.status === 'ready' ? data.result.rows : null
  const selected = selections[component.id] ?? null

  // Nowe dane (np. inny rok) = poprzednio kliknięta kategoria jest nieaktualna.
  useEffect(() => {
    onSelect(component.id, null)
  }, [rows, onSelect, component.id])

  const model = useMemo(
    () => (rows ? buildChartModel(component, rows, columns, selected) : null),
    [component, rows, columns, selected],
  )

  // Kliknięcie elementu wykresu zaznacza jego wiersz; ponowne kliknięcie odznacza.
  const handleClick = (dataIndex: number) => {
    const row = model?.pointRows[dataIndex] ?? null
    onSelect(component.id, row === selected ? null : row)
  }

  return (
    <BlockFrame testId={`chart-${component.id}`} title={component.title} data={data} titleOf={titleOf}>
      {() =>
        model && (
<EChart option={model.option} onClick={handleClick} />
        )
      }
    </BlockFrame>
  )
}
