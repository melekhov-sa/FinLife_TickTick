"use client";

/**
 * Раздел 3 «Источники и направления» (Д-07, Д-08): статьи расходов и
 * источники доходов. Восемь (пять) крупнейших, остальные — по кнопке;
 * подстатьи раскрываются прямо в списке; «Что повлияло» — вклад статей
 * в изменение суммы. Изменения расходов — нейтральным цветом (СТ-07),
 * доходов — рост зелёным, падение красным (решение В-14).
 */

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { SERIES_MAIN } from "@/components/stats/StatsCharts";
import { Quiet, Section, toneColor } from "@/components/stats/StatsBlocks";
import type { MoneyCategory, MoneyStats } from "@/hooks/useStats";
import { formatPct, formatRub, plural, type Tone } from "@/lib/stats";
import { useDrill } from "./drill";
import { Metric, TapRow, TitleWithHint } from "./ui";

type Kind = "EXPENSE" | "INCOME";
type Drivers = MoneyStats["expense_drivers"];
type Sub = MoneyCategory["children"][number];

/** Доля: меньше процента — с десятой, чтобы маленькая статья не читалась как «0 %». */
function shareText(share: number): string {
  return formatPct(share, { digits: share > 0 && share < 1 ? 1 : 0 });
}

function changeTone(kind: Kind, change: number): Tone {
  if (kind === "EXPENSE" || !change) return "neutral";
  return change > 0 ? "good" : "bad";
}

function ChangeNote({ kind, amount, prev, change, pct }: {
  kind: Kind; amount: number; prev: number; change: number; pct: number | null | undefined;
}) {
  if (!prev && !amount) return null;
  if (!prev) return <span style={{ color: "var(--t-faint)" }}>в прошлом периоде не было</span>;
  return (
    <span style={{ color: "var(--t-faint)" }}>
      было {formatRub(prev)} ·{" "}
      <span style={{ color: changeTone(kind, change) === "neutral" ? "var(--t-muted)" : toneColor(changeTone(kind, change)) }}>
        {formatRub(change, { sign: true })}
        {pct !== null && pct !== undefined && ` (${formatPct(pct, { sign: true, digits: 0 })})`}
      </span>
    </span>
  );
}

function ShareBar({ share }: { share: number }) {
  return (
    <div className="flex-1 h-1.5 rounded-full overflow-hidden" style={{ background: "var(--app-border)" }}>
      <div className="h-full rounded-full" style={{ width: `${Math.max(1.5, Math.min(100, share))}%`, background: SERIES_MAIN }} />
    </div>
  );
}

function SubRow({ kind, parent, sub }: { kind: Kind; parent: MoneyCategory; sub: Sub }) {
  const drill = useDrill();
  const req = sub.own
    ? { metric: "category", key: String(parent.id), kind, own: true }
    : { metric: "category", key: sub.id === null ? "none" : String(sub.id), kind };
  return (
    <li>
      <TapRow onClick={() => drill(req)} label={`${sub.title}: операции`}>
        <span className="block">
          <span className="flex items-baseline justify-between gap-2 text-[12.5px]">
            <span className="truncate" style={{ color: sub.own ? "var(--t-muted)" : "var(--t-secondary)" }}>
              {sub.emoji && !sub.own && <span className="mr-1">{sub.emoji}</span>}
              {sub.title}
            </span>
            <span className="shrink-0 tabular-nums font-medium" style={{ color: "var(--t-primary)" }}>{formatRub(sub.amount)}</span>
          </span>
          <span className="flex items-center justify-between gap-2 text-[11px] tabular-nums">
            <span style={{ color: "var(--t-faint)" }}>{shareText(sub.share)} статьи</span>
            <ChangeNote kind={kind} amount={sub.amount} prev={sub.prev_amount} change={sub.change} pct={sub.change_pct} />
          </span>
        </span>
      </TapRow>
    </li>
  );
}

function CategoryRow({ kind, cat, open, onToggle }: {
  kind: Kind; cat: MoneyCategory; open: boolean; onToggle: () => void;
}) {
  const drill = useDrill();
  const subs = cat.children ?? [];
  return (
    <li>
      <div className="flex items-start gap-1">
        {subs.length > 0 ? (
          <button
            type="button"
            onClick={onToggle}
            aria-expanded={open}
            aria-label={open ? `Свернуть подстатьи «${cat.title}»` : `Показать подстатьи «${cat.title}»`}
            className="mt-0.5 shrink-0 w-6 h-6 -ml-1 rounded-md inline-flex items-center justify-center transition-colors hover:bg-[var(--app-accent-weak)]"
            style={{ color: "var(--t-muted)" }}
          >
            <ChevronDown size={15} aria-hidden className={`transition-transform ${open ? "" : "-rotate-90"}`} />
          </button>
        ) : (
          <span className="shrink-0 w-6 -ml-1" aria-hidden />
        )}
        <div className="min-w-0 flex-1">
          <TapRow
            onClick={() => drill({ metric: "category", key: cat.id === null ? "none" : String(cat.id), kind })}
            label={`${cat.title}: операции`}
          >
            <span className="block">
              <span className="flex items-baseline justify-between gap-2">
                <span className="truncate text-[13px]" style={{ color: "var(--t-secondary)" }}>
                  {cat.emoji && <span className="mr-1">{cat.emoji}</span>}
                  {cat.title}
                </span>
                <span className="shrink-0 text-[13px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
                  {formatRub(cat.amount)}
                </span>
              </span>
              <span className="mt-1 flex items-center gap-2">
                <ShareBar share={cat.share} />
                <span className="shrink-0 w-10 text-right text-[11px] tabular-nums" style={{ color: "var(--t-muted)" }}>
                  {shareText(cat.share)}
                </span>
              </span>
              <span className="mt-0.5 block text-[11px] tabular-nums">
                <ChangeNote kind={kind} amount={cat.amount} prev={cat.prev_amount} change={cat.change} pct={cat.change_pct} />
              </span>
            </span>
          </TapRow>
          {open && subs.length > 0 && (
            <ul className="mt-1 mb-1 ml-1 pl-2.5 space-y-0.5 border-l" style={{ borderColor: "var(--app-border)" }}>
              {subs.map((s) => <SubRow key={`${s.id}-${s.own}`} kind={kind} parent={cat} sub={s} />)}
            </ul>
          )}
        </div>
      </div>
    </li>
  );
}

