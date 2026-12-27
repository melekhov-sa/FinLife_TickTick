import { NextResponse, type NextRequest } from "next/server";

// Регистрации нет: приложение личное, пользователей заводит админ.
const PUBLIC_ROUTES = new Set(["/login", "/reset-password", "/logout"]);
const PUBLIC_PREFIXES = ["/share/"];
// Cookie сессии входа (app/api/v2/session_cookie.py): __Host- — на https,
// без префикса — на локальном стенде и в CI по http.
const SESSION_COOKIES = ["__Host-cc_session", "cc_session"];

function isPublicPath(pathname: string): boolean {
  if (PUBLIC_ROUTES.has(pathname)) return true;
  return PUBLIC_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

// Здесь только решаем, пускать ли на страницу или вести на /login, — по
// наличию cookie, без запросов куда-либо. Данные защищает бэкенд: он
// проверяет сессию на каждом запросе к API, а недействительную cookie
// стирает в ответе 401 — поэтому /login с такой cookie не зацикливается.
export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const hasSession = SESSION_COOKIES.some((name) => request.cookies.has(name));

  if (!hasSession && !isPublicPath(pathname)) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = "";
    url.searchParams.set("from", pathname);
    return NextResponse.redirect(url);
  }

  if (hasSession && pathname === "/login") {
    const url = request.nextUrl.clone();
    url.pathname = "/dashboard";
    url.search = "";
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

// Статика не должна проходить проверку авторизации: иначе запрос за шрифтом
// или манифестом получает 307 на /login и отдаёт HTML вместо файла, а каждый
// такой запрос ещё и зря проверял бы сессию.
// Кроме _next/* и картинок исключаем: шрифты (public/fonts), манифест PWA и
// service worker — всё это лежит в public и обязано отдаваться без сессии.
//
// Запросы к API (`api/`) тоже исключены целиком: бэкенд сам проверяет
// сессию (cookie) на каждом запросе.
// Эндпоинты без собственной авторизации — только намеренно публичные:
// виджеты (свой токен в адресе), публичные списки /share, вебхук Telegram
// (секрет в адресе), публичный VAPID-ключ, вход, выход и сброс пароля
// (/api/v2/auth). Заодно до бэкенда
// доходят картинки публичных списков для гостей без входа.
export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|fonts/|manifest.json|service-worker.js|api/|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico|woff2|woff|ttf|otf)$).*)",
  ],
};
