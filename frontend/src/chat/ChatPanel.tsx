// Panel czatu z agentem: lista wiadomości, status pracy agenta i pole do pisania.
// Każda wiadomość idzie do backendu razem z bieżącym widokiem; nowy widok od agenta
// trafia od razu na tablicę (onView).
import { Alert, Button, Group, Loader, Paper, ScrollArea, Stack, Text, Textarea, Title } from '@mantine/core'
import { useEffect, useRef, useState } from 'react'
import { streamChat, type ChatEvent } from '../api'
import type { SavedViewSummary, ViewDefinition } from '../types'

type Message = { role: 'user' | 'agent' | 'error'; text: string }

// Opisy narzędzi agenta pokazywane jako status („Agent: …”).
const TOOL_LABELS: Record<string, string> = {
  list_components: 'przegląda dostępne klocki',
  search_datasources: 'szuka źródeł danych',
  get_datasource_schema: 'czyta opis źródła danych',
  get_current_view: 'sprawdza bieżący widok',
  apply_view_patch: 'zmienia widok',
  save_view: 'zapisuje widok',
}

type ChatPanelProps = {
  view: ViewDefinition | null
  onView: (view: ViewDefinition) => void
  onSaved: (saved: SavedViewSummary) => void
}

export default function ChatPanel({ view, onView, onSaved }: ChatPanelProps) {
  // Jedna sesja agenta na czas życia panelu (nowy widok = nowy panel = nowa sesja).
  const [sessionId] = useState(() => crypto.randomUUID())
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [status, setStatus] = useState<string | null>(null)
  const viewport = useRef<HTMLDivElement>(null)
  // Przerywa trwającą odpowiedź agenta, gdy panel znika (np. otwarto inny widok) –
  // inaczej spóźniona odpowiedź nadpisałaby nowo otwarty widok.
  const abort = useRef<AbortController | null>(null)
  useEffect(() => () => abort.current?.abort(), [])

  // Po każdej nowej wiadomości przewijamy listę na dół.
  useEffect(() => {
    viewport.current?.scrollTo({ top: viewport.current.scrollHeight })
  }, [messages, status])

  // Dopisuje fragment odpowiedzi agenta do ostatniej wiadomości agenta (strumieniowanie tekstu).
  const appendAgentText = (text: string) =>
    setMessages((previous) => {
      const last = previous[previous.length - 1]
      if (last?.role === 'agent') return [...previous.slice(0, -1), { ...last, text: last.text + text }]
      return [...previous, { role: 'agent', text }]
    })

  const handleEvent = (event: ChatEvent) => {
    switch (event.type) {
      case 'text':
        appendAgentText(event.text)
        break
      case 'tool':
        setStatus(TOOL_LABELS[event.tool] ?? event.tool)
        // Kolejny tekst po narzędziu to nowa wypowiedź – zaczynamy nowy dymek.
        setMessages((previous) => (previous[previous.length - 1]?.role === 'agent' ? [...previous, { role: 'agent', text: '' }] : previous))
        break
      case 'view':
        onView(event.view)
        break
      case 'saved':
        onSaved(event.saved)
        break
      case 'error':
        setMessages((previous) => [...previous, { role: 'error', text: event.text }])
        break
      case 'done':
        break
    }
  }

  const send = async () => {
    const message = input.trim()
    if (!message || status !== null) return
    setInput('')
    setMessages((previous) => [...previous, { role: 'user', text: message }])
    setStatus('myśli')
    const controller = new AbortController()
    abort.current = controller
    try {
      await streamChat({ session_id: sessionId, message, view }, handleEvent, controller.signal)
    } catch (error) {
      if (controller.signal.aborted) return
      setMessages((previous) => [...previous, { role: 'error', text: (error as Error).message }])
    } finally {
      setStatus(null)
      // Puste dymki (gdy po narzędziu nie było już tekstu) nie są potrzebne.
      setMessages((previous) => previous.filter((m) => m.role !== 'agent' || m.text.trim() !== ''))
    }
  }

  return (
    <Stack data-testid="chat-panel" h="100%" p="md" gap="sm">
      <Title order={4}>Czat</Title>
      <ScrollArea style={{ flex: 1 }} viewportRef={viewport}>
        <Stack gap="xs" data-testid="chat-messages">
          {messages.length === 0 && (
            <Text c="dimmed" size="sm">
              Opisz, jakiego okna potrzebujesz, np. „Pokaż klientów, a pod spodem zamówienia wybranego klienta”.
            </Text>
          )}
          {messages.map((message, index) => (
            <ChatMessage key={index} message={message} />
          ))}
          {status && (
            <Group gap="xs" data-testid="chat-status">
              <Loader size="xs" />
              <Text size="sm" c="dimmed">
                Agent {status}…
              </Text>
            </Group>
          )}
        </Stack>
      </ScrollArea>
      <Textarea
        data-testid="chat-input"
        placeholder="Opisz widok… (Enter – wyślij, Shift+Enter – nowa linia)"
        value={input}
        onChange={(event) => setInput(event.currentTarget.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault()
            void send()
          }
        }}
        autosize
        minRows={2}
        maxRows={6}
      />
      <Button data-testid="chat-send" onClick={() => void send()} disabled={status !== null || input.trim() === ''}>
        Wyślij
      </Button>
    </Stack>
  )
}

// Jeden dymek rozmowy: użytkownik po prawej, agent po lewej, błąd na czerwono.
function ChatMessage({ message }: { message: Message }) {
  if (message.role === 'error')
    return (
      <Alert color="red" p="xs" data-testid="chat-error">
        {message.text}
      </Alert>
    )
  const isUser = message.role === 'user'
  return (
    <Paper
      p="xs"
      radius="md"
      bg={isUser ? 'blue.0' : 'gray.0'}
      ml={isUser ? 'xl' : 0}
      mr={isUser ? 0 : 'xl'}
      data-testid={isUser ? 'chat-user-message' : 'chat-agent-message'}
    >
      <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
        {message.text}
      </Text>
    </Paper>
  )
}
