"use client";

import { useEffect } from "react";
import { isChunkLoadError, recoverFromChunkError } from "@/lib/chunkError";

/**
 * Ловит ошибки загрузки чанка мимо React и перезагружает страницу.
 *
 * Одного `error.tsx` мало: туда попадает только то, что сломало рендер.
 * Чанк чаще всего просят вне рендера — при переходе на другую страницу
 * или при динамическом импорте модалки, — и тогда ошибка приходит
 * необработанным промисом или событием загрузки скрипта, а пользователь
 * видит просто ничего не делающую кнопку.
 *
 * Подробнее о причине — в lib/chunkError.ts.
 */
export function ChunkReloadGuard() {
  useEffect(() => {
    const onRejection = (event: PromiseRejectionEvent) => {
      if (!isChunkLoadError(event.reason)) return;
      // Гасим красную ошибку в консоли: мы её обработали перезагрузкой.
      event.preventDefault();
      recoverFromChunkError();
    };

    const onError = (event: ErrorEvent) => {
      if (isChunkLoadError(event.error ?? event.message)) {
        recoverFromChunkError();
        return;
      }

      // Упавший <script> приходит сюда без Error — только с target. Своими
      // файлами ограничиваемся намеренно: падение чужого скрипта
      // (аналитика, расширение браузера) перезагрузкой не лечится.
      const target = event.target;
      if (
        target instanceof HTMLScriptElement &&
        target.src.includes("/_next/static/")
      ) {
        recoverFromChunkError();
      }
    };

    window.addEventListener("unhandledrejection", onRejection);
    // capture: события загрузки ресурсов не всплывают
    window.addEventListener("error", onError, true);

    return () => {
      window.removeEventListener("unhandledrejection", onRejection);
      window.removeEventListener("error", onError, true);
    };
  }, []);

  return null;
}
