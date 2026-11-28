// Ukrywanie i pokazywanie czatu (bez agenta).
import { expect, test } from '@playwright/test'
import { expectReady, openExample } from './helpers'

test('hiding the chat widens the board and keeps the conversation input', async ({ page }) => {
  await openExample(page, 'master-detail')
  await expectReady(page, 'grid-customers')
  const board = page.getByTestId('board')
  const narrow = (await board.boundingBox())!.width
  await page.getByTestId('chat-input').fill('szkic wiadomości')

  await page.getByTestId('toggle-chat').click()

  await expect(page.getByTestId('toggle-chat')).toHaveText('Pokaż czat')
  await expect(page.getByTestId('chat-panel')).not.toBeInViewport()
  await expect.poll(async () => (await board.boundingBox())!.width).toBeGreaterThan(narrow + 300)

  await page.getByTestId('toggle-chat').click()

  await expect(page.getByTestId('toggle-chat')).toHaveText('Ukryj czat')
  await expect(page.getByTestId('chat-panel')).toBeInViewport()
  // Panel był tylko schowany – wpisany tekst nie zniknął.
  await expect(page.getByTestId('chat-input')).toHaveValue('szkic wiadomości')
})

test('hidden chat stays hidden after a page reload', async ({ page }) => {
  await page.goto('/')
  await page.getByTestId('toggle-chat').click()
  await expect(page.getByTestId('chat-panel')).not.toBeInViewport()

  await page.reload()

  await expect(page.getByTestId('toggle-chat')).toHaveText('Pokaż czat')
  await expect(page.getByTestId('chat-panel')).not.toBeInViewport()
})
