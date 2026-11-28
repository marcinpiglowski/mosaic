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

test('A and B: master-detail from chat, then a third grid keeping existing ones @llm', async ({ page }) => {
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

test('H and I: views on data sheets built from chat @llm', async ({ page }) => {
  test.setTimeout(3 * AGENT_TIMEOUT)
  await page.goto('/')

  // H: rok z comboboxa → zamówienia z płachty (filtr roku) → pozycje zamówienia.
  await ask(
    page,
    'Potrzebuję widoku master-detail: na górze combobox z latami, pod nim zamówienia z wybranego roku, a na dole pozycje klikniętego zamówienia.',
  )
  await expect(gridsOnBoard(page)).toHaveCount(2)
  const ordersId = (await gridsOnBoard(page).nth(0).getAttribute('data-testid'))!
  const linesId = (await gridsOnBoard(page).nth(1).getAttribute('data-testid'))!
  const yearInput = page.getByTestId('board').locator('[data-testid^="select-"][data-testid$="-input"]')
  await yearInput.click()
  await page.getByRole('option', { name: '2022' }).click()
  await expect(page.getByTestId(`${ordersId}-count`)).toHaveText('1691 wierszy', { timeout: 15_000 })
  await columnFilter(page, ordersId, 'Numer').fill('SO43659')
  await expect(page.getByTestId(ordersId).getByRole('gridcell', { name: /^SO\d+$/ })).toHaveCount(1)
  await cell(page, ordersId, 'SO43659').click()
  await expect(page.getByTestId(`${linesId}-count`)).toHaveText('12 wierszy', { timeout: 15_000 })
  await page.screenshot({ path: 'test-results/chat-h.png' })

  // I: nowy widok – produkt → zamówienia, na których występuje.
  await page.getByTestId('menu-new-view').click()
  await ask(page, 'Pokaż listę produktów, a pod nią zamówienia, na których występuje zaznaczony produkt.')
  await expect(gridsOnBoard(page)).toHaveCount(2)
  const productsId = (await gridsOnBoard(page).nth(0).getAttribute('data-testid'))!
  const productLinesId = (await gridsOnBoard(page).nth(1).getAttribute('data-testid'))!
  await expectReady(page, productsId)
  await expect(gridsOnBoard(page).nth(1)).toHaveAttribute('data-status', 'waiting')
  await columnFilter(page, productsId, 'Produkt').fill('LL Touring Frame - Blue, 58')
  await expect(cell(page, productsId, 'Adjustable Race')).toBeHidden()
  await cell(page, productsId, 'LL Touring Frame - Blue, 58').click()
  await expectReady(page, productLinesId)
  await expect(cell(page, productLinesId, /^SO\d+$/)).toBeVisible()
  await page.screenshot({ path: 'test-results/chat-i.png' })
})

test('K: sales per country report from chat uses backend aggregation @llm', async ({ page }) => {
  test.setTimeout(2 * AGENT_TIMEOUT)
  await page.goto('/')

  await ask(page, 'Potrzebuję raport, gdzie będę widzieć, jaka jest sprzedaż w każdym kraju.')
  const blocks = page.getByTestId('board').locator('[data-testid^="grid-"][data-status], [data-testid^="chart-"][data-status]')
  await expect(blocks.first()).toBeVisible()
  for (const blockLocator of await blocks.all()) {
    await expect(blockLocator).toHaveAttribute('data-status', 'ready', { timeout: 15_000 })
  }
  // Jeden wiersz/słupek na kraj – na tablicy widać nazwy krajów.
  await expect(page.getByTestId('board')).toContainText('United States')
  await expect(page.getByTestId('board')).toContainText('France')
  await page.screenshot({ path: 'test-results/chat-k.png' })
})

test('D, E, F and G: charts, drill-down, saving from chat and a missing block @llm', async ({ page, request }) => {
  test.setTimeout(5 * AGENT_TIMEOUT)
  const name = `Sprzedaż roczna ${Date.now()}`
  await page.goto('/')

  await ask(
    page,
    'Pokaż sprzedaż miesięczną w wybranym roku jako słupki z linią marży, a obok udział kategorii produktów na wykresie kołowym.',
  )
  const charts = page.getByTestId('board').locator('[data-testid^="chart-"][data-status]')
  await expect(charts).toHaveCount(2)
  await expect(charts.nth(0)).toHaveAttribute('data-status', 'ready', { timeout: 15_000 })
  await expect(charts.nth(1)).toHaveAttribute('data-status', 'ready', { timeout: 15_000 })

  await ask(page, 'Po kliknięciu kategorii na wykresie pokaż produkty z tej kategorii.')
  await expect(gridsOnBoard(page)).toHaveCount(1)
  await expect(gridsOnBoard(page).first()).toHaveAttribute('data-status', 'waiting')

  try {
    await ask(page, `Zapisz to jako »${name}«.`)
    await expect(page.getByTestId('view-saved-as')).toHaveText(`zapisany jako „${name}”`)

    // G: prośba spoza katalogu nie zmienia widoku.
    await ask(page, 'Pokaż klientów na mapie.')
    await expect(page.getByTestId('chat-agent-message').last()).toContainText(/map/i)
    await expect(charts).toHaveCount(2)

    await page.reload()
    await page.getByTestId('menu-views').click()
    await page.getByTestId('menu-views-list').getByRole('menuitem', { name }).click()
    await expect(charts).toHaveCount(2)
    await expect(gridsOnBoard(page)).toHaveCount(1)
  } finally {
    const views: { id: number; name: string }[] = await (await request.get('/api/views')).json()
    const saved = views.find((view) => view.name === name)
    if (saved) await request.delete(`/api/views/${saved.id}`)
  }
})
