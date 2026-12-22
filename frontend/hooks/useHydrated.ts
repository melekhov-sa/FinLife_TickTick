"use client";

import { useSyncExternalStore } from "react";

const subscribe = () => () => {};

/**
 * `false` при серверном рендере и во время гидрации, `true` сразу после неё.
 * Замена паттерну `useEffect(() => setMounted(true), [])` — без лишнего
 * каскадного рендера и без предупреждения React Compiler.
 */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}
