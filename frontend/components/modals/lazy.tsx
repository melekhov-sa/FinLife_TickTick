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
 *
 * Не next/dynamic: тот на React.lazy и первый показ откладывает даже для
 * загруженного чанка — модалка появлялась на кадр позже нажатия, и iPhone
 * не открывал клавиатуру для autoFocus (см. lib/lazyComponent).
 */
import { lazyComponent } from "@/lib/lazyComponent";

export const CreateTaskModal = lazyComponent(() =>
  import("./CreateTaskModal").then((m) => m.CreateTaskModal),
);
export const CreateOperationModal = lazyComponent(() =>
  import("./CreateOperationModal").then((m) => m.CreateOperationModal),
);
export const CreateEventModal = lazyComponent(() =>
  import("./CreateEventModal").then((m) => m.CreateEventModal),
);
export const CreateHabitModal = lazyComponent(() =>
  import("./CreateHabitModal").then((m) => m.CreateHabitModal),
);

export type { CreateOperationInitialValues } from "./CreateOperationModal";

/** Подгрузить чанки модалок заранее (вызывается в простое после старта). */
export function preloadCreateModals(): void {
  // Нет сети — не страшно: модалка догрузится при открытии.
  const quiet = () => {};
  CreateTaskModal.preload().catch(quiet);
  CreateOperationModal.preload().catch(quiet);
  CreateEventModal.preload().catch(quiet);
  CreateHabitModal.preload().catch(quiet);
}
