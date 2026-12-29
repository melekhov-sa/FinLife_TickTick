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
 * Сменить, когда у какого-то ответа API меняется формат: сохранённый кэш
 * у всех сбросится. v2 (23.12): /system/errors получил by_source и
 * slow_24h, а у телефонов в кэше лежал ответ старого формата — «Настройки»
 * падали на data.by_source[...].
 */
export const QUERY_CACHE_BUSTER = "v2";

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
