"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { resetAppCaches } from "@/lib/bootWatchdog";
import { chunkAssetUrls, isChunkLoadError, recoverFromChunkError, refreshAssets } from "@/lib/chunkError";
import { reportClientError } from "@/lib/errorReporter";

/**
 * Экран на случай упавшего рендера.
 *
 * Адрес страницы показывается не для красоты: на проде стек
 * минифицирован, и по одному `Cannot read properties of undefined`
 * непонятно даже, какой экран сломался. С адресом скриншот сразу
 * называет место.
 *
 * «Сбросить кэш» — выход, когда страница падает на сохранённых данных
 * (31.12 «Деньги» на ответе старого формата): «Попробовать снова» рисует
 * те же данные, свежие не приходят — рендер падает раньше запроса.
 */
export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const pathname = usePathname();

  // Протухший чанк — не поломка приложения, а след деплоя: кода, который
  // просит страница, на сервере уже нет. Лечится перезагрузкой, поэтому
  // вместо стека показываем спокойное сообщение и обновляемся сами.
  const staleBuild = isChunkLoadError(error);

  useEffect(() => {
    if (staleBuild) recoverFromChunkError(chunkAssetUrls(error));
    // Упавший рендер — в журнал ошибок (Настройки), иначе о нём знает
    // только тот, кто видел этот экран.
    else reportClientError("react", error);
  }, [staleBuild, error]);

  if (staleBuild) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center p-8 gap-4">
        <h2
          className="text-lg font-semibold"
          style={{ color: "var(--t-primary)" }}
        >
          Приложение обновилось
        </h2>
        <p className="text-sm text-center" style={{ color: "var(--t-muted)" }}>
          Загружаю свежую версию…
        </p>
        <button
          onClick={() => void refreshAssets(chunkAssetUrls(error)).then(() => window.location.reload())}
          className="px-4 py-2 text-sm font-medium rounded-xl bg-[var(--app-accent)] hover:brightness-110 text-[#fff] transition-colors"
        >
          Обновить сейчас
        </button>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-8 gap-4">
      <h2
        className="text-lg font-semibold"
        style={{ color: "var(--t-primary)" }}
      >
        Что-то пошло не так
      </h2>
      <p className="text-xs font-mono" style={{ color: "var(--t-muted)" }}>
        {pathname}
        {error.digest ? ` · ${error.digest}` : ""}
      </p>
      <pre
        className="text-xs max-w-xl w-full overflow-auto p-4 rounded-xl border"
        style={{
          color: "var(--t-secondary)",
          background: "rgba(255,255,255,0.03)",
          borderColor: "rgba(255,255,255,0.08)",
        }}
      >
        {error.message}
        {"\n\n"}
        {error.stack}
      </pre>
      <div className="flex flex-col items-center gap-2">
        <button
          onClick={reset}
          className="px-4 py-2 text-sm font-medium rounded-xl bg-[var(--app-accent)] hover:brightness-110 text-[#fff] transition-colors"
        >
          Попробовать снова
        </button>
        <button
          onClick={() => void resetAppCaches()}
          className="px-4 py-2 text-sm font-medium rounded-xl border border-[var(--app-border)] text-[var(--t-secondary)] hover:text-[var(--t-primary)] transition-colors"
        >
          Сбросить кэш и перезагрузить
        </button>
      </div>
    </div>
  );
}
