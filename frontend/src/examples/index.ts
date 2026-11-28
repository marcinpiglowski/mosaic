// Ręcznie napisane definicje widoków (etap 2) – do menu „Przykłady” i testów Playwright.
// Backend sprawdza w testach, że każda z nich przechodzi walidator.
import type { ViewDefinition } from '../types'
import masterDetail from './master-detail.json'
import ordersByYear from './orders-by-year.json'
import productOrders from './product-orders.json'
import salesByCountry from './sales-by-country.json'
import salesDashboard from './sales-dashboard.json'

export const EXAMPLES: { id: string; view: ViewDefinition }[] = [
  { id: 'master-detail', view: masterDetail as ViewDefinition },
  { id: 'sales-dashboard', view: salesDashboard as ViewDefinition },
  // Dwa przykłady na płachtach: filtr zamiast dedykowanej procedury.
  { id: 'orders-by-year', view: ordersByYear as ViewDefinition },
  { id: 'product-orders', view: productOrders as ViewDefinition },
  // Agregacja w backendzie: suma, liczba, min i max per kraj.
  { id: 'sales-by-country', view: salesByCountry as ViewDefinition },
]
