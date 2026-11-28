// Formatowanie wartości według typu i jednostki kolumny z katalogu (USD, %, szt.).
import type { CatalogColumn } from '../types'

const numberFormat = new Intl.NumberFormat('pl-PL', { maximumFractionDigits: 2 })
const moneyFormat = new Intl.NumberFormat('pl-PL', { style: 'currency', currency: 'USD' })

export function formatValue(value: unknown, column?: CatalogColumn): string {
  if (value === null || value === undefined) return ''
  if (typeof value !== 'number' || !column) return String(value)
  if (column.unit === 'USD') return moneyFormat.format(value)
  // Procedury zwracają procenty jako liczby procentowe (12.5 = 12,5%).
  if (column.unit === '%') return `${numberFormat.format(value)}%`
  if (column.unit) return `${numberFormat.format(value)} ${column.unit}`
  // Identyfikatory (klucz albo kolumna wskazująca encję, np. ID zamówienia) bez spacji tysięcy.
  return column.role === 'key' || column.refers_to ? String(value) : numberFormat.format(value)
}

// Polska odmiana: 1 wiersz, 2–4 wiersze, 5 wierszy, 22 wiersze, 112 wierszy.
export function formatRowCount(count: number): string {
  const lastDigit = count % 10
  const lastTwo = count % 100
  const word =
    count === 1 ? 'wiersz' : lastDigit >= 2 && lastDigit <= 4 && (lastTwo < 12 || lastTwo > 14) ? 'wiersze' : 'wierszy'
  return `${count.toLocaleString('pl-PL')} ${word}`
}

export function isNumericColumn(column?: CatalogColumn): boolean {
  return column?.type === 'int' || column?.type === 'decimal'
}
