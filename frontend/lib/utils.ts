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
  return dateToISO(new Date());
}

const pad2 = (n: number) => String(n).padStart(2, "0");

/**
 * Дата устройства (местные поля) → YYYY-MM-DD.
 *
 * Не d.toISOString().slice(0, 10): для местной полуночи в Москве это
 * 21:00 UTC предыдущего дня — дата съезжает на сутки назад.
 */
export function dateToISO(d: Date): string {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

/** Дата, собранная через Date.UTC(...) (UTC-поля) → YYYY-MM-DD. */
export function utcDateToISO(d: Date): string {
  return `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}`;
}

/** «ЧЧ:ММ» в 24-часовом формате (00:00–23:59). */
export function isValidTime(s: string): boolean {
  return /^([01]\d|2[0-3]):[0-5]\d$/.test(s);
}

/** Баланс кошелька для подписи: «12 345,5 RUB»; не число — как есть. */
export function formatWalletBalance(balance: string, currency: string): string {
  const n = parseFloat(balance);
  if (isNaN(n)) return balance;
  return new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(n) + " " + currency;
}

const WEEKDAY_SHORT = ["Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"];

/**
 * Заголовок дня в Плане: «Понедельник, 4 января» и короткий «Пн, 4 января».
 * На телефоне полное название вместе с праздником, «сегодня» и счётчиком не
 * влезает в строку — счётчик и «+» переносились вниз.
 */
export function dayHeader(iso: string): { long: string; short: string } {
  const [y, m, d] = iso.split("-").map(Number);
  const date = new Date(y, m - 1, d);
  const weekday = date.toLocaleDateString("ru-RU", { weekday: "long" });
  const dayMonth = date.toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
  return {
    long: `${weekday.charAt(0).toUpperCase()}${weekday.slice(1)}, ${dayMonth}`,
    short: `${WEEKDAY_SHORT[date.getDay()]}, ${dayMonth}`,
  };
}

/** YYYY-MM-DD, сдвинутая на n дней (по календарю, без часов и поясов). */
export function addDaysISO(iso: string, n: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  return dateToISO(new Date(y, m - 1, d + n));
}

/**
 * День момента из базы по часам устройства → YYYY-MM-DD.
 *
 * Сервер отдаёт время в UTC ("2026-12-22T21:22:22+00:00"), и первые
 * 10 символов такой строки — дата по UTC: операция в 00:22 по Москве
 * попала бы во «вчера». Строку с одной датой ("2026-12-23") отдаём как
 * есть: new Date() прочёл бы её как полночь UTC.
 */
export function localDayOf(iso: string): string {
  if (!iso.includes("T")) return iso.slice(0, 10);
  const d = new Date(iso);
  return isNaN(d.getTime()) ? iso.slice(0, 10) : dateToISO(d);
}

/**
 * Переход с полной перезагрузкой страницы — для входа и выхода.
 * Осознанно не router.push: перезагрузка сбрасывает кэш react-query
 * и всё состояние в памяти, чтобы данные прошлой сессии не остались на экране.
 */
export function hardNavigate(path: "/" | "/login"): void {
  window.location.href = path;
}
