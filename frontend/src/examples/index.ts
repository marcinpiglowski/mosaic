// Ręcznie napisane definicje widoków (etap 2) – do menu „Przykłady” i testów Playwright.
// Backend sprawdza w testach, że każda z nich przechodzi walidator.
import type { ViewDefinition } from '../types'
import masterDetail from './master-detail.json'
import salesDashboard from './sales-dashboard.json'

export const EXAMPLES: { id: string; view: ViewDefinition }[] = [
  { id: 'master-detail', view: masterDetail as ViewDefinition },
  { id: 'sales-dashboard', view: salesDashboard as ViewDefinition },
]
