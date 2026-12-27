// Логика расширенного бюджета без интерфейса — покрыта lib/__tests__/budgetMatrix.test.ts.

export type FactKind = "income" | "expense" | "neutral";

/**
 * Красить ли факт красным. Только когда уже ясно, что плохо: расход сверх
 * плана или доход меньше плана в закончившемся месяце. В середине месяца
 * «не добрал» ещё ничего не значит, а «вписался» в цвете не нуждается:
 * цифр на экране много, и цвет должен показывать только то, куда смотреть.
 * Накопления, «взять из отложенного» и долги — `neutral`: больше или
 * меньше плана там не «хорошо» и не «плохо».
 */
export function isFactAlarming(kind: FactKind, fact: number, plan: number, monthOver: boolean): boolean {
  if (!fact || !plan) return false;
  if (kind === "expense") return fact > plan;
  if (kind === "income") return monthOver && fact < plan;
  return false;
}

/** Месяц бюджета относительно сегодня — по календарю, без режима «один месяц как текущий». */
export function monthState(p: { year: number; month: number }, now: Date = new Date()): "over" | "now" | "upcoming" {
  const cy = now.getFullYear();
  const cm = now.getMonth() + 1;
  if (p.year < cy || (p.year === cy && p.month < cm)) return "over";
  if (p.year === cy && p.month === cm) return "now";
  return "upcoming";
}

/** past — колонки Ф/Δ, current — П/Ф/Ост, future — только П. */
export type PeriodKind = "past" | "current" | "future";

/**
 * Вид месяца в таблице. Факт, внесённый заранее, раскрывает три колонки
 * только у следующего месяца: доход, разнесённый на год вперёд, давал по
 * три колонки каждому месяцу, и таблица превращалась в стену цифр. Дальние
 * месяцы — одна колонка плана; их факт по-прежнему виден в просмотре месяца
 * по отдельности и учтён в прогнозе (см. cellRemainder).
 */
export function periodKind(
  p: { year: number; month: number; has_fact?: boolean },
  now: Date = new Date(),
): PeriodKind {
  const state = monthState(p, now);
  if (state === "over") return "past";
  if (state === "now") return "current";
  const next = new Date(now.getFullYear(), now.getMonth() + 1, 1);
  const isNext = p.year === next.getFullYear() && p.month === next.getMonth() + 1;
  return isNext && p.has_fact ? "current" : "future";
}

/**
 * Сколько ещё ждать по клетке — для «Ост» и прогноза: план минус факт, не
 * меньше нуля (перевыполнение не уходит в общий итог). У будущего месяца
 * факт тоже вычитается, даже когда его колонку не показываем: иначе доход,
 * полученный заранее, считался бы в прогнозе второй раз.
 */
export function cellRemainder(cell: { plan: number; fact: number } | undefined, kind: PeriodKind): number {
  if (!cell || kind === "past") return 0;
  return Math.max(0, cell.plan - cell.fact);
}

/**
 * Строки без подстатей свёрнутых групп. Сама группа остаётся: в её строке
 * итог по всем подстатьям, так что цифры не теряются.
 */
export function hideCollapsedChildren<T extends { category_id: number | null; parent_id: number | null }>(
  rows: T[],
  collapsed: ReadonlySet<number>,
): T[] {
  if (collapsed.size === 0) return rows;
  const parentOf = new Map<number, number | null>();
  for (const r of rows) if (r.category_id != null) parentOf.set(r.category_id, r.parent_id);
  return rows.filter((r) => {
    const seen = new Set<number>();
    if (r.category_id != null) seen.add(r.category_id);
    let parent = r.parent_id;
    while (parent != null && !seen.has(parent)) {
      if (collapsed.has(parent)) return false;
      seen.add(parent);
      parent = parentOf.get(parent) ?? null;
    }
    return true;
  });
}

type RemCell = { plan: number; fact: number };

const cents = (x: number) => Math.round(x * 100) / 100;

