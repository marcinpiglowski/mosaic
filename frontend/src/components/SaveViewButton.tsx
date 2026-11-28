// Przycisk „Zapisz widok” z oknem na nazwę. Zapisany widok pojawia się w menu „Widoki”.
import { Alert, Button, Group, Modal, TextInput } from '@mantine/core'
import { useState } from 'react'
import { saveView } from '../api'
import type { SavedViewSummary, ViewDefinition } from '../types'

type SaveViewButtonProps = {
  view: ViewDefinition | null
  // Nazwa, pod którą widok był już zapisany (podpowiadana – zapis ją nadpisze).
  currentName: string | null
  onSaved: (saved: SavedViewSummary) => void
}

export default function SaveViewButton({ view, currentName, onSaved }: SaveViewButtonProps) {
  const [opened, setOpened] = useState(false)
  const [name, setName] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const open = () => {
    setName(currentName ?? view?.title ?? '')
    setError(null)
    setOpened(true)
  }

  const save = async () => {
    if (!view || !name.trim()) return
    setSaving(true)
    try {
      onSaved(await saveView(name.trim(), view))
      setOpened(false)
    } catch (exception) {
      setError((exception as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <Button variant="light" data-testid="save-view" disabled={!view || view.components.length === 0} onClick={open}>
        Zapisz widok
      </Button>
      <Modal opened={opened} onClose={() => setOpened(false)} title="Zapisz widok" centered>
        <TextInput
          label="Nazwa w menu"
          data-testid="save-view-name"
          value={name}
          onChange={(event) => setName(event.currentTarget.value)}
          onKeyDown={(event) => event.key === 'Enter' && void save()}
          data-autofocus
          maxLength={100}
        />
        {error && (
          <Alert color="red" mt="md" title="Nie udało się zapisać">
            {error}
          </Alert>
        )}
        <Group justify="flex-end" mt="md">
          <Button variant="default" onClick={() => setOpened(false)}>
            Anuluj
          </Button>
          <Button data-testid="save-view-ok" loading={saving} disabled={!name.trim()} onClick={() => void save()}>
            Zapisz
          </Button>
        </Group>
      </Modal>
    </>
  )
}
