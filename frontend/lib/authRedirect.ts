/** Куда вести без входа и куда вернуть после него. */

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
