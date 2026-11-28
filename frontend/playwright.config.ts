import { defineConfig, devices } from '@playwright/test'

// Konfiguracja testów end-to-end (Playwright).
// Testy z tagiem @llm (prawdziwy agent) pomija `npm run test:e2e`;
// uruchamiamy je ręcznie: `npm run test:e2e:llm`.
export default defineConfig({
  testDir: './e2e',
  reporter: 'list',
  // Testy działają na jednej, wspólnej bazie – uruchamiamy je po kolei.
  workers: 1,
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1600, height: 1000 } } }],
  // Playwright sam uruchamia backend (FastAPI) i frontend (Vite) albo używa już działających.
  webServer: [
    {
      command: 'uv run uvicorn app.api:create_app --factory --port 8000',
      cwd: '../backend',
      url: 'http://localhost:8000/health',
      reuseExistingServer: true,
    },
    {
      command: 'npm run dev',
      url: 'http://localhost:5173',
      reuseExistingServer: true,
    },
  ],
})
