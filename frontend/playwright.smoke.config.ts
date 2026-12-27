import { defineConfig, devices } from "@playwright/test";

// Сквозная проверка главных сценариев (npm run test:smoke). Идёт на
// локальном стенде CI — джоб «Сквозная проверка (браузер)»: Postgres,
// настоящий бэкенд, прод-сборка фронта, вход паролем smoke-пользователя.
// Против прода не запускать: сценарии создают данные.
export default defineConfig({
  testDir: "./e2e/smoke",
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: process.env.CI
    ? [["list"], ["junit", { outputFile: "smoke-report.xml" }]]
    : "list",
  use: {
    baseURL: process.env.SMOKE_BASE_URL || "http://localhost:3000",
    trace: "off",
    // Без него застрявший клик ждёт до общего тайм-аута теста (60 с)
    actionTimeout: 15_000,
  },
  projects: [
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } },
    },
  ],
});
