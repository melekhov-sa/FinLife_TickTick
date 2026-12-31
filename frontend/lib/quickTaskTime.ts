/**
 * Время из строки быстрого добавления на главной: «Переключить аккаунт в 15:10»
 * → задача «Переключить аккаунт» на сегодня в 15:10 с напоминанием в это время.
 *
 * Понимает: «в 15:10», «в 9.30», «15:10», «в 15», «в 15 часов», «в 15 позвонить»
 * (в начале), «через 30 минут», «через 2 часа», «через час», «через полчаса»;
 * перед временем можно «сегодня». Время — по часам устройства, как todayISO().
 * Покрыто тестами: lib/__tests__/quickTaskTime.test.ts.
 */
import { dateToISO } from "@/lib/utils";

export interface QuickTime {
  /** Название без фразы о времени. */
  title: string;
  /** YYYY-MM-DD: сегодня, у «через …» за полночь — завтра. */
  date: string;
  /** ЧЧ:ММ. */
  time: string;
  /** Время сегодня уже прошло — напоминание не придёт, задачу создаём без него. */
  past: boolean;
}

type Kind = "clock" | "hour" | "in" | "half";

// Конец фразы о времени: конец строки, пробел или знак препинания.
const END = String.raw`(?=$|[\s,;!?)]|\.(?!\d))`;
const TODAY = String.raw`(?:сегодня\s+)?`;

// Порядок важен: при совпадении в одном месте берётся первый. Группа 1 —
// пробел перед фразой (он остаётся в названии), дальше — числа.
const PATTERNS: { re: RegExp; kind: Kind }[] = [
  // «в 15:10», «в 9.30», «сегодня в 15:10»
  { re: new RegExp(String.raw`(^|\s)${TODAY}в\s*(\d{1,2})[:.](\d{2})${END}`, "iu"), kind: "clock" },
  // «15:10» без «в» — только с двоеточием: «9.30» без «в» может быть ценой
  { re: new RegExp(String.raw`(^|\s)${TODAY}(\d{1,2}):(\d{2})${END}`, "iu"), kind: "clock" },
  // «в 15 ч», «в 15 часов» — где угодно
  { re: new RegExp(String.raw`(^|\s)${TODAY}в\s+(\d{1,2})\s*(?:ч|час|часа|часов)${END}`, "iu"), kind: "hour" },
  // «в 15» — в конце или перед знаком: «сделать в 2 этапа» — не время
  { re: new RegExp(String.raw`(^|\s)${TODAY}в\s+(\d{1,2})(?=$|[,;!?)]|\.(?!\d))`, "iu"), kind: "hour" },
  // «в 15 позвонить маме» — в начале фразы
  { re: new RegExp(String.raw`(^)${TODAY}в\s+(\d{1,2})(?=\s)`, "iu"), kind: "hour" },
  // «через 30 минут», «через 2 часа», «через час»
  { re: new RegExp(String.raw`(^|\s)через\s+(?:(\d{1,4})\s*)?(минуту|минуты|минут|мин|час|часа|часов|ч)${END}`, "iu"), kind: "in" },
  { re: new RegExp(String.raw`(^|\s)через\s+полчаса${END}`, "iu"), kind: "half" },
];

const pad2 = (n: number) => String(n).padStart(2, "0");
const DAY_MINUTES = 24 * 60;

function atClock(now: Date, h: number, m: number): Date {
  const d = new Date(now);
  d.setHours(h, m, 0, 0);
  return d;
}

/** Момент из совпадения; null — числа не время («в 25», «через 0 минут»). */
function targetOf(kind: Kind, m: RegExpExecArray, now: Date, nowMinute: Date): Date | null {
  if (kind === "half") return new Date(nowMinute.getTime() + 30 * 60_000);
  if (kind === "in") {
    const n = m[2] ? Number(m[2]) : 1;
    const minutes = n * (m[3].toLowerCase().startsWith("мин") ? 1 : 60);
    if (minutes < 1 || minutes > DAY_MINUTES) return null;
    return new Date(nowMinute.getTime() + minutes * 60_000);
  }
  const h = Number(m[2]);
  const min = kind === "clock" ? Number(m[3]) : 0;
  if (h > 23 || min > 59) return null;
  let t = atClock(now, h, min);
  // «в 4» в 15:00 — это 16:00: утреннее время уже прошло, вечернее впереди.
  if (h >= 1 && h <= 11 && t < nowMinute) {
    const pm = atClock(now, h + 12, min);
    if (pm >= nowMinute) t = pm;
  }
  return t;
}

/** Убрать фразу о времени из названия и подчистить швы. */
function cutTitle(text: string, from: number, to: number): string {
  let title = (text.slice(0, from) + " " + text.slice(to))
    .replace(/\s{2,}/g, " ")
    .replace(/\s+([,;!?.])/g, "$1")
    .replace(/^[\s,;—–-]+|[\s,;—–-]+$/g, "")
    .trim();
  // Время стояло в начале — первая буква названия заглавная, как была у фразы.
  if (from === 0 && title) title = title[0].toUpperCase() + title.slice(1);
  return title;
}

/** Время из текста; null — времени нет или кроме него ничего не написано. */
export function parseQuickTime(text: string, now: Date): QuickTime | null {
  const nowMinute = new Date(now);
  nowMinute.setSeconds(0, 0);
  let best: { index: number; lead: number; length: number; target: Date } | null = null;
  for (const { re, kind } of PATTERNS) {
    const m = re.exec(text);
    if (!m || (best && m.index >= best.index)) continue;
    const target = targetOf(kind, m, now, nowMinute);
    if (target) best = { index: m.index, lead: m[1].length, length: m[0].length, target };
  }
  if (!best) return null;
  const from = best.index + best.lead;
  const title = cutTitle(text, from, best.index + best.length);
  if (!title) return null;
  const t = best.target;
  return {
    title,
    date: dateToISO(t),
    time: `${pad2(t.getHours())}:${pad2(t.getMinutes())}`,
    past: t < nowMinute,
  };
}

/** Подпись под полем: «Сегодня в 15:10», «Завтра в 00:20». */
export function quickTimeLabel(q: QuickTime, today: string): string {
  return `${q.date === today ? "Сегодня" : "Завтра"} в ${q.time}`;
}
