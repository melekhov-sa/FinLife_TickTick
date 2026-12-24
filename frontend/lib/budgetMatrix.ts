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
