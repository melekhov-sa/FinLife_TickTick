"use client";

/**
 * Модалки создания — одна точка импорта.
 *
 * Задача и операция (меню «+», главное действие приложения) — обычным
 * импортом: их код приезжает вместе с оболочкой. Ленивое окно, чей код
 * ещё не догрузился, рисует пустоту, и на iPhone это выглядело как
 * «нажимаю плюс — открылась клавиатура, а окна нет» (29.12): после каждой
 * выкладки файл окна качается заново, и медленная сеть в эту минуту
 * оставляла кнопку немой. Цена — около 160 КБ кода при запуске (с Zod
 * для схем форм); из кэша service worker это десятки миллисекунд.
 * Страж — lib/__tests__/createModalsEager.test.ts.
 *
 * Событие и привычка открываются редко — они в отдельных чанках, оболочка
 * догружает их в простое (preloadCreateModals).
 *
 * Не next/dynamic: тот на React.lazy и первый показ откладывает даже для
 * загруженного чанка — модалка появлялась на кадр позже нажатия, и iPhone
 * не открывал клавиатуру для autoFocus (см. lib/lazyComponent).
 */
import { lazyComponent } from "@/lib/lazyComponent";

export { CreateTaskModal } from "./CreateTaskModal";
export { CreateOperationModal } from "./CreateOperationModal";
export const CreateEventModal = lazyComponent(() =>
  import("./CreateEventModal").then((m) => m.CreateEventModal),
);
export const CreateHabitModal = lazyComponent(() =>
  import("./CreateHabitModal").then((m) => m.CreateHabitModal),
);

export type { CreateOperationInitialValues } from "./CreateOperationModal";

/** Подгрузить чанки редких модалок заранее (вызывается в простое после старта). */
export function preloadCreateModals(): void {
  // Нет сети — не страшно: модалка догрузится при открытии.
  const quiet = () => {};
  CreateEventModal.preload().catch(quiet);
  CreateHabitModal.preload().catch(quiet);
}
