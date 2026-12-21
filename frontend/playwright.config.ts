import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";
import {
  E2E_API_BASE_URL,
  E2E_API_PORT,
  E2E_WEB_BASE_URL,
  E2E_WEB_PORT,
  buildServerEnv,
  getE2EPython,
  requireSafeTestDatabaseUrl,
  resolveViteApiBaseUrl,
} from "./e2e/support/safety";

const FRONTEND_DIR = path.dirname(fileURLToPath(import.meta.url));
const ROOT_DIR = path.resolve(FRONTEND_DIR, "..");
const BACKEND_DIR = path.join(ROOT_DIR, "backend");
const PYTHON = getE2EPython();

// Fail fast before any server starts if the test database is missing or unsafe.
const testDatabaseUrl = requireSafeTestDatabaseUrl();
const viteApiBaseUrl = resolveViteApiBaseUrl();

export default defineConfig({
  testDir: "./e2e",
  outputDir: "./test-results",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"]],
  globalTeardown: "./e2e/global-teardown.ts",
  use: {
    baseURL: E2E_WEB_BASE_URL,
    browserName: "chromium",
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    video: "off",
    viewport: { width: 1440, height: 900 },
  },
  projects: [{ name: "chromium" }],
  webServer: [
    {
      command: `"${PYTHON}" scripts/e2e_server.py`,
      cwd: BACKEND_DIR,
      url: `${E2E_API_BASE_URL}/health`,
      env: buildServerEnv(
        {
          TEST_DATABASE_URL: testDatabaseUrl,
          E2E_API_PORT: String(E2E_API_PORT),
        },
        ["DATABASE_URL", "AUTO_SEED", "API_PORT", "VITE_API_BASE_URL"],
      ),
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: "pipe",
      stderr: "pipe",
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${E2E_WEB_PORT} --strictPort --bypass-lock`,
      cwd: FRONTEND_DIR,
      url: E2E_WEB_BASE_URL,
      env: buildServerEnv(
        { VITE_API_BASE_URL: viteApiBaseUrl },
        ["DATABASE_URL", "TEST_DATABASE_URL", "GADA_PG_TEST_MODE"],
      ),
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: "pipe",
      stderr: "pipe",
    },
  ],
});
