// Katalog z backendu dostępny w każdym komponencie bez przekazywania go przez propsy
// (React Context – wbudowany mechanizm Reacta, nie dodatkowa biblioteka).
import { createContext, useContext } from 'react'
import type { Catalog, CatalogColumn, CatalogDataSource, QueryResult } from './types'

export const CatalogContext = createContext<Catalog>({ datasources: [], actions: [] })

const NO_COLUMNS: CatalogColumn[] = []

export function useDataSource(name: string): CatalogDataSource | undefined {
  return useContext(CatalogContext).datasources.find((source) => source.name === name)
}

// Opis kolumn danych komponentu: dla agregacji – z odpowiedzi backendu (column_info),
// w przeciwnym razie – z katalogu.
export function useColumns(sourceName: string, result: QueryResult | null): CatalogColumn[] {
  const catalogColumns = useDataSource(sourceName)?.columns ?? NO_COLUMNS
  return result?.column_info ?? catalogColumns
}
