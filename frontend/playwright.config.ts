import { defineConfig, devices } from "@playwright/test";
import { storageStatePath } from "./e2e/users";

/**
 * Tests de punta a punta. Levantan su propio backend (puerto 8001, base `crm_e2e` que se recrea
 * en cada corrida) y su propio frontend (puerto 3001, carpeta .next-e2e), así no tocan los
 * datos ni el servidor de desarrollo. Usan el Chrome instalado (no descargan navegadores).
 *
 *   npm run test:e2e
 */
const API_PORT = 8001;
const WEB_PORT = 3001;
const baseURL = `http://localhost:${WEB_PORT}`;
// cmd.exe (Windows) no acepta "/" en la ruta del ejecutable.
const python = process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";

const desktop = { ...devices["Desktop Chrome"], channel: "chrome", viewport: { width: 1280, height: 800 } };
const mobile = {
  ...devices["Desktop Chrome"],
  channel: "chrome",
  viewport: { width: 375, height: 812 },
  isMobile: true,
  hasTouch: true,
  deviceScaleFactor: 2
};

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: { baseURL, trace: "retain-on-failure", screenshot: "only-on-failure", locale: "es-AR", timezoneId: "America/Argentina/Buenos_Aires" },
  projects: [
    { name: "setup", testMatch: /auth\.setup\.ts/, use: desktop },
    { name: "desktop", testIgnore: /auth\.setup\.ts/, dependencies: ["setup"], use: { ...desktop, storageState: storageStatePath("admin") } },
    { name: "mobile", testIgnore: /auth\.setup\.ts/, dependencies: ["setup"], use: { ...mobile, storageState: storageStatePath("admin") } }
  ],
  webServer: [
    {
      command: `${python} scripts/e2e_server.py`,
      cwd: "../backend",
      url: `http://127.0.0.1:${API_PORT}/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: { E2E_API_PORT: String(API_PORT), E2E_FRONTEND_URL: baseURL }
    },
    {
      command: `npx next dev -p ${WEB_PORT}`,
      url: `${baseURL}/login`,
      reuseExistingServer: false,
      timeout: 180_000,
      env: { API_URL: `http://127.0.0.1:${API_PORT}`, AUTH_URL: baseURL, NEXT_DIST_DIR: ".next-e2e" }
    }
  ]
});
