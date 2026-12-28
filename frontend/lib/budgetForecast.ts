// «На конец месяца» в расширенном бюджете: сколько денег останется на
// счетах к концу каждого месяца. Деньги на счетах уже включают весь факт,
// поэтому к ним прибавляется только то, что ещё ожидается, — «Ост» блоков
// (положительные остатки планов: перевыполненный доход и перерасход не
// дают минуса в прогнозе).

/** «Ост» блоков по месяцам таблицы. */
export interface SectionRemaining {
  income: number[];
  expense: number[];
  withdrawal: number[];
  goal: number[];
}

/** Один месяц прогноза: с чего начали, что ещё придёт и уйдёт, чем кончили. */
export interface ForecastStep {
  start: number;
  income: number;
  expense: number;
  withdrawal: number;
  goal: number;
  end: number;
}

/**
 * Прогноз по месяцам таблицы. До `startIdx` — прошлые месяцы, у них
 * прогноза нет (null); первый прогнозный месяц начинается с денег на
 * счетах, каждый следующий — с остатка предыдущего.
 */
export function forecastSteps(
  walletBalance: number,
  startIdx: number,
  periodCount: number,
  rem: SectionRemaining,
): (ForecastStep | null)[] {
  const steps: (ForecastStep | null)[] = [];
  let running = walletBalance;
  for (let i = 0; i < periodCount; i++) {
    if (i < startIdx) {
      steps.push(null);
      continue;
    }
    const income = rem.income[i] ?? 0;
    const expense = rem.expense[i] ?? 0;
    const withdrawal = rem.withdrawal[i] ?? 0;
    const goal = rem.goal[i] ?? 0;
    const end = running + income - expense + withdrawal - goal;
    steps.push({ start: running, income, expense, withdrawal, goal, end });
    running = end;
  }
  return steps;
}

function money(n: number): string {
  return Math.round(n).toLocaleString("ru-RU");
}

/**
 * Расшифровка для подсказки: из чего сложилась сумма. Нулевые строки не
 * пишем — в подсказке важно то, что двигает сумму. `first` — первый
 * прогнозный месяц: он начинается с денег на счетах, остальные — с
 * остатка прошлого месяца.
 */
export function forecastHint(step: ForecastStep, first: boolean): string {
  const lines = [`${first ? "Сейчас на счетах" : "С прошлого месяца"} ${money(step.start)}`];
  if (step.income) lines.push(`+ ещё придёт ${money(step.income)}`);
  if (step.expense) lines.push(`\u2212 ещё уйдёт ${money(step.expense)}`);
  if (step.withdrawal) lines.push(`+ взять из отложенного ${money(step.withdrawal)}`);
  if (step.goal) lines.push(`\u2212 отложить ${money(step.goal)}`);
  lines.push(`= ${money(step.end)}`);
  return lines.join("\n");
}
