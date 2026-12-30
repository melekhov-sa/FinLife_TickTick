# Раздел «Год» — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** раздел `/year`: цели на выбранный год (капитал, кредиты, вес,
задачи, событие) с прогрессом, темпом «где должен быть сегодня» и итогами
прошедшего года с переносом целей.

**Architecture:** таблица `year_goals` + `tasks.year_goal_id`. Расчёт всех
цифр — в `app/application/year_goals.py` пачкой на год (история капитала и
кредитов одним проходом, задачи `GROUP BY`, вхождения событий по списку).
Роутер `app/api/v2/year_goals.py` с моделями ответов. Фронт — страница
`app/(app)/year`, части в `components/year`, хуки `hooks/useYearGoals.ts`,
тексты и форматы — чистые функции `lib/yearGoals.ts`.

**Tech Stack:** FastAPI, SQLAlchemy 2.0, Alembic, Postgres/SQLite (тесты);
Next.js 16, React 19, react-query v5, recharts, Tailwind v4.

Спека: `docs/superpowers/specs/2026-12-30-year-goals-design.md`.

## Global Constraints

- Импорты роутера: `from app.infrastructure.db.session import get_db`,
  `from app.infrastructure.db.models import …`, `from app.api.v2.deps import get_user_id`.
- `account_id` — `Integer` + индекс, без FK. FK на свои таблицы можно.
- Время — только `app/utils/clock.py` (`today_local`, `local_midnight`, `as_utc`).
- Кривой ввод — 400 с понятным текстом, не 500 и не 422.
- Списки — без запроса на элемент; новый экран — в `tests/test_api/test_screen_query_counts.py`.
- Миграция вперёд-совместимая: только новая таблица и nullable-колонка;
  revision ID проверить grep'ом; `down_revision = "h4lfd3f4u1t5"`.
- Типы фронта — алиасы контракта (`Schemas[...]`, `Narrow`); тела запросов —
  `Schemas["…Create/Update"]`. После правки ручек — `python scripts/gen_api.py`.
- Поверх контента — `var(--app-sheet-bg)`; цвета — переменные темы.
- Тесты бэкенда — на фикстуре `db_session`, строки — после `order_by`.
- Definition of done каждого этапа: `py_compile`, `ruff check .`, pytest
  (новые + стражи), `npx tsc --noEmit`, `npx eslint --max-warnings 0 .`,
  `npm test`, тесты-стражи бэкенда по файлам фронта; коммит и push.

## Файлы

| Файл | Отвечает за |
|---|---|
| `migrations/versions/yg1r2g3o4a5l_year_goals.py` | таблица `year_goals`, `tasks.year_goal_id` |
| `app/infrastructure/db/models.py` | `YearGoalModel`, поле `TaskModel.year_goal_id` |
| `app/application/capital_history.py` | + `credit_debt_on_days()` |
| `app/application/year_goals.py` | расчёт целей: фаза года, темп, капитал, кредиты, вес, задачи, событие, график, перенос |
| `app/api/v2/year_goals.py` | ручки `/api/v2/year-goals*` |
| `app/api/v2/__init__.py` | регистрация роутера |
| `app/api/v2/ownership.py` | + `own_year_goal()` |
| `app/api/v2/tasks.py` | `year_goal_id` в создании и правке задачи |
| `app/application/plan.py`, `app/application/dashboard.py` | `year_goal_id`, `list_id` в meta задачи |
| `tests/test_api/test_year_goals.py` | ручки и расчёты |
| `frontend/lib/yearGoals.ts` (+ тест) | тексты темпа, формат значений, подписи типов |
| `frontend/hooks/useYearGoals.ts` | запросы и мутации |
| `frontend/components/year/*` | карточка, окно цели, форма, график, итоги |
| `frontend/app/(app)/year/page.tsx` | страница |
| `frontend/components/layout/AppSidebar.tsx` | пункт «Год» |
| `frontend/components/modals/CreateTaskModal.tsx`, `EntryDetailModal.tsx`, `frontend/lib/planEntryEdit.ts` | поле «Цель года» |

## Расчёты (общие правила для всех задач)

- Фаза: `year < today.year` → `past`, `==` → `current`, `>` → `future`.
- Доля года: `fraction = (min(today, 31.12) − 31.12 прошлого года).days / дней в году`;
  `past` → 1; `future` → 0.
- Лучше-направление `dir`: капитал +1; кредиты −1; вес −1, если цель ниже
  старта, иначе +1.
- `expected = start + (target − start) × fraction`;
  `gap = (current − expected) × dir` (плюс — опережаем).
- Допуск «в графике»: `max(|target − start| × 0.02, минимум)`; минимум —
  1 ₽ для денег, 0.1 кг для веса. Событие: `gap = done − round(expected)`,
  допуск 0.
- `progress = (current − start) / (target − start)`; при `target == start`
  — 1, если достигнута, иначе 0.
- Достигнута: `(current − target) × dir ≥ 0`.
- Статусы: `future` → `not_started`; нет данных → `no_data`; `past` →
  `reached` / `missed`; `current` → `ahead` / `on_track` / `behind`; цель
  «задачи» → всегда `vector`.
