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
