// Widoki na płachtach (filtry w pamięci backendu) na stałych definicjach – bez agenta.
import { expect, test } from '@playwright/test'
import { block, cell, columnFilter, expectReady, openExample } from './helpers'

test('orders of the chosen year come from the sheet filter and show their lines', async ({ page }) => {
  await openExample(page, 'orders-by-year')
  await expectReady(page, 'grid-orders')
  await expect(page.getByTestId('select-year-input')).toHaveValue('2025')
  await expect(block(page, 'grid-lines')).toContainText('Wybierz pozycję w „Zamówienia z wybranego roku”')

  await page.getByTestId('select-year-input').click()
  await page.getByRole('option', { name: '2022' }).click()
  // W 2022 jest 1691 zamówień – lista się przeładowała i zawiera tylko ten rok.
  await expect(page.getByTestId('grid-orders-count')).toHaveText('1691 wierszy')

  await columnFilter(page, 'grid-orders', 'Numer').fill('SO43659')
  // Filtr kolumny działa z opóźnieniem – czekamy, aż zostanie jedno zamówienie.
  await expect(block(page, 'grid-orders').getByRole('gridcell', { name: /^SO\d+$/ })).toHaveCount(1)
  await cell(page, 'grid-orders', 'SO43659').click()

  await expectReady(page, 'grid-lines')
  await expect(page.getByTestId('grid-lines-count')).toHaveText('12 wierszy')
})

test('selecting a product shows the orders that contain it', async ({ page }) => {
  await openExample(page, 'product-orders')
  await expectReady(page, 'grid-products')
  await expect(block(page, 'grid-lines')).toContainText('Wybierz pozycję w „Produkty”')

  await columnFilter(page, 'grid-products', 'Produkt').fill('LL Touring Frame - Blue, 58')
  // Pierwszy produkt alfabetycznie znika, gdy filtr zadziała.
  await expect(cell(page, 'grid-products', 'Adjustable Race')).toBeHidden()
  await cell(page, 'grid-products', 'LL Touring Frame - Blue, 58').click()

  await expectReady(page, 'grid-lines')
  await expect(page.getByTestId('grid-lines-count')).toHaveText(/^\d+ wiersz/)
  await expect(cell(page, 'grid-lines', /^SO\d+$/)).toBeVisible()
})

test('a selected row without a value in the bound field shows no rows instead of the whole sheet', async ({
  page,
  request,
}) => {
  // Widok zapisany przez API: pozycje z kategorii zaznaczonego produktu.
  const name = `E2E pusta kategoria ${Date.now()}`
  const definition = {
    title: 'Pozycje z kategorii produktu',
    layout: { direction: 'column', items: ['products', 'lines'] },
    components: [
      { id: 'products', type: 'grid', title: 'Produkty', source: { name: 'app.GetProducts', params: {} } },
      {
        id: 'lines',
        type: 'grid',
        title: 'Pozycje z tej kategorii',
        source: { name: 'app.GetOrderLinesSheet', params: { CategoryID: { from: 'products', field: 'CategoryID' } } },
      },
    ],
  }
  const saved: { id: number } = await (await request.post('/api/views', { data: { name, definition } })).json()
  try {
    await page.goto('/')
    await page.getByTestId('menu-views').click()
    await page.getByTestId('menu-views-list').getByRole('menuitem', { name }).click()
    await expectReady(page, 'grid-products')

    // „Adjustable Race” to część bez kategorii (CategoryID = NULL).
    await cell(page, 'grid-products', 'Adjustable Race').click()

    await expect(block(page, 'grid-lines')).toHaveAttribute('data-status', 'ready')
    await expect(block(page, 'grid-lines')).toContainText('Brak danych.')
  } finally {
    await request.delete(`/api/views/${saved.id}`)
  }
})

test('grid header warns when the backend returned only the beginning of a list', async ({ page }) => {
  // Podmieniona odpowiedź: 2 wiersze z 50 000 (tak wygląda płachta bez filtrów ponad limit).
  await page.route('**/api/data/app.GetOrdersSheet*', (route) =>
    route.fulfill({
      json: {
        columns: ['SalesOrderID', 'SalesOrderNumber'],
        rows: [
          { SalesOrderID: 1, SalesOrderNumber: 'SO1' },
          { SalesOrderID: 2, SalesOrderNumber: 'SO2' },
        ],
        total_rows: 50_000,
      },
    }),
  )
  await openExample(page, 'orders-by-year')
  await expectReady(page, 'grid-orders')

  await expect(page.getByTestId('grid-orders-count')).toHaveText('pokazano 2 z 50 000 wierszy')
})
