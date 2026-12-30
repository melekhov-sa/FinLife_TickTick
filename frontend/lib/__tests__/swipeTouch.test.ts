import { describe, expect, it } from "vitest";
import { isRowTouch } from "@/lib/swipeTouch";

// Узел-заглушка: только то, чем пользуется isRowTouch (contains/closest).
interface FakeNode {
  nodeType: number;
  role?: string;
  parent: FakeNode | null;
  parentElement: FakeNode | null;
  contains(other: unknown): boolean;
  closest(selector: string): FakeNode | null;
}

function node(parent: FakeNode | null, role?: string, nodeType = 1): FakeNode {
  const n: FakeNode = {
    nodeType,
    role,
    parent,
    parentElement: parent,
    contains(other) {
      for (let p = other as FakeNode | null; p; p = p.parent) if (p === n) return true;
      return false;
    },
    closest(selector) {
      const roles = [...selector.matchAll(/role="([^"]+)"/g)].map((m) => m[1]);
      for (let p: FakeNode | null = n; p; p = p.parent) if (p.role && roles.includes(p.role)) return p;
      return null;
    },
  };
  return n;
}

const asEl = (n: FakeNode | null) => n as unknown as Element;

describe("isRowTouch — чьё касание у строки со свайпом", () => {
  it("касание по самой строке — её", () => {
    const row = node(null);
    const title = node(row);
    expect(isRowTouch(asEl(row), asEl(title))).toBe(true);
  });

  it("текстовый узел внутри строки — тоже её", () => {
    const row = node(null);
    const span = node(row);
    const text = node(span, undefined, 3);
    expect(isRowTouch(asEl(row), asEl(text))).toBe(true);
  });

  // Тот самый баг: меню «⋮» рисуется внутри строки. Касание по «Удалить»
  // включало у строки режим свайпа с overflow-hidden, меню обрезалось под
  // пальцем, и iPhone отменял нажатие — цель касания сменилась.
  it("касание по меню, открытому из строки, — не её", () => {
    const row = node(null);
    const menu = node(row, "dialog");
    const item = node(menu);
    expect(isRowTouch(asEl(row), asEl(item))).toBe(false);
  });

  it("выпадающий список внутри строки — тоже не её", () => {
    const row = node(null);
    const list = node(row, "listbox");
    expect(isRowTouch(asEl(row), asEl(node(list)))).toBe(false);
  });

  it("строка внутри окна (день в календаре) свайпается как обычно", () => {
    const modal = node(null, "dialog");
    const row = node(modal);
    const title = node(row);
    expect(isRowTouch(asEl(row), asEl(title))).toBe(true);
  });

  it("окно из портала: в React-дереве оно внутри строки, в DOM — нет", () => {
    const row = node(null);
    const sheet = node(null, "dialog");
    expect(isRowTouch(asEl(row), asEl(node(sheet)))).toBe(false);
  });

  it("без корня или цели — не её", () => {
    const row = node(null);
    expect(isRowTouch(null, asEl(node(row)))).toBe(false);
    expect(isRowTouch(asEl(row), null)).toBe(false);
  });
});
