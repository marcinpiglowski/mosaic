// ViewRenderer: składa ekran z definicji widoku. Trzyma zaznaczenia wszystkich komponentów
// (to one łączą komponenty: zaznaczony klient → zamówienia tego klienta) i rysuje układ.
import { Alert, Flex } from '@mantine/core'
import { useCallback, useState } from 'react'
import ChartBlock from '../components/ChartBlock'
import GridBlock from '../components/GridBlock'
import SelectBlock from '../components/SelectBlock'
import type { Component, Layout, Row, ViewDefinition } from '../types'
import type { Selections } from './params'

type ViewRendererProps = { view: ViewDefinition }

export default function ViewRenderer({ view }: ViewRendererProps) {
  const [selections, setSelections] = useState<Selections>({})

  // Stała funkcja (useCallback) – komponenty mogą jej bezpiecznie używać w efektach.
  // Zwracamy ten sam obiekt, gdy nic się nie zmienia, żeby nie przerysowywać ekranu.
  const select = useCallback((componentId: string, row: Row | null) => {
    setSelections((previous) => (previous[componentId] === row ? previous : { ...previous, [componentId]: row }))
  }, [])

  const titleOf = (componentId: string) => {
    const component = view.components.find((candidate) => candidate.id === componentId)
    return component?.title ?? componentId
  }

  const renderComponent = (componentId: string) => {
    const component = view.components.find((candidate) => candidate.id === componentId)
    if (!component) return <Alert color="red">Nieznany komponent: {componentId}</Alert>
    return <ComponentBlock component={component} selections={selections} onSelect={select} titleOf={titleOf} />
  }

  return <LayoutNode layout={view.layout} renderComponent={renderComponent} />
}

type LayoutNodeProps = { layout: Layout; renderComponent: (componentId: string) => React.ReactNode }

// Układ: elementy jeden pod drugim (column) albo obok siebie (row), zagnieżdżany dowolnie.
function LayoutNode({ layout, renderComponent }: LayoutNodeProps) {
  return (
    <Flex direction={layout.direction} gap="md" style={{ flex: 1, minWidth: 0 }}>
      {layout.items.map((item, index) =>
        typeof item === 'string' ? (
          <Flex key={item} style={{ flex: 1, minWidth: 0 }}>
            {renderComponent(item)}
          </Flex>
        ) : (
          <LayoutNode key={`layout-${index}`} layout={item} renderComponent={renderComponent} />
        ),
      )}
    </Flex>
  )
}

type ComponentBlockProps = {
  component: Component
  selections: Selections
  onSelect: (componentId: string, row: Row | null) => void
  titleOf: (componentId: string) => string
}

// Wybór klocka React według typu komponentu z definicji.
function ComponentBlock({ component, ...props }: ComponentBlockProps) {
  switch (component.type) {
    case 'grid':
      return <GridBlock component={component} {...props} />
    case 'chart':
      return <ChartBlock component={component} {...props} />
    case 'select':
      return <SelectBlock component={component} {...props} />
  }
}
