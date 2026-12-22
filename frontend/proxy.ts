import { NextResponse, type NextRequest } from "next/server";
import { createServerClient } from "@supabase/ssr";

// Регистрации нет: приложение личное, пользователей заводит админ.
const PUBLIC_ROUTES = new Set(["/login", "/reset-password", "/logout"]);
const PUBLIC_PREFIXES = ["/share/"];

function isPublicPath(pathname: string): boolean {
  if (PUBLIC_ROUTES.has(pathname)) return true;
  return PUBLIC_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isPublic = isPublicPath(pathname);

  let response = NextResponse.next({ request });

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(cookiesToSet) {
          cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value));
          response = NextResponse.next({ request });
          cookiesToSet.forEach(({ name, value, options }) =>
            response.cookies.set(name, value, options)
          );
        },
      },
    }
  );

  // getClaims, а не getUser: getUser — сетевой запрос в Supabase на каждый
  // переход между страницами (каждый RSC-запрос проходит через middleware).
  // getClaims проверяет подпись JWT локально по закэшированным ключам
  // (JWKS), при старом симметричном ключе сам откатывается на getUser.
  // Защищает данные всё равно бэкенд — он проверяет токен на каждом запросе
  // к API; здесь только решаем, пускать ли на страницу или вести на /login.
  let user: { id: string } | null = null;
  try {
    const { data } = await supabase.auth.getClaims();
    const sub = data?.claims?.sub;
    user = sub ? { id: sub } : null;
  } catch (err) {
    console.error("[proxy] getClaims failed:", err);
    // Fail-safe: treat as unauthenticated
    user = null;
  }

  if (!user && !isPublic) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.searchParams.set("from", pathname);
    const redirect = NextResponse.redirect(url);
    // Forward any cookies the supabase client set during getUser (e.g. refresh)
    response.cookies.getAll().forEach((c) => {
      redirect.cookies.set(c.name, c.value);
    });
    return redirect;
  }

  if (user && pathname === "/login") {
    const url = request.nextUrl.clone();
    url.pathname = "/dashboard";
    url.search = "";
    return NextResponse.redirect(url);
  }

  return response;
}

// Статика не должна проходить проверку авторизации: иначе запрос за шрифтом
// или манифестом получает 307 на /login и отдаёт HTML вместо файла, а каждый
// такой запрос ещё и зря дёргает getUser() в Supabase.
// Кроме _next/* и картинок исключаем: шрифты (public/fonts), манифест PWA и
// service worker — всё это лежит в public и обязано отдаваться без сессии.
//
// Запросы к API (`api/`) тоже исключены целиком. Бэкенд сам проверяет
// Bearer-токен на каждом запросе, а проход через middleware стоил лишнего
// похода в Supabase на каждый вызов API — по несколько на каждый экран.
// Эндпоинты без собственной авторизации — только намеренно публичные:
// виджеты (свой токен в адресе), публичные списки /share, вебхук Telegram
// (секрет в адресе), публичный VAPID-ключ, logout. Заодно до бэкенда
// доходят картинки публичных списков для гостей без входа.
export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|fonts/|manifest.json|service-worker.js|api/|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico|woff2|woff|ttf|otf)$).*)",
  ],
};
