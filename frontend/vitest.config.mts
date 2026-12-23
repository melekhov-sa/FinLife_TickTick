import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// Юнит-тесты логики фронта (даты, деньги, разбор ошибок). Запуск: npm test.
// Приложение живёт по Москве — тесты тоже: иначе на машине в другом поясе
// даты «съезжали» бы не так, как у пользователя.
process.env.TZ = "Europe/Moscow";

export default defineConfig({
  resolve: {
    alias: { "@": fileURLToPath(new URL(".", import.meta.url)) },
  },
  test: {
    include: ["**/*.test.ts"],
    exclude: ["node_modules/**", ".next/**", "e2e/**"],
    environment: "node",
    env: { TZ: "Europe/Moscow" },
  },
});
