import type { Metadata, Viewport } from "next";
import "./globals.css";
import { Providers } from "@/components/Providers";
import { bootWatchdogScript } from "@/lib/bootWatchdog";

// Сторож запуска (lib/bootWatchdog.ts): только в прод-сборке — в dev первая
// компиляция страницы законно идёт дольше его 12 с.
const BOOT_WATCHDOG =
  process.env.NODE_ENV === "production"
    ? bootWatchdogScript(process.env.NEXT_PUBLIC_APP_VERSION ?? "dev")
    : null;

// Шрифты подключены локально: файлы в public/fonts, @font-face в app/fonts.css,
// семейства — через CSS-переменные в globals.css. next/font/google убран
// намеренно: его загрузчик плавающе падает в сборке Turbopack
// («next/font/google queries have exactly one entry») и требует сети при сборке.

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  userScalable: false,
  viewportFit: "cover",
  themeColor: "#7C3AED",
};

export const metadata: Metadata = {
  title: "FinLife",
  description: "Personal finance & productivity",
  manifest: "/manifest.json",
  icons: {
    icon: "/icon-192.png",
    apple: "/apple-touch-icon.png",
  },
  // Эксперимент: убран легаси apple-mobile-web-app-capable — iOS 26 должна
  // ставить PWA по манифесту (display: standalone). Легаси-режим — главный
  // подозреваемый в укороченном вьюпорте (812 vs 874).
  appleWebApp: {
    title: "FinLife",
  },
};

const THEME_BOOT =
  'try{var k="finlife_color_theme",t=localStorage.getItem(k);' +
  'if(t==="neon"){t="emerald";localStorage.setItem(k,t)}' +
  'if(t)document.documentElement.setAttribute("data-color-theme",t)}catch(e){}';

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ru" suppressHydrationWarning>
      <head>
        {/* Цветовая тема — до первой отрисовки. Раньше её ставил эффект в
            оболочке приложения, и при каждом открытии сначала мелькал
            тёмно-синий фон темы по умолчанию. «Неон» удалён — у кого он
            был сохранён, тот получает Emerald. */}
        <script dangerouslySetInnerHTML={{ __html: THEME_BOOT }} />
        {/* До скриптов Next: ловит и их ошибки загрузки. Чёрный экран после
            выкладки (29.12) журнал не видел — некому было сообщить. */}
        {BOOT_WATCHDOG && <script dangerouslySetInnerHTML={{ __html: BOOT_WATCHDOG }} />}
      </head>
      <body className="antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
