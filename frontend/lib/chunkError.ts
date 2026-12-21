/**
 * Распознавание и лечение ошибок загрузки чанка.
 *
 * Next раздаёт JS кусками, в имени каждого — хеш сборки. При деплое
 * контейнер пересобирается, старые файлы из `.next/static` исчезают.
 * Открытая вкладка (а в PWA она живёт неделями) всё ещё помнит старый
 * манифест и при переходе на страницу просит чанк, которого на сервере
 * больше нет, — получается `ChunkLoadError`. Руками лечится обычным
 * обновлением страницы, так что делаем это за пользователя.
 */

const RELOAD_AT_KEY = "finlife-chunk-reload-at";

/**
 * Пауза между авто-перезагрузками. Защита от петли: если чанк не грузится
 * не из-за деплоя (упал CDN, нет сети), перезагрузка не поможет, и без
 * паузы страница уходила бы в бесконечный цикл.
 */
const RELOAD_COOLDOWN_MS = 30_000;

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
 * Перезагружает страницу, если с прошлой попытки прошло достаточно времени.
 * Возвращает true, если перезагрузка запущена, — вызывающий код тогда может
 * не показывать экран ошибки.
 */
export function recoverFromChunkError(): boolean {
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

  window.location.reload();
  return true;
}
