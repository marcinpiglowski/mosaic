import { expect, test } from '@playwright/test'

test('strona otwiera się z menu, tablicą i czatem', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByTestId('app-menu')).toBeVisible()
  await expect(page.getByTestId('board')).toBeVisible()
  await expect(page.getByTestId('chat-panel')).toBeVisible()
  // Znaczek w nagłówku potwierdza, że backend połączył się z bazą.
  await expect(page.getByTestId('health-ok')).toHaveText('Baza: AdventureWorksPOC')
})
