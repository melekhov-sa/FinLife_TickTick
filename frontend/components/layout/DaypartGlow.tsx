"use client";

/**
 * Атмосфера времени суток: тонкое свечение в верхней части экрана.
 *
 * Раньше висело только на главной — один экран из двадцати. Теперь живёт
 * в оболочке, поэтому приложение целиком меняет настроение к вечеру.
 * Утро — тёплое, день — небесное, вечер — фиолетовое, ночь — приглушённое.
 * Рендерится после маунта (часы клиента ≠ часы сервера — избегаем гидрации).
 */

import { useSyncExternalStore } from "react";

const subscribe = () => () => {};

function gradientFor(hour: number): string {
  if (hour >= 5 && hour < 11)
    // Цвет утра и дня тема может сменить: тусклый оранжевый поверх
    // тёмно-зелёного Emerald давал буро-серую дымку над шапкой.
    return "radial-gradient(ellipse 90% 75% at 50% -20%, var(--daypart-morning, rgba(251,146,60,0.13)), transparent 62%)";
  if (hour >= 11 && hour < 17)
    return "radial-gradient(ellipse 90% 75% at 50% -20%, var(--daypart-day, rgba(56,189,248,0.10)), transparent 62%)";
  if (hour >= 17 && hour < 22)
    return "radial-gradient(ellipse 90% 75% at 50% -20%, color-mix(in srgb, var(--app-accent) 16%, transparent), transparent 62%)";
  return "radial-gradient(ellipse 90% 75% at 50% -20%, color-mix(in srgb, var(--app-accent) 9%, transparent), transparent 62%)";
}

export function DaypartGlow() {
  // На сервере null, на клиенте — по местным часам (без рассинхрона гидрации).
  const grad = useSyncExternalStore(
    subscribe,
    () => gradientFor(new Date().getHours()),
    () => null,
  );
  if (!grad) return null;
  return (
    <div
      aria-hidden
      className="daypart-glow pointer-events-none absolute inset-x-0 top-0 h-72 z-0"
      style={{ background: grad }}
    />
  );
}
