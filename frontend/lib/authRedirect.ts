/** Куда вести без входа и куда вернуть после него. Списки публичных
 * страниц — общие для proxy.ts и API-клиента. */

// Регистрации нет: приложение личное, пользователей заводит админ.
const PUBLIC_ROUTES = new Set(["/login", "/reset-password", "/logout"]);
const PUBLIC_PREFIXES = ["/share/"];

/** Страница открывается без входа (и 401 на ней никуда не уводит). */
export function isPublicPath(pathname: string): boolean {
  if (PUBLIC_ROUTES.has(pathname)) return true;
  return PUBLIC_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

export function loginRedirectPath(current: string): string {
  if (current.startsWith("/login") || current.startsWith("/logout")) return "/login";
  return `/login?from=${encodeURIComponent(current)}`;
}

/** Только свой путь: «//evil.com» и полный адрес увели бы на чужой сайт. */
export function safeFrom(from: string | null): string {
  if (!from || !from.startsWith("/") || from.startsWith("//")) return "/dashboard";
  if (from.startsWith("/login") || from.startsWith("/logout")) return "/dashboard";
  return from;
}
