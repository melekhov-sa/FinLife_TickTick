"use client";

import { useState, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { PageHeader } from "@/components/primitives/PageHeader";
import { api } from "@/lib/api";
import Link from "next/link";
import {
  User, Bell, Database, Shield, Users, Palette,
  ChevronRight, Smartphone, LayoutGrid, Send, Download, CheckCircle2, Zap, Sparkles,
  ScanFace, HardDriveDownload, AlertTriangle, KeyRound } from "lucide-react";
import { useMe } from "@/hooks/useMe";
import type { BackupStatus, SystemErrors, NotifyHealth, ErrorSource } from "@/types/api";
import { Switch } from "@/components/primitives/Switch";
import { isNative, biometryAvailable, bioLockEnabled, setBioLockEnabled, hapticSuccess, notificationDiagnostics, testLocalNotification } from "@/lib/native";
import { Button } from "@/components/primitives/Button";
import { Card } from "@/components/primitives/Card";
import { usePwaInstall } from "@/hooks/usePwaInstall";
import { AppVersionCard } from "@/components/layout/AppVersionCard";
import type { Schemas } from "@/types/contract";

// ── Settings Items ───────────────────────────────────────────────────────────

const SETTINGS_ITEMS = [
  { href: "/profile",            icon: User,       label: "Профиль",           desc: "Аккаунт, XP, активность",                          color: "var(--app-accent)" },
  { href: "/settings/devices",   icon: KeyRound,   label: "Вход и устройства", desc: "Где выполнен вход, смена пароля",                  color: "#f97316" },
  { href: "/notifications",      icon: Bell,       label: "Уведомления",       desc: "Список уведомлений",                               color: "#f59e0b" },
  { href: "/work-categories",    icon: Database,   label: "Категории дел",     desc: "Типы задач и привычек",                            color: "var(--app-accent)" },
  { href: "/task-presets",       icon: Shield,     label: "Шаблоны задач",     desc: "Быстрое создание из шаблонов",                     color: "#06b6d4" },
  { href: "/settings/theme",     icon: Palette,    label: "Тема оформления",   desc: "Obsidian, Graphite, Midnight, Snow, Emerald",      color: "#ec4899" },
  { href: "/settings/caldav",    icon: Smartphone, label: "iPhone Reminders",  desc: "CalDAV-синхронизация задач с Напоминаниями",        color: "#10b981" },
  { href: "/settings/widget",    icon: LayoutGrid, label: "Виджеты на iPhone", desc: "Кэшбеки и задачи на домашнем экране",               color: "#8b5cf6" },
];

// ── Page ─────────────────────────────────────────────────────────────────────

type NotifSettings = Pick<Schemas["SettingsOut"], "telegram_connected" | "telegram_chat_id">;

function PushActions() {
  const [result, setResult] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleReconnect() {
    setBusy(true);
    setResult(null);
    try {
      const { unsubscribePush, subscribePush } = await import("@/lib/push");
      await unsubscribePush();
      const ok = await subscribePush();
      setResult(ok ? "Push подключены! Нажмите «Тест»." : "Не удалось подключить push. Разрешите уведомления в настройках браузера.");
    } catch {
      setResult("Ошибка подключения");
    }
    setTimeout(() => setResult(null), 5000);
    setBusy(false);
  }

  async function handleTest() {
    setBusy(true);
    setResult(null);
    try {
      const res = await api.post<{ ok: boolean; sent: number }>("/api/v2/push/test");
      setResult(res.sent > 0 ? "Push отправлен! Проверьте уведомления." : "Нет подписок. Нажмите «Подключить push».");
    } catch {
      setResult("Ошибка отправки");
    }
    setTimeout(() => setResult(null), 5000);
    setBusy(false);
  }

  return (
    <Card padding="sm" className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <Button
          variant="primary"
          size="sm"
          leftIcon={<Smartphone size={14} />}
          disabled={busy}
          loading={busy}
          onClick={handleReconnect}
        >
          Подключить push
        </Button>
        <Button
          variant="primary"
          size="sm"
          leftIcon={<Zap size={14} />}
          disabled={busy}
          loading={busy}
          onClick={handleTest}
          className="from-amber-500 to-amber-600 hover:from-amber-400 hover:to-amber-500"
        >
          Тест push
        </Button>
      </div>
      {result && (
        <p className={
          result.includes("отправлен") || result.includes("подключены")
            ? "text-[12px] font-medium text-emerald-400"
            : "text-[12px] font-medium text-amber-400"
        }>
          {result}
        </p>
      )}
    </Card>
  );
}

const SOURCE_LABEL: Record<ErrorSource, string> = {
  backend: "сервер",
  frontend: "приложение",
  job: "фоновые задачи",
  csp: "защита CSP",
};

function formatMs(ms: number): string {
  return ms >= 1000 ? `${(ms / 1000).toLocaleString("ru-RU", { maximumFractionDigits: 1 })} с` : `${ms} мс`;
}

/** Время записи журнала: «14:05» или «вчера 23:40» (журнал — за сутки). */
function formatWhen(iso: string): string {
  const d = new Date(iso);
  const hm = d.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
  return d.toDateString() === new Date().toDateString() ? hm : `вчера ${hm}`;
}

const GROUPS_SHOWN = 4;

/**
 * Журнал ошибок за сутки: сервер, само приложение (ошибки на iPhone) и
 * фоновые задачи, плюс медленные запросы. Только для админа — остальным
 * сервер отвечает 403, и карточка не показывается.
 */
function SystemErrorsCard() {
  const [showAll, setShowAll] = useState(false);
  const [opened, setOpened] = useState<Set<number>>(() => new Set());
  const { data } = useQuery<SystemErrors>({
    queryKey: ["system-errors"],
    queryFn: () => api.get<SystemErrors>("/api/v2/system/errors"),
    retry: false,            // не админу придёт 403 — просто молчим
    staleTime: 10 * 60 * 1000,
  });

  if (!data) return null;

  const clean = data.count_24h === 0;
  const split = (Object.keys(SOURCE_LABEL) as ErrorSource[])
    .filter((src) => (data.by_source[src] ?? 0) > 0)
    .map((src) => `${SOURCE_LABEL[src]} ${data.by_source[src]}`)
    .join(" · ");
  const slow = data.slow_24h;
  // Старый сервер групп не отдаёт — тогда последние записи по одной.
  const groups = data.groups?.length
    ? data.groups
    : data.recent.map((e) => ({ ...e, count: 1, last_at: e.occurred_at }));
  return (
    <Card padding="md" className="flex items-start gap-4">
      <div
        className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0"
        style={{ background: clean ? "rgba(16,185,129,0.10)" : "rgba(239,68,68,0.12)" }}
      >
        <AlertTriangle size={18} style={{ color: clean ? "#10b981" : "#dc2626" }} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
          Ошибки
        </p>
        <p className="text-[12px] mt-1 leading-relaxed" style={{ color: "var(--t-faint)" }}>
          {clean ? "За сутки ни одной — всё спокойно" : `За сутки: ${data.count_24h} (${split})`}
        </p>
        {!clean && (
          <>
            {/* Все виды ошибок за сутки: одинаковые — одной строкой со счётчиком.
                Нажатие раскрывает текст целиком (у сбоев задач он длинный). */}
            <ul className="mt-2 space-y-2">
              {groups.slice(0, showAll ? groups.length : GROUPS_SHOWN).map((g, i) => (
                <li key={i} className="text-[11px] leading-snug" style={{ color: "var(--t-muted)" }}>
                  <button
                    type="button"
                    className="w-full text-left"
                    onClick={() => setOpened((s) => { const n = new Set(s); if (n.has(i)) n.delete(i); else n.add(i); return n; })}
                    aria-expanded={opened.has(i)}
                  >
                    <span className="flex items-baseline gap-2">
                      <span className="flex-1 min-w-0" style={{ color: "var(--t-secondary)" }}>
                        {SOURCE_LABEL[g.source] ?? g.source} · {g.method} {g.path}
                      </span>
                      <span className="shrink-0 tabular-nums" style={{ color: "var(--t-faint)" }}>
                        {g.count > 1 ? `×${g.count} · ` : ""}{formatWhen(g.last_at)}
                      </span>
                    </span>
                    <span className={`font-mono break-words mt-0.5 ${opened.has(i) ? "block whitespace-pre-wrap" : "line-clamp-3"}`}>
                      {g.message}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            {groups.length > GROUPS_SHOWN && (
              <button
                type="button"
                onClick={() => setShowAll((v) => !v)}
                className="mt-2 text-[12px] font-medium"
                style={{ color: "var(--app-accent)" }}
              >
                {showAll ? "Свернуть" : `Показать все (${groups.length})`}
              </button>
            )}
          </>
        )}
        {slow.count > 0 && (
          <div className="mt-3 pt-3 border-t" style={{ borderColor: "var(--app-border)" }}>
            <p className="text-[12px] font-medium" style={{ color: "var(--t-secondary)" }}>
              Медленные запросы за сутки: {slow.count}
            </p>
            <ul className="mt-1 space-y-0.5">
              {slow.top.slice(0, 3).map((p) => (
                <li key={`${p.method} ${p.path}`} className="text-[11px] font-mono break-words" style={{ color: "var(--t-muted)" }}>
                  {p.path} — до {formatMs(p.max_ms)}, в среднем {formatMs(p.avg_ms)} ({p.count}×)
                </li>
              ))}
            </ul>
            {/* Самые долгие — с разбивкой: база, проверка входа, остальное */}
            {(data.slowest ?? []).some((s) => s.detail) && (
              <>
                <p className="text-[12px] font-medium mt-2" style={{ color: "var(--t-secondary)" }}>
                  Самые долгие
                </p>
                <ul className="mt-1 space-y-1">
                  {(data.slowest ?? []).slice(0, 3).map((s, i) => (
                    <li key={i} className="text-[11px] font-mono break-words leading-snug" style={{ color: "var(--t-muted)" }}>
                      {formatWhen(s.occurred_at)} {s.path} — {formatMs(s.duration_ms)}
                      {s.detail && <span className="block" style={{ color: "var(--t-faint)" }}>{s.detail}</span>}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}

function NotifyHealthCard() {
  const { data } = useQuery<NotifyHealth>({
    queryKey: ["notify-health"],
    queryFn: () => api.get<NotifyHealth>("/api/v2/system/notifications"),
    staleTime: 5 * 60 * 1000,
  });

  if (!data) return null;

  const ok = data.healthy;
  return (
    <Card padding="md" className="flex items-start gap-4">
      <div
        className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0"
        style={{ background: ok ? "rgba(16,185,129,0.10)" : "rgba(245,158,11,0.12)" }}
      >
        <Send size={18} style={{ color: ok ? "#10b981" : "#d97706" }} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
          Доставка уведомлений
        </p>
        <p className="text-[12px] mt-1 leading-relaxed" style={{ color: ok ? "var(--t-faint)" : "var(--t-secondary)" }}>
          {ok
            ? "Уведомления доходят"
            : data.problem}
        </p>
        {!ok && data.hint && (
          <p className="text-[12px] mt-1 leading-relaxed" style={{ color: "var(--t-faint)" }}>
            {data.hint}
          </p>
        )}
        {ok && data.failures_24h > 0 && (
          <p className="text-[11px] mt-1" style={{ color: "var(--t-faint)" }}>
            Сбоев за сутки: {data.failures_24h}
          </p>
        )}
      </div>
    </Card>
  );
}

function BackupStatusCard() {
  const { data } = useQuery<BackupStatus>({
    queryKey: ["backup-status"],
    queryFn: () => api.get<BackupStatus>("/api/v2/system/backup-status"),
    retry: false,            // не админу придёт 403 — просто молчим
    staleTime: 30 * 60 * 1000,
  });

  if (!data) return null;

  const ok = data.healthy;
  return (
    <Card padding="md" className="flex items-start gap-4">
      <div
        className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0"
        style={{ background: ok ? "rgba(16,185,129,0.10)" : "rgba(245,158,11,0.12)" }}
      >
        <HardDriveDownload size={18} style={{ color: ok ? "#10b981" : "#d97706" }} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
          Бэкап
        </p>
        <p className="text-[12px] mt-1 leading-relaxed" style={{ color: "var(--t-faint)" }}>
          {ok
            ? `Последний ${data.last_run_at ? new Date(data.last_run_at).toLocaleString("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : ""}`
              + `${data.size_text ? ` · ${data.size_text}` : ""} · копия на Яндекс.Диске есть`
            : data.problem ?? "Что-то не так"}
        </p>
      </div>
    </Card>
  );
}

function NotifDiagCard() {
  const [diag, setDiag] = useState<{ permission: string; pending: number } | null>(null);
  const [testMsg, setTestMsg] = useState<string | null>(null);

  const refresh = () => void notificationDiagnostics().then(setDiag);
  useEffect(() => {
    if (isNative()) refresh();
  }, []);

  if (!isNative()) return null;

  return (
    <Card padding="md" className="flex items-start gap-4">
      <div className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0 bg-amber-500/10">
        <Bell size={18} className="text-amber-500" />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
          Локальные уведомления
        </p>
        <p className="text-[12px] mt-1" style={{ color: "var(--t-faint)" }}>
          Разрешение: <b>{diag?.permission ?? "…"}</b> · Запланировано: <b>{diag?.pending ?? "…"}</b>
        </p>
        {testMsg && (
          <p className="text-[12px] mt-1 font-medium" style={{ color: "var(--app-accent)" }}>{testMsg}</p>
        )}
        <div className="mt-3 flex items-center gap-2 flex-wrap">
          <Button
            size="sm"
            variant="primary"
            onClick={() => void testLocalNotification().then((m) => { setTestMsg(m); refresh(); })}
          >
            Тест через 10 сек
          </Button>
          <Button size="sm" variant="secondary" onClick={refresh}>
            Обновить статус
          </Button>
        </div>
      </div>
    </Card>
  );
}

function FaceIdToggle() {
  const [available, setAvailable] = useState(false);
  const [enabled, setEnabled] = useState(false);

  useEffect(() => {
    if (!isNative()) return;
    void biometryAvailable().then((ok) => {
      setAvailable(ok);
      setEnabled(bioLockEnabled());
    });
  }, []);

  if (!isNative()) return null;

  return (
    <Card padding="md" className="flex items-start gap-4">
      <div className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0 bg-emerald-500/10">
        <ScanFace size={18} className="text-emerald-500" />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
          Face ID при входе
        </p>
        <p className="text-[12px] mt-1 leading-relaxed" style={{ color: "var(--t-faint)" }}>
          {available
            ? "Блокировать приложение при запуске и после 3 минут в фоне — разблокировка по Face ID."
            : "Биометрия недоступна на этом устройстве."}
        </p>
        <div className="mt-3 flex items-center gap-3 flex-wrap">
          <Switch
            checked={enabled}
            onChange={(v) => {
              if (!available) return;
              setBioLockEnabled(v);
              setEnabled(v);
            }}
            disabled={!available}
          />
          <span className="text-[13px]" style={{ color: "var(--t-secondary)" }}>
            {enabled ? "Включено" : "Выключено"}
          </span>
          <Button size="sm" variant="secondary" onClick={() => void hapticSuccess()}>
            Тест вибро
          </Button>
        </div>
      </div>
    </Card>
  );
}

export default function SettingsPage() {
  const pwa = usePwaInstall();
  const { data: me } = useMe();

  const { data: notifSettings } = useQuery<NotifSettings>({
    queryKey: ["notification-settings"],
    queryFn: () => api.get("/api/v2/notification-settings"),
    staleTime: 30_000,
  });

  const tgConnected = notifSettings?.telegram_connected ?? false;

  return (
    <>
      <PageHeader title="Настройки" density="compact" />
      <main className="flex-1 p-6">
        <div className="max-w-lg space-y-6">

          {/* ── Notifications Setup Banner ── */}
          <Card padding="lg" className="space-y-4">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg flex items-center justify-center bg-amber-500/10">
                <Bell size={16} className="text-amber-400" />
              </div>
              <h2 className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
                Каналы уведомлений
              </h2>
            </div>

            {/* PWA Install */}
            <Card padding="md" className="flex items-start gap-4">
              <div className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0 bg-[var(--app-accent-light)]">
                <Smartphone size={18} className="text-[var(--app-accent)]" />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
                    Push-уведомления
                  </p>
                  {pwa.isInstalled && (
                    <span className="flex items-center gap-1 text-[10px] font-medium text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded-md">
                      <CheckCircle2 size={10} /> Установлено
                    </span>
                  )}
                </div>
                <p className="text-[12px] mt-1 leading-relaxed" style={{ color: "var(--t-faint)" }}>
                  Добавьте FinLife на главный экран, чтобы получать мгновенные push-уведомления о задачах, подписках и платежах.
                </p>
                {!pwa.isInstalled && (
                  <div className="mt-3">
                    {pwa.canInstall ? (
                      <Button variant="primary" size="sm" leftIcon={<Download size={14} />} onClick={pwa.install}>
                        Установить приложение
                      </Button>
                    ) : (
                      <div className="space-y-2">
                        <p className="text-[11px] font-medium" style={{ color: "var(--t-secondary)" }}>
                          Как установить:
                        </p>
                        <div className="space-y-1.5 text-[11px]" style={{ color: "var(--t-faint)" }}>
                          <p><span className="font-medium" style={{ color: "var(--t-secondary)" }}>iOS Safari:</span> Нажмите «Поделиться» → «На экран Домой»</p>
                          <p><span className="font-medium" style={{ color: "var(--t-secondary)" }}>Android Chrome:</span> Меню ⋮ → «Добавить на главный экран»</p>
                          <p><span className="font-medium" style={{ color: "var(--t-secondary)" }}>Desktop Chrome:</span> Иконка в адресной строке → «Установить»</p>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </Card>

            {/* Test Push Button */}
            <PushActions />

            {/* Telegram Bot */}
            <Card padding="md" className="flex items-start gap-4">
              <div className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0 bg-sky-500/10">
                <Send size={18} className="text-sky-400" />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
                    Telegram-бот
                  </p>
                  {tgConnected && (
                    <span className="flex items-center gap-1 text-[10px] font-medium text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded-md">
                      <CheckCircle2 size={10} /> Подключён
                    </span>
                  )}
                </div>
                <p className="text-[12px] mt-1 leading-relaxed" style={{ color: "var(--t-faint)" }}>
                  {tgConnected
                    ? `Уведомления отправляются в чат ${notifSettings?.telegram_chat_id}`
                    : "Получайте уведомления прямо в Telegram: задачи, подписки, платежи."
                  }
                </p>
                <div className="mt-3">
                  <Link
                    href="/settings/notifications"
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-[13px] font-semibold text-[#fff] transition-all hover:opacity-90"
                    style={{ background: tgConnected ? "rgba(255,255,255,0.06)" : "linear-gradient(135deg, #0ea5e9 0%, #0284c7 100%)" }}
                  >
                    <Send size={14} /> {tgConnected ? "Настройки" : "Подключить Telegram"}
                  </Link>
                </div>
              </div>
            </Card>
          </Card>

          {/* ── Face ID (только нативное приложение) ── */}
          <FaceIdToggle />

          {/* ── Диагностика уведомлений (нативное) ── */}
          <NotifDiagCard />

          {/* ── Доставка уведомлений (всем) ── */}
          <NotifyHealthCard />

          {/* ── Состояние бэкапа (только админ) ── */}
          <BackupStatusCard />

          {/* ── Ошибки бэкенда (только админ) ── */}
          <SystemErrorsCard />

          {/* ── Settings Links ── */}
          <div className="space-y-2">
            {SETTINGS_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className="flex items-center gap-4 p-4 rounded-xl border transition-all hover:scale-[1.01] border-slate-200 bg-white dark:border-white/[0.06] dark:bg-white/[0.02]"
                >
                  <div
                    className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0"
                    style={{ background: `${item.color}12` }}
                  >
                    <Icon size={18} style={{ color: item.color }} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>
                      {item.label}
                    </p>
                    <p className="text-[12px] mt-0.5" style={{ color: "var(--t-faint)" }}>
                      {item.desc}
                    </p>
                  </div>
                  <ChevronRight size={16} style={{ color: "var(--t-faint)" }} className="shrink-0" />
                </Link>
              );
            })}

            {/* Contacts — admin only */}
            {notifSettings && me?.is_admin && (
              <Link
                href="/contacts"
                className="flex items-center gap-4 p-4 rounded-xl border transition-all hover:scale-[1.01] border-slate-200 bg-white dark:border-white/[0.06] dark:bg-white/[0.02]"
              >
                <div className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0" style={{ background: "#10b98112" }}>
                  <Users size={18} style={{ color: "#10b981" }} />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>Участники</p>
                  <p className="text-[12px] mt-0.5" style={{ color: "var(--t-faint)" }}>Управление участниками подписок</p>
                </div>
                <ChevronRight size={16} style={{ color: "var(--t-faint)" }} className="shrink-0" />
              </Link>
            )}

            {/* AI Settings — admin only */}
            {me?.is_admin && (
              <Link
                href="/settings/ai"
                className="flex items-center gap-4 p-4 rounded-xl border transition-all hover:scale-[1.01] border-slate-200 bg-white dark:border-white/[0.06] dark:bg-white/[0.02]"
              >
                <div className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0" style={{ background: "color-mix(in srgb, var(--app-accent) 7%, transparent)" }}>
                  <Sparkles size={18} style={{ color: "var(--app-accent)" }} />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-[14px] font-semibold" style={{ color: "var(--t-primary)" }}>API ключи</p>
                  <p className="text-[12px] mt-0.5" style={{ color: "var(--t-faint)" }}>OpenAI, Кинопоиск и другие интеграции</p>
                </div>
                <ChevronRight size={16} style={{ color: "var(--t-faint)" }} className="shrink-0" />
              </Link>
            )}
          </div>

          <AppVersionCard />

        </div>
      </main>
    </>
  );
}
