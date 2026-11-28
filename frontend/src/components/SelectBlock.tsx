// Lista wyboru jednej pozycji ze źródła (np. rok). Wybrana pozycja to zaznaczenie komponentu,
// od którego mogą zależeć parametry innych komponentów. Domyślnie wybiera pierwszą pozycję.
import { Select } from '@mantine/core'
import { useEffect } from 'react'
import type { Selections } from '../renderer/params'
import type { Row, SelectComponent } from '../types'
import BlockFrame from './BlockFrame'
import { useSourceData } from './useSourceData'

type SelectBlockProps = {
  component: SelectComponent
  selections: Selections
  onSelect: (componentId: string, row: Row | null) => void
  titleOf: (componentId: string) => string
}

export default function SelectBlock({ component, selections, onSelect, titleOf }: SelectBlockProps) {
  const data = useSourceData(component.source, selections)
  const rows = data.status === 'ready' ? data.result.rows : null
  const selected = selections[component.id] ?? null
  const valueOf = (row: Row) => String(row[component.value_field])
  const labelOf = (row: Row) => String(row[component.label_field ?? component.value_field])

  // Po załadowaniu opcji wybieramy pierwszą – zależne wykresy od razu mają dane.
  useEffect(() => {
    onSelect(component.id, rows?.[0] ?? null)
  }, [rows, onSelect, component.id])

  return (
    <BlockFrame testId={`select-${component.id}`} data={data} titleOf={titleOf} height={64}>
      {(result) => (
        <Select
          label={component.title}
          data-testid={`select-${component.id}-input`}
          data={result.rows.map((row) => ({ value: valueOf(row), label: labelOf(row) }))}
          value={selected ? valueOf(selected) : null}
          onChange={(value) => onSelect(component.id, result.rows.find((row) => valueOf(row) === value) ?? null)}
          allowDeselect={false}
          w={240}
        />
      )}
    </BlockFrame>
  )
}
