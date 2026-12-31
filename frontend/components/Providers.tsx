"use client";

import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { createSyncStoragePersister } from "@tanstack/query-sync-storage-persister";
import { ThemeProvider } from "next-themes";
import { useState } from "react";
import { ToastProvider } from "@/components/primitives/Toast";
import { UndoFabProvider } from "@/components/primitives/UndoFab";
import { ChunkReloadGuard } from "@/components/ChunkReloadGuard";
import { ClientErrorReporter } from "@/components/ClientErrorReporter";
import { ServiceWorkerRegistrar } from "@/components/ServiceWorkerRegistrar";
import { BootMark } from "@/components/BootMark";
import { PERSIST_MAX_AGE_MS, QUERY_CACHE_BUSTER, QUERY_CACHE_KEY, shouldPersistQuery } from "@/lib/queryPersist";
import { AppQueryClient } from "@/lib/derivedQueries";

// SSR-безопасная заглушка хранилища (на сервере окна нет)
const noopStorage = {
  getItem: () => null,
  setItem: () => undefined,
  removeItem: () => undefined,
};

export function Providers({ children }: { children: React.ReactNode }) {
  // AppQueryClient сам сбрасывает производные запросы (капитал вслед за
  // кошельками и операциями) — lib/derivedQueries.ts.
  const [queryClient] = useState(
    () =>
      new AppQueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30 * 1000,
            // держим кэш сутки — иначе персист бесполезен (GC съест раньше)
            gcTime: 24 * 60 * 60 * 1000,
            retry: (failureCount, error) => {
              if (error instanceof Error && error.message.includes("401")) return false;
              if (error instanceof Error && error.message.includes("404")) return false;
              return failureCount < 2;
            },
          },
        },
      })
  );

  // Персист кэша запросов: холодный старт мгновенно рисует последние данные,
  // свежее подтягивается фоном. Сменился контракт API — кэш сбрасывается
  // сам (QUERY_CACHE_BUSTER в lib/queryPersist.ts).
  const [persister] = useState(() =>
    createSyncStoragePersister({
      storage: typeof window !== "undefined" ? window.localStorage : noopStorage,
      key: QUERY_CACHE_KEY,
      throttleTime: 2000,
    })
  );

  return (
    <ThemeProvider attribute="class" defaultTheme="light" disableTransitionOnChange>
      <PersistQueryClientProvider
        client={queryClient}
        persistOptions={{
          persister,
          maxAge: PERSIST_MAX_AGE_MS,
          buster: QUERY_CACHE_BUSTER,
          dehydrateOptions: { shouldDehydrateQuery: (q) => shouldPersistQuery(q) },
        }}
      >
        <ChunkReloadGuard />
        <ClientErrorReporter />
        <BootMark />
        <ServiceWorkerRegistrar />
        <ToastProvider>
          <UndoFabProvider>{children}</UndoFabProvider>
        </ToastProvider>
      </PersistQueryClientProvider>
    </ThemeProvider>
  );
}
