/**
 * Чьё касание: строки со свайпом или того, что открыто поверх неё.
 *
 * Меню «⋮» в «Плане» рисуется внутри строки (так оно встаёт рядом с
 * кнопкой), поэтому касание пункта меню всплывало в обработчик свайпа.
 * Тот на touchstart включал у строки overflow-hidden, и меню обрезалось
 * прямо под пальцем. iPhone выбирает цель касания на touchstart и сверяет
 * её на touchend: под пальцем к тому моменту оказывалась соседняя строка,
 * и нажатие отменялось — «Удалить» не нажималось вовсе. В Chromium клик
 * проходил, поэтому на компьютере баг не виден.
 *
 * Свайп берёт только касания, которые в DOM лежат внутри строки и не
 * внутри всплывающего слоя, открытого из неё. Окно из портала (в DOM оно
 * в body, а в React-дереве — внутри строки) тоже не её.
 */

const FLOATING_LAYER = '[role="dialog"], [role="menu"], [role="listbox"]';

export function isRowTouch(root: Element | null, target: EventTarget | null): boolean {
  if (!root || !target) return false;
  const node = target as Node;
  if (!root.contains(node)) return false;
  const el = node.nodeType === 1 ? (node as Element) : node.parentElement;
  const layer = el?.closest(FLOATING_LAYER);
  // Слой снаружи строки (строка лежит в окне дня) свайпу не мешает.
  return !layer || !root.contains(layer);
}
