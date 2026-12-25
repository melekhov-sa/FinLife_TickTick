import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { THEMES } from "@/lib/themes";

// Страж семейств Emerald: темы собраны из общей формы в globals.css
// (раздел 6 — тёмные, 6б — светлые). Тема из выбора, которой нет в списках
// :is(...), получила бы только свои семена без самой формы — фон, рамки и
// шиты остались бы от темы по умолчанию. И наоборот: блок в CSS без пункта
// в выборе не найти.

const css = readFileSync(join(__dirname, "..", "..", "app", "globals.css"), "utf8");
const family = THEMES.filter((t) => t.family === "emerald").map((t) => t.id);

const SEEDS = [
  "--fam-canvas", "--fam-sidebar", "--fam-sheet", "--fam-raised", "--fam-row-group", "--fam-section",
  "--fam-accent-rgb", "--fam-glow", "--fam-glow-2", "--fam-bg-a1", "--fam-bg-a2", "--fam-line",
  "--fam-tint", "--fam-mint", "--fam-gloss", "--fam-ink", "--fam-muted-rgb", "--fam-hero-end", "--fam-hero-end-a",
  "--t-primary", "--t-secondary", "--t-muted", "--t-faint", "--c-neutral-fg",
  "--app-accent", "--app-accent-ink", "--app-accent-gradient", "--brand-gradient", "--today-habit-ink",
  "--chart-accent", "--chart-2nd", "--chart-3rd", "--chart-4th", "--chart-5th", "--chart-6th",
  "--primary", "--ring", "--color-slate-50", "--color-slate-500", "--color-slate-950",
];

function themeBlock(id: string): string {
  const head = `html.dark[data-color-theme="${id}"] {`;
  const start = css.indexOf(head);
  if (start < 0) return "";
  return css.slice(start, css.indexOf("\n}", start));
}

function hex(block: string, name: string): string {
  const m = block.match(new RegExp(`${name}:\\s*(#[0-9A-Fa-f]{6})\\b`));
  return m ? m[1] : "";
}

// Контраст WCAG
function luminance(h: string): number {
  const ch = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
}
const contrast = (a: string, b: string) => {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};

describe("семейство Emerald", () => {
  it("в семействе Emerald и новые темы", () => {
    expect(family).toContain("emerald");
    expect(family.length).toBeGreaterThanOrEqual(13);
  });

  it("каждый список :is(...) семейства — ровно темы из выбора", () => {
    const lists = [...css.matchAll(/html\.dark:is\(((?:\[data-color-theme="[a-z]+"\],?\s*)+)\)/g)]
      .map((m) => [...m[1].matchAll(/"([a-z]+)"/g)].map((x) => x[1]));
    expect(lists.length).toBeGreaterThanOrEqual(5); // форма, фоны, редактор ×2, кружки задач ×2
    for (const ids of lists) expect([...ids].sort()).toEqual([...family].sort());
  });

  it.each(family)("%s: у темы свой блок со всеми семенами", (id) => {
    const block = themeBlock(id);
    expect(block, `нет блока html.dark[data-color-theme="${id}"]`).not.toBe("");
    const missing = SEEDS.filter((name) => !new RegExp(`\\s${name}:`).test(block));
    expect(missing).toEqual([]);
  });

  it.each(family)("%s: белый текст на кнопке ≥ 3:1, акцент текстом на фоне ≥ 4.5:1", (id) => {
    const block = themeBlock(id);
    const accent = hex(block, "--app-accent");
    const canvas = hex(block, "--fam-canvas");
    expect(contrast(accent, "#FFFFFF")).toBeGreaterThanOrEqual(3);
    expect(contrast(accent, canvas)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(hex(block, "--t-muted"), canvas)).toBeGreaterThanOrEqual(4.5);
  });

  it("превью в выборе совпадает с фоном и акцентом темы", () => {
    for (const t of THEMES.filter((x) => x.family === "emerald" && x.id !== "emerald")) {
      const block = themeBlock(t.id);
      expect(t.preview.bg.toUpperCase(), t.id).toBe(hex(block, "--fam-canvas").toUpperCase());
      expect(t.preview.accent.toUpperCase(), t.id).toBe(hex(block, "--app-accent").toUpperCase());
    }
  });
});

