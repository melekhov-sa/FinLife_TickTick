/**
 * Статистика и KPI капитала: формат чисел и знак изменения.
 *
 * Логика без интерфейса — покрыта тестами (lib/__tests__/stats.test.ts).
 * Минус — типографский (U+2212), разряды и знак ₽ — через неразрывный пробел.
 */

const NBSP = "\u00a0";
const MINUS = "\u2212";

export type Tone = "good" | "bad" | "neutral";

function group(n: number): string {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 })
    .format(Math.round(Math.abs(n)))
    .replace(/\s/g, NBSP);
}

/** «1 050 ₽», «−50 ₽»; sign=true — «+120 ₽» у положительных. Ноль — без знака. */
export function formatRub(n: number, opts: { sign?: boolean } = {}): string {
  const r = Math.round(n);
  const s = r < 0 ? MINUS : opts.sign && r > 0 ? "+" : "";
  return `${s}${group(r)}${NBSP}₽`;
}

/** Компактно для осей: «12 тыс», «2,5 тыс», «1,3 млн», «−800». */
/** Округлённое значение для короткой подписи: [число в тыс/млн, множитель, суффикс]. */
function shortParts(a: number, digits: number): [number, number, string] {
  const unit = a >= 1_000_000 ? 1_000_000 : a >= 1_000 ? 1_000 : 1;
  const v = a / unit;
  if (unit === 1) return [Math.round(v), 1, ""];
  // До 10 — digits знаков после запятой, от 10 — на один меньше: «2,5 тыс», «12 тыс».
  const d = Math.max(0, v >= 10 ? digits - 1 : digits);
  return [Number(v.toFixed(d)), unit, unit === 1_000_000 ? "млн" : "тыс"];
}

export function formatRubShort(n: number, digits = 1): string {
  const [v, , suffix] = shortParts(Math.abs(n), digits);
  const text = String(v).replace(".", ",");
  return `${n < 0 ? MINUS : ""}${text}${suffix ? NBSP + suffix : ""}`;
}

/**
 * Подписи оси в рублях без обмана: точности ровно столько, чтобы каждое
 * деление читалось как есть — «1,05 млн», «12,5 тыс», а не «1,1 млн» дважды.
 */
export function rubAxisFormatter(ticks: number[]): (v: number) => string {
  for (const digits of [1, 2, 3]) {
    const exact = ticks.every((t) => {
      const [v, unit] = shortParts(Math.abs(t), digits);
      return Math.abs(v * unit - Math.abs(t)) < 0.5;
    });
    if (exact) return (v) => formatRubShort(v, digits);
  }
  return (v) => formatRub(v);
}

/**
 * «Круглые» деления оси: шаг 1, 2, 2,5 или 5 × 10ⁿ, края — кратные шагу.
 * integer — для счётчиков (шаг не меньше 1).
 */
export function niceTicks(min: number, max: number, count = 4, integer = false): number[] {
  let lo0 = min;
  let hi0 = max;
  if (hi0 === lo0) {
    const d = Math.abs(hi0) * 0.1 || 1;
    lo0 = lo0 >= 0 && lo0 - d < 0 ? 0 : lo0 - d;
    hi0 += d;
  }
  const raw = (hi0 - lo0) / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const norm = raw / mag;
  let step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
  if (integer) step = Math.max(1, Math.round(step));
  const lo = Math.floor(lo0 / step) * step;
  const hi = Math.ceil(hi0 / step) * step;
  const out: number[] = [];
  for (let v = lo; v <= hi + step / 2; v += step) out.push(Number(v.toFixed(6)));
  return out;
}

/**
 * Где линия цели относительно графика капитала. "in" — рисуем её, раздвинув
 * шкалу; так делаем, только если цель не дальше от данных, чем их размах
 * (у ровной линии запас — 5 % значения). Иначе график сплющился бы в
 * полоску — тогда "above"/"below": линию не рисуем, пишем словами.
 */
export function goalPlacement(values: number[], goal: number): "in" | "above" | "below" | null {
  if (values.length === 0) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const reach = Math.max(max - min, Math.abs(max) * 0.05, 1);
  if (goal > max + reach) return "above";
  if (goal < min - reach) return "below";
  return "in";
}

