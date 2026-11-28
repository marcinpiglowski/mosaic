// Renderer na stałej definicji „Sprzedaż w roku”: lista lat, wykresy i drill-down (bez agenta).
import { expect, test } from '@playwright/test'
import { block, cell, expectReady, openExample } from './helpers'

test.beforeEach(async ({ page }) => {
  await openExample(page, 'sales-dashboard')
  await expectReady(page, 'chart-monthly')
  await expectReady(page, 'chart-categories')
})

test('rok jest wybrany domyślnie, wykresy są narysowane, produkty czekają na kategorię', async ({ page }) => {
  await expect(page.getByTestId('select-year-input')).toHaveValue('2025')
  await expect(block(page, 'chart-monthly').locator('svg')).toBeVisible()
  await expect(block(page, 'chart-monthly')).toContainText('Marża %')
  await expect(block(page, 'chart-categories')).toContainText('Bikes')
  await expect(block(page, 'grid-products')).toContainText('Wybierz pozycję w „Udział kategorii w przychodzie”')
})

test('zmiana roku przeładowuje wykresy', async ({ page }) => {
  await page.getByTestId('select-year-input').click()
  await page.getByRole('option', { name: '2023' }).click()

  await expect(page.getByTestId('select-year-input')).toHaveValue('2023')
  await expectReady(page, 'chart-monthly')
  await expectReady(page, 'chart-categories')
})

test('kliknięcie wycinka kategorii pokazuje produkty tej kategorii (drill-down)', async ({ page }) => {
  // „Bikes” to ponad 80% przychodu – zajmuje całą lewą połowę koła (środek wykresu: 50%, 55%).
  const chart = block(page, 'chart-categories').locator('svg').first()
  const box = await chart.boundingBox()
  if (!box) throw new Error('chart not rendered')
  await page.mouse.click(box.x + box.width * 0.5 - 40, box.y + box.height * 0.55)

  await expectReady(page, 'grid-products')
  await expect(cell(page, 'grid-products', 'Mountain-100 Black, 38')).toBeVisible()
  await expect(cell(page, 'grid-products', /^(Accessories|Clothing|Components)$/)).toBeHidden()
})
