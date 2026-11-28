// Akcja „Usuń zamówienie” z menu kontekstowego na stałej definicji master-detail.
// Test usuwa prawdziwe zamówienie z bazy (reset bazy: sql/01_restore_database.sql).
import { expect, test } from '@playwright/test'
import { block, cell, columnFilter, expectReady, openExample } from './helpers'

test('usunięcie zamówienia z potwierdzeniem usuwa wiersz z grida', async ({ page }) => {
  await openExample(page, 'master-detail')
  await expectReady(page, 'grid-customers')

  // Klient z największą liczbą zamówień (sortowanie malejąco po „Liczba zamówień”).
  const header = block(page, 'grid-customers').getByRole('columnheader', { name: 'Liczba zamówień' })
  await header.click()
  await header.click()
  await block(page, 'grid-customers').getByRole('row').nth(2).getByRole('gridcell').first().click()
  await expectReady(page, 'grid-orders')

  const count = page.getByTestId('grid-orders-count')
  const before = Number((await count.textContent())?.split(' ')[0])
  const firstOrder = block(page, 'grid-orders').getByRole('gridcell', { name: /^SO\d+$/ }).first()
  const orderNumber = (await firstOrder.textContent())!.trim()

  // Prawy przycisk → menu → „Usuń zamówienie” → okno potwierdzenia.
  await firstOrder.click({ button: 'right' })
  await page.getByTestId('grid-orders-context-menu').getByRole('menuitem', { name: 'Usuń zamówienie' }).click()
  await expect(page.getByText('Czy na pewno usunąć zamówienie?')).toBeVisible()
  await page.getByTestId('confirm-action-ok').click()

  await expect(count).toHaveText(new RegExp(`^${before - 1} `))
  await expect(block(page, 'grid-orders').getByRole('gridcell', { name: orderNumber, exact: true })).toHaveCount(0)
})

test('anulowanie potwierdzenia nie usuwa zamówienia', async ({ page }) => {
  await openExample(page, 'master-detail')
  await expectReady(page, 'grid-customers')
  await columnFilter(page, 'grid-customers', 'Klient').fill('Aaron Adams')
  await expect(cell(page, 'grid-customers', 'Aaron Alexander')).toBeHidden()
  await cell(page, 'grid-customers', 'Aaron Adams').click()
  await expectReady(page, 'grid-orders')

  await cell(page, 'grid-orders', 'SO56918').click({ button: 'right' })
  await page.getByRole('menuitem', { name: 'Usuń zamówienie' }).click()
  await page.getByRole('button', { name: 'Anuluj' }).click()

  await expect(page.getByTestId('grid-orders-count')).toHaveText('1 wiersz')
  await expect(cell(page, 'grid-orders', 'SO56918')).toBeVisible()
})
