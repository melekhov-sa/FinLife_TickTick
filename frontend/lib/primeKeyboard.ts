/**
 * Открыть экранную клавиатуру прямо в момент нажатия, ещё до появления формы.
 *
 * iOS открывает клавиатуру, только если фокус ставится внутри обработчика
 * нажатия. Форма, которая появляется чуть позже (код модалки ещё грузится),
 * получает курсор, но без клавиатуры. Поэтому в обработчике кнопки фокус
 * сразу ставится в невидимое поле — клавиатура открывается, — а когда форма
 * появится, её autoFocus забирает фокус себе: переход фокуса между полями
 * клавиатуру не закрывает. Невидимое поле убирается, как только теряет фокус.
 *
 * Звать только из обработчика нажатия и только там, где форма точно ставит
 * курсор в поле (autoFocus): иначе клавиатура повисит над пустым местом,
 * пока не сработает страховка по таймеру.
 */
const PRIMER_ATTR = "data-keyboard-primer";
/** Форма так и не забрала фокус (нет сети?) — не держим клавиатуру. */
const GIVE_UP_MS = 3000;

export function primeKeyboard(inputMode: "text" | "decimal" = "text"): void {
  if (typeof window === "undefined" || typeof document === "undefined") return;
  // Мышь — экранной клавиатуры нет, а курсор autoFocus поставит и так.
  if (!window.matchMedia?.("(pointer: coarse)").matches) return;

  document.querySelector(`[${PRIMER_ATTR}]`)?.remove();

  const input = document.createElement("input");
  input.setAttribute(PRIMER_ATTR, "");
  input.setAttribute("aria-hidden", "true");
  input.tabIndex = -1;
  // Та же раскладка, что у поля формы, — клавиатура не перестраивается.
  input.inputMode = inputMode;
  // Невидимое, но не display:none: такое поле iOS не фокусирует.
  // 16px — иначе iOS увеличивает страницу при фокусе.
  input.style.cssText =
    "position:fixed;top:0;left:0;width:1px;height:1px;padding:0;border:0;opacity:0;font-size:16px;";
  input.addEventListener("blur", () => input.remove(), { once: true });
  document.body.appendChild(input);
  input.focus({ preventScroll: true });

  window.setTimeout(() => {
    if (document.activeElement === input) input.blur();
    input.remove();
  }, GIVE_UP_MS);
}