/**
 * Где по высоте линия меняет цвет с «выше цели» на «ниже»: доля от верха
 * (top — наибольшее значение, bottom — наименьшее). 0 — вся линия ниже
 * цели, 1 — вся выше; у ровной линии — 0 или 1 (на уровне цели — «выше»).
 */
export function splitOffset(top: number, bottom: number, goal: number): number {
  if (top <= bottom) return top >= goal ? 1 : 0;
  return Math.min(1, Math.max(0, (top - goal) / (top - bottom)));
}

/** Индексы максимума и минимума (первые вхождения); у ровной линии — null. */
export function extremeIndexes(values: number[]): { max: number; min: number } | null {
  if (values.length < 2) return null;
  let max = 0;
  let min = 0;
  values.forEach((v, i) => {
    if (v > values[max]) max = i;
    if (v < values[min]) min = i;
  });
  return values[max] === values[min] ? null : { max, min };
}

/** Выравнивание подписи точки: у краёв графика — внутрь, чтобы не обрезалась. */
export function labelAnchor(index: number, count: number): "start" | "middle" | "end" {
  const pos = count > 1 ? index / (count - 1) : 0.5;
  return pos < 0.15 ? "start" : pos > 0.85 ? "end" : "middle";
}

/** Ширина оси Y под самую длинную подпись (шрифт 10,5px). */
export function axisWidth(labels: string[]): number {
  const longest = Math.max(0, ...labels.map((l) => l.length));
  return Math.max(24, Math.ceil(longest * 6.4) + 8);
}

/** «−3,3 %»; sign=true — «+6,7 %». digits — знаков после запятой. */
export function formatPct(n: number, opts: { sign?: boolean; digits?: number } = {}): string {
  const digits = opts.digits ?? 1;
  const rounded = Number(n.toFixed(digits));
  const body = Math.abs(rounded).toFixed(digits).replace(".", ",").replace(/,0+$/, "");
  const s = rounded < 0 ? MINUS : opts.sign && rounded > 0 ? "+" : "";
  return `${s}${body}${NBSP}%`;
}

/** Пункты прогресса: «+1,2 п.п.». */
export function formatPp(n: number): string {
  const rounded = Number(n.toFixed(1));
  const body = Math.abs(rounded).toFixed(1).replace(".", ",").replace(/,0$/, "");
  const s = rounded < 0 ? MINUS : rounded > 0 ? "+" : "";
  return `${s}${body}${NBSP}п.п.`;
}

/** Изменение в процентах к прошлому; null — сравнивать не с чем. */
export function pctChange(cur: number, prev: number | null | undefined): number | null {
  if (!prev) return null;
  return ((cur - prev) / Math.abs(prev)) * 100;
}

/**
 * Хорошо это изменение или плохо. Рост расходов — плохо, рост доходов —
 * хорошо; мелочь (меньше threshold %) — нейтрально.
 */
export function changeTone(
  change: number | null,
  goodWhen: "up" | "down",
  threshold = 0,
): Tone {
  if (change === null || !Number.isFinite(change) || Math.abs(change) <= threshold) return "neutral";
  const up = change > 0;
  return up === (goodWhen === "up") ? "good" : "bad";
}

/**
 * Полоса прогресса пути к цели. Прогресс может быть меньше нуля (ушли
 * ниже старта) и больше 100 % — полоса обрезается, а знак сохраняется.
 */
export function progressBar(progress: number | null | undefined): { width: number; negative: boolean } {
  const p = progress ?? 0;
  return { width: Math.max(0, Math.min(100, p)), negative: p < 0 };
}

const MONTHS_SHORT = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
const MONTHS_GEN = [
  "января", "февраля", "марта", "апреля", "мая", "июня",
  "июля", "августа", "сентября", "октября", "ноября", "декабря",
];
const MONTHS_NOM = [
  "январь", "февраль", "март", "апрель", "май", "июнь",
  "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь",
];

function parts(iso: string): [number, number, number] {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return [y, m, d];
}