/**
 * «Ост» статей и раздела по периодам.
 *
 * Строка группы с бэкенда — это её собственные план и факт плюс подстатьи
 * (план или операции могут лежать прямо на родителе: план остался с тех пор,
 * как подстатей не было, или операцию провели на саму группу). Поэтому
 * собственная часть = ячейка группы − Σ ячеек подстатей, и она считается
 * отдельной статьёй: её остаток входит и в «Ост» группы, и в раздел —
 * ровно один раз. Раньше она терялась, и вместе с ней уезжал прогноз.
 *
 * remOf — остаток одной ячейки (не меньше нуля: перевыполнение одной статьи
 * не съедает остаток другой); closed — статья закрыта в периоде, её
 * собственная часть даёт 0 (подстатьи закрываются каждая сама).
 */
export function categoryRemainders(
  rows: { category_id: number | null; parent_id: number | null; cells: RemCell[] }[],
  n: number,
  remOf: (cell: RemCell, periodIdx: number) => number,
  closed: (categoryId: number, periodIdx: number) => boolean,
): { byCategory: Record<number, number[]>; section: number[] } {
  const ids = new Set<number>();
  for (const r of rows) if (r.category_id != null) ids.add(r.category_id);
  const children = new Map<number, typeof rows>();
  for (const r of rows) {
    if (r.category_id == null || r.parent_id == null || !ids.has(r.parent_id)) continue;
    const list = children.get(r.parent_id) ?? [];
    list.push(r);
    children.set(r.parent_id, list);
  }

  const section: number[] = new Array(n).fill(0);
  const own: Record<number, number[]> = {};
  for (const r of rows) {
    if (r.category_id == null) continue;
    const kids = children.get(r.category_id) ?? [];
    const arr: number[] = new Array(n).fill(0);
    for (let i = 0; i < n; i++) {
      const cell = r.cells[i] ?? { plan: 0, fact: 0 };
      const part = kids.length === 0 ? cell : {
        plan: cents(cell.plan - kids.reduce((s, k) => s + (k.cells[i]?.plan ?? 0), 0)),
        fact: cents(cell.fact - kids.reduce((s, k) => s + (k.cells[i]?.fact ?? 0), 0)),
      };
      arr[i] = closed(r.category_id, i) ? 0 : remOf(part, i);
      section[i] += arr[i];
    }
    own[r.category_id] = arr;
  }

  const byCategory: Record<number, number[]> = {};
  const full = (id: number, visiting: Set<number>): number[] => {
    if (byCategory[id]) return byCategory[id];
    const arr = [...own[id]];
    visiting.add(id);
    for (const k of children.get(id) ?? []) {
      if (k.category_id == null || visiting.has(k.category_id)) continue;
      const kr = full(k.category_id, visiting);
      for (let i = 0; i < n; i++) arr[i] += kr[i];
    }
    visiting.delete(id);
    byCategory[id] = arr.map(cents);
    return byCategory[id];
  };
  for (const id of ids) full(id, new Set());
  return { byCategory, section: section.map(cents) };
}

/** Разница со средним, меньше которой «план ниже обычного» не стоит внимания. */
const BELOW_USUAL_MIN_GAP = 1000;

/**
 * План расхода заметно ниже того, что обычно уходит: меньше половины
 * среднего за последние месяцы и на 1 000 ₽ и больше. План не задан —
 * не отмечаем (иначе отметкой покрылись бы все пустые клетки). Траты были
 * лишь в одном месяце из трёх — это разовая покупка, а не «обычно».
 */
export function isPlanBelowUsual(
  plan: number,
  avgFact: number | null | undefined,
  monthsUsed: number | null | undefined,
  avgMonths = 3,
): boolean {
  const avg = avgFact ?? 0;
  if (plan <= 0 || avg <= 0) return false;
  if ((monthsUsed ?? avgMonths) < 2) return false;
  return plan < avg / 2 && avg - plan >= BELOW_USUAL_MIN_GAP;
}