- Капитал: старт — `capital_on_days(31.12 прошлого года)`; факт — сегодня
  (`current`, `future`) или 31.12 (`past`); `future` — старт = сегодня.
- Кредиты: долг = −Σ балансов кредитных кошельков (RUB, не в архиве), на
  прошлые дни — назад по операциям, как капитал.
- Вес: старт — последний замер ≤ 1.01, иначе первый замер года; факт —
  последний замер ≤ min(сегодня, 31.12). `future` — старт и факт = последний замер.
- Задачи: привязанные, кроме `ARCHIVED`; всего, выполнено (`DONE`),
  просрочено (`ACTIVE` и срок < сегодня).
- Событие: вхождения года; сделано — не отменено и (`is_completed` или
  (режим не `manual` и дата < сегодня)); пропущено — отменённые; максимум —
  вхождения до сегодня (с отменёнными) + даты правила с сегодня до 31.12
  (`past` — все вхождения года, `future` — даты правила за год); по
  графику = цель × (вхождения до сегодня) / максимум.

---

## Этап 1

### Task 1: схема — таблица целей и привязка задачи

**Files:**
- Create: `migrations/versions/yg1r2g3o4a5l_year_goals.py`
- Modify: `app/infrastructure/db/models.py` (`TaskModel`, новый `YearGoalModel` в конце рядом с `CapitalGoalModel`)

**Interfaces — Produces:**
- `YearGoalModel(id, account_id, year, kind, title, target_value: Decimal|None, event_id: int|None, created_at)`
- `TaskModel.year_goal_id: int | None`

- [x] grep: `yg1r2g3o4a5l` нигде не встречается.
- [x] Модель и миграция: `year_goals` (+ индекс `ix_year_goals_account_year`), `tasks.year_goal_id` (FK `year_goals.id` ON DELETE SET NULL, индекс).
- [x] `py -m py_compile` обоих файлов; `py -m pytest -q tests/test_migrate_on_start.py tests/test_dropped_tables.py`.

### Task 2: расчёт целей — каркас, темп, капитал, задачи

**Files:**
- Create: `app/application/year_goals.py`
- Test: `tests/test_api/test_year_goals.py`

**Interfaces — Produces:**
- `year_phase(year: int, today: date) -> Literal["past","current","future"]`
- `year_fraction(year: int, today: date) -> float`
- `pace(kind, start, current, target, fraction, phase) -> PaceResult(expected, gap, progress, status)`
- `compute_goals(db, account_id, year, today=None) -> list[dict]` — словари с полями `YearGoalOut`
- `goal_detail(db, account_id, goal: YearGoalModel, today=None) -> dict` (points, plan, tasks)

- [x] Тесты (падают): фаза и доля года; темп опережаем/в графике/отстаём; капитал — старт на 31.12 прошлого года по операциям, факт сегодня, `past` → `reached`/`missed`, `future` → `not_started`; задачи — всего/выполнено/просрочено, архивные не в счёт, чужие задачи не в счёт.
- [x] Реализация, тесты зелёные.

### Task 3: ручки `/api/v2/year-goals` (этап 1)

**Files:**
- Create: `app/api/v2/year_goals.py`; Modify: `app/api/v2/__init__.py`, `app/api/v2/ownership.py`
- Test: `tests/test_api/test_year_goals.py`, `tests/test_api/test_screen_query_counts.py`

**Interfaces — Produces (модели ответов):**
- `YearGoalOut`: `id, year, kind, title, unit (rub|kg|times|tasks), target_value, start_value, current_value, expected_value, gap, progress, status, tasks_total, tasks_done, tasks_overdue, event_id, event_title, event_done, event_skipped, event_max` (числа — `float | None`)
- `YearGoalsOut`: `year, phase, today, goals, reached_count, total_count, can_carry_over, prev_year (YearSummaryOut | None)`
- `YearGoalDetailOut`: `goal, points: list[YearGoalPoint], plan: list[YearGoalPoint], tasks: list[YearGoalTask]`
- `YearGoalCreate {year, kind, title, target_value?, event_id?}`, `YearGoalUpdate {title?, target_value?}`
- `TaskGoalOption {id, year, title}`
- `GET /year-goals?year=`, `GET /year-goals/{id}`, `POST /year-goals`, `PATCH /year-goals/{id}`, `DELETE /year-goals/{id}`, `GET /year-goals/task-goals`
- `own_year_goal(db, account_id, goal_id | None, kind="tasks")` — 400, если чужая/не та

- [x] Тесты: создание капитала/задач, 400 на кривой ввод (нет цели у капитала, пустое название, неизвестный тип, год вне 2000–2100), чужая цель — 404, удаление отвязывает задачи, `task-goals` — текущий и следующий год; страж числа запросов (число SELECT не растёт с числом целей и задач).
- [x] Реализация, регистрация роутера, тесты зелёные.

### Task 4: задача знает свою цель

