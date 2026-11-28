// Pomocnicze funkcje testów e2e: otwieranie przykładów i odczyt gridów.
import { expect, type Locator, type Page } from '@playwright/test'

export async function openExample(page: Page, exampleId: string) {
  await page.goto('/')
  await page.getByTestId('menu-examples').click()
  await page.getByTestId(`example-${exampleId}`).click()
}

export function block(page: Page, testId: string): Locator {
  return page.getByTestId(testId)
}

// Komórka danych o podanej treści w gridzie (pomija wiersz filtrów).
export function cell(page: Page, gridTestId: string, text: string | RegExp): Locator {
  return block(page, gridTestId).getByRole('gridcell', { name: text, exact: true }).first()
}

// Pole filtra kolumny (AG Grid nadaje mu etykietę „<nagłówek> Filter Input”).
export function columnFilter(page: Page, gridTestId: string, header: string): Locator {
  return block(page, gridTestId).getByRole('textbox', { name: `${header} Filter Input` })
}

export async function expectReady(page: Page, testId: string) {
  await expect(block(page, testId)).toHaveAttribute('data-status', 'ready', { timeout: 15_000 })
}
