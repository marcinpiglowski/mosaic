// Cienka obudowa biblioteki ECharts dla Reacta: tworzy wykres raz, podmienia jego konfigurację
// przy zmianie `option` i przekazuje kliknięcia (numer klikniętego punktu/wycinka).
import * as echarts from 'echarts'
import { useEffect, useRef } from 'react'

type EChartProps = {
  option: echarts.EChartsOption
  onClick: (dataIndex: number) => void
}

export default function EChart({ option, onClick }: EChartProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<echarts.ECharts | null>(null)
  // Zawsze najnowsza funkcja obsługi kliknięcia (bez ponownego tworzenia wykresu).
  const onClickRef = useRef(onClick)
  useEffect(() => {
    onClickRef.current = onClick
  }, [onClick])

  // Tworzenie wykresu przy pojawieniu się komponentu i sprzątanie przy jego usunięciu.
  // Renderer SVG: każdy słupek/wycinek to osobny element strony.
  useEffect(() => {
    const container = containerRef.current
    if (!container) return
    const chart = echarts.init(container, undefined, { renderer: 'svg' })
    chart.on('click', (params) => onClickRef.current(params.dataIndex))
    // Wykres dopasowuje się do rozmiaru ramki (np. po zmianie szerokości okna).
    // resize() w następnej klatce – inaczej przeglądarka zgłasza „ResizeObserver loop”.
    const observer = new ResizeObserver(() =>
      requestAnimationFrame(() => {
        if (!chart.isDisposed()) chart.resize()
      }),
    )
    observer.observe(container)
    chartRef.current = chart
    return () => {
      observer.disconnect()
      chart.dispose()
      chartRef.current = null
    }
  }, [])

  // Nowa konfiguracja (dane, zaznaczenie) – podmieniamy całą (notMerge), bez łączenia ze starą.
  useEffect(() => {
    chartRef.current?.setOption(option, { notMerge: true })
  }, [option])

  return <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
}
