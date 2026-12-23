import { createElement, useEffect, useState, type ComponentType } from "react";

/**
 * Компонент из отдельного чанка, который рисуется сразу, если код уже загружен.
 *
 * Зачем не next/dynamic: тот построен на React.lazy, а React.lazy первый
 * показ всегда откладывает (Suspense), даже когда чанк давно подгружен.
 * Модалка появлялась на кадр позже нажатия, и iPhone ставил курсор в поле
 * без клавиатуры: iOS открывает её, только если фокус ставится прямо в
 * обработчике нажатия.
 *
 * Здесь: после preload() компонент рисуется в том же рендере, что и
 * нажатие, — autoFocus успевает внутри жеста. Если код ещё не загружен,
 * рисуем пусто и догружаем; сбой загрузки уходит в ближайший error boundary,
 * как и раньше.
 */
export type LazyComponent<P extends object> = ComponentType<P> & {
  /** Загрузить код заранее. Повторные вызовы не грузят второй раз. */
  preload: () => Promise<void>;
};

export function lazyComponent<P extends object>(
  load: () => Promise<ComponentType<P>>,
): LazyComponent<P> {
  let loaded: ComponentType<P> | null = null;
  let pending: Promise<void> | null = null;

  const preload = (): Promise<void> => {
    pending ??= load().then(
      (component) => {
        loaded = component;
      },
      (error: unknown) => {
        pending = null; // нет сети — следующая попытка загрузит заново
        throw error;
      },
    );
    return pending;
  };

  function Lazy(props: P) {
    const [component, setComponent] = useState<ComponentType<P> | null>(() => loaded);
    const [failure, setFailure] = useState<{ error: unknown } | null>(null);

    useEffect(() => {
      if (component) return;
      let alive = true;
      preload().then(
        () => {
          if (alive) setComponent(() => loaded);
        },
        (error: unknown) => {
          if (alive) setFailure({ error });
        },
      );
      return () => {
        alive = false;
      };
    }, [component]);

    if (failure) throw failure.error;
    return component ? createElement(component, props) : null;
  }

  return Object.assign(Lazy, { preload });
}
