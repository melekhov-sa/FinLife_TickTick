"use client";
import { useEffect } from "react";
import { reportClientError } from "@/lib/errorReporter";

/**
 * Поворот экрана в PWA на iPhone: после «горизонталь → вертикаль» нижняя
 * панель переставала нажиматься (юзер, 23.12). В эмуляции Chromium не
 * воспроизводится — подозрение на WebKit: окно остаётся чуть прокрученным
 * или увеличенным, и зона нажатия съезжает относительно картинки.
 *
 * 1. Лечение: после поворота прокрутка окна возвращается в 0 (оболочка на
 *    fixed inset-0, своей прокрутки у окна быть не должно).
 * 2. ВРЕМЕННО — диагностика в журнал ошибок (Настройки → «Ошибки»): замеры
 *    после возврата в вертикаль и первое касание нижней панели — куда пришёл
 *    тап и был ли клик. Не больше 3 замеров и 3 касаний за сеанс.
 *    Убрать, когда причина станет ясна.
 */
const MAX_REPORTS = 3;
let rotationReports = 0;
let tapReports = 0;

function describeOne(el: Element): string {
  const label = (el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 12);
  const cls = typeof el.className === "string" ? el.className.split(" ").slice(0, 3).join(".") : "";
  return `${el.tagName.toLowerCase()}${cls ? "." + cls : ""}${label ? `«${label}»` : ""}`;
}

function describeEl(el: Element | null): string {
  if (!el) return "ничего";
  // иконка внутри кнопки — важна кнопка, а не svg/path
  const control = el.closest("a,button");
  return control && control !== el ? `${el.tagName.toLowerCase()} в ${describeOne(control)}` : describeOne(el);
}

function viewportState(): string {
  const vv = window.visualViewport;
  const r = (n: number | undefined) => (n === undefined ? "?" : Math.round(n * 100) / 100);
  return (
    `окно ${innerWidth}×${innerHeight}, прокрутка ${r(scrollX)},${r(scrollY)}, ` +
    `vv ${r(vv?.width)}×${r(vv?.height)} сдвиг ${r(vv?.offsetLeft)},${r(vv?.offsetTop)} масштаб ${r(vv?.scale)}`
  );
}

export function useRotationGuard(navSelector: string) {
  useEffect(() => {
    // Только телефоны/планшеты: на компьютере «поворот» — это просто
    // изменение размера окна, замеры там не нужны.
    if (!window.matchMedia?.("(pointer: coarse)").matches) return;
    let portrait = innerHeight >= innerWidth;
    let timer = 0;
    let armedTap = false;

    const onTouchEnd = (e: TouchEvent) => {
      if (!armedTap) return;
      const t = e.changedTouches[0];
      if (!t || t.clientY < innerHeight - 140) return; // только касания у нижней панели
      armedTap = false;
      if (tapReports >= MAX_REPORTS) return;
      tapReports += 1;
      const under = document.elementFromPoint(t.clientX, t.clientY);
      let clicked = "клика нет";
      const onClick = (c: MouseEvent) => { clicked = `клик в ${describeEl(c.target as Element)} @${Math.round(c.clientX)},${Math.round(c.clientY)}`; };
      document.addEventListener("click", onClick, true);
      window.setTimeout(() => {
        document.removeEventListener("click", onClick, true);
        reportClientError(
          "error",
          `[поворот, касание] тап @${Math.round(t.clientX)},${Math.round(t.clientY)} → цель ${describeEl(e.target as Element)}, ` +
            `под пальцем ${describeEl(under)}; ${clicked}; ${viewportState()}`,
        );
      }, 600);
    };

    const onResize = () => {
      const nowPortrait = innerHeight >= innerWidth;
      if (nowPortrait === portrait) return;
      portrait = nowPortrait;
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        const before = viewportState();
        if (scrollX || scrollY) window.scrollTo(0, 0);
        if (!nowPortrait) return;
        armedTap = true;
        if (rotationReports >= MAX_REPORTS) return;
        rotationReports += 1;
        const nav = document.querySelector(navSelector);
        const buttons = nav
          ? Array.from(nav.querySelectorAll("a,button")).map((el) => {
              const r = el.getBoundingClientRect();
              const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
              const ok = !!top && (el === top || el.contains(top));
              const name = (el.getAttribute("aria-label") || el.textContent || "?").trim().slice(0, 12);
              return `${name}:${ok ? "ok" : describeEl(top)}@${Math.round(r.top)}`;
            })
          : ["панели нет"];
        reportClientError(
          "error",
          `[поворот, диагностика] до: ${before}; после: ${viewportState()}; кнопки: ${buttons.join(" ")}`,
        );
      }, 600);
    };

    window.addEventListener("resize", onResize);
    document.addEventListener("touchend", onTouchEnd, { passive: true });
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("resize", onResize);
      document.removeEventListener("touchend", onTouchEnd);
    };
  }, [navSelector]);
}
