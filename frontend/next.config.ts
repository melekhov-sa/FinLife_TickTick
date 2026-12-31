import type { NextConfig } from "next";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

// Server-side only — proxied by Next.js rewrites, never sent to the browser.
// In production this is set via BACKEND_URL env var (container name DNS).
const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

/**
 * Content-Security-Policy — главная защита от XSS: браузер выполняет и
 * загружает только то, что разрешено списком, остальное блокирует.
 * Включена 24.12 после двух дней в режиме Report-Only без единого отчёта
 * и проверки всех страниц на прод-сборке. Нарушения по-прежнему уходят в
 * журнал ошибок (Настройки → «Ошибки», источник «защита CSP»): если после
 * новой функции там появились записи — её что-то блокирует, расширить список.
 * Откатить быстро — вернуть имя заголовка Content-Security-Policy-Report-Only.
 *
 * 'unsafe-inline' в script-src — плата за встроенные скрипты Next без
 * nonce; внешние скрипты с чужих доменов всё равно запрещены.
 * img-src https: — обложки фильмов и карточек приходят с разных сайтов.
 * 'unsafe-eval' — только в `next dev`: React в режиме разработки собирает
 * стек ошибок через eval. `next build` всегда идёт с NODE_ENV=production.
 */
const DEV_EVAL = process.env.NODE_ENV === "production" ? "" : " 'unsafe-eval'";
const CSP = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${DEV_EVAL}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https:",
  "font-src 'self' data:",
  "connect-src 'self'",
  "media-src 'self' data: blob:",
  "worker-src 'self' blob:",
  "manifest-src 'self'",
  "frame-ancestors 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "report-uri /api/v2/system/csp-report",
].join("; ");

// Заголовки безопасности на все ответы (страницы, статика, прокси к API).
// HSTS без includeSubDomains: на поддоменах живут сторонние сервисы.
const SECURITY_HEADERS = [
  { key: "Strict-Transport-Security", value: "max-age=31536000" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "SAMEORIGIN" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
  { key: "Content-Security-Policy", value: CSP },
];

/**
 * Отпечаток контракта API (schemas/openapi.json, его пишет gen_api.py при
 * любой правке моделей ответа). Входит в метку сохранённого кэша запросов
 * (lib/queryPersist.ts): сменился формат ответа — кэш у всех сбросится сам.
 * Ручная метка дважды забывалась: 23.12 падали «Настройки», 31.12 — «Деньги».
 */
const API_SCHEMA_HASH = createHash("sha256")
  .update(readFileSync(path.join(process.cwd(), "schemas", "openapi.json"), "utf8").replace(/\r\n/g, "\n"))
  .digest("hex")
  .slice(0, 12);

const nextConfig: NextConfig = {
  output: "standalone",
  env: { NEXT_PUBLIC_API_SCHEMA_HASH: API_SCHEMA_HASH },
  /**
   * Наружу проксируется только JSON API v2 — им пользуется фронт.
   *
   * Раньше здесь были ещё /api/v1/*, общий /api/* и /legacy/* → корень
   * бэкенда. Фронт их не использует, а /legacy открывал из интернета весь
   * бэкенд: старый вход по паролю без ограничения попыток, /admin, /docs и
   * SSR-страницы v1. CalDAV ходит к бэкенду напрямую через Caddy.
   */
  async rewrites() {
    return [
      { source: "/api/v2/:path*", destination: `${BACKEND}/api/v2/:path*` },
    ];
  },
  async headers() {
    return [
      { source: "/:path*", headers: SECURITY_HEADERS },
      // Шрифты из public/ Next по умолчанию отдаёт с max-age=0 — браузер
      // перепроверял их при каждом запуске. Файлы меняются раз в годы,
      // а при замене получают новое имя.
      {
        source: "/fonts/:file*",
        headers: [{ key: "Cache-Control", value: "public, max-age=31536000, immutable" }],
      },
    ];
  },
};

export default nextConfig;
