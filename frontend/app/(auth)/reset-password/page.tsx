"use client";

import { useState, useSyncExternalStore } from "react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/formErrors";
import type { Schemas } from "@/types/contract";

// Новый пароль по разовой ссылке. Ссылку присылает в Telegram команда на
// сервере (./reset_password_link.sh); ключ — после «#t=»: часть адреса после
// «#» не уходит на сервер и не попадает в логи.

const MIN_LENGTH = 8;

function subscribeHash(cb: () => void) {
  window.addEventListener("hashchange", cb);
  return () => window.removeEventListener("hashchange", cb);
}

const readToken = () => new URLSearchParams(window.location.hash.slice(1)).get("t") ?? "";

const inputCls =
  "w-full bg-white/[0.05] border border-white/[0.10] rounded-lg px-4 py-2.5 text-sm text-white/85 outline-none " +
  "focus:border-fuchsia-400/60 focus:bg-white/[0.07] transition-colors placeholder:text-white/40";

export default function ResetPasswordPage() {
  // На сервере ключа нет («» при пререндере), в браузере — из адреса.
  const token = useSyncExternalStore(subscribeHash, readToken, () => "");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (password.length < MIN_LENGTH) { setError(`Пароль — не короче ${MIN_LENGTH} символов`); return; }
    if (password !== confirm) { setError("Пароли не совпадают"); return; }

    setLoading(true);
    setError("");
    try {
      const body: Schemas["AuthResetIn"] = { token, new_password: password };
      await api.post<Schemas["AuthOkOut"]>("/api/v2/auth/reset", body);
      // Ключ израсходован — убираем его из адреса и истории.
      window.history.replaceState(null, "", "/reset-password");
      setDone(true);
    } catch (err) {
      setError(errorMessage(err, "Не удалось сменить пароль"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      className="min-h-screen flex items-center justify-center px-4"
      style={{
        // Самодостаточный брендовый фон — как у страницы входа
        background:
          "radial-gradient(ellipse 70% 50% at 15% 0%, rgba(124,58,237,0.35) 0%, transparent 55%)," +
          "radial-gradient(ellipse 60% 45% at 90% 100%, rgba(219,39,119,0.28) 0%, transparent 55%)," +
          "#140E26",
      }}
    >
      <div className="w-full max-w-sm animate-rise">
        <div className="flex items-center gap-2.5 justify-center mb-10">
          <div
            className="w-10 h-10 rounded-xl flex items-center justify-center shadow-lg"
            style={{ background: "linear-gradient(135deg, #7C3AED 0%, #DB2777 100%)" }}
          >
            <span className="text-white text-sm font-bold tracking-tight">FL</span>
          </div>
          <span className="font-display text-white/90 font-semibold text-lg">FinLife</span>
        </div>

        {done ? (
          <div className="text-center space-y-4">
            <p className="text-white/80 text-sm">Пароль изменён. На всех устройствах нужно войти заново.</p>
            <a href="/login" className="block text-fuchsia-300 text-sm hover:underline">Войти</a>
          </div>
        ) : !token ? (
          <div className="text-center space-y-4">
            <p className="text-white/70 text-sm">Ссылка неполная или уже использована.</p>
            <p className="text-white/45 text-xs leading-relaxed">
              Новую ссылку присылает в Telegram команда на сервере: ./reset_password_link.sh
            </p>
            <a href="/login" className="block text-white/50 text-xs hover:text-white/70 transition-colors">
              Ко входу
            </a>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <h2 className="text-white/85 font-semibold text-base text-center mb-2">Новый пароль</h2>
            <div>
              <label htmlFor="reset-password" className="block text-xs text-white/68 mb-1.5">Пароль</label>
              <input
                id="reset-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoFocus
                autoComplete="new-password"
                className={inputCls}
                placeholder={`Не менее ${MIN_LENGTH} символов`}
              />
            </div>
            <div>
              <label htmlFor="reset-confirm" className="block text-xs text-white/68 mb-1.5">Повторите пароль</label>
              <input
                id="reset-confirm"
                type="password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                required
                autoComplete="new-password"
                className={inputCls}
                placeholder="••••••••"
              />
            </div>
            {error && <p className="text-red-400/80 text-xs">{error}</p>}
            <button
              type="submit"
              disabled={loading}
              className="w-full disabled:opacity-50 text-[#fff] font-semibold text-sm rounded-lg py-2.5 transition-all hover:brightness-110 active:scale-[0.98] motion-reduce:transform-none mt-2"
              style={{ background: "linear-gradient(135deg, #7C3AED 0%, #DB2777 100%)" }}
            >
              {loading ? "Сохраняем…" : "Сохранить пароль"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
