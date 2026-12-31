/**
 * Контракт сайт ↔ сервер: типы ответов берутся из openapi.generated.ts,
 * который собирается из самого сервера (python scripts/gen_api.py).
 *
 * Сервер поменял формат и типы перегенерировали — tsc покажет каждое место
 * на сайте, которое читает пропавшее или изменившееся поле. Забыли
 * перегенерировать — упадут стражи свежести в CI.
 */
import type { components, paths } from "./openapi.generated";

/** Схемы ответов и запросов сервера по имени Pydantic-модели. */
export type Schemas = components["schemas"];

/**
 * Уточнить поля схемы, не отрываясь от сервера: каждое уточняемое поле
 * должно быть в схеме, а новый тип — частным случаем серверного
 * (например, строка → союз известных значений).
 */
export type Narrow<T, R extends { [K in keyof R]: K extends keyof T ? T[K] : never }> =
  Omit<T, keyof R> & R;

/**
 * Тело запроса, где поля с умолчанием на сервере можно не слать. Генератор
 * помечает их обязательными (в модели они есть всегда), а Pydantic сам
 * подставит умолчание: WithDefaults<Schemas["CreateTaskRequest"], "mode">.
 */
export type WithDefaults<T, K extends keyof T> = Omit<T, K> & Partial<Pick<T, K>>;

type JsonOf<R> = R extends { content: { "application/json": infer B } } ? B : never;

/** Тело успешного ответа ручки: ResponseOf<"/api/v2/tasks", "get">. */
export type ResponseOf<P extends keyof paths, M extends keyof paths[P]> =
  paths[P][M] extends { responses: infer Rs }
    ? Rs extends { 200: infer R } ? JsonOf<R>
      : Rs extends { 201: infer R } ? JsonOf<R>
        : never
    : never;

/** Тело запроса ручки: BodyOf<"/api/v2/tasks", "post">. */
export type BodyOf<P extends keyof paths, M extends keyof paths[P]> =
  paths[P][M] extends { requestBody?: infer B } ? JsonOf<NonNullable<B>> : never;
