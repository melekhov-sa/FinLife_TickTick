"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { safeFrom } from "@/lib/authRedirect";
import { errorMessage } from "@/lib/formErrors";
import type { Schemas } from "@/types/contract";

// Вход — свой (с 27.12): пароль проверяет наш сервер и ставит cookie сессии.
// Забыли пароль — ссылку на новый присылает команда на сервере
// (./reset_password_link.sh), кнопки здесь нет: так ссылку не запросит
// посторонний.

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const body: Schemas["AuthLoginIn"] = { email, password };
      await api.post<Schemas["AuthLoginOut"]>("/api/v2/auth/login", body);
      window.location.replace(safeFrom(new URLSearchParams(window.location.search).get("from")));
    } catch (err) {
      // 400 — неверная почта или пароль, 429 — много попыток: текст сервера.
      setError(errorMessage(err, "Не удалось войти — проверьте сеть"));
      setLoading(false);
    }
  }

  return (
    <div
      className="min-h-screen flex items-center justify-center px-4"
      style={{
        // Самодостаточный брендовый фон — не зависит от темы приложения
        background:
          "radial-gradient(ellipse 70% 50% at 15% 0%, rgba(124,58,237,0.35) 0%, transparent 55%)," +
          "radial-gradient(ellipse 60% 45% at 90% 100%, rgba(219,39,119,0.28) 0%, transparent 55%)," +
          "#140E26",
      }}
    >
      <div className="w-full max-w-sm animate-rise">
        {/* Logo */}
        <div className="flex items-center gap-2.5 justify-center mb-10">
          <div
            className="w-10 h-10 rounded-xl flex items-center justify-center shadow-lg"
            style={{ background: "linear-gradient(135deg, #7C3AED 0%, #DB2777 100%)" }}
          >
            <span className="text-white text-sm font-bold tracking-tight">FL</span>
          </div>
          <span className="font-display text-white/90 font-semibold text-lg">FinLife</span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="login-email" className="block text-xs text-white/68 mb-1.5">Email</label>
            <input
              id="login-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
              className="w-full bg-white/[0.05] border border-white/[0.10] rounded-lg px-4 py-2.5 text-sm text-white/85 outline-none focus:border-fuchsia-400/60 focus:bg-white/[0.07] transition-colors placeholder:text-white/40"
              placeholder="you@example.com"
            />
          </div>
          <div>
            <label htmlFor="login-password" className="block text-xs text-white/68 mb-1.5">Пароль</label>
            <input
              id="login-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="current-password"
              className="w-full bg-white/[0.05] border border-white/[0.10] rounded-lg px-4 py-2.5 text-sm text-white/85 outline-none focus:border-fuchsia-400/60 focus:bg-white/[0.07] transition-colors placeholder:text-white/40"
              placeholder="••••••••"
            />
          </div>

          {error && (
            <p className="text-red-400/80 text-xs">{error}</p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full disabled:opacity-50 text-[#fff] font-semibold text-sm rounded-lg py-2.5 transition-all hover:brightness-110 active:scale-[0.98] motion-reduce:transform-none mt-2"
            style={{ background: "linear-gradient(135deg, #7C3AED 0%, #DB2777 100%)" }}
          >
            {loading ? "Вход…" : "Войти"}
          </button>
        </form>
      </div>
    </div>
  );
}
