// Główny układ ekranu: menu u góry, tablica z widokiem w środku, czat po prawej.
import { AppShell, Badge, Center, Group, Stack, Text, Title } from '@mantine/core'
import { useEffect, useState } from 'react'
import { fetchHealth, type Health } from './api'
import ChatPanel from './chat/ChatPanel'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)

  // Po otwarciu strony sprawdzamy raz, czy backend łączy się z bazą (znaczek w nagłówku).
  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth({ status: 'error', error: 'backend_unavailable' }))
  }, [])

  return (
    <AppShell header={{ height: 56 }} aside={{ width: 380, breakpoint: 'sm' }} padding="md">
      <AppShell.Header data-testid="app-menu">
        <Group h="100%" px="md" justify="space-between">
          <Title order={3}>Mosaic</Title>
          <HealthBadge health={health} />
        </Group>
      </AppShell.Header>

      <AppShell.Main>
        <Center data-testid="board" mih="calc(100vh - 120px)">
          <Stack align="center" gap={4}>
            <Text size="lg" fw={500}>
              Tablica jest pusta
            </Text>
            <Text c="dimmed">Opisz w czacie, jakiego widoku potrzebujesz.</Text>
          </Stack>
        </Center>
      </AppShell.Main>

      <AppShell.Aside>
        <ChatPanel />
      </AppShell.Aside>
    </AppShell>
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
