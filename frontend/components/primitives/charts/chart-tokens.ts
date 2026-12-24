"use client";

/**
 * Chart tokens — единая палитра, типографика, tooltip-стиль для всех графиков.
 *
 * НЕ ленить и НЕ хардкодить цвета в каждом графике — только отсюда.
 * Цвета подобраны так, чтобы соседние оттенки различались и для дальтоников.
 */

// Первые шесть цветов — через переменные: тема может их сменить (SVG
// понимает var() в fill/stroke). Emerald задаёт свой набор: главная серия
// изумрудная, остальные подобраны под тёмный зелёный фон и проверены на
// различимость, в том числе для дальтоников (globals.css, блок Emerald).
export const CHART_PALETTE = [
  "var(--chart-accent, #6366F1)", // indigo  — primary
  "var(--chart-2nd, #10B981)",    // emerald
  "var(--chart-3rd, #F59E0B)",    // amber
  "var(--chart-4th, #EC4899)",    // pink
  "var(--chart-5th, #06B6D4)",    // cyan
  "var(--chart-6th, #8B5CF6)",    // violet
  "#F97316", // orange
  "#84CC16", // lime
  "#14B8A6", // teal
  "#F43F5E", // rose
  "#3B82F6", // blue
  "#A855F7", // purple
] as const;

export const CHART_PAIR = {
  income:  "#0F8B5A",
  expense: "#C0392B",
  neutral: "#94A3B8",
  accent:  "var(--chart-accent, #5B5EF5)",
  warning: "#D4872A",
} as const;

/**
 * Капитал относительно цели: выше — зелёный, ниже — красный. Не пара
 * «доход/расход»: та для дальтоников почти сливается (ΔE 1,3). Здесь
 * зелёный светлее красного — различимы и при дальтонизме (ΔE ≥ 12),
 * контраст с фоном ≥ 3:1; в тёмных темах — свои значения (globals.css, .dark).
 */
export const CHART_GOAL = {
  above: "var(--chart-good, #20A067)",
  below: "var(--chart-bad, #A62F33)",
} as const;

/** Цвет для серии по индексу (с циклом). */
export function seriesColor(index: number): string {
  return CHART_PALETTE[index % CHART_PALETTE.length];
}

export const CHART_AXIS = {
  fill: "var(--t-muted)",
  fontSize: 11,
  fontWeight: 500,
} as const;

export const CHART_GRID = {
  stroke: "var(--app-border)",
  strokeDasharray: "3 3",
} as const;

/** Стиль контейнера tooltip — для recharts <Tooltip contentStyle/itemStyle/labelStyle>. */
export const CHART_TOOLTIP_STYLE = {
  // Не --app-card-bg: в тёмных темах он почти прозрачный, и подсказка
  // просвечивала — сквозь неё были видны линии графика.
  background: "var(--app-sheet-bg)",
  border: "1px solid var(--app-border)",
  borderRadius: 10,
  boxShadow:
    "0 16px 32px -16px rgba(0,0,0,.18), 0 4px 12px -4px rgba(0,0,0,.10)",
  padding: "8px 10px",
  fontSize: 12,
  color: "var(--t-primary)",
} as const;

export const CHART_TOOLTIP_ITEM_STYLE = {
  color: "var(--t-secondary)",
  fontSize: 12,
  padding: 0,
} as const;

export const CHART_TOOLTIP_LABEL_STYLE = {
  color: "var(--t-muted)",
  fontSize: 11,
  fontWeight: 600,
  textTransform: "uppercase" as const,
  letterSpacing: "0.05em",
  marginBottom: 4,
};
