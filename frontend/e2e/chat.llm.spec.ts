// Scenariusze demo przez czat z prawdziwym agentem (tag @llm – uruchamiane ręcznie,
// npm run test:e2e:llm; kosztuje i trwa dłużej). Sprawdzamy strukturę, nie dokładne odpowiedzi.
import { expect, test, type Page } from '@playwright/test'
import { cell, columnFilter, expectReady } from './helpers'

const AGENT_TIMEOUT = 120_000

async function ask(page: Page, message: string) {
  await page.getByTestId('chat-input').fill(message)
  await page.getByTestId('chat-send').click()
  await expect(page.getByTestId('chat-status')).toBeVisible()
  await expect(page.getByTestId('chat-status')).toBeHidden({ timeout: AGENT_TIMEOUT })
  await expect(page.getByTestId('chat-error')).toHaveCount(0)
}

// Grid o podanym tytule nagłówka (agent sam wybiera id i tytuły, więc szukamy po treści).
function gridsOnBoard(page: Page) {
  return page.getByTestId('board').locator('[data-testid^="grid-"][data-status]')
}

test('A i B: master-detail z czatu, potem trzeci grid bez zmiany istniejących @llm', async ({ page }) => {
  test.setTimeout(4 * AGENT_TIMEOUT)
  await page.goto('/')

  await ask(
    page,
    'Potrzebuję dwóch list: na górze wszyscy klienci, na dole zamówienia wybranego klienta. Chcę sortować i filtrować.',
  )
  await expect(gridsOnBoard(page)).toHaveCount(2)
  const [customers, orders] = [gridsOnBoard(page).nth(0), gridsOnBoard(page).nth(1)]
  const customersId = await customers.getAttribute('data-testid')
  const ordersId = await orders.getAttribute('data-testid')
  await expectReady(page, customersId!)
  await expect(orders).toHaveAttribute('data-status', 'waiting')

  // Master-detail działa: wybór klienta ładuje jego zamówienia.
  await columnFilter(page, customersId!, 'Klient').fill('Aaron Adams')
  await expect(cell(page, customersId!, 'Aaron Alexander')).toBeHidden()
  await cell(page, customersId!, 'Aaron Adams').click()
  await expectReady(page, ordersId!)
  await expect(cell(page, ordersId!, 'SO56918')).toBeVisible()

  await ask(page, 'Dodaj pod spodem pozycje zaznaczonego zamówienia z nazwą produktu.')
  await expect(gridsOnBoard(page)).toHaveCount(3)
  // Istniejące gridy zostały te same (te same id, zaznaczenie klienta zachowane).
  await expect(gridsOnBoard(page).nth(0)).toHaveAttribute('data-testid', customersId!)
  await expect(gridsOnBoard(page).nth(1)).toHaveAttribute('data-testid', ordersId!)
  const linesId = await gridsOnBoard(page).nth(2).getAttribute('data-testid')
  await cell(page, ordersId!, 'SO56918').click()
  await expectReady(page, linesId!)
  await expect(cell(page, linesId!, 'Sport-100 Helmet, Red')).toBeVisible()
  await page.screenshot({ path: 'test-results/chat-a-b.png' })
})
