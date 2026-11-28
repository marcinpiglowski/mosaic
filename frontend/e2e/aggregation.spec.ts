// Agregacja w backendzie na stałej definicji „Sprzedaż wg krajów” (bez agenta).
import { expect, test } from '@playwright/test'
import { block, cell, expectReady, openExample } from './helpers'

// Liczba z tekstu (np. „3 845 wierszy” albo „3845”) – bez spacji i jednostek.
const numberIn = (text: string | null) => Number((text ?? '').replace(/\D/g, ''))

test.beforeEach(async ({ page }) => {
  await openExample(page, 'sales-by-country')
  await expectReady(page, 'chart-chart')
  await expectReady(page, 'grid-countries')
})

test('aggregated grid shows one row per country with labelled computed columns', async ({ page }) => {
  await expect(page.getByTestId('grid-countries-count')).toHaveText('6 wierszy')
  const headers = block(page, 'grid-countries').getByRole('columnheader')
  for (const label of [
    'Kraj',
    'Wartość netto',
    'Liczba zamówień',
    'Wartość netto (maks.)',
    'Data zamówienia (najwcześniej)',
    'Data zamówienia (najpóźniej)',
  ]) {
    await expect(headers.filter({ hasText: label }).first()).toBeAttached()
  }
  await expect(cell(page, 'grid-countries', 'France')).toBeVisible()
  await expect(block(page, 'chart-chart')).toContainText('Wartość netto')
})

test('clicking the biggest country bar shows that many orders below', async ({ page }) => {
  // Pierwszy wiersz podsumowania = kraj z największą sprzedażą = pierwszy słupek wykresu.
  const firstRow = block(page, 'grid-countries').getByRole('row').nth(2)
  const orderCount = numberIn(await firstRow.getByRole('gridcell').nth(2).textContent())

  const chart = block(page, 'chart-chart').locator('svg').first()
  const box = await chart.boundingBox()
  if (!box) throw new Error('chart not rendered')
  // Oś X zaczyna się 60 px od lewej, 6 kategorii; klikamy środek pierwszego słupka przy osi.
  const slot = (box.width - 80) / 6
  await page.mouse.click(box.x + 60 + slot / 2, box.y + box.height - 45)

  await expectReady(page, 'grid-orders')
  expect(numberIn(await page.getByTestId('grid-orders-count').textContent())).toBe(orderCount)
  await page.screenshot({ path: 'test-results/sales-by-country.png' })
})
