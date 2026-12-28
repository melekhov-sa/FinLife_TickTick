# Бюджет по половинам — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** в расширенном бюджете по кнопке «По половинам» один месяц делится на «1-ю часть» и «2-ю часть» с планом, фактом по порядку, остатком и строкой «Свободно».

**Architecture:** сервер хранит одно число на строку плана (`budget_lines.plan_part1`, событие `budget_line_split_set`) и отдаёт его в ячейке матрицы. Всё остальное — факт по частям, суммы групп, «Свободно» — считает сайт в `lib/budgetHalves.ts`. Таблица получает вид периода `"halves"` на 6 колонок.

**Tech Stack:** FastAPI + SQLAlchemy 2.0 + Alembic; Next.js 16 / React 19 / react-query 5; pytest, Vitest.

Спецификация: `docs/superpowers/specs/2026-12-28-budget-halves-design.md`.

## Global Constraints

- Части называются «1-я часть» / «2-я часть», без дат.
- Делится: один месяц на экране — он; несколько — только текущий календарный.
- Не разбитая статья — одной ячейкой на обе части, в «Свободно» не входит, сумма в строке «Не разбито».
- Факт заполняет части по порядку: 1-я, затем 2-я.
- Миграция вперёд-совместимая (nullable-колонка), revision ID уникален (`grep`).
- Тело запроса на сайте — `Schemas["BudgetPlanSplitIn"]`; ответ ручки — модель (`OkOut`).
- Ошибки ввода — 400 с понятным текстом (`bad_input`), не 500.
- DoD: `ruff check .`, `py -m py_compile`, pytest, `python scripts/gen_api.py`, `npx tsc --noEmit`, `npm run lint` (0 предупреждений), `npm test`, стражи фронта в pytest.

---

### Task 1: Хранение и событие разбивки (сервер)

**Files:**
- Modify: `app/infrastructure/db/models.py` (BudgetLine)
- Create: `migrations/versions/h4lf1p2a3r4t_budget_plan_part1.py`
- Modify: `app/domain/budget.py`, `app/readmodels/projectors/budget.py`, `app/application/budget.py`
- Test: `tests/test_application/test_budget_halves.py`

**Interfaces:**
- Produces: `BudgetLine.plan_part1: Decimal | None`;
  `Budget.set_split(budget_month_id, line_id, category_id, kind, plan_part1: str | None) -> dict`;
  `SetBudgetSplitUseCase(db).execute(account_id, year, month, category_id, kind, plan_part1: Decimal | None, actor_user_id=None, budget_variant_id=None) -> None`
  (ошибки — `BudgetValidationError`).

- [ ] Тесты: разбивка существующей строки; создание строки с планом 0, если её нет; `None` очищает; `None` без строки ничего не создаёт; отрицательная сумма и неверный вид — `BudgetValidationError`; `budget_line_set` после разбивки не сбрасывает `plan_part1`.
- [ ] Запустить — падают (нет use case).
- [ ] Колонка `plan_part1 = mapped_column(Numeric(20, 2), nullable=True)`; миграция `op.add_column("budget_lines", sa.Column("plan_part1", sa.Numeric(20, 2), nullable=True))`, downgrade — `drop_column`; `down_revision = "au7h1s2e3s4n"`.
- [ ] `Budget.set_split`, обработчик `budget_line_split_set` в проекторе, `SetBudgetSplitUseCase` (ensure month → событие → commit → проектор).
- [ ] Тесты зелёные, `ruff check .`.

### Task 2: Ручка и матрица (сервер)

**Files:**
- Modify: `app/api/v2/budget.py`, `app/application/budget_matrix.py`
- Test: `tests/test_api/test_budget_halves_api.py`, `tests/test_application/test_budget_halves.py`
- Regenerate: `frontend/schemas/openapi.json`, `frontend/schemas/api.generated.ts`, `frontend/types/openapi.generated.ts`

**Interfaces:**
- Consumes: `SetBudgetSplitUseCase`.
- Produces: `POST /api/v2/budget/plan-split` с телом `BudgetPlanSplitIn {year, month, category_id, kind: "INCOME"|"EXPENSE", plan_part1: float|null, variant_id?: int|null}` → `OkOut {ok: bool}`;
  у ячейки статьи матрицы поле `plan_part1: float | null` (шаг «месяц», у групп `null`).

