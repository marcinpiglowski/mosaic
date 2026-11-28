// Katalog z backendu dostępny w każdym komponencie bez przekazywania go przez propsy
// (React Context – wbudowany mechanizm Reacta, nie dodatkowa biblioteka).
import { createContext, useContext } from 'react'
import type { Catalog, CatalogDataSource } from './types'

export const CatalogContext = createContext<Catalog>({ datasources: [], actions: [] })

export function useDataSource(name: string): CatalogDataSource | undefined {
  return useContext(CatalogContext).datasources.find((source) => source.name === name)
}
