import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

// Страж: всё, что лежит поверх контента (модалки, поповеры, меню, подсказки,
// перетаскиваемые карточки), — на фоне --app-sheet-bg. --app-card-bg в
// тёмных темах (стандартная, Graphite, Emerald) почти прозрачный: окно
// просвечивает, сквозь него видна страница. Так было с выбором периода
// в матрице бюджета и ещё с 13 местами.
//
// Эвристика: открывающий тег, в атрибутах которого стоит
// var(--app-card-bg), не должен быть плавающим (fixed/absolute, z-index,
// крупная тень). Запасное значение «var(--app-sheet-bg, var(--app-card-bg))»
// не считается.

const ROOT = join(__dirname, "..", "..");
const DIRS = ["app", "components"];
const FLOATING = /\b(fixed|absolute)\b|z-\[\d+\]|\bz-\d+\b|shadow-(lg|xl|2xl)\b|zIndex|position:\s*"(fixed|absolute)"/;

function tsxFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return tsxFiles(path);
    return path.endsWith(".tsx") ? [path] : [];
  });
}

function floatingCardBg(source: string): number[] {
  const lines: number[] = [];
  const re = /var\(--app-card-bg\)/g;
  for (let m = re.exec(source); m; m = re.exec(source)) {
    if (source.slice(Math.max(0, m.index - 2), m.index) === ", ") continue; // запасное значение
    const tagStart = source.lastIndexOf("<", m.index);
    const tag = source.slice(tagStart, m.index);
    if (FLOATING.test(tag)) lines.push(source.slice(0, m.index).split("\n").length);
  }
  return lines;
}

describe("фон всплывающих элементов", () => {
  it("эвристика ловит плавающий элемент на card-bg и пропускает обычный", () => {
    expect(floatingCardBg(`<div className="fixed z-50" style={{ background: "var(--app-card-bg)" }}>`)).toEqual([1]);
    expect(floatingCardBg(`<div\n  style={{ position: "fixed", zIndex: 9999,\n    background: "var(--app-card-bg)" }}>`)).toEqual([3]);
    expect(floatingCardBg(`<div className="rounded-xl border" style={{ background: "var(--app-card-bg)" }}>`)).toEqual([]);
    expect(floatingCardBg(`<span className="absolute z-50" style={{ background: "var(--app-sheet-bg, var(--app-card-bg))" }}>`)).toEqual([]);
  });

  it("всё поверх контента — на --app-sheet-bg, не на полупрозрачном --app-card-bg", () => {
    const offenders = DIRS.flatMap((d) => tsxFiles(join(ROOT, d))).flatMap((file) =>
      floatingCardBg(readFileSync(file, "utf8")).map((line) => `${relative(ROOT, file)}:${line}`),
    );
    expect(offenders, "поменять фон на var(--app-sheet-bg)").toEqual([]);
  });
});

// Страж: поле ввода не на фоне страницы. --app-bg — самый тёмный слой (местами
// градиент): в окне или карточке поле на нём выглядело чёрной дырой — так было
// в окне клетки бюджета (сумма, комментарий), выборе периода, вводе времени.
// Фон поля — var(--app-card-bg), как у Input из дизайн-системы.
function fieldOnPageBg(source: string): number[] {
  const lines: number[] = [];
  const re = /var\(--app-bg\)/g;
  for (let m = re.exec(source); m; m = re.exec(source)) {
    const tag = source.slice(source.lastIndexOf("<", m.index), m.index);
    if (/^<(input|select|textarea)\b/.test(tag)) lines.push(source.slice(0, m.index).split("\n").length);
  }
  return lines;
}

describe("фон полей ввода", () => {
  it("эвристика ловит поле на фоне страницы и пропускает обёртку", () => {
    expect(fieldOnPageBg(`<input\n  className="h-10"\n  style={{ background: "var(--app-bg)" }} />`)).toEqual([3]);
    expect(fieldOnPageBg(`<textarea style={{ background: "var(--app-bg)" }} />`)).toEqual([1]);
    expect(fieldOnPageBg(`<div style={{ background: "var(--app-bg)" }}><input /></div>`)).toEqual([]);
  });

  it("поля — не на --app-bg", () => {
    const offenders = DIRS.flatMap((d) => tsxFiles(join(ROOT, d))).flatMap((file) =>
      fieldOnPageBg(readFileSync(file, "utf8")).map((line) => `${relative(ROOT, file)}:${line}`),
    );
    expect(offenders, "фон поля — var(--app-card-bg)").toEqual([]);
  });
});

// Страж: меню пунктов у <select>. Фон самого поля — полупрозрачный
// --app-card-bg, а меню браузер (Chrome на Windows) рисует этим же фоном
// поверх белого: в тёмной теме выходил светлый текст на белом — так было
// с выбором месяца в бюджете (28.12). У пунктов — свой непрозрачный фон.
describe("меню выпадающего списка", () => {
  it("у пунктов <select> непрозрачный фон и цвет текста темы", () => {
    const css = readFileSync(join(ROOT, "app", "globals.css"), "utf8");
    const rule = css.match(/(?:^|\n)\s*select option[^{]*\{([^}]*)\}/);
    expect(rule, "правило «select option» в app/globals.css").not.toBeNull();
    expect(rule![1]).toMatch(/background-color:\s*var\(--app-sheet-bg\)/);
    expect(rule![1]).toMatch(/(?:^|[\s;])color:\s*var\(--t-primary\)/);
  });
});

// Страж: шапка расширенного бюджета закреплена (sticky), под ней при
// прокрутке едут строки таблицы. Подложка строки «П / Ф / Ост»
// (--bgt-subhead-bg) в тёмных темах — rgba(0,0,0,.25–.3): сквозь подписи
// проступали суммы уехавшей под шапку строки «Доходы» (29.12). Полупрозрачный
// слой кладётся поверх непрозрачного --bgt-head-bg, а не сам по себе.
describe("закреплённая шапка расширенного бюджета", () => {
  const page = readFileSync(join(ROOT, "app", "(app)", "budget", "matrix", "page.tsx"), "utf8");
  const css = readFileSync(join(ROOT, "app", "globals.css"), "utf8");

  it("строка П / Ф / Ост — на непрозрачной подложке шапки", () => {
    expect(page).not.toMatch(/background:\s*"(?:var\(--bgt-subhead-bg\)|color-mix\([^"]*var\(--bgt-subhead-bg\)\))"/);
  });

  it("подложка шапки (--bgt-head-bg) непрозрачна во всех темах", () => {
    const opaque = (v: string) => /^#[0-9a-f]{6}$/i.test(v);
    const head = [...css.matchAll(/--bgt-head-bg:\s*([^;]+);/g)].map((m) => m[1].trim());
    const fam = [...css.matchAll(/--fam-sidebar:\s*([^;]+);/g)].map((m) => m[1].trim());
    expect(head.length).toBeGreaterThan(0);
    for (const v of head) expect(v === "var(--fam-sidebar)" || opaque(v), `--bgt-head-bg: ${v}`).toBe(true);
    for (const v of fam) expect(opaque(v), `--fam-sidebar: ${v}`).toBe(true);
  });
});
