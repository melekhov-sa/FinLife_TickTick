"use client";

import { useState, useSyncExternalStore } from "react";
import { PageHeader } from "@/components/primitives/PageHeader";
import { useTheme } from "next-themes";
import { ArrowLeft, Check, Moon, Sun } from "lucide-react";
import Link from "next/link";
import { clsx } from "clsx";
import { DEFAULT_THEME, THEME_KEY, THEMES, type ThemeDef } from "@/lib/themes";

// Сохранённая тема из localStorage; на сервере — тема по умолчанию.
function subscribeStorage(cb: () => void) {
  window.addEventListener("storage", cb);
  return () => window.removeEventListener("storage", cb);
}
const readSavedTheme = () => localStorage.getItem(THEME_KEY) ?? DEFAULT_THEME;
const serverTheme = () => DEFAULT_THEME;

function applyColorTheme(themeId: string) {
  document.documentElement.setAttribute("data-color-theme", themeId);
  localStorage.setItem(THEME_KEY, themeId);
}

export default function ThemeSettingsPage() {
  const { resolvedTheme, setTheme } = useTheme();
  const isDark = resolvedTheme === "dark";
  const savedTheme = useSyncExternalStore(subscribeStorage, readSavedTheme, serverTheme);
  const [pickedTheme, setActiveTheme] = useState<string | null>(null);
  const activeTheme = pickedTheme ?? savedTheme;

  function selectTheme(theme: ThemeDef) {
    setActiveTheme(theme.id);
    applyColorTheme(theme.id);
    // Switch dark/light mode if needed
    if (theme.mode === "light" && isDark) setTheme("light");
    if (theme.mode === "dark" && !isDark) setTheme("dark");
  }

  return (
    <>
      <PageHeader title="Тема оформления" density="compact" />
      <main className="flex-1 p-6">
        <div className="max-w-lg space-y-5">

          <Link href="/settings" className="inline-flex items-center gap-1.5 text-[13px] font-medium transition-colors hover:opacity-80" style={{ color: "var(--t-faint)" }}>
            <ArrowLeft size={14} /> Настройки
          </Link>

          <div className="grid grid-cols-1 gap-3">
            {THEMES.map((theme) => {
              const selected = activeTheme === theme.id;
              return (
                <button
                  key={theme.id}
                  onClick={() => selectTheme(theme)}
                  className={clsx(
                    "w-full flex items-center gap-4 p-4 rounded-xl border text-left transition-all",
                    selected
                      ? "border-[var(--app-accent)]/40 bg-[var(--app-accent)]/[0.06]"
                      : "border-white/[0.06] bg-white/[0.02] hover:bg-white/[0.04]"
                  )}
                  style={selected ? { borderColor: `${theme.preview.accent}55`, background: `${theme.preview.accent}0f` } : {}}
                >
                  {/* Preview swatch */}
                  <div className="w-14 h-14 rounded-xl overflow-hidden shrink-0 border border-slate-200 dark:border-white/[0.08] relative" style={{ background: theme.preview.bg }}>
                    {/* Sidebar bar */}
                    <div className="absolute left-0 top-0 bottom-0 w-3" style={{ background: theme.preview.sidebar }} />
                    {/* Card area */}
                    <div className="absolute right-1.5 top-1.5 w-7 h-4 rounded-sm" style={{ background: theme.preview.card }} />
                    {/* Accent dot (у разноцветных тем — их градиент) */}
                    <div className="absolute right-2 bottom-2 w-2.5 h-2.5 rounded-full" style={{ background: theme.preview.gradient ?? theme.preview.accent }} />
                    {/* Mode icon */}
                    <div className="absolute left-[14px] bottom-1.5">
                      {theme.mode === "dark" ? <Moon size={8} className="text-slate-400 dark:text-white/40" /> : <Sun size={8} className="text-black/40" />}
                    </div>
                  </div>

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
                        {theme.name}
                      </p>
                      <span className={clsx(
                        "text-[9px] font-semibold uppercase px-1.5 py-0.5 rounded",
                        theme.mode === "dark" ? "bg-white/[0.06] text-white/40" : "bg-black/[0.06] text-black/40"
                      )}>
                        {theme.mode === "dark" ? "Dark" : "Light"}
                      </span>
                    </div>
                    <p className="text-[12px] mt-0.5" style={{ color: "var(--t-faint)" }}>
                      {theme.desc}
                    </p>
                  </div>

                  {selected && (
                    <span className="w-6 h-6 rounded-full flex items-center justify-center shrink-0"
                      style={{ background: theme.preview.gradient ?? theme.preview.accent }}>
                      <Check size={13} className="text-[#fff]" />
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      </main>
    </>
  );
}
