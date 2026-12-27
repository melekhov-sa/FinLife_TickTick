"use client";

import { useEffect } from "react";
import { api } from "@/lib/api";

// Остатки входа через Supabase (до 27.12): cookie sb-* и записи в
// localStorage. Чистим при выходе, чтобы не лежали вечно.
function clearSupabaseLeftovers() {
  const cookies = document.cookie.split(";");
  for (const cookie of cookies) {
    const name = cookie.split("=")[0]?.trim();
    if (!name) continue;
    if (name.startsWith("sb-") || name.includes("supabase")) {
      // Try common path/domain combos — at least one will match the real cookie.
      document.cookie = `${name}=; Max-Age=0; path=/`;
      document.cookie = `${name}=; Max-Age=0; path=/; domain=${window.location.hostname}`;
      document.cookie = `${name}=; Max-Age=0; path=/; domain=.${window.location.hostname}`;
    }
  }
  // Also purge any localStorage leftovers from the pre-SSR client.
  try {
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const key = localStorage.key(i);
      if (key && (key.startsWith("sb-") || key.includes("supabase"))) {
        localStorage.removeItem(key);
      }
    }
  } catch { /* ignore */ }
}

export default function LogoutPage() {
  useEffect(() => {
    (async () => {
      // Сервер удаляет сессию и стирает cookie. Не ответил за 3 с — всё
      // равно уходим на вход: cookie без сессии на сервере ничего не даёт.
      try {
        await Promise.race([
          api.post("/api/v2/auth/logout"),
          new Promise((resolve) => setTimeout(resolve, 3000)),
        ]);
      } catch { /* сервер недоступен — уходим на вход всё равно */ }
      clearSupabaseLeftovers();
      window.location.replace("/login");
    })();
  }, []);

  return (
    <div className="min-h-screen flex items-center justify-center" style={{ background: "var(--app-bg)" }}>
      <div className="w-6 h-6 border-2 border-indigo-500/30 border-t-indigo-500 rounded-full animate-spin" />
    </div>
  );
}
