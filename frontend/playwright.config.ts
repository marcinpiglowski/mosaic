import { defineConfig, devices } from '@playwright/test'

// Konfiguracja testów end-to-end (Playwright).
// Testy z tagiem @llm (prawdziwy agent) pomija `npm run test:e2e`;
// uruchamiamy je ręcznie: `npm run test:e2e:llm`.
export default defineConfig({
  testDir: './e2e',
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  // Playwright sam uruchamia serwer deweloperski Vite (albo używa już działającego).
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5173',
    reuseExistingServer: true,
  },
})
