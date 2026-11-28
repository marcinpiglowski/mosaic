// Wspólna ramka każdego klocka: tytuł oraz stany „czekam na wybór”, ładowanie, błąd, brak danych.
// Dzięki niej użytkownik nigdy nie widzi pustego pola bez wyjaśnienia.
import { Alert, Center, Group, Loader, Paper, Text, Title } from '@mantine/core'
import type { ReactNode } from 'react'
import type { QueryResult } from '../types'
import type { DataState } from './useSourceData'

type BlockFrameProps = {
  testId: string
  title?: string | null
  data: DataState
  // Zwraca tytuł komponentu po id – do komunikatu „Wybierz pozycję w …”.
  titleOf: (componentId: string) => string
  height?: number
  footer?: ReactNode
  children: (result: QueryResult) => ReactNode
}

export default function BlockFrame({
  testId,
  title,
  data,
  titleOf,
  height = 320,
  footer,
  children,
}: BlockFrameProps) {
  return (
    <Paper withBorder p="sm" radius="md" data-testid={testId} data-status={data.status} style={{ flex: 1, minWidth: 0 }}>
      <Group justify="space-between" mb="xs">
        {title && <Title order={5}>{title}</Title>}
        {footer}
      </Group>
      <div style={{ height }}>{renderContent(data, titleOf, children)}</div>
    </Paper>
  )
}

function renderContent(
  data: DataState,
  titleOf: (componentId: string) => string,
  children: (result: QueryResult) => ReactNode,
) {
  switch (data.status) {
    case 'waiting':
      return (
        <Center h="100%">
          <Text c="dimmed">Wybierz pozycję w „{titleOf(data.waitingFor)}”, aby zobaczyć dane.</Text>
        </Center>
      )
    case 'loading':
      return (
        <Center h="100%">
          <Loader size="sm" />
        </Center>
      )
    case 'error':
      return (
        <Alert color="red" title="Nie udało się pobrać danych">
          {data.message}
        </Alert>
      )
    case 'ready':
      if (data.result.rows.length === 0)
        return (
          <Center h="100%">
            <Text c="dimmed">Brak danych.</Text>
          </Center>
        )
      return children(data.result)
  }
}
