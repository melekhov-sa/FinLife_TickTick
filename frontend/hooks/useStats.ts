import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Tone } from "@/lib/stats";

/** Ответы /api/v2/stats/* (app/application/stats). Даты — ISO-строки. */

export type StatsPeriodKind = "week" | "month" | "quarter" | "year";
export type StatsSection = "money" | "tasks" | "events" | "habits";

export interface StatsPeriod {
  kind: StatsPeriodKind;
  offset: number;
  label: string;
  prev_label: string;
  start: string;
  end: string;
  to: string;
  prev_start: string;
  prev_to: string;
  is_current: boolean;
  days_elapsed: number;
  days_total: number;
}

export interface Insight {
  tone: Tone;
  text: string;
}

export interface DayValue {
  date: string;
  value: number;
}

interface Base {
  period: StatsPeriod;
  insights: Insight[];
}

export interface MoneyCategory {
  id: number | null;
  title: string;
  emoji: string | null;
  color: string | null;
  amount: number;
  share: number;
  prev_amount: number;
  change: number;
  change_pct: number | null;
}

export interface MoneyStats extends Base {
  totals: {
    income: number;
    expense: number;
    net: number;
    savings_rate: number | null;
    prev_income: number;
    prev_expense: number;
    prev_net: number;
    prev_savings_rate: number | null;
    avg_income: number | null;
    avg_expense: number | null;
    avg_periods: number;
    per_day_expense: number;
    no_spend_days: number;
  };
  forecast: { expense: number; vs_avg_pct: number | null } | null;
  series: { label: string; start: string; end: string; income: number | null; expense: number | null }[];
  cumulative: { current: number[]; previous: number[] };
  calendar: DayValue[];
  categories: MoneyCategory[];
  income_sources: MoneyCategory[];
  mandatory: { amount: number; share: number | null; share_of_income: number | null } | null;
  weekdays: { day: string; total: number; avg: number }[];
  top_expenses: {
    transaction_id: number;
    date: string;
    amount: number;
    description: string;
    category: string;
    emoji: string | null;
  }[];
  capital: { start: number | null; end: number | null; change: number | null; points: DayValue[] };
}

export interface CountItem {
  id: number | null;
  title: string;
  emoji: string | null;
  count: number;
  share: number;
}

export interface TaskStats extends Base {
  totals: {
    done: number;
    prev_done: number;
    one_off: number;
    recurring: number;
    created: number;
    prev_created: number;
    on_time_rate: number | null;
    prev_on_time_rate: number | null;
    with_due: number;
    avg_per_day: number;
    reschedules: number;
    prev_reschedules: number;
  };
  overdue: { count: number; items: { task_id: number; title: string; due_date: string; days: number }[] };
  recurring_schedule: { scheduled: number; done: number; skipped: number; missed: number; rate: number | null };
  series: { label: string; start: string; end: string; done: number | null; created: number | null }[];
  calendar: DayValue[];
  weekdays: { day: string; count: number }[];
  hours: { hour: number; count: number }[];
  categories: CountItem[];
  streak: { current: number; best: number };
  reschedule_top: { task_id: number; title: string; count: number }[];
}

export interface EventItem {
  event_id: number;
  title: string;
  date: string;
  time: string | null;
  days_until: number;
  emoji: string | null;
  birthday_age: number | null;
}

export interface EventStats extends Base {
  totals: {
    total: number;
    past: number;
    upcoming: number;
    completed: number;
    cancelled: number;
    compared: number;
    prev_compared: number;
    free_days: number;
  };
  series: { label: string; start: string; end: string; count: number; future: boolean }[];
  calendar: DayValue[];
  weekdays: { day: string; count: number }[];
  categories: CountItem[];
  upcoming: EventItem[];
  birthdays: EventItem[];
}

export interface HabitStats extends Base {
  totals: {
    rate: number | null;
    prev_rate: number | null;
    done: number;
    missed: number;
    skipped: number;
    perfect_days: number;
    habits: number;
  };
  habits: {
    habit_id: number;
    title: string;
    emoji: string | null;
    done: number;
    due: number;
    skipped: number;
    rate: number | null;
    prev_rate: number | null;
    current_streak: number;
    best_streak: number;
    archived: boolean;
  }[];
  series: { label: string; start: string; end: string; rate: number | null; done: number | null }[];
  calendar: { date: string; value: number; due: number; rate: number | null }[];
  weekdays: { day: string; rate: number | null }[];
}

type SectionData = {
  money: MoneyStats;
  tasks: TaskStats;
  events: EventStats;
  habits: HabitStats;
};

export function useStats<S extends StatsSection>(section: S, period: StatsPeriodKind, offset: number) {
  return useQuery<SectionData[S]>({
    queryKey: ["stats", section, period, offset],
    queryFn: () => api.get<SectionData[S]>(`/api/v2/stats/${section}?period=${period}&offset=${offset}`),
    staleTime: 60_000,
    // При смене периода держим прошлый ответ, пока грузится новый, — без мигания.
    // Только того же раздела: ответ «Денег» во вкладке «Задачи» сломал бы показ.
    placeholderData: (prev, prevQuery) => (prevQuery?.queryKey[1] === section ? prev : undefined),
  });
}
