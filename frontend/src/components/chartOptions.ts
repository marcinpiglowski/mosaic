// Budowa konfiguracji ECharts z definicji wykresu i wierszy danych.
// Czysta funkcja (bez Reacta) – łatwo ją czytać i zmieniać niezależnie od komponentu.
import type { EChartsOption } from 'echarts'
import type { CatalogColumn, ChartComponent, Row } from '../types'
import { formatValue } from './format'

// Zabezpieczenie (agent nie zna liczby wierszy): kołowy ma najwyżej tyle wycinków, reszta to „Inne”.
const MAX_PIE_SLICES = 8

export type ChartModel = {
  option: EChartsOption
  // Wiersz źródła dla każdego punktu/wycinka (null dla „Inne”) – do obsługi kliknięcia.
  pointRows: (Row | null)[]
}

export function buildChartModel(
  chart: ChartComponent,
  rows: Row[],
  columns: CatalogColumn[],
  selected: Row | null,
): ChartModel {
  const column = (name: string) => columns.find((candidate) => candidate.name === name)
  return chart.chart_type === 'pie'
    ? buildPie(chart, rows, column, selected)
    : buildCartesian(chart, rows, column, selected)
}

type ColumnLookup = (name: string) => CatalogColumn | undefined

function buildCartesian(chart: ChartComponent, rows: Row[], column: ColumnLookup, selected: Row | null): ChartModel {
  const usesRightAxis = chart.series.some((series) => series.axis === 'right')
  const axisUnit = (side: 'left' | 'right') =>
    chart.series.filter((series) => (series.axis ?? 'left') === side).map((series) => column(series.field)?.unit)[0]
  const yAxis = (side: 'left' | 'right') => ({
    type: 'value' as const,
    name: axisUnit(side) ?? '',
    position: side,
    axisLabel: { formatter: (value: number) => compactNumber(value) },
  })
  // Zaznaczony punkt w pełnym kolorze, pozostałe przygaszone (tylko gdy coś jest zaznaczone).
  const opacity = (row: Row) => (selected === null || row === selected ? 1 : 0.35)

  return {
    pointRows: rows,
    option: {
      tooltip: { trigger: 'axis' },
      legend: { top: 0 },
      grid: { left: 60, right: usesRightAxis ? 60 : 20, top: 40, bottom: 30 },
      xAxis: { type: 'category', data: rows.map((row) => String(row[chart.category] ?? '')) },
      yAxis: usesRightAxis ? [yAxis('left'), yAxis('right')] : [yAxis('left')],
      series: chart.series.map((series) => {
        const kind = chart.chart_type === 'bar-line' ? (series.kind ?? 'bar') : chart.chart_type
        const seriesColumn = column(series.field)
        return {
          type: kind === 'line' ? 'line' : 'bar',
          name: seriesColumn?.label ?? series.field,
          yAxisIndex: usesRightAxis && series.axis === 'right' ? 1 : 0,
          tooltip: { valueFormatter: (value) => formatValue(value, seriesColumn) },
          data: rows.map((row) => ({ value: row[series.field] as number, itemStyle: { opacity: opacity(row) } })),
        }
      }),
    },
  }
}

function buildPie(chart: ChartComponent, rows: Row[], column: ColumnLookup, selected: Row | null): ChartModel {
  const measure = chart.series[0].field
  const sorted = [...rows].sort((a, b) => Number(b[measure]) - Number(a[measure]))
  const shown = sorted.slice(0, MAX_PIE_SLICES)
  const rest = sorted.slice(MAX_PIE_SLICES)
  const slices = shown.map((row) => ({
    name: String(row[chart.category] ?? ''),
    value: Number(row[measure]),
    selected: row === selected,
  }))
  if (rest.length > 0) {
    slices.push({ name: 'Inne', value: rest.reduce((sum, row) => sum + Number(row[measure]), 0), selected: false })
  }
  const measureColumn = column(measure)
  return {
    pointRows: [...shown, ...(rest.length > 0 ? [null] : [])],
    option: {
      tooltip: { trigger: 'item', valueFormatter: (value) => formatValue(value, measureColumn) },
      legend: { top: 0 },
      series: [
        {
          type: 'pie',
          name: measureColumn?.label ?? measure,
          radius: '65%',
          center: ['50%', '55%'],
          selectedMode: 'single',
          data: slices,
          label: { formatter: '{b}: {d}%' },
        },
      ],
    },
  }
}

// Krótki zapis dużych liczb na osi: 1,2 mln, 350 tys.
function compactNumber(value: number): string {
  return new Intl.NumberFormat('pl-PL', { notation: 'compact', maximumFractionDigits: 1 }).format(value)
}
