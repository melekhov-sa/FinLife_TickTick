"use client";

import { useEffect } from "react";

/**
 * Регистрирует service worker при запуске приложения.
 *
 * Раньше его регистрировал только экран уведомлений, и до первого визита
 * туда не работал кэш быстрого запуска (public/service-worker.js). Только
 * в продакшен-сборке: в dev кэш файлов сборки мешал бы горячей перезагрузке.
 * Регистрация — после загрузки страницы, чтобы не отнимать сеть у запуска.
 */
export function ServiceWorkerRegistrar() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    const register = () => {
      navigator.serviceWorker.register("/service-worker.js").catch(() => undefined);
    };
    if (document.readyState === "complete") {
      register();
      return;
    }
    window.addEventListener("load", register, { once: true });
    return () => window.removeEventListener("load", register);
  }, []);
  return null;
}
