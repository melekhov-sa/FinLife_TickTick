"use client";

/**
 * «Год» — цели на выбранный год с KPI: капитал, кредиты, вес, большие цели
 * из задач, повторяющиеся события. У каждой — прогресс и «где я должен
 * быть сегодня». Прошедший год — итоги и перенос целей в следующий.
 * Спека: docs/superpowers/specs/2026-12-30-year-goals-design.md.
 */
import { useState } from "react";
import { ArrowRight, ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { PageHeader } from "@/components/primitives/PageHeader";
import { Button } from "@/components/primitives/Button";
import { ConfirmDialog } from "@/components/primitives/ConfirmDialog";
import { EmptyState } from "@/components/primitives/EmptyState";
import { Skeleton } from "@/components/primitives/Skeleton";
import { useToast } from "@/components/primitives/Toast";
import { YearGoalCard } from "@/components/year/YearGoalCard";
import { YearGoalForm } from "@/components/year/YearGoalForm";
import { YearGoalSheet } from "@/components/year/YearGoalSheet";
import { useCarryOverYearGoals, useYearGoals } from "@/hooks/useYearGoals";
import { errorMessage } from "@/lib/formErrors";
import { offerCarryOver, summaryLine, type YearGoal } from "@/lib/yearGoals";

const MIN_YEAR = 2000;
const MAX_YEAR = 2100;

const boxStyle = {
  background: "var(--app-card-bg)",
  border: "1px solid var(--app-card-border, var(--app-border))",
} as const;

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
  // Из какого года переносим (ждёт подтверждения).
  const [carryFrom, setCarryFrom] = useState<number | null>(null);
  const carry = useCarryOverYearGoals();
  const { toast } = useToast();

  const goals = data?.goals ?? [];
  const opened = goals.find((g) => g.id === openId) ?? null;
  const summary = data?.phase === "past" ? summaryLine(data.reached_count, data.total_count) : null;
  const showCarry = data ? offerCarryOver(data) : false;
  const prevYear = goals.length === 0 ? data?.prev_year ?? null : null;

  function switchYear(y: number) {
    setYear(y);
    setOpenId(null);
  }

  function confirmCarry() {
    const from = carryFrom;
    setCarryFrom(null);
    if (from === null) return;
    carry.mutate({ from_year: from }, {
      onSuccess: (res) => {
        toast({
          title: res.created > 0 ? `Цели перенесены в ${res.to_year}` : `Все цели уже есть в ${res.to_year}`,
          variant: "success",
        });
        switchYear(res.to_year);
      },
      onError: (err) => toast({ title: errorMessage(err, "Не удалось перенести цели"), variant: "danger" }),
    });
  }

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
            <YearSwitch year={year} onChange={switchYear} />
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
        ) : prevYear !== null ? (
          // Новый год пуст, а у прошлого цели есть: итоги и перенос в один шаг.
          <section className="rounded-2xl p-4 md:p-5" style={boxStyle}>
            <p className="text-[15px] font-semibold" style={{ color: "var(--t-primary)" }}>
              Целей на {year} пока нет
            </p>
            <p className="mt-1 text-[13px] leading-snug" style={{ color: "var(--t-muted)" }}>
              Посмотрите, чем закончился {prevYear}, и перенесите цели — с теми же названиями и цифрами,
              поправите потом.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button variant="primary" size="sm" disabled={carry.isPending} onClick={() => setCarryFrom(prevYear)}>
                Перенести цели из {prevYear}
              </Button>
              <Button variant="secondary" size="sm" onClick={() => switchYear(prevYear)}>
                Итоги {prevYear}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setForm({ goal: null })}>
                Новая цель
              </Button>
            </div>
          </section>
        ) : goals.length === 0 ? (
          <EmptyState
            emoji="🎯"
            title={`Целей на ${year} нет`}
            description="Поставьте 5–7 целей на год: капитал, большие дела из задач — и следите, успеваете ли."
            action={{ label: "Поставить цель", onClick: () => setForm({ goal: null }) }}
          />
        ) : (
          <>
            {(summary || showCarry) && (
              <section className="rounded-2xl p-4 flex flex-wrap items-center gap-x-4 gap-y-3" style={boxStyle}>
                <div className="flex-1 min-w-[12rem]">
                  {summary ? (
                    <>
                      <p className="text-[12px]" style={{ color: "var(--t-faint)" }}>Итоги {year}</p>
                      <p className="text-[17px] font-semibold tabular-nums" style={{ color: "var(--t-primary)" }}>{summary}</p>
                    </>
                  ) : (
                    <p className="text-[13px] leading-snug" style={{ color: "var(--t-muted)" }}>
                      {data?.phase === "past"
                        ? `Перенесите цели в ${year + 1} — с теми же названиями, цифры поправите.`
                        : `Год заканчивается — перенесите цели в ${year + 1}, а цифры поправите.`}
                    </p>
                  )}
                </div>
                {showCarry && (
                  <Button variant={summary ? "secondary" : "primary"} size="sm" disabled={carry.isPending}
                          onClick={() => setCarryFrom(year)}>
                    Перенести цели в {year + 1} <ArrowRight size={14} className="ml-1" />
                  </Button>
                )}
              </section>
            )}
            <div className="grid gap-3 md:grid-cols-2">
              {goals.map((g) => (
                <YearGoalCard key={g.id} goal={g} onOpen={() => setOpenId(g.id)} />
              ))}
            </div>
          </>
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

      <ConfirmDialog
        open={carryFrom !== null}
        title={`Перенести цели в ${(carryFrom ?? year) + 1}?`}
        description={`Цели появятся в ${(carryFrom ?? year) + 1} с теми же названиями и цифрами — поправите, если нужно. `
          + `Невыполненные задачи целей-задач переедут в новые цели, выполненные останутся в ${carryFrom ?? year}. `
          + "Цели, которые уже есть в следующем году, не повторятся."}
        confirmLabel="Перенести"
        onCancel={() => setCarryFrom(null)}
        onConfirm={confirmCarry}
      />
    </>
  );
}