function DriverList({ kind, title, items }: { kind: Kind; title: string; items: Drivers["up"] }) {
  const drill = useDrill();
  if (!items.length) return null;
  return (
    <div className="min-w-0">
      <div className="text-[11px] mb-1" style={{ color: "var(--t-faint)" }}>{title}</div>
      <ul className="space-y-0.5">
        {items.map((d) => (
          <li key={d.id ?? d.title}>
            <TapRow onClick={() => drill({ metric: "category", key: d.id === null ? "none" : String(d.id), kind })}>
              <span className="flex items-baseline justify-between gap-2 text-[12.5px]">
                <span className="truncate" style={{ color: "var(--t-secondary)" }}>
                  {d.emoji && <span className="mr-1">{d.emoji}</span>}
                  {d.title}
                </span>
                <span
                  className="shrink-0 tabular-nums font-medium"
                  style={{ color: changeTone(kind, d.change) === "neutral" ? "var(--t-primary)" : toneColor(changeTone(kind, d.change)) }}
                >
                  {formatRub(d.change, { sign: true })}
                </span>
              </span>
            </TapRow>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Drivers({ kind, drivers, title }: { kind: Kind; drivers: Drivers; title: string }) {
  if (!drivers.up.length && !drivers.down.length) return null;
  return (
    <div className="mt-4 pt-3 border-t" style={{ borderColor: "var(--app-border)" }}>
      <div className="text-[12.5px] font-semibold mb-2" style={{ color: "var(--t-primary)" }}>{title}</div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <DriverList kind={kind} title={kind === "EXPENSE" ? "Выросли больше всего" : "Выросли"} items={drivers.up} />
        <DriverList kind={kind} title={kind === "EXPENSE" ? "Снизились больше всего" : "Снизились"} items={drivers.down} />
      </div>
    </div>
  );
}

function CategoryList({ kind, rows, limit }: { kind: Kind; rows: MoneyCategory[]; limit: number }) {
  const [showAll, setShowAll] = useState(false);
  const [open, setOpen] = useState<Set<string>>(() => new Set());
  const shown = showAll ? rows : rows.slice(0, limit);
  const toggle = (key: string) => setOpen((s) => {
    const next = new Set(s);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    return next;
  });
  return (
    <>
      <ul className="space-y-1.5">
        {shown.map((c) => {
          const key = String(c.id ?? "none");
          return <CategoryRow key={key} kind={kind} cat={c} open={open.has(key)} onToggle={() => toggle(key)} />;
        })}
      </ul>
      {rows.length > limit && (
        <button
          type="button"
          onClick={() => setShowAll((v) => !v)}
          className="mt-2.5 text-[12.5px] font-medium"
          style={{ color: "var(--app-accent)" }}
        >
          {showAll ? "Свернуть" : `Показать все (${rows.length})`}
        </button>
      )}
    </>
  );
}

export function ExpenseCategories({ data }: { data: MoneyStats }) {
  const rows = data.categories;
  return (
    <Section
      title="Расходы по категориям"
      hint="Доля статьи — от всех расходов, подстатьи — от своей статьи"
    >
      {rows.length ? (
        <>
          <CategoryList kind="EXPENSE" rows={rows} limit={8} />
          <Drivers kind="EXPENSE" drivers={data.expense_drivers} title="Что повлияло на расходы" />
        </>
      ) : (
        <Quiet>Расходов за период нет.</Quiet>
      )}
    </Section>
  );
}

export function IncomeSources({ data }: { data: MoneyStats }) {
  const rows = data.income_sources;
  const s = data.income_summary;
  return (
    <Section
      title={
        <TitleWithHint title="Источники доходов">
          <p>Источник — статья дохода верхнего уровня, а не конкретный плательщик. Кешбэк — только если записан операцией дохода.</p>
          <p>Высокая доля одного источника сама по себе не плохо — это просто концентрация.</p>
        </TitleWithHint>
      }
      hint="Доли и изменение к прошлому периоду"
    >
      {rows.length ? (
        <>
          {s.sources > 0 && (
            <div className="grid grid-cols-3 gap-2 mb-3">
              <Metric label="Источников" value={`${s.sources}`} sub={plural(s.sources, "статья", "статьи", "статей")} />
              <Metric
                label="Крупнейший"
                value={s.top_share !== null ? formatPct(s.top_share, { digits: 0 }) : "—"}
                sub={s.top_title ?? undefined}
              />
              <Metric label="Без крупнейшего" value={s.without_top !== null ? formatRub(s.without_top) : "—"} />
            </div>
          )}
          <CategoryList kind="INCOME" rows={rows} limit={5} />
          <Drivers kind="INCOME" drivers={data.income_drivers} title="Что повлияло на доходы" />
        </>
      ) : (
        <Quiet>Доходов за период нет.</Quiet>
      )}
    </Section>
  );
}
