import type { NextConfig } from "next";

// Server-side only — proxied by Next.js rewrites, never sent to the browser.
// In production this is set via BACKEND_URL env var (container name DNS).
const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

// Заголовки безопасности на все ответы (страницы, статика, прокси к API).
// HSTS без includeSubDomains: на поддоменах живут сторонние сервисы.
const SECURITY_HEADERS = [
  { key: "Strict-Transport-Security", value: "max-age=31536000" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "SAMEORIGIN" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
];

const nextConfig: NextConfig = {
  output: "standalone",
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