/** «14 дек» */
export function shortDate(iso: string): string {
  const [, m, d] = parts(iso);
  return `${d}${NBSP}${MONTHS_SHORT[m - 1]}`;
}

/** «14 декабря» */
export function longDate(iso: string): string {
  const [, m, d] = parts(iso);
  return `${d}${NBSP}${MONTHS_GEN[m - 1]}`;
}

/** «март 2027» */
export function monthYear(iso: string): string {
  const [y, m] = parts(iso);
  return `${MONTHS_NOM[m - 1]} ${y}`;
}

const MONTHS_DAT = [
  "январю", "февралю", "марту", "апрелю", "маю", "июню",
  "июлю", "августу", "сентябрю", "октябрю", "ноябрю", "декабрю",
];

/** «к маю 2027» — срок прогноза. */
export function byMonth(iso: string): string {
  const [y, m] = parts(iso);
  return `к${NBSP}${MONTHS_DAT[m - 1]} ${y}`;
}

/** Русское множественное число: plural(3, "день", "дня", "дней"). */
export function plural(n: number, one: string, few: string, many: string): string {
  const a = Math.abs(n) % 100;
  const b = a % 10;
  if (b === 1 && a !== 11) return one;
  if (b >= 2 && b <= 4 && (a < 12 || a > 14)) return few;
  return many;
}

/** ISO-дата как локальная полночь (new Date("2026-12-01") дал бы UTC). */
export function parseISODate(iso: string): Date {
  const [y, m, d] = parts(iso);
  return new Date(y, m - 1, d);
}

/** Подпись столбика в подсказке: «5 декабря», «неделя 2–8 дек», «март 2027». */
export function bucketTitle(kind: "week" | "month" | "quarter" | "year", start: string, end: string): string {
  if (kind === "year") return monthYear(start);
  if (kind === "quarter") {
    const [, m1, d1] = parts(start);
    const [, m2, d2] = parts(end);
    return m1 === m2
      ? `${d1}–${d2}${NBSP}${MONTHS_SHORT[m2 - 1]}`
      : `${d1}${NBSP}${MONTHS_SHORT[m1 - 1]} – ${d2}${NBSP}${MONTHS_SHORT[m2 - 1]}`;
  }
  return longDate(start);
}

/** Сколько недельных столбцов нужно календарю, чтобы вместить период. */
export function heatmapWeeks(start: string, end: string): number {
  const a = parseISODate(start);
  const b = parseISODate(end);
  const mondayOffset = (a.getDay() + 6) % 7;
  const days = Math.round((b.getTime() - a.getTime()) / 86_400_000) + 1;
  return Math.ceil((days + mondayOffset) / 7);
}

/** Сумма из поля ввода: «−1 000», «1 000 000,50», «- 300 ₽» → число; мусор — null. */
export function parseAmount(raw: string): number | null {
  const s = raw.replace(/[\s\u00a0₽]/g, "").replace(/[\u2212\u2013]/g, "-").replace(",", ".");
  if (!/^-?\d+(\.\d+)?$/.test(s)) return null;
  return Number(s);
}

/** «Сравнение с 1–24 ноября» / «Сравнение: ноябрь 2026». */
export function compareLabel(p: {
  is_current: boolean;
  to: string;
  end: string;
  prev_start: string;
  prev_to: string;
  prev_label: string;
}): string {
  if (!p.is_current || p.to === p.end) return `Сравнение: ${p.prev_label.toLowerCase()}`;
  const [y1, m1, d1] = parts(p.prev_start);
  const [y2, m2, d2] = parts(p.prev_to);
  const year = y1 !== y2 ? "" : ` ${y2}`;
  const range = y1 !== y2
    ? `${d1}${NBSP}${MONTHS_GEN[m1 - 1]} ${y1} – ${d2}${NBSP}${MONTHS_GEN[m2 - 1]} ${y2}`
    : m1 === m2
      ? `${d1}–${d2}${NBSP}${MONTHS_GEN[m2 - 1]}${year}`
      : `${d1}${NBSP}${MONTHS_GEN[m1 - 1]} – ${d2}${NBSP}${MONTHS_GEN[m2 - 1]}${year}`;
  return `Сравнение с тем же сроком: ${range}`;
}
