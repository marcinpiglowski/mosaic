// Główny układ ekranu: menu u góry, tablica z widokiem w środku, czat po prawej.
// Tu żyje bieżąca definicja widoku – zmieniają ją przykłady, zapisane widoki i agent w czacie.
import { Alert, AppShell, Badge, Button, Center, Group, Menu, Stack, Text, Title } from '@mantine/core'
import { useCallback, useEffect, useState } from 'react'
import { fetchCatalog, fetchHealth, fetchSavedView, fetchSavedViews, type Health } from './api'
import { CatalogContext } from './CatalogContext'
import ChatPanel from './chat/ChatPanel'
import SaveViewButton from './components/SaveViewButton'
import { EXAMPLES } from './examples'
import ViewRenderer from './renderer/ViewRenderer'
import type { Catalog, SavedViewSummary, ViewDefinition } from './types'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [view, setView] = useState<ViewDefinition | null>(null)
  // Zmiana klucza = nowy widok od zera (czyste zaznaczenia). Poprawki z czatu klucza nie zmieniają,
  // dzięki czemu istniejące komponenty zachowują swój stan.
  const [viewKey, setViewKey] = useState(0)
  // Zapisane widoki (menu „Widoki”) i ten, który jest teraz otwarty (jeśli był zapisany).
  const [savedViews, setSavedViews] = useState<SavedViewSummary[]>([])
  const [currentSaved, setCurrentSaved] = useState<SavedViewSummary | null>(null)
  const [openError, setOpenError] = useState<string | null>(null)
  // Widok zmieniony w czacie po ostatnim zapisie/otwarciu – znaczek „zapisany jako” byłby mylący.
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false)
  // Czat schowany = więcej miejsca na tablicę. Panel tylko się zwija – rozmowa zostaje.
  const [chatHidden, setChatHidden] = useState(readChatHidden)

  const toggleChat = () => {
    const hidden = !chatHidden
    setChatHidden(hidden)
    saveChatHidden(hidden)
  }

  const refreshSavedViews = useCallback(() => {
    fetchSavedViews()
      .then(setSavedViews)
      .catch(() => setSavedViews([]))
  }, [])

  // Po otwarciu strony: stan bazy, katalog (etykiety kolumn, akcje) i lista zapisanych widoków.
  useEffect(() => {
    refreshSavedViews()
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth({ status: 'error', error: 'backend_unavailable' }))
    fetchCatalog()
      .then(setCatalog)
      .catch(() => setCatalog({ datasources: [], actions: [] }))
  }, [refreshSavedViews])

  const openView = (definition: ViewDefinition | null, saved: SavedViewSummary | null = null) => {
    setView(definition)
    setCurrentSaved(saved)
    setHasUnsavedChanges(false)
    setOpenError(null)
    setViewKey((key) => key + 1)
  }

  // Poprawka od agenta: nowy widok na tablicy, ale bez czyszczenia zaznaczeń (ten sam klucz).
  const applyAgentView = (definition: ViewDefinition) => {
    setView(definition)
    setHasUnsavedChanges(true)
  }

  const openSavedView = (summary: SavedViewSummary) => {
    fetchSavedView(summary.id)
      .then((saved) => openView(saved.definition, summary))
      .catch((error: Error) => setOpenError(error.message))
  }

  // Widok zapisany przyciskiem albo przez agenta („Zapisz to jako …”) – odświeżamy menu.
  const handleSaved = (saved: SavedViewSummary) => {
    setCurrentSaved(saved)
    setHasUnsavedChanges(false)
    refreshSavedViews()
  }

  return (
    <CatalogContext.Provider value={catalog ?? { datasources: [], actions: [] }}>
      <AppShell
        header={{ height: 56 }}
        aside={{ width: 400, breakpoint: 'sm', collapsed: { desktop: chatHidden, mobile: chatHidden } }}
        padding="md"
      >
        <AppShell.Header data-testid="app-menu">
          <Group h="100%" px="md" justify="space-between">
            <Group>
              <Title order={3}>Mosaic</Title>
              <Button variant="subtle" data-testid="menu-new-view" onClick={() => openView(null)}>
                Nowy widok
              </Button>
              <Menu>
                <Menu.Target>
                  <Button variant="subtle" data-testid="menu-views">
                    Widoki
                  </Button>
                </Menu.Target>
                <Menu.Dropdown data-testid="menu-views-list">
                  {savedViews.length === 0 && <Menu.Label>Brak zapisanych widoków</Menu.Label>}
                  {savedViews.map((saved) => (
                    <Menu.Item key={saved.id} onClick={() => openSavedView(saved)}>
                      {saved.name}
                    </Menu.Item>
                  ))}
                </Menu.Dropdown>
              </Menu>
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
            <Group>
              <SaveViewButton view={view} currentName={currentSaved?.name ?? null} onSaved={handleSaved} />
              <Button variant="default" data-testid="toggle-chat" onClick={toggleChat}>
                {chatHidden ? 'Pokaż czat' : 'Ukryj czat'}
              </Button>
              <HealthBadge health={health} />
            </Group>
          </Group>
        </AppShell.Header>

        <AppShell.Main>
          <div data-testid="board">
            {openError && (
              <Alert color="red" mb="md" title="Nie udało się otworzyć widoku">
                {openError}
              </Alert>
            )}
            {view && catalog ? (
              <Stack gap="md">
                <Group gap="sm">
                  <Title order={2} data-testid="view-title">
                    {view.title}
                  </Title>
                  {currentSaved && (
                    <Badge variant="light" color={hasUnsavedChanges ? 'orange' : 'blue'} data-testid="view-saved-as">
                      {hasUnsavedChanges
                        ? `niezapisane zmiany (widok „${currentSaved.name}”)`
                        : `zapisany jako „${currentSaved.name}”`}
                    </Badge>
                  )}
                </Group>
                <ViewRenderer key={viewKey} view={view} />
              </Stack>
            ) : (
              <EmptyBoard />
            )}
          </div>
        </AppShell.Main>

        <AppShell.Aside>
          {/* Nowy widok (z menu) = nowa rozmowa; poprawki od agenta rozmowy nie przerywają. */}
          <ChatPanel key={viewKey} view={view} onView={applyAgentView} onSaved={handleSaved} />
        </AppShell.Aside>
      </AppShell>
    </CatalogContext.Provider>
  )
}

// Zapamiętanie, czy czat był schowany (pamięć przeglądarki). Pamięć może być niedostępna
// (np. tryb prywatny) – wtedy po prostu startujemy z widocznym czatem.
const CHAT_HIDDEN_KEY = 'mosaic.chatHidden'

function readChatHidden(): boolean {
  try {
    return localStorage.getItem(CHAT_HIDDEN_KEY) === 'true'
  } catch {
    return false
  }
}

function saveChatHidden(hidden: boolean) {
  try {
    localStorage.setItem(CHAT_HIDDEN_KEY, String(hidden))
  } catch {
    // brak pamięci przeglądarki – wybór obowiązuje tylko do odświeżenia strony
  }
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