**Files:** Modify `app/api/v2/tasks.py` (`CreateTaskRequest`, `UpdateTaskRequest`, `create_task`, `update_task`), `app/application/plan.py`, `app/application/dashboard.py`
**Test:** `tests/test_api/test_year_goals.py`

- [x] Тесты: задача создаётся с `year_goal_id`; PATCH меняет и снимает (`null`); чужая цель или цель не «задачи» — 400; в `/api/v2/plan` и на дашборде meta задачи содержит `year_goal_id` и `list_id`.
- [x] Реализация; `python scripts/gen_api.py` (контракт); `py -m pytest -q tests/test_api_contract.py`.

### Task 5: фронт этапа 1

**Files:**
- Create: `frontend/lib/yearGoals.ts`, `frontend/lib/__tests__/yearGoals.test.ts`, `frontend/hooks/useYearGoals.ts`, `frontend/components/year/YearGoalCard.tsx`, `YearGoalForm.tsx`, `YearGoalSheet.tsx`, `YearGoalChart.tsx`, `frontend/app/(app)/year/page.tsx`
- Modify: `frontend/components/layout/AppSidebar.tsx`, `frontend/components/modals/CreateTaskModal.tsx`, `frontend/components/modals/EntryDetailModal.tsx`, `frontend/lib/planEntryEdit.ts`, `frontend/lib/__tests__/planEntryEdit.test.ts`

**Interfaces — Produces:**
- `lib/yearGoals.ts`: `YEAR_GOAL_KINDS`, `kindLabel(kind)`, `formatGoalValue(unit, v)`, `paceLabel(goal) -> {text, tone: "good"|"bad"|"neutral"}`, `progressWidth(progress)`, `goalLine(goal)` (главная строка карточки)
- `hooks/useYearGoals.ts`: `useYearGoals(year)`, `useYearGoalDetail(id|null)`, `useCreateYearGoal()`, `useUpdateYearGoal()`, `useDeleteYearGoal()`, `useTaskGoalOptions()`
- `CreateTaskModal` prop `initialYearGoalId?: number`

- [x] Тесты `lib/yearGoals.ts` (падают) → реализация → зелёные; тест `entryEdit` с `yearGoalId`.
- [x] Страница, карточки, форма, окно цели (график / задачи), пункт меню, поле «Цель года».
- [x] `tsc`, eslint, `npm test`, стражи бэкенда по файлам фронта; снимок страницы на стенде (Emerald, телефон).
- [x] Коммит + push этапа 1 (вместе с этапом 2 — расчёты в тех же файлах).

## Этап 2

### Task 6: кредиты и вес

**Files:** Modify `app/application/capital_history.py` (+ `credit_debt_on_days(db, account_id, days) -> dict[date, Decimal]`), `app/application/year_goals.py`; Test `tests/test_api/test_year_goals.py`

- [x] Тесты: долг на 1.01 по операциям кредитного кошелька, новый кредит отбрасывает прогресс, цель достигнута при остатке ≤ X; вес — старт по замеру до 1.01 и по первому замеру года, направление худеем/набираем, нет замеров → `no_data`; страж запросов с кредитом и весом.
- [x] Реализация; график для обоих типов.

### Task 7: событие

**Files:** Modify `app/application/year_goals.py`, `app/api/v2/year_goals.py` (+ `GET /year-goals/event-options?year=` → `[EventGoalOption {event_id, title, max_count}]`); Test `tests/test_api/test_year_goals.py`

- [x] Тесты: 2 раза в неделю → максимум по правилу; прошедшие засчитаны, отменённые — пропущены и уменьшают максимум; manual-режим — только отмеченные; цель по умолчанию = максимум; не повторяющееся событие — 400; удалённое событие → `no_data`.
- [x] Реализация; `gen_api.py`.

### Task 8: фронт этапа 2

- [x] Форма: типы «Кредиты», «Вес», «Событие» (выбор события с «104 раза в 2027», цель по умолчанию — максимум).
- [x] Карточки и окно: график для кредитов и веса, строка события.
- [x] Проверки, снимок, коммит + push этапа 2.

## Этап 3

### Task 9: итоги и перенос

**Files:** Modify `app/application/year_goals.py` (`carry_over(db, account_id, from_year) -> int`), `app/api/v2/year_goals.py` (`POST /year-goals/carry-over {from_year}` → `{created}`); Test `tests/test_api/test_year_goals.py`

- [ ] Тесты: копируются тип/название/событие/цель; повторный перенос не дублирует; открытые задачи целей-задач переходят в новую цель, выполненные остаются; `reached_count`/`total_count` прошедшего года; `prev_year` в январе при пустом новом году.
- [ ] Реализация; `gen_api.py`.

### Task 10: фронт итогов

- [ ] Прошедший год — вид итогов («Достигнуто 4 из 6», ✓/✗ у карточек), кнопка «Перенести цели в N+1»; баннер в пустом новом году.
- [ ] Проверки, снимок, коммит + push этапа 3; находки — в `docs/private/roadmap.md`.
