"use client";

import { useEffect } from "react";
import { resetAppCaches } from "@/lib/bootWatchdog";
import { chunkAssetUrls, isChunkLoadError, recoverFromChunkError, refreshAssets } from "@/lib/chunkError";
import { reportClientError } from "@/lib/errorReporter";

/**
 * Экран на случай, когда упала сама оболочка, а не страница.
 *
 * (app)/error.tsx ловит только страницы: ошибка в layout приложения
 * (шапка, нижняя панель, окна «+») или в корневом layout уходила в
 * экран Next по умолчанию — по-английски и мимо журнала ошибок. Здесь она
 * записывается в журнал, протухший после выкладки чанк лечится
 * перезагрузкой, как и на страницах, и есть «Сбросить кэш».
 *
 * Корневой layout в этот момент заменён целиком — стили приложения могут
 * не действовать, поэтому оформление встроенное, с запасными цветами.
 */
export default function GlobalError({ error }: { error: Error & { digest?: string } }) {
  const staleBuild = isChunkLoadError(error);

  useEffect(() => {
    if (staleBuild) recoverFromChunkError(chunkAssetUrls(error));
    else reportClientError("react", error);
  }, [staleBuild, error]);

  const button = {
    padding: "12px 18px",
    borderRadius: 12,
    fontSize: 15,
    fontWeight: 600,
    width: "100%",
    maxWidth: 320,
    cursor: "pointer",
  } as const;

  return (
    <html lang="ru">
      <body
        style={{
          margin: 0,
          minHeight: "100vh",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: 12,
          padding: 24,
          boxSizing: "border-box",
          textAlign: "center",
          fontFamily: "system-ui, -apple-system, sans-serif",
          background: "var(--app-sheet-bg, #fff)",
          color: "var(--t-primary, #111)",
        }}
      >
        <div style={{ fontSize: 18, fontWeight: 700 }}>
          {staleBuild ? "Приложение обновилось" : "Приложение не смогло открыться"}
        </div>
        <div style={{ fontSize: 14, maxWidth: 340, opacity: 0.8 }}>
          {staleBuild
            ? "Загружаю свежую версию…"
            : "Ошибка записана в журнал (Настройки → «Ошибки»)."}
        </div>
        {!staleBuild && error.message && (
          <div style={{ fontSize: 12, maxWidth: 340, opacity: 0.6, wordBreak: "break-word" }}>
            {error.message}
          </div>
        )}
        <button
          type="button"
          onClick={() => void refreshAssets(chunkAssetUrls(error)).then(() => window.location.reload())}
          style={{ ...button, border: "none", background: "var(--app-accent, #7C3AED)", color: "#fff" }}
        >
          Перезагрузить
        </button>
        <button
          type="button"
          onClick={() => void resetAppCaches()}
          style={{
            ...button,
            border: "1px solid var(--app-border, rgba(127,127,127,.35))",
            background: "transparent",
            color: "inherit",
          }}
        >
          Сбросить кэш и перезагрузить
        </button>
      </body>
    </html>
  );
}
