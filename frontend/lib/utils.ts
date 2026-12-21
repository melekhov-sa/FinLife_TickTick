import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function pluralizeYears(n: number): string {
  const last2 = Math.abs(n) % 100;
  const last1 = Math.abs(n) % 10;
  if (last2 >= 11 && last2 <= 19) return "лет";
  if (last1 === 1) return "год";
  if (last1 >= 2 && last1 <= 4) return "года";
  return "лет";
}

/**
 * Сегодняшняя дата в формате YYYY-MM-DD по часам устройства.
 *
 * Собирается из локальных полей, а не через toISOString(): тот отдаёт UTC,
 * и после полуночи по Москве подставил бы вчерашний день.
 */
export function todayISO(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate(),
  ).padStart(2, "0")}`;
}
