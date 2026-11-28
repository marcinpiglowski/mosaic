// Zapis widoku i otwarcie go z menu „Widoki” po odświeżeniu strony (bez agenta).
import { expect, test } from '@playwright/test'
import { expectReady, openExample } from './helpers'

test('zapisany widok otwiera się z menu po odświeżeniu strony', async ({ page, request }) => {
  const name = `E2E ${Date.now()}`
  await openExample(page, 'sales-dashboard')
  await expectReady(page, 'chart-monthly')

  await page.getByTestId('save-view').click()
  await page.getByTestId('save-view-name').fill(name)
  await page.getByTestId('save-view-ok').click()
  await expect(page.getByTestId('view-saved-as')).toHaveText(`zapisany jako „${name}”`)

  try {
    await page.reload()
    await expect(page.getByTestId('board')).toContainText('Tablica jest pusta')
    await page.getByTestId('menu-views').click()
    await page.getByTestId('menu-views-list').getByRole('menuitem', { name }).click()

    await expect(page.getByTestId('view-title')).toHaveText('Sprzedaż w roku')
    await expect(page.getByTestId('view-saved-as')).toHaveText(`zapisany jako „${name}”`)
    await expectReady(page, 'chart-monthly')
    await expectReady(page, 'chart-categories')
  } finally {
    // Sprzątanie: usuwamy testowy widok przez API.
    const views: { id: number; name: string }[] = await (await request.get('/api/views')).json()
    const saved = views.find((view) => view.name === name)
    if (saved) await request.delete(`/api/views/${saved.id}`)
  }
})
