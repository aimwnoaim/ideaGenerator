import { defineConfig, devices } from "@playwright/test";

const processEnv = (globalThis as typeof globalThis & {
  process?: { env?: Record<string, string | undefined> };
}).process?.env ?? {};
const uiPort = Number(processEnv.UI_PORT ?? "5197");

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  timeout: 240000,
  retries: processEnv.CI ? 1 : 0,
  reporter: processEnv.CI ? "github" : "list",
  outputDir: "./test-results",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: `http://127.0.0.1:${uiPort}`,
    trace: "retain-on-failure",
  },
  webServer: {
    command: `npm run dev -- --host 127.0.0.1 --port ${uiPort} --strictPort`,
    url: `http://127.0.0.1:${uiPort}`,
    reuseExistingServer: false,
    env: { API_PROXY_TARGET: processEnv.API_PROXY_TARGET ?? "http://127.0.0.1:18000" },
  },
});
