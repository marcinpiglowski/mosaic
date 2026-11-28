// Renderer na stałej definicji „Klienci, zamówienia i pozycje” (bez agenta).
import { expect, test } from '@playwright/test'
import { block, cell, columnFilter, expectReady, openExample } from './helpers'

test.beforeEach(async ({ page }) => {
  await openExample(page, 'master-detail')
  await expectReady(page, 'grid-customers')
})

test('customers grid loads and dependent grids wait for a selection', async ({ page }) => {
  await expect(page.getByTestId('view-title')).toHaveText('Klienci, zamówienia i pozycje')
  await expect(page.getByTestId('grid-customers-count')).toHaveText('19 820 wierszy')
  await expect(block(page, 'grid-orders')).toHaveAttribute('data-status', 'waiting')
  await expect(block(page, 'grid-orders')).toContainText('Wybierz pozycję w „Klienci”')
  await expect(block(page, 'grid-lines')).toContainText('Wybierz pozycję w „Zamówienia wybranego klienta”')
})

test('sorting by a column reorders rows', async ({ page }) => {
  const header = block(page, 'grid-customers').getByRole('columnheader', { name: 'Liczba zamówień' })
  // Pierwsze kliknięcie – rosnąco, drugie – malejąco.
  await header.click()
  await header.click()

  await expect(header).toHaveAttribute('aria-sort', 'descending')
  // Wiersze 0 i 1 to nagłówek i filtry; liczba zamówień jest w ostatniej kolumnie.
  const orderCount = async (rowIndex: number) =>
    parseInt((await block(page, 'grid-customers').getByRole('row').nth(rowIndex).getByRole('gridcell').last().textContent()) ?? '')
  const [first, second] = [await orderCount(2), await orderCount(3)]
  expect(first).toBeGreaterThan(1)
  expect(first).toBeGreaterThanOrEqual(second)
})

test('column filter narrows the customer list', async ({ page }) => {
  await columnFilter(page, 'grid-customers', 'Klient').fill('Aaron Adams')

  await expect(cell(page, 'grid-customers', 'Aaron Adams')).toBeVisible()
  await expect(cell(page, 'grid-customers', 'Aaron Alexander')).toBeHidden()
})

test('selecting a customer shows its orders and selecting an order shows its lines', async ({ page }) => {
  await columnFilter(page, 'grid-customers', 'Klient').fill('Aaron Adams')
  // Filtr działa z opóźnieniem – czekamy, aż lista się zawęzi, zanim klikniemy wiersz.
  await expect(cell(page, 'grid-customers', 'Aaron Alexander')).toBeHidden()
  await cell(page, 'grid-customers', 'Aaron Adams').click()

  await expectReady(page, 'grid-orders')
  await expect(page.getByTestId('grid-orders-count')).toHaveText('1 wiersz')
  await cell(page, 'grid-orders', 'SO56918').click()

  await expectReady(page, 'grid-lines')
  await expect(page.getByTestId('grid-lines-count')).toHaveText('4 wiersze')
  await expect(cell(page, 'grid-lines', 'Sport-100 Helmet, Red')).toBeVisible()
})

test('changing the customer clears the order selection and its lines', async ({ page }) => {
  await columnFilter(page, 'grid-customers', 'Klient').fill('Aaron A')
  await expect(cell(page, 'grid-customers', 'Aaron Baker')).toBeHidden()
  await cell(page, 'grid-customers', 'Aaron Adams').click()
  await cell(page, 'grid-orders', 'SO56918').click()
  await expectReady(page, 'grid-lines')

  await cell(page, 'grid-customers', 'Aaron Allen').click()

  await expectReady(page, 'grid-orders')
  await expect(block(page, 'grid-lines')).toHaveAttribute('data-status', 'waiting')
})
