"use client";

import { useState } from "react";

const NEVER: unique symbol = Symbol("never");

/**
 * Подстроить состояние, когда меняется любое из `deps` (и на первом рендере) —
 * как `useEffect(() => { setX(...) }, deps)`, но прямо в рендере.
 *
 * Эффект с setState даёт лишний проход: сначала рисуется кадр со старым
 * состоянием, потом эффект его поправляет. Здесь поправка случается до
 * отрисовки (штатный приём React «хранить значение с прошлого рендера»).
 *
 * `adjust` должен только вызывать сеттеры этого же компонента — без
 * запросов, подписок и прочих побочных эффектов (для них — useEffect).
 *
 * ⚠️ deps сравниваются через Object.is: передавать примитивы или стабильные
 * ссылки (данные react-query, состояние). Массив, который создаётся заново
 * на каждый рендер (`data ?? []`, `.filter(...)`), зациклит рендер.
 *
 * `skipFirst` — не срабатывать на первом рендере: для сбросов, которые
 * иначе затрут значения, переданные форме при открытии.
 */
export function useSyncOnChange(
  deps: readonly unknown[],
  adjust: () => void,
  { skipFirst = false }: { skipFirst?: boolean } = {},
): void {
  const [prev, setPrev] = useState<readonly unknown[] | typeof NEVER>(() => (skipFirst ? deps : NEVER));
  const changed =
    prev === NEVER ||
    prev.length !== deps.length ||
    prev.some((d, i) => !Object.is(d, deps[i]));
  if (changed) {
    setPrev(deps);
    adjust();
  }
}
