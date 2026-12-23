"use client";
import { useEffect } from "react";

/**
 * Поворот экрана в PWA на iPhone: после «горизонталь → вертикаль» нижняя
 * панель переставала нажиматься (юзер, 23.12). WebKit оставлял окно чуть
 * прокрученным, и зона нажатия съезжала относительно картинки.
 *
 * Лечение: после смены ориентации прокрутка окна возвращается в 0 (оболочка
 * на fixed inset-0, своей прокрутки у окна быть не должно). Проверено на
 * iPhone 23.12 — кнопки после поворота работают.
 */
export function useRotationGuard() {
  useEffect(() => {
    // Только телефоны/планшеты: на компьютере «поворот» — это просто
    // изменение размера окна.
    if (!window.matchMedia?.("(pointer: coarse)").matches) return;
    let portrait = innerHeight >= innerWidth;
    let timer = 0;

    const onResize = () => {
      const nowPortrait = innerHeight >= innerWidth;
      if (nowPortrait === portrait) return;
      portrait = nowPortrait;
      window.clearTimeout(timer);
      // Ждём, пока WebKit закончит перестраивать окно после поворота.
      timer = window.setTimeout(() => {
        if (scrollX || scrollY) window.scrollTo(0, 0);
      }, 600);
    };

    window.addEventListener("resize", onResize);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("resize", onResize);
    };
  }, []);
}
