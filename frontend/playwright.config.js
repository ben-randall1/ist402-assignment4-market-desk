import { defineConfig } from '@playwright/test'
const python = "'" + (process.env.PYTHON || 'python').replaceAll("'", "'\\''") + "'"
export default defineConfig({
  testDir: './tests', fullyParallel: false, workers: 1,
  use: { baseURL: 'http://127.0.0.1:8000', viewport: {width:1280,height:900}, trace: 'retain-on-failure' },
  webServer: {
    command: `cd .. && MARKET_OFFLINE=1 ${python} tests/serve_browser.py`,
    url: 'http://127.0.0.1:8000/api/status', reuseExistingServer: false,
  },
})
