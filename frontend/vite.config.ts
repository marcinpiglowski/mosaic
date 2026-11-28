import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Konfiguracja serwera deweloperskiego Vite.
// Proxy: zapytania z przeglądarki na /api/... trafiają do backendu FastAPI
// (http://localhost:8000/...), więc frontend i backend wyglądają jak jedna strona (bez CORS).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
