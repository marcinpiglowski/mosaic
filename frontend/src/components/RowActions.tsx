// Menu kontekstowe wiersza grida (prawy przycisk myszy) z akcjami z definicji widoku
// oraz okno potwierdzenia. AG Grid Community nie ma własnego menu kontekstowego
// (to funkcja wersji Enterprise), więc używamy menu Mantine otwieranego w miejscu kliknięcia.
import { Alert, Button, Group, Menu, Modal, Text } from '@mantine/core'
import { useContext, useState } from 'react'
import { executeAction } from '../api'
import { CatalogContext } from '../CatalogContext'
import { resolveParams, type Selections } from '../renderer/params'
import type { GridAction, Row } from '../types'

// Miejsce kliknięcia i wiersz, na którym otwarto menu.
export type ContextMenuTarget = { x: number; y: number; row: Row }

type RowActionsProps = {
  gridId: string
  actions: GridAction[]
  target: ContextMenuTarget | null
  selections: Selections
  onClose: () => void
  // Wywoływane po udanej akcji – grid pobiera dane ponownie.
  onDone: () => void
}

export default function RowActions({ gridId, actions, target, selections, onClose, onDone }: RowActionsProps) {
  const catalog = useContext(CatalogContext)
  // Akcja czekająca na potwierdzenie razem z wierszem, którego dotyczy.
  const [pending, setPending] = useState<{ action: GridAction; row: Row } | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Opis akcji z katalogu: czy wymaga potwierdzenia i jaką treścią.
  const specOf = (action: GridAction) => catalog.actions.find((candidate) => candidate.name === action.action)

  // Błąd pokazujemy w oknie akcji – także dla akcji bez potwierdzenia (okno otwiera się wtedy z błędem).
  const fail = (action: GridAction, row: Row, message: string) => {
    setError(message)
    setPending({ action, row })
  }

  const run = async (action: GridAction, row: Row) => {
    const resolved = resolveParams(action.params, selections, row)
    if (!resolved.ready) {
      fail(action, row, `Najpierw wybierz pozycję w komponencie „${resolved.waitingFor}”.`)
      return
    }
    setRunning(true)
    setError(null)
    try {
      await executeAction(action.action, resolved.params)
      setPending(null)
      onDone()
    } catch (exception) {
      fail(action, row, (exception as Error).message)
    } finally {
      setRunning(false)
    }
  }

  const choose = (action: GridAction) => {
    if (!target) return
    const row = target.row
    onClose()
    setError(null)
    if (specOf(action)?.confirm ?? true) setPending({ action, row })
    else void run(action, row)
  }

  return (
    <>
      <Menu opened={target !== null} onChange={(opened) => !opened && onClose()} position="bottom-start" withinPortal>
        <Menu.Target>
          {/* Niewidoczny punkt zaczepienia menu w miejscu kliknięcia. */}
          <div style={{ position: 'fixed', left: target?.x ?? 0, top: target?.y ?? 0, width: 0, height: 0 }} />
        </Menu.Target>
        <Menu.Dropdown data-testid={`grid-${gridId}-context-menu`}>
          {actions.map((action) => (
            <Menu.Item key={action.action} color="red" onClick={() => choose(action)}>
              {action.label}
            </Menu.Item>
          ))}
        </Menu.Dropdown>
      </Menu>

      <Modal
        opened={pending !== null}
        onClose={() => !running && setPending(null)}
        title={pending?.action.label}
        centered
        data-testid="confirm-action"
      >
        {pending && <Text mb="md">{specOf(pending.action)?.confirm_message ?? 'Czy na pewno?'}</Text>}
        {error && (
          <Alert color="red" mb="md" title="Akcja nie powiodła się">
            {error}
          </Alert>
        )}
        <Group justify="flex-end">
          <Button variant="default" onClick={() => setPending(null)} disabled={running}>
            Anuluj
          </Button>
          <Button
            color="red"
            loading={running}
            data-testid="confirm-action-ok"
            onClick={() => pending && void run(pending.action, pending.row)}
          >
            {pending?.action.label}
          </Button>
        </Group>
      </Modal>
    </>
  )
}
