/**
 * Цветовые темы для выбора в настройках. Сама тема — блок переменных в
 * app/globals.css по атрибуту data-color-theme; здесь — название, описание
 * и цвета для превью.
 *
 * family: "emerald" — тёмные темы с цветным подтоном, собранные из общей
 * формы Emerald (раздел 6 в globals.css); "emerald-light" — светлые темы
 * той же формы (раздел 6б). Их id должны стоять в каждом списке :is(...)
 * своего семейства — это проверяет lib/__tests__/themes.test.ts.
 */

export interface ThemeDef {
  id: string;
  name: string;
  desc: string;
  mode: "dark" | "light";
  family?: "emerald" | "emerald-light";
  /** gradient — для разноцветных тем: кружок превью рисуется им. */
  preview: { bg: string; sidebar: string; accent: string; card: string; gradient?: string };
}

export const THEME_KEY = "finlife_color_theme";
export const DEFAULT_THEME = "obsidian";

export const THEMES: ThemeDef[] = [
  {
    id: "vivid",
    name: "Живой",
    desc: "Электрический фиолет + фуксия. Яркий, живой fintech.",
    mode: "light",
    preview: { bg: "#FAF7FF", sidebar: "#F6F0FD", accent: "#7C3AED", card: "#FFFFFF" },
  },
  {
    id: "obsidian",
    name: "Obsidian",
    desc: "Тёмно-синий + индиго. Как Linear.",
    mode: "dark",
    preview: { bg: "#070b16", sidebar: "#0c1122", accent: "#6366f1", card: "#1E2636" },
  },
  {
    id: "graphite",
    name: "Graphite",
    desc: "Тёплый серый без синевы. Как Notion Dark.",
    mode: "dark",
    preview: { bg: "#111111", sidebar: "#161616", accent: "#888888", card: "#1c1c1c" },
  },
  {
    id: "midnight",
    name: "Midnight",
    desc: "Чистый чёрный. OLED-режим.",
    mode: "dark",
    preview: { bg: "#000000", sidebar: "#000000", accent: "#818cf8", card: "#0a0a0a" },
  },
  {
    id: "snow",
    name: "Snow",
    desc: "Тёплый белый. Как Things 3.",
    mode: "light",
    preview: { bg: "#FAFAF9", sidebar: "#FFFFFF", accent: "#4F46E5", card: "#FFFFFF" },
  },
  {
    id: "claude",
    name: "Claude",
    desc: "Тёплый крем + коралловый акцент. Работает в светлом и тёмном режиме.",
    mode: "light",
    preview: { bg: "#FAF9F6", sidebar: "#F4F2EE", accent: "#D97756", card: "#FFFFFF" },
  },
  {
    id: "emerald",
    name: "Emerald",
    desc: "Тёмный + зелёный акцент. Финансовый стиль.",
    mode: "dark",
    family: "emerald",
    preview: { bg: "#070F0B", sidebar: "#0A1510", accent: "#10B981", card: "#0f1f18" },
  },
  {
    id: "sapphire",
    name: "Sapphire",
    desc: "Как Emerald, но синий: сапфировый акцент на глубоком тёмно-синем.",
    mode: "dark",
    family: "emerald",
    preview: { bg: "#090D14", sidebar: "#0D131B", accent: "#3B82F6", card: "#131A24" },
  },
  {
    id: "amethyst",
    name: "Amethyst",
    desc: "Как Emerald, но фиолетовый: аметист на сливово-чёрном.",
    mode: "dark",
    family: "emerald",
    preview: { bg: "#0E0B13", sidebar: "#13101A", accent: "#9472F7", card: "#1B1722" },
  },
  {
    id: "gold",
    name: "Gold",
    desc: "Как Emerald, но золото: тёплый золотой акцент на тёмном шоколаде.",
    mode: "dark",
    family: "emerald",
    preview: { bg: "#100C07", sidebar: "#17110A", accent: "#B88413", card: "#1F190F" },
  },
  {
    id: "aurora",
    name: "Aurora",
    desc: "Северное сияние: зелёный и фиолетовый свет на ночном небе.",
    mode: "dark",
    family: "emerald",
    preview: {
      bg: "#070E13", sidebar: "#0A141A", accent: "#0891B2", card: "#101B22",
      gradient: "linear-gradient(135deg, #10B981 0%, #06B6D4 50%, #8B5CF6 100%)",
    },
  },
  {
    id: "sunset",
    name: "Sunset",
    desc: "Закат: янтарный, малиновый и сиреневый на сливовом.",
    mode: "dark",
    family: "emerald",
    preview: {
      bg: "#120A0E", sidebar: "#190F13", accent: "#E9589B", card: "#22161B",
      gradient: "linear-gradient(135deg, #F59E0B 0%, #EC4899 50%, #A855F7 100%)",
    },
  },
  {
    id: "tropic",
    name: "Tropic",
    desc: "Тропики: бирюза, лайм и солнце на глубокой морской волне.",
    mode: "dark",
    family: "emerald",
    preview: {
      bg: "#060F0E", sidebar: "#081513", accent: "#5C9410", card: "#0D1D1B",
      gradient: "linear-gradient(135deg, #14B8A6 0%, #84CC16 55%, #EAB308 100%)",
    },
  },
  {
    id: "ruby",
    name: "Ruby",
    desc: "Как Emerald, но рубин: глубокий красный на винно-чёрном.",
    mode: "dark",
    family: "emerald",
    preview: { bg: "#14090B", sidebar: "#1C0E10", accent: "#EA3B4F", card: "#251417" },
  },
  {
    id: "copper",
    name: "Copper",
    desc: "Как Emerald, но медь: тёплый медный акцент на тёмной бронзе.",
    mode: "dark",
    family: "emerald",
    preview: { bg: "#130B07", sidebar: "#19100B", accent: "#C17A48", card: "#221710" },
  },
  {
    id: "orchid",
    name: "Orchid",
    desc: "Как Emerald, но орхидея: пурпур на тёмно-сливовом.",
    mode: "dark",
    family: "emerald",
    preview: { bg: "#100B11", sidebar: "#171018", accent: "#C960DA", card: "#1F1620" },
  },
  {
    id: "lagoon",
    name: "Lagoon",
    desc: "Лагуна: небесный, бирюзовый и морская зелень на глубокой воде.",
    mode: "dark",
    family: "emerald",
    preview: {
      bg: "#050F10", sidebar: "#081516", accent: "#0B9C8C", card: "#0D1D1E",
      gradient: "linear-gradient(135deg, #0EA5E9 0%, #14B8A6 50%, #4ADE80 100%)",
    },
  },
  {
    id: "prism",
    name: "Prism",
    desc: "Призма: все цвета радуги, розовый и голубой свет на тёмном.",
    mode: "dark",
    family: "emerald",
    preview: {
      bg: "#0B0C14", sidebar: "#10121B", accent: "#757EFE", card: "#171924",
      gradient: "linear-gradient(135deg, #F43F5E 0%, #F59E0B 25%, #10B981 50%, #3B82F6 75%, #8B5CF6 100%)",
    },
  },
  {
    id: "ember",
    name: "Ember",
    desc: "Угли: красный, оранжевый и янтарный жар на тёмном.",
    mode: "dark",
    family: "emerald",
    preview: {
      bg: "#100C0A", sidebar: "#16110F", accent: "#F84F2F", card: "#1E1816",
      gradient: "linear-gradient(135deg, #DC2626 0%, #F97316 50%, #FBBF24 100%)",
    },
  },
  // Светлое семейство Emerald (25.12)
  {
    id: "mint",
    name: "Mint",
    desc: "Светлый Emerald: изумрудный акцент на мятно-белом.",
    mode: "light",
    family: "emerald-light",
    preview: { bg: "#F1FBF6", sidebar: "#E7F7EF", accent: "#07815A", card: "#FFFFFF" },
  },
  {
    id: "sky",
    name: "Sky",
    desc: "Как Sapphire, но светлая: синий акцент на небесно-белом.",
    mode: "light",
    family: "emerald-light",
    preview: { bg: "#F3F9FF", sidebar: "#E9F4FE", accent: "#2A69E6", card: "#FFFFFF" },
  },
  {
    id: "lilac",
    name: "Lilac",
    desc: "Как Amethyst, но светлая: аметист на лавандово-белом.",
    mode: "light",
    family: "emerald-light",
    preview: { bg: "#F9F7FF", sidebar: "#F3F0FF", accent: "#7F55DF", card: "#FFFFFF" },
  },
  {
    id: "sand",
    name: "Sand",
    desc: "Как Gold, но светлая: золото на тёплом песке.",
    mode: "light",
    family: "emerald-light",
    preview: { bg: "#FEF8ED", sidebar: "#FCF1DF", accent: "#A85F01", card: "#FFFFFF" },
  },
  {
    id: "sakura",
    name: "Sakura",
    desc: "Сакура: розовый, персиковый и сиреневый свет на светлом.",
    mode: "light",
    family: "emerald-light",
    preview: {
      bg: "#FFF6F9", sidebar: "#FDEEF4", accent: "#CD3078", card: "#FFFFFF",
      gradient: "linear-gradient(135deg, #F9A8D4 0%, #FDBA74 50%, #C4B5FD 100%)",
    },
  },
  {
    id: "breeze",
    name: "Breeze",
    desc: "Бриз: небесный, бирюзовый и мятный свет на светлом.",
    mode: "light",
    family: "emerald-light",
    preview: {
      bg: "#F1FBFB", sidebar: "#E5F6F7", accent: "#087C91", card: "#FFFFFF",
      gradient: "linear-gradient(135deg, #38BDF8 0%, #2DD4BF 50%, #4ADE80 100%)",
    },
  },
];
