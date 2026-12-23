import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { lazyComponent } from "@/lib/lazyComponent";

// Модалки создания грузятся отдельно от стартового кода. Если уже
// загруженная модалка рисуется не в том же кадре, что и нажатие, iPhone
// ставит курсор в поле, но клавиатуру не открывает (next/dynamic через
// React.lazy первый показ всегда откладывал).

function Greeting({ name }: { name: string }) {
  return createElement("p", null, `Привет, ${name}`);
}

describe("lazyComponent", () => {
  it("после preload первый же рендер — сразу компонент, без пустого кадра", async () => {
    const Lazy = lazyComponent(() => Promise.resolve(Greeting));
    await Lazy.preload();

    expect(renderToString(createElement(Lazy, { name: "Мир" }))).toContain("Привет, Мир");
  });

  it("пока код не загружен — пусто, а не ошибка", () => {
    const Lazy = lazyComponent(() => new Promise<typeof Greeting>(() => {}));

    expect(renderToString(createElement(Lazy, { name: "Мир" }))).toBe("");
  });

  it("загрузчик зовётся один раз, сколько ни проси", async () => {
    const load = vi.fn(() => Promise.resolve(Greeting));
    const Lazy = lazyComponent(load);

    await Promise.all([Lazy.preload(), Lazy.preload()]);
    await Lazy.preload();

    expect(load).toHaveBeenCalledTimes(1);
  });

  it("сбой загрузки (нет сети) не залипает — следующая попытка грузит заново", async () => {
    const load = vi
      .fn<() => Promise<typeof Greeting>>()
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(Greeting);
    const Lazy = lazyComponent(load);

    await expect(Lazy.preload()).rejects.toThrow("offline");
    await Lazy.preload();

    expect(load).toHaveBeenCalledTimes(2);
    expect(renderToString(createElement(Lazy, { name: "Мир" }))).toContain("Привет, Мир");
  });
});
