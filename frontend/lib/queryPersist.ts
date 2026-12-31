import { defaultShouldDehydrateQuery, type Query } from "@tanstack/react-query";

/**
 * Сохранение кэша запросов в localStorage (Providers.tsx): холодный старт
 * сразу рисует последние данные, свежие подтягиваются фоном.
 */

/** Ключ в localStorage. Его же стирает «Сбросить кэш» (lib/bootWatchdog.ts). */
export const QUERY_CACHE_KEY = "finlife-query-cache";

/** Сколько живут сохранённые данные. */
export const PERSIST_MAX_AGE_MS = 24 * 60 * 60 * 1000;

/**
 * Метка сохранённого кэша: сменилась — кэш у всех сбрасывается.
 *
 * Вторая часть — отпечаток контракта API (next.config.ts считает его из
 * schemas/openapi.json): поменялась модель ответа — метка меняется сама.
 * Ручную часть сменить, только если меняется формат ответа ручки без
 * модели (список UNTYPED_GET в tests/test_api_contract.py).
 *
 * Почему так: в сохранённом кэше лежит ответ старого формата, и новый код
 * падает на нём раньше, чем придут свежие данные. 23.12 «Настройки» падали
 * на data.by_source, 31.12 «Деньги» — на data.series_summary.surplus:
 * ручную метку оба раза забыли сменить.
 */
export const QUERY_CACHE_BUSTER = `v2-${process.env.NEXT_PUBLIC_API_SCHEMA_HASH ?? "dev"}`;

/**
 * Сохранять ли запрос. Только успешные и обновлённые не раньше срока.
 *
 * Срок persistOptions.maxAge считается от момента сохранения всего кэша, а
 * не от возраста данных. Приложение при каждом запуске восстанавливает кэш
 * и сохраняет его снова, поэтому без этой проверки данные экрана, который
 * давно не открывали, жили бы вечно — вместе со старым форматом ответа.
 */
export function shouldPersistQuery(query: Query, now: number = Date.now()): boolean {
  return defaultShouldDehydrateQuery(query) && now - query.state.dataUpdatedAt <= PERSIST_MAX_AGE_MS;
}
