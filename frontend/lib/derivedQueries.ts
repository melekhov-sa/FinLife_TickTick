import {
  QueryClient,
  type InvalidateOptions,
  type InvalidateQueryFilters,
  type QueryKey,
} from "@tanstack/react-query";

/**
 * Запросы, посчитанные из других данных. Сбросился кэш источника — вслед
 * сбрасывается и производный запрос.
 *
 * Зачем: капитал на дашборде (/capital-goal) — это кошельки, долги и
 * коллекция. Окна операций сбрасывали кошельки и операции, а капитал — нет,
 * и карточка показывала старую цифру. Перезагрузка не помогала: кэш
 * сохраняется между запусками (Providers), и минуту после запроса данные
 * считаются свежими. Дописывать капитал в каждое из ~15 мест — забудут в
 * шестнадцатом, поэтому зависимость объявлена здесь, один раз.
 */
export const DERIVED_QUERIES: readonly { key: QueryKey; from: readonly string[] }[] = [
  {
    key: ["capital-goal"],
    from: ["wallets", "transactions", "debts", "collection-items", "collection-summary"],
  },
];

/** Какие производные запросы сбросить вслед за этим ключом. */
export function derivedKeys(source: QueryKey | undefined): QueryKey[] {
  const head = source?.[0];
  if (typeof head !== "string") return [];
  return DERIVED_QUERIES.filter((d) => d.from.includes(head)).map((d) => d.key);
}

/**
 * QueryClient, который сам сбрасывает производные запросы. Окно обычно
 * сбрасывает сразу несколько ключей подряд (операции, кошельки, дашборд) —
 * производный сбрасывается один раз на пачку, иначе карточка перезапросила
 * бы капитал трижды.
 */
export class AppQueryClient extends QueryClient {
  private pendingDerived = new Map<string, QueryKey>();

  override invalidateQueries<TTaggedQueryKey extends QueryKey = QueryKey>(
    filters?: InvalidateQueryFilters<TTaggedQueryKey>,
    options?: InvalidateOptions,
  ): Promise<void> {
    const done = super.invalidateQueries(filters, options);
    const extra = derivedKeys(filters?.queryKey);
    if (extra.length === 0) return done;

    const batchStarted = this.pendingDerived.size > 0;
    for (const key of extra) this.pendingDerived.set(JSON.stringify(key), key);
    if (batchStarted) return done;

    const derived = Promise.resolve().then(() => {
      const keys = [...this.pendingDerived.values()];
      this.pendingDerived.clear();
      return Promise.all(keys.map((queryKey) => super.invalidateQueries({ queryKey })));
    });
    return Promise.all([done, derived]).then(() => undefined);
  }
}
