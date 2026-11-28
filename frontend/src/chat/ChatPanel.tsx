// Panel czatu z agentem (na razie tylko układ – logika w etapie 4).
import { Button, Stack, Text, Textarea, Title } from '@mantine/core'

export default function ChatPanel() {
  return (
    <Stack data-testid="chat-panel" h="100%" p="md" gap="sm">
      <Title order={4}>Czat</Title>
      <Text c="dimmed" size="sm" style={{ flex: 1 }}>
        Tu pojawi się rozmowa z agentem.
      </Text>
      <Textarea data-testid="chat-input" placeholder="Opisz widok…" disabled autosize minRows={2} />
      <Button data-testid="chat-send" disabled>
        Wyślij
      </Button>
    </Stack>
  )
}
