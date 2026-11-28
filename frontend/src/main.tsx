// Punkt wejścia frontendu: podłącza style Mantine i AG Grid, a potem rysuje aplikację.
import '@mantine/core/styles.css'
import { MantineProvider } from '@mantine/core'
import { AllCommunityModule, ModuleRegistry } from 'ag-grid-community'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.tsx'

// AG Grid od wersji 33 wymaga jawnej rejestracji modułów; bierzemy wszystkie darmowe.
ModuleRegistry.registerModules([AllCommunityModule])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <MantineProvider>
      <App />
    </MantineProvider>
  </StrictMode>,
)
