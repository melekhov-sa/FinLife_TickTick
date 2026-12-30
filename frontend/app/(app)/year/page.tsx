"use client";

/**
 * «Год» — цели на выбранный год с KPI: капитал, кредиты, вес, большие цели
 * из задач, повторяющиеся события. У каждой — прогресс и «где я должен
 * быть сегодня». Спека: docs/superpowers/specs/2026-12-30-year-goals-design.md.
 */
import { useState } from "react";
import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { PageHeader } from "@/components/primitives/PageHeader";
import { Button } from "@/components/primitives/Button";
import { EmptyState } from "@/components/primitives/EmptyState";
import { Skeleton } from "@/components/primitives/Skeleton";
import { YearGoalCard } from "@/components/year/YearGoalCard";
import { YearGoalForm } from "@/components/year/YearGoalForm";
import { YearGoalSheet } from "@/components/year/YearGoalSheet";
import { useYearGoals } from "@/hooks/useYearGoals";
import type { YearGoal } from "@/lib/yearGoals";

const MIN_YEAR = 2000;
const MAX_YEAR = 2100;

function YearSwitch({ year, onChange }: { year: number; onChange: (y: number) => void }) {
  const btn = "w-8 h-8 inline-flex items-center justify-center rounded-lg transition-colors disabled:opacity-30";
  return (
    <div className="inline-flex items-center gap-0.5 rounded-xl px-0.5" style={{ border: "1px solid var(--app-border)" }}>
      <button type="button" className={btn} style={{ color: "var(--t-secondary)" }} aria-label="Прошлый год"
              disabled={year <= MIN_YEAR} onClick={() => onChange(year - 1)}>
        <ChevronLeft size={16} />
      </button>
      <span className="min-w-[3.25rem] text-center text-[14px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>
        {year}
      </span>
      <button type="button" className={btn} style={{ color: "var(--t-secondary)" }} aria-label="Следующий год"
              disabled={year >= MAX_YEAR} onClick={() => onChange(year + 1)}>
        <ChevronRight size={16} />
      </button>
    </div>
  );
}

export default function YearPage() {
  const [year, setYear] = useState(() => new Date().getFullYear());
  const { data, isLoading, isError } = useYearGoals(year);
  const [openId, setOpenId] = useState<number | null>(null);
  const [form, setForm] = useState<{ goal: YearGoal | null } | null>(null);

  const goals = data?.goals ?? [];
  const opened = goals.find((g) => g.id === openId) ?? null;

  // Коротко: справа в шапке переключатель года и кнопка, длинный текст
  // на телефоне ломается в три строки.
  const subtitle =
    data?.phase === "future" ? "Ещё не начался"
      : data?.phase === "past" ? "Прошедший год"
        : "Цели и темп";

  return (
    <>
      <PageHeader
        title="Год"
        subtitle={subtitle}
        density="compact"
        actions={
          <div className="flex items-center gap-2">
            <YearSwitch year={year} onChange={(y) => { setYear(y); setOpenId(null); }} />
            <Button variant="primary" size="sm" onClick={() => setForm({ goal: null })}>
              <Plus size={14} className="mr-1" /> Цель
            </Button>
          </div>
        }
      />

      <main className="flex-1 p-4 md:p-6 max-w-3xl space-y-3">
        {isLoading ? (
          <div className="grid gap-3 md:grid-cols-2">
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-[112px] w-full rounded-2xl" />)}
          </div>
        ) : isError ? (
          <p className="text-[13px] py-10 text-center" style={{ color: "var(--c-danger-fg)" }}>
            Не удалось загрузить цели
          </p>
        ) : goals.length === 0 ? (
          <EmptyState
            emoji="🎯"
            title={`Целей на ${year} нет`}
            description="Поставьте 5–7 целей на год: капитал, большие дела из задач — и следите, успеваете ли."
            action={{ label: "Поставить цель", onClick: () => setForm({ goal: null }) }}
          />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {goals.map((g) => (
              <YearGoalCard key={g.id} goal={g} onOpen={() => setOpenId(g.id)} />
            ))}
          </div>
        )}
      </main>

      {opened && (
        <YearGoalSheet
          goal={opened}
          onClose={() => setOpenId(null)}
          onEdit={() => { setOpenId(null); setForm({ goal: opened }); }}
        />
      )}

      <YearGoalForm open={form !== null} onClose={() => setForm(null)} year={year} goal={form?.goal ?? null} />
    </>
  );
}
