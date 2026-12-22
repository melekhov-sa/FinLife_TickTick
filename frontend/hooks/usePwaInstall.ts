"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

/** Событие Chrome/Android «можно установить как приложение». В iOS его нет:
 *  там установка только через «Поделиться → На экран „Домой“». */
interface BeforeInstallPromptEvent extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

const STANDALONE = "(display-mode: standalone)";

function subscribeStandalone(onChange: () => void) {
  const mq = window.matchMedia(STANDALONE);
  mq.addEventListener("change", onChange);
  return () => mq.removeEventListener("change", onChange);
}

/** Установка PWA: можно ли предложить установку и запущено ли уже как приложение. */
export function usePwaInstall() {
  // Режим «как приложение» читаем из браузера напрямую, а не копируем
  // в state эффектом: так нет лишней перерисовки и мигания кнопки.
  const standalone = useSyncExternalStore(
    subscribeStandalone,
    () => window.matchMedia(STANDALONE).matches,
    () => false,
  );
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [installedNow, setInstalledNow] = useState(false);

  useEffect(() => {
    if (standalone) return;
    function onPrompt(e: Event) {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
    }
    function onInstalled() {
      setInstalledNow(true);
      setDeferredPrompt(null);
    }
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, [standalone]);

  async function install() {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    if (outcome === "accepted") setInstalledNow(true);
    setDeferredPrompt(null);
  }

  const isInstalled = standalone || installedNow;
  return { canInstall: !isInstalled && !!deferredPrompt, isInstalled, install };
}