// Светлое семейство (раздел 6б): та же форма на светлом фоне. Шапка —
// насыщенная полоса с белым текстом (на iPhone над ней белые часы), поэтому
// белый должен читаться на каждой точке её градиента.
const light = THEMES.filter((t) => t.family === "emerald-light").map((t) => t.id);

const LIGHT_SEEDS = [
  "--fam-canvas", "--fam-sidebar", "--fam-sheet", "--fam-raised", "--fam-row-group", "--fam-section",
  "--fam-accent-rgb", "--fam-glow", "--fam-glow-2", "--fam-bg-a1", "--fam-bg-a2", "--fam-line",
  "--fam-shadow", "--fam-ink", "--fam-muted-rgb", "--fam-hero-end", "--fam-hero-end-a", "--fam-morning",
  "--fam-topbar",
  "--t-primary", "--t-secondary", "--t-muted", "--t-faint", "--c-neutral-fg",
  "--app-accent", "--app-accent-ink", "--app-accent-gradient", "--brand-gradient", "--today-habit-ink",
  "--chart-accent", "--chart-2nd", "--chart-3rd", "--chart-4th", "--chart-5th", "--chart-6th",
  "--primary", "--ring", "--color-slate-50", "--color-slate-500", "--color-slate-950",
];

function lightBlock(id: string): string {
  const head = `html:not(.dark)[data-color-theme="${id}"] {`;
  const start = css.indexOf(head);
  if (start < 0) return "";
  return css.slice(start, css.indexOf("\n}", start));
}

describe("светлое семейство Emerald", () => {
  it("в семействе шесть светлых тем", () => {
    expect(light).toEqual(["mint", "sky", "lilac", "sand", "sakura", "breeze"]);
    for (const t of THEMES.filter((x) => x.family === "emerald-light")) expect(t.mode, t.id).toBe("light");
  });

  it("каждый список :is/:where(...) светлого семейства — ровно темы из выбора", () => {
    const lists = [...css.matchAll(/html:not\(\.dark\):(?:is|where)\(((?:\[data-color-theme="[a-z]+"\],?\s*)+)\)/g)]
      .map((m) => [...m[1].matchAll(/"([a-z]+)"/g)].map((x) => x[1]));
    expect(lists.length).toBeGreaterThanOrEqual(5); // форма, подмены серого, редактор, кружки задач
    for (const ids of lists) expect([...ids].sort()).toEqual([...light].sort());
  });

  it.each(light)("%s: у темы свой блок со всеми семенами", (id) => {
    const block = lightBlock(id);
    expect(block, `нет блока html:not(.dark)[data-color-theme="${id}"]`).not.toBe("");
    const missing = LIGHT_SEEDS.filter((name) => !new RegExp(`\\s${name}:`).test(block));
    expect(missing).toEqual([]);
  });

  it.each(light)("%s: акцент и белый на кнопке ≥ 4.5:1, тексты читаются, белый на шапке ≥ 4.5:1", (id) => {
    const block = lightBlock(id);
    const canvas = hex(block, "--fam-canvas");
    const accent = hex(block, "--app-accent");
    expect(contrast(accent, "#FFFFFF")).toBeGreaterThanOrEqual(4.5);
    expect(contrast(accent, canvas)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(hex(block, "--app-accent-ink"), canvas)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(hex(block, "--t-muted"), canvas)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(hex(block, "--t-primary"), hex(block, "--fam-sheet"))).toBeGreaterThanOrEqual(7);
    const topbar = block.match(/--fam-topbar:\s*([^;]+);/)?.[1] ?? "";
    const stops = topbar.match(/#[0-9A-Fa-f]{6}/g) ?? [];
    expect(stops.length).toBeGreaterThanOrEqual(2);
    for (const s of stops) expect(contrast(s, "#FFFFFF"), s).toBeGreaterThanOrEqual(4.5);
  });

  it("превью в выборе совпадает с фоном и акцентом темы", () => {
    for (const t of THEMES.filter((x) => x.family === "emerald-light")) {
      const block = lightBlock(t.id);
      expect(t.preview.bg.toUpperCase(), t.id).toBe(hex(block, "--fam-canvas").toUpperCase());
      expect(t.preview.accent.toUpperCase(), t.id).toBe(hex(block, "--app-accent").toUpperCase());
    }
  });
});
