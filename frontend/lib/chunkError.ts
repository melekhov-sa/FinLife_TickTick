/**
 * Распознавание и лечение ошибок загрузки чанка.
 *
 * Next раздаёт JS кусками, в имени каждого — хеш сборки. При деплое
 * контейнер пересобирается, старые файлы из `.next/static` исчезают.
 * Открытая вкладка (а в PWA она живёт неделями) всё ещё помнит старый
 * манифест и при переходе на страницу просит чанк, которого на сервере
 * больше нет, — получается `ChunkLoadError`. Руками лечится обычным
 * обновлением страницы, так что делаем это за пользователя.
 *
 * Но не в WebKit (iPhone, 29.12): файл, который однажды не загрузился,
 * при перезагрузке или переходе в той же вкладке он не запрашивает снова —
 * подставляет из памяти тот же сбой, хотя ответ был no-store. Вкладка
 * «отравлена», пока iOS не выгрузит её процесс: у PWA — 20–30 минут
 * чёрного экрана после каждой выкладки. Chrome перезапрашивает, поэтому
 * на компьютере всё работало. Выход — перекачать сам файл с
 * cache: "reload" и только потом перезагружать (refreshAssets). Тот же
 * приём во встроенном стороже запуска (lib/bootWatchdog.ts) — на случай,
 * когда не загрузился стартовый файл и бандла, где живёт этот модуль, нет.
 */

/** Отметка последней авто-перезагрузки (sessionStorage); её же читает сторож запуска. */
export const RELOAD_AT_KEY = "finlife-chunk-reload-at";

/**
 * Пауза между авто-перезагрузками. Защита от петли: если чанк не грузится
 * не из-за деплоя (упал CDN, нет сети), перезагрузка не поможет, и без
 * паузы страница уходила бы в бесконечный цикл.
 */
export const RELOAD_COOLDOWN_MS = 30_000;

/** Сколько ждать перекачки файлов перед перезагрузкой. */
const REFRESH_TIMEOUT_MS = 5_000;

const ASSET_RE = /(https?:\/\/[^/\s"'()]+)?(\/?_next\/|\/)?static\/[^\s"'()]+?\.(?:js|css)\b/g;

/**
 * Адреса файлов сборки из ошибки загрузки чанка. Turbopack пишет
 * «Failed to load chunk /_next/static/chunks/….js from module …»; у
 * webpack и Safari адреса в тексте нет — тогда пусто.
 */
export function chunkAssetUrls(error: unknown): string[] {
  const text =
    typeof error === "string" ? error : String((error as { message?: unknown } | null)?.message ?? "");
  const urls = new Set<string>();
  for (const m of text.matchAll(ASSET_RE)) {
    const [whole, origin, prefix = ""] = m;
    const path = whole.slice((origin ?? "").length + prefix.length);
    urls.add(`${origin ?? ""}/_next/${path}`);
  }
  return [...urls];
}

/**
 * Перекачать файлы мимо кэша: после этого WebKit берёт при перезагрузке
 * свежую копию, а не запомненный сбой. Не падает и не ждёт дольше
 * REFRESH_TIMEOUT_MS: файл старой сборки после выкладки так и не найдётся,
 * и это нормально — новой странице он не нужен.
 */
export function refreshAssets(urls: readonly string[]): Promise<void> {
  if (urls.length === 0) return Promise.resolve();
  const all = Promise.all(
    urls.map((url) =>
      window.fetch(url, { cache: "reload", credentials: "same-origin" }).then(
        () => undefined,
        () => undefined,
      ),
    ),
  ).then(() => undefined);
  const timeout = new Promise<void>((resolve) => setTimeout(resolve, REFRESH_TIMEOUT_MS));
  return Promise.race([all, timeout]);
}

export function isChunkLoadError(error: unknown): boolean {
  if (!error) return false;

  if (typeof error === "object" && (error as { name?: unknown }).name === "ChunkLoadError") {
    return true;
  }

  const message =
    typeof error === "string"
      ? error
      : String((error as { message?: unknown })?.message ?? "");

  // Формулировка зависит от сборщика и браузера: webpack пишет «Loading
  // chunk 42 failed», Turbopack — «Failed to load chunk … from module …»,
  // нативный import() в Safari — «Importing a module script failed».
  return [
    /loading chunk/i,
    /load chunk/i,
    /loading css chunk/i,
    /dynamically imported module/i,
    /importing a module script failed/i,
  ].some((re) => re.test(message));
}

/**
 * Перезагружает страницу, если с прошлой попытки прошло достаточно времени,
 * — предварительно перекачав упавшие файлы (failedUrls, см. chunkAssetUrls).
 * Возвращает true, если перезагрузка запущена, — вызывающий код тогда может
 * не показывать экран ошибки.
 */
export function recoverFromChunkError(failedUrls: readonly string[] = []): boolean {
  if (typeof window === "undefined") return false;

  let lastReloadAt = 0;
  try {
    lastReloadAt = Number(window.sessionStorage.getItem(RELOAD_AT_KEY)) || 0;
  } catch {
    // приватный режим / заблокированное хранилище — считаем, что не грузились
  }

  if (Date.now() - lastReloadAt < RELOAD_COOLDOWN_MS) return false;

  try {
    window.sessionStorage.setItem(RELOAD_AT_KEY, String(Date.now()));
  } catch {
    // не смогли запомнить — всё равно перезагружаемся, но один раз сработает
    // показ экрана ошибки ниже по течению, а не петля: следующий заход
    // пойдёт уже за свежим манифестом
  }

  // Сначала перекачать упавшие файлы: иначе WebKit подставит при
  // перезагрузке запомненный сбой, и страница снова не откроется.
  void refreshAssets(failedUrls).then(() => window.location.reload());
  return true;
}
