// Główny układ ekranu: menu u góry, tablica z widokiem w środku, czat po prawej.
// Tu żyje bieżąca definicja widoku – zmieniają ją przykłady, zapisane widoki i agent w czacie.
import { AppShell, Badge, Button, Center, Group, Menu, Stack, Text, Title } from '@mantine/core'
import { useEffect, useState } from 'react'
import { fetchCatalog, fetchHealth, type Health } from './api'
import { CatalogContext } from './CatalogContext'
import ChatPanel from './chat/ChatPanel'
import { EXAMPLES } from './examples'
import ViewRenderer from './renderer/ViewRenderer'
import type { Catalog, ViewDefinition } from './types'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [view, setView] = useState<ViewDefinition | null>(null)
  // Zmiana klucza = nowy widok od zera (czyste zaznaczenia). Poprawki z czatu klucza nie zmieniają,
  // dzięki czemu istniejące komponenty zachowują swój stan.
  const [viewKey, setViewKey] = useState(0)

  // Po otwarciu strony: stan bazy (znaczek w nagłówku) i katalog (etykiety kolumn, akcje).
  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth({ status: 'error', error: 'backend_unavailable' }))
    fetchCatalog()
      .then(setCatalog)
      .catch(() => setCatalog({ datasources: [], actions: [] }))
  }, [])

  const openView = (definition: ViewDefinition | null) => {
    setView(definition)
    setViewKey((key) => key + 1)
  }

  return (
    <CatalogContext.Provider value={catalog ?? { datasources: [], actions: [] }}>
      <AppShell header={{ height: 56 }} aside={{ width: 400, breakpoint: 'sm' }} padding="md">
        <AppShell.Header data-testid="app-menu">
          <Group h="100%" px="md" justify="space-between">
            <Group>
              <Title order={3}>Mosaic</Title>
              <Button variant="subtle" data-testid="menu-new-view" onClick={() => openView(null)}>
                Nowy widok
              </Button>
              <Menu>
                <Menu.Target>
                  <Button variant="subtle" data-testid="menu-examples">
                    Przykłady
                  </Button>
                </Menu.Target>
                <Menu.Dropdown>
                  {EXAMPLES.map((example) => (
                    <Menu.Item
                      key={example.id}
                      data-testid={`example-${example.id}`}
                      onClick={() => openView(example.view)}
                    >
                      {example.view.title}
                    </Menu.Item>
                  ))}
                </Menu.Dropdown>
              </Menu>
            </Group>
            <HealthBadge health={health} />
          </Group>
        </AppShell.Header>

        <AppShell.Main>
          <div data-testid="board">
            {view && catalog ? (
              <Stack gap="md">
                <Title order={2} data-testid="view-title">
                  {view.title}
                </Title>
                <ViewRenderer key={viewKey} view={view} />
              </Stack>
            ) : (
              <EmptyBoard />
            )}
          </div>
        </AppShell.Main>

        <AppShell.Aside>
          {/* Nowy widok (z menu) = nowa rozmowa; poprawki od agenta rozmowy nie przerywają. */}
          <ChatPanel key={viewKey} view={view} onView={setView} onSaved={() => {}} />
        </AppShell.Aside>
      </AppShell>
    </CatalogContext.Provider>
  )
}

function EmptyBoard() {
  return (
    <Center mih="calc(100vh - 120px)">
      <Stack align="center" gap={4}>
        <Text size="lg" fw={500}>
          Tablica jest pusta
        </Text>
        <Text c="dimmed">Opisz w czacie, jakiego widoku potrzebujesz, albo otwórz przykład z menu.</Text>
      </Stack>
    </Center>
  )
}

type HealthBadgeProps = { health: Health | null }

// Znaczek stanu połączenia z bazą: szary – sprawdzam, zielony – OK, czerwony – błąd.
function HealthBadge({ health }: HealthBadgeProps) {
  if (health === null) return <Badge color="gray">Baza: sprawdzam…</Badge>
  if (health.status === 'ok')
    return (
      <Badge color="green" data-testid="health-ok">
        Baza: {health.database}
      </Badge>
    )
  return <Badge color="red">Baza: błąd ({health.error})</Badge>
}
