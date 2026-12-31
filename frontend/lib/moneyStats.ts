/**
 * Вкладка «Деньги» в «Статистике»: логика без интерфейса.
 *
 * Сетки календаря под каждый период (Д-12.1), шкала интенсивности дней,
 * свёртка лишних серий графика, шкала доли сбережений и ссылка
 * расшифровки в «Операции».
 * Покрыто тестами: lib/__tests__/moneyStats.test.ts.
 */
import { niceTicks } from "@/lib/stats";
import { addDaysISO, dateToISO } from "@/lib/utils";

/** День недели ISO-даты: 0 — понедельник … 6 — воскресенье. */
export function weekdayIndex(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  return (new Date(y, m - 1, d).getDay() + 6) % 7;
}

/** Все даты от start до end включительно. */
export function daysBetween(start: string, end: string): string[] {
  const out: string[] = [];
  for (let d = start; d <= end; d = addDaysISO(d, 1)) out.push(d);
  return out;
}

/**
 * Классический календарь: строки-недели с понедельника, пустые клетки
 * (null) до первого и после последнего дня.
 */
export function monthGrid(start: string, end: string): (string | null)[][] {
  const cells: (string | null)[] = Array(weekdayIndex(start)).fill(null);
  cells.push(...daysBetween(start, end));
  while (cells.length % 7) cells.push(null);
  const rows: (string | null)[][] = [];
  for (let i = 0; i < cells.length; i += 7) rows.push(cells.slice(i, i + 7));
  return rows;
}

/** Последний день месяца ISO-даты. */
function monthEnd(iso: string): string {
  const [y, m] = iso.split("-").map(Number);
  return dateToISO(new Date(y, m, 0));
}

/** Период, разбитый на календарные месяцы: квартал — три мини-календаря. */
export function monthsOf(start: string, end: string): { first: string; last: string }[] {
  const out: { first: string; last: string }[] = [];
  for (let first = start; first <= end; ) {
    const last = monthEnd(first) < end ? monthEnd(first) : end;
    out.push({ first, last });
    first = addDaysISO(last, 1);
  }
  return out;
}

/**
 * Шкала интенсивности: 0 — трат нет, 1–4 — по квартилям ненулевых сумм.
 * Квартили, а не доля от максимума: один крупный день не делает все
 * остальные одинаково бледными.
 */
export function intensityScale(values: (number | null | undefined)[]): (v: number | null | undefined) => 0 | 1 | 2 | 3 | 4 {
  const nonZero = values.filter((v): v is number => typeof v === "number" && v > 0).sort((a, b) => a - b);
  if (!nonZero.length) return () => 0;
  const q = (p: number) => nonZero[Math.min(nonZero.length - 1, Math.floor(p * nonZero.length))];
  const cuts = [q(0.25), q(0.5), q(0.75)];
  return (v) => {
    if (!v || v <= 0) return 0;
    return (1 + cuts.filter((c) => v > c).length) as 1 | 2 | 3 | 4;
  };
}

/** Сумма в клетке календаря: «850», «1,2к», «12к», «1,3м» — влезает в 40 px. */
export function cellAmount(v: number): string {
  const a = Math.abs(Math.round(v));
  if (a < 1000) return String(a);
  if (a < 10_000) return `${(a / 1000).toFixed(1).replace(".", ",").replace(",0", "")}к`;
  if (a < 1_000_000) return `${Math.round(a / 1000)}к`;
  return `${(a / 1_000_000).toFixed(1).replace(".", ",").replace(",0", "")}м`;
}

export interface SeriesFold {
  titles: string[];
  /** Значения по точкам: [точка][серия]. */
  values: number[][];
  /** Последняя серия — «Остальные» (сумма свёрнутых). */
  folded: boolean;
}

/**
 * Не больше max серий на графике (решение навыка dataviz: девятый цвет не
 * генерируется). Остаются серии с наибольшим максимумом, в исходном
 * порядке — цвет следует за картой, а не за местом в рейтинге; остальные
 * складываются в «Остальные».
 */
export function foldSeries(titles: string[], values: number[][], max: number): SeriesFold {
  if (titles.length <= max) return { titles, values, folded: false };
  const peak = titles.map((_, i) => Math.max(0, ...values.map((row) => row[i] ?? 0)));
  const keep = new Set(
    titles.map((_, i) => i).sort((a, b) => peak[b] - peak[a] || a - b).slice(0, max - 1),
  );
  const kept = titles.map((_, i) => i).filter((i) => keep.has(i));
  return {
    titles: [...kept.map((i) => titles[i]), "Остальные"],
    values: values.map((row) => [
      ...kept.map((i) => row[i] ?? 0),
      row.reduce((s, v, i) => (keep.has(i) ? s : s + (v ?? 0)), 0),
    ]),
    folded: true,
  };
}

export interface OperationsLink {
  operation_type?: string | null;
  category_id?: number | null;
  wallet_id?: number | null;
  date_from?: string | null;
  date_to?: string | null;
  budget_dates?: boolean;
}

/** Ссылка «Открыть в Операциях» с теми же фильтрами, что у расшифровки. */
export function operationsHref(link: OperationsLink): string {
  const p = new URLSearchParams({ src: "stats" });
  if (link.operation_type) p.set("type", link.operation_type);
  if (link.wallet_id != null) p.set("wallet", String(link.wallet_id));
  if (link.category_id != null) p.set("category", String(link.category_id));
  if (link.date_from) p.set("from", link.date_from);
  if (link.date_to) p.set("to", link.date_to);
  if (link.budget_dates && (link.date_from || link.date_to)) p.set("budget", "1");
  return `/money?${p.toString()}`;
}

export interface BreakdownRequest {
  metric: string;
  key?: string | null;
  kind?: "INCOME" | "EXPENSE" | null;
  own?: boolean;
}

/** Адрес ручки расшифровки для выбранного периода. */
export function breakdownPath(req: BreakdownRequest, period: string, offset: number): string {
  const p = new URLSearchParams({ metric: req.metric, period, offset: String(offset) });
  if (req.key != null && req.key !== "") p.set("key", req.key);
  if (req.kind) p.set("kind", req.kind);
  if (req.own) p.set("own", "true");
  return `/api/v2/stats/money/breakdown?${p.toString()}`;
}

/**
 * Ниже этой доли сбережений шкала не опускается: −100 % — потрачено вдвое
 * больше заработанного. Сверху доля не больше 100 %, а снизу не ограничена:
 * в первые дни месяца доходов почти нет, и доля с начала периода уходит в
 * −900 % — шкала растягивалась под два дня, остальной месяц сливался в
 * линию у нуля (снимок юзера 31.12).
 */
export const RATE_FLOOR = -100;

export interface RateScale {
  ticks: number[];
  /** Нижний край шкалы, если часть значений ниже него; иначе null. */
  floor: number | null;
}

/** Шкала графика доли сбережений: значения ниже RATE_FLOOR — за краем. */
export function rateScale(values: (number | null)[], floor: number = RATE_FLOOR): RateScale {
  const vals = values.filter((v): v is number => v !== null);
  const min = Math.min(0, ...vals);
  const max = Math.max(0, ...vals);
  if (min >= floor) return { ticks: niceTicks(min, max), floor: null };
  return { ticks: niceTicks(floor, max), floor };
}
