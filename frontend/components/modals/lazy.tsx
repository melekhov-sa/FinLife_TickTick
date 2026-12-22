"use client";

/**
 * Ленивые версии больших модалок создания.
 *
 * Вместе они — около 4000 строк плюс zod (через схемы форм), и при
 * статическом импорте всё это грузилось и разбиралось при старте любого
 * экрана, хотя открываются модалки по нажатию. Здесь каждая уходит в
 * отдельный чанк. Чтобы первое открытие не ждало сеть, оболочка вызывает
 * preloadCreateModals() в простое сразу после старта.
 *
 * Пропсы те же, что у оригиналов, — меняется только путь импорта.
 */
import dynamic from "next/dynamic";

const loadTask = () => import("./CreateTaskModal");
const loadOperation = () => import("./CreateOperationModal");
const loadEvent = () => import("./CreateEventModal");
const loadHabit = () => import("./CreateHabitModal");

export const CreateTaskModal = dynamic(
  () => loadTask().then((m) => m.CreateTaskModal),
  { ssr: false },
);
export const CreateOperationModal = dynamic(
  () => loadOperation().then((m) => m.CreateOperationModal),
  { ssr: false },
);
export const CreateEventModal = dynamic(
  () => loadEvent().then((m) => m.CreateEventModal),
  { ssr: false },
);
export const CreateHabitModal = dynamic(
  () => loadHabit().then((m) => m.CreateHabitModal),
  { ssr: false },
);

export type { CreateOperationInitialValues } from "./CreateOperationModal";

/** Подгрузить чанки модалок заранее (вызывается в простое после старта). */
export function preloadCreateModals(): void {
  void loadTask();
  void loadOperation();
  void loadEvent();
  void loadHabit();
}