- [ ] Тесты: матрица отдаёт `plan_part1` у статьи и `None` у группы и у неразбитой; ручка 200 + значение видно в матрице; чужая статья — 400; отрицательная сумма — 400; `null` очищает.
- [ ] Реализация: `_load_manual_plans_ranged` возвращает и карту `plan_part1`; `_build_row` кладёт `plan_part1` в ячейку (только `grain == "month"`); `_apply_parent_aggregation` ставит группе `None`; `MatrixCategoryCell.plan_part1: float | None = Field(None, ...)`; ручка с `own_fin_categories` и `bad_input`.
- [ ] `python scripts/gen_api.py`; `pytest tests/test_api_contract.py tests/test_api tests/test_application -q -k "budget or contract"`.
- [ ] Коммит сервера.

### Task 3: Расчёт половин (сайт, без интерфейса)

**Files:**
- Create: `frontend/lib/budgetHalves.ts`, `frontend/lib/__tests__/budgetHalves.test.ts`

**Interfaces:**
- Produces:
  - `splitCell(cell?: {plan, fact, plan_part1?}) -> HalfSplit | null`, `HalfSplit = {p1, f1, o1, p2, f2, o2}`;
  - `rowPartSums(row, rows, idx) -> PartSums` (`{p1, f1, o1, p2, f2, o2, unsplitPlan, unsplitFact, splitCount}`);
  - `halvesSummary(incomeRows, expenseRows, idx, isClosed: (categoryId) => boolean) -> {income: PartSums, expense: PartSums, free1, free2}`;
  - `halvesTargetIndex(periods, on, now?) -> number` (−1 — не делится);
  - `otherPart(total, part) -> number`, `halfOf(total) -> number`.

- [ ] Тесты (по порядку, урезка 1-й части планом, перерасход во 2-й, группа = подстатьи + собственный неразбитый план, «Свободно» с переносом и перерасходом, закрытая статья по факту, выбор месяца-цели, `otherPart`/`halfOf`).
- [ ] Реализация, `npm test` зелёный.

### Task 4: Таблица на ПК

**Files:**
- Modify: `frontend/components/budget/matrixShared.tsx` (вид `"halves"`, `setHalvesTarget`, `isOpenKind`, `periodColCount`)
- Modify: `frontend/app/(app)/budget/matrix/page.tsx`
- Create: `frontend/components/budget/HalvesSplitSheet.tsx`

- [ ] Кнопка «По половинам» (localStorage `bgt_halves`), месяц-цель через `halvesTargetIndex`, `setHalvesTarget` до вызовов `getPeriodKind`.
- [ ] Заголовки: «<месяц> · 1-я часть» и «2-я часть» по 3 колонки, подзаголовки П/Ф/Ост ×2, тонировка колонок.
- [ ] Ветка `"halves"` во всех строках: статья (части или общая ячейка «не разбит»), группа (суммы), итоги доходов/расходов (суммы частей), остальные строки — общая ячейка на 6 колонок; прогноз и «Результат» — тоже.
- [ ] Строки «Свободно» и «Не разбито» перед «Результатом».
- [ ] Окно разбивки: план месяца, 1-я, 2-я (связаны), кнопки «Поровну» / «Всё в 1-ю» / «Всё во 2-ю» / «Не делить»; сохранение: план (если менялся) → `/budget/plan`, затем `/budget/plan-split`; ошибки — `errorMessage`.
- [ ] CSV, фокус телефона и прогноз считают `"halves"` как текущий (`isOpenKind`).
- [ ] `npx tsc --noEmit`, `npm run lint`.

### Task 5: Телефон

**Files:**
- Modify: `frontend/app/(app)/budget/matrix/page.tsx` (MobileCatRow, блок «Свободно»)

- [ ] Под статьёй в режиме половин — строка «1-я план · ост | 2-я план · ост» или «не разбит», нажатие — окно разбивки (у листовой статьи).
- [ ] Блок «Свободно» после «Итого расходы».
- [ ] tsc, lint.

### Task 6: Проверка и выкладка

- [ ] `npm test`, стражи фронта в pytest, полный pytest.
- [ ] Стенд: снимки ПК (1 и 6 месяцев) и телефона в режиме половин, без ошибок на странице.
- [ ] Находки — в roadmap; коммит, push, CI.
