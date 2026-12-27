# CLAUDE.md

Инструкции для Claude Code и любого ИИ-ассистента по этому репозиторию.
Цель файла — чтобы не приходилось каждый раз заново «угадывать» конвенции проекта.

## Что это за проект

Full-stack приложение «финансы + продуктивность» (внутреннее имя — Centricore / FinLife).

- **Backend**: FastAPI, SQLAlchemy 2.0 (`Mapped`/`mapped_column`), Alembic, PostgreSQL.
  Вход — свой: пароль (argon2) + сессия в HttpOnly-cookie (`app/application/auth`,
  ручки `/api/v2/auth/*`; до 27.12 был Supabase). Python в `.venv`.
- **Frontend**: Next.js 16, React 19, Tailwind v4, TypeScript 5,
  `@tanstack/react-query` v5, Tiptap, dnd-kit,
  zod (валидация форм), recharts, lucide-react.

## Структура репозитория

```
app/                        # backend (только JSON API; старого v1/SSR больше нет)
  api/v2/                   # JSON API для фронта, префикс /api/v2
    __init__.py             # регистрация роутеров (include_router)
    deps.py                 # get_user_id — зависимость авторизации
  api/caldav/               # CalDAV для календарей (вход по своему токену, не сессией)
  application/              # бизнес-логика (use cases, сервисы)
  domain/, readmodels/      # события и проекторы (event sourcing части сущностей)
  infrastructure/db/
    models.py               # SQLAlchemy-модели
    session.py              # get_db, check_db_connection
  utils/clock.py            # «сейчас» и «сегодня» — только отсюда (см. ниже)
  main.py                   # точка входа FastAPI
migrations/versions/        # Alembic
frontend/
  app/(app)/<page>/page.tsx # страницы приложения
  components/primitives/     # дизайн-система (PageHeader, EmptyState, Tabs, Heatmap…)
  components/dashboard/      # виджеты дашборда
  components/layout/AppSidebar.tsx  # навигация (NAV_ITEMS)
  lib/api.ts                # API-клиент
  hooks/                    # react-query хуки
  types/api.ts              # типы ответов: алиасы контракта + ручные (где нет модели)
  types/contract.ts         # Schemas, Narrow, ResponseOf, BodyOf — доступ к контракту
  types/openapi.generated.ts # TS-типы из openapi.json (генерируется)
  schemas/openapi.json      # описание /api/v2 из сервера (генерируется)
  schemas/api.generated.ts  # Zod-схемы форм (генерируется)
scripts/                    # утилиты: сидинг, codegen
tests/                      # pytest
```

## Команды

| Задача | Команда |
|---|---|
| Backend dev | `.\run.ps1` (uvicorn :8000, нужен `.venv`) |
| Frontend dev | `cd frontend; npm run dev` |
| **Проверка типов фронта** | `cd frontend; npx tsc --noEmit` |
| Lint фронта | `cd frontend; npm run lint` |
| Юнит-тесты фронта | `cd frontend; npm test` (Vitest, `lib/__tests__`, пояс Москвы). На Windows запускать из `C:\...` с заглавной буквой диска — из `c:\...` Vitest падает с «reading 'config'» |
| Тесты backend | `py -m pytest -q -p no:cacheprovider` (SQLite в памяти, ~5 мин; CI гоняет на каждый push) |
| Тесты на Postgres | только CI (джоб «Тесты бэкенда на Postgres»): схема из миграций, `TEST_DATABASE_URL`; идут тесты с фикстурой `db_session`. Новые тесты с базой писать на `db_session`, а не на своём SQLite-движке |
| Сквозная проверка в браузере | CI (джоб «Сквозная проверка (браузер)»): Postgres + бэкенд + прод-сборка фронта, вход паролем smoke-пользователя (CI задаёт его `python -m app.auth_cli set-password`); сценарии — `frontend/e2e/smoke`, `npm run test:smoke` с `SMOKE_BASE_URL` (только 127.0.0.1/localhost: сценарии создают данные). Поменял текст кнопки или подписи поля — поправь и сценарий |
| **Контракт API** (после правки моделей/ручек) | `python scripts/gen_api.py` в окружении из `requirements.txt` (FastAPI/Pydantic тех же версий, иначе схема другая) → `openapi.json`, Zod-схемы форм, `types/openapi.generated.ts`. Только TS-часть — `cd frontend; npm run gen:api:types` |
| Деплой (на сервере) | `cd /opt/centricore; ./deploy_prod.sh` |
| Откат (на сервере) | `./rollback_prod.sh` (на прошлую версию), `--list` — что есть |
| Авария на проде | `RUNBOOK.md`: диагностика, откат, восстановление базы (`restore_prod_db.sh` сам снимает страховочный дамп), новый сервер |

Деплой: **проверка CI** (выкладывается только коммит с зелёным «Тесты и сборка»,
скрипт ждёт до 12 мин, аварийно — `--skip-ci`) → бэкап БД → переход ровно на
проверенный коммит → `docker compose -f docker-compose.prod.yml up -d --build`
→ проверка: `/ready` + версия нового бэкенда + фронт и его прокси к API.
Образы получают тег версии (коммит), последние 5 хранятся — `rollback_prod.sh`
возвращает прошлую за минуту, без пересборки. **Миграции применяются
автоматически** при старте контейнера (`python -m app.infrastructure.db.migrate`;
если база новее кода — при откате — миграции пропускаются). CI репетирует
деплой: тот же compose, чистый Postgres 16, все миграции с нуля. Поэтому
красный CI на main = прод не обновится.

## Backend — конвенции

- **Канонические импорты v2-роутера** (копировать дословно, НЕ угадывать пути):
  ```python
  from app.infrastructure.db.session import get_db        # НЕ ...db.database
  from app.infrastructure.db.models import <Модели>
  from app.api.v2.deps import get_user_id                 # НЕ ...v2.auth, НЕ get_current_account_id
  ```
  Перед коммитом нового роутера — открыть рабочий (напр. `habits.py`) и сверить импорты 1-в-1.
- **Авторизация v2**: скоуп по пользователю всегда через
  `account_id: int = Depends(get_user_id)` (импорт `from app.api.v2.deps import get_user_id`).
  ⚠️ НЕ выдумывать имена вроде `get_current_account_id` — их нет.
- **Таблицы `accounts` НЕТ** (пользователи — `users`). Поле `account_id` — это обычный
  `Integer` с индексом, **без ForeignKey**:
  `account_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)`.
  В миграции — колонка + `op.create_index`, без `ForeignKeyConstraint` на `accounts`.
  FK на собственные таблицы проекта (напр. `shared_lists.id`) — можно.
- **Pydantic-схемы** определяются inline в файле роутера (`BaseModel`), у эндпоинтов — `response_model`.
- **Модели**: SQLAlchemy 2.0 (`Mapped`/`mapped_column`).
  В `models.py` импорт `from datetime import date as date_type, time as time_type` —
  использовать алиасы `date_type`/`time_type`. Таймстемпы — `TIMESTAMP(timezone=True)`.
- **Новый роутер** обязательно регистрировать в `app/api/v2/__init__.py` (импорт + `include_router`).
- **Кривой ввод — 400 с понятным текстом, не 500** (дата, сумма из строки).
  `except Exception` с `str(e)` в ответ не отдавать: ловить ошибки правил
  (`ValueError` и наследники — `SubscriptionValidationError`,
  `TransactionValidationError`…), остальное пусть будет обычной 500.
- **Списки — без запроса на каждый элемент**: данные для строк грузить пачкой
  (`.in_(ids)`, `GROUP BY`), не запросом в цикле. Страж —
  `tests/test_api/test_screen_query_counts.py` (число запросов не растёт с
  числом записей); новый тяжёлый экран — добавить туда.
- **Тесты ручек**: `TestClient(app)` + `app.dependency_overrides[get_db]` на
  `db_session`; если ручка зовёт `get_user_id(request, db)` внутри, ещё
  `patch("app.api.v2.<модуль>.get_user_id", return_value=ACCT)` (пример —
  `tests/test_api/test_subscriptions_api.py`). Строки из базы в тестах
  сравнивать после `order_by`: Postgres без него отдаёт их в любом порядке.
- **Время и даты — только через `app/utils/clock.py`.** Сервер живёт в UTC, а
  «сегодня» у пользователя — по Москве (настройка `TIMEZONE`). Поэтому:
  - «сегодня» → `today_local()`, «сейчас» для показа/логики дня → `now_local()`,
    момент для записи в БД → `now_utc()`;
  - день момента из БД → `local_date_of(dt)`; фильтр «за этот день» →
    `on_local_day(col, day)` или границы `local_day_bounds(day)`;
    группировка по дням в SQL → `local_date(col)`; неделя, месяц, день
    недели — от `local_date(col)` (не `date_trunc`/`extract` по самой колонке:
    они берут UTC и не идут на SQLite).
  - граница периода по timestamptz-колонке («с 1 января») →
    `local_midnight(day)`, не `datetime(y, m, d)`: время без пояса база читает
    как UTC, и месяц начинался бы в 03:00 по Москве.
  - бюджет (к какому дню/месяцу относится операция) → `BUDGET_DAY` из
    `app/application/budget_day.py`: выбранный месяц бюджета или день
    операции по Москве. Это дата — сравнивать с датами.
  - время, которое ввёл человек (строка без пояса из формы) →
    `from_user_input(dt)`: это часы пользователя, не UTC.
  - ⛔ Нельзя: `date.today()`, голый `datetime.now()`, `datetime.now(ZoneInfo(...))`,
    зашитый `+3`, `func.date(col)`. Это ловит тест-страж
    `tests/test_domain/test_no_server_clock.py` (и `toISOString().slice(0,10)` на фронте —
    там `todayISO()` / `dateToISO(d)` из `lib/utils.ts`).
  - В тестах время подменяют через `patch.object(clock, "now_utc", return_value=...)`.
  - Время из базы вычитать/сравнивать с `now_utc()` только через `as_utc(dt)`:
    Postgres отдаёт его с поясом, SQLite в тестах — без, и смешение даёт
    TypeError только на проде. Проверять такой код тестом с фикстурой
    `pg_like_datetimes` (SQLite отдаёт время с поясом, как Postgres).
    Ruff (правила DTZ) не пропустит `utcnow()`, `now()` без пояса, `date.today()`,
    `datetime(...)` и `strptime()` без пояса.
- **Вход — свой** (`app/application/auth`, ручки `app/api/v2/auth.py`).
  Пароль — argon2id в `users.password_hash`; сессия — случайный ключ в
  HttpOnly-cookie (`app/api/v2/session_cookie.py`), в `auth_sessions` — его
  sha256; 90 дней без использования. `deps.get_user_id` — один запрос к
  своей базе, внешних сервисов в проверке нет. Регистрации нет: пароль
  задаёт `python -m app.auth_cli set-password --email …`, «забыл пароль» —
  `./reset_password_link.sh` на сервере (разовая ссылка в Telegram).
  Изменяющие запросы с cookie проверяются на свой сайт
  (`deps.check_same_origin`: `Sec-Fetch-Site`/`Origin` — SameSite не
  защищает от поддоменов). Ошибки входа и смены пароля — 400/403/429,
  **не 401**: 401 у фронта значит «сессии нет» и уводит на `/login`.
  Входит только владелец (админ); у остальных ~10 учёток пароля нет, но
  данные свои — каждый запрос скоупить по `account_id`, глобальные
  настройки (ключи, конфиг) — только админу.
- **Миграции**:
  - revision ID — буквенно-цифровая строка; **всегда** grep'ом проверять уникальность перед созданием.
  - `down_revision` = текущая голова (одна голова в цепочке).
  - Каждая миграция в транзакции (DDL в Postgres транзакционный) — упавшая миграция откатывается целиком.
  - **Вперёд-совместимые**: прошлая версия кода должна работать с новой схемой
    (иначе откат кода не спасёт). Добавлять — можно (новые колонки nullable или
    с `server_default`). Удалять/переименовывать колонку или таблицу — в два
    релиза: сначала код перестаёт её использовать, удаление — следующим релизом.

## Frontend — конвенции

- **API-клиент** (`lib/api.ts`):
  - `api.get<T>(path)` возвращает `T` **напрямую** (не AxiosResponse; никаких `.then(r => r.data)`).
  - `api.post<T>(path, bodyObj)` / `put` / `patch` — тело это объект, сериализуется в JSON автоматически.
    `delete`, `postForm` (для `FormData`).
  - **Нет опции `params`** — query-строку собирать вручную (`?q=${encodeURIComponent(...)}`).
  - 204 / пустой ответ → `undefined`. Вход — cookie сессии, браузер шлёт её сам;
    401 → переход на `/login?from=…` (кроме публичных страниц, `lib/authRedirect.ts`).
- **Данные**: `@tanstack/react-query` v5 (`useQuery`/`useMutation`, `queryKey`-массивы,
  `invalidateQueries` для обновления).
- **Ошибка сервера в форме** — `errorMessage(err, "запасной текст")` из
  `lib/formErrors.ts`: пользователь видит, почему сервер отказал, а не «Не удалось».
- **Типы ответов — из контракта, не руками.** Если у ручки есть модель ответа
  (`response_model`), тип на фронте — алиас: `type X = Schemas["XOut"]`
  (`import type { Schemas } from "@/types/contract"`), уточнение строки до союза —
  `Narrow<Schemas["X"], { mode: "a" | "b" }>`. Ручной интерфейс — только для ручки
  без модели; новую ручку сразу делать с `response_model`. Модель ответа FastAPI
  молча вырезает поля, которых в ней нет (так пропадал праздник на главной), — с
  алиасом это ловит `tsc`. Поменял модель/ручку → `python scripts/gen_api.py` и
  закоммить три сгенерированных файла; забыл — упадут стражи
  `tests/test_api_contract.py` и `frontend/lib/__tests__/apiContract.test.ts`.
  `Decimal` в ответе уходит строкой («1500.00») — для сумм в ответах `float`.
  Новая GET-ручка без модели ответа не пройдёт храповик `UNTYPED_GET` в
  `tests/test_api_contract.py`; описал модель старой — убери её из списка.
- **Тела запросов — тоже из контракта.** Лишние поля в теле Pydantic молча
  отбрасывает и отвечает 200: форма «сохраняет», а ничего не меняется (так
  не работала галочка задачи в поездке и дата обслуживания при правке).
  Тело в хуке — `Schemas["XCreate"]` / `Schemas["XUpdate"] & { id: number }`,
  не тип ответа и не `Record<string, unknown>`. Поле, которое форма может
  очистить, сервер применяет по `model_fields_set` (null — очистить), а не
  `if body.x is not None`. Страж — `frontend/lib/__tests__/requestBodies.test.ts`.
- **Дизайн-система** в `components/primitives`. Важные API:
  - `PageHeader`: `title`, `subtitle`, `back={{ onClick }}` (НЕ `backHref`), `tabs`, `actions`, `divider`.
  - `EmptyState`: `action={{ label, onClick, icon? }}` — объект, не JSX.
  - `BottomSheet` (лежит в `components/ui/BottomSheet.tsx`, НЕ в primitives): пропсы
    `open: boolean`, `onClose`, `title`, `footer?`, `children`, `onSubmit?`, `detent?: "half"|"full"`.
  - `Tabs`: `items=[{id,label,count?}]`, `active`, `onChange`, `variant "underline"|"pills"`.
  - `Heatmap`: `cells=[{date,value,label?}]`.
- **Темизация** через CSS-переменные: `var(--t-primary)`, `var(--t-muted)`, `var(--t-faint)`,
  `var(--app-accent)`, `var(--app-accent-weak)`, `var(--app-card-bg)`, `var(--app-border)`.
  Использовать их, а не хардкод цветов (кроме осознанных акцентов).
  **Всё, что лежит поверх контента** (модалки, поповеры, выпадающие меню,
  подсказки, перетаскиваемые карточки), — на `var(--app-sheet-bg)`, не на
  `--app-card-bg`: тот в тёмных темах (стандартная, Graphite, Emerald) почти
  прозрачный, и окно просвечивает. Страж — `frontend/lib/__tests__/floatingSurfaces.test.ts`.
- **Новая страница**: `app/(app)/<name>/page.tsx` + пункт в `components/layout/AppSidebar.tsx`
  (`NAV_ITEMS`) с иконкой из `lucide-react`.

## Definition of done

- После изменений фронта — `npx tsc --noEmit` в `frontend/` (должно быть 0 ошибок).
  Логику без интерфейса (даты, деньги, разбор ошибок) — покрывать в
  `frontend/lib/__tests__/*.test.ts` и гонять `npm test`.
  Несколько тестов бэкенда читают файлы фронта (страж часов
  `test_no_server_clock.py` запрещает `toISOString().slice(0,10)` везде,
  включая тесты фронта) — после правок фронта прогнать и их:
  `py -m pytest -q tests/test_domain/test_no_server_clock.py tests/test_error_journal.py tests/test_events_api.py`.
- И `npm run lint` в `frontend/`: 0 ошибок; предупреждений не больше потолка
  в CI (`--max-warnings` в `.github/workflows/tests.yml`). Форму из пропсов
  сбрасывать не эффектом с setState, а в рендере по смене id
  (`if (formFor !== id) { setFormFor(id); setX(...) }`) или хуком
  `useSyncOnChange(deps, adjust, { skipFirst? })` из `hooks/useSyncOnChange.ts`.
- После изменений Python (роутеры, модели, **скрипты/сиды**) — компиляция:
  `py -m py_compile <файл>` (локальный `.venv` битый, но launcher `py` работает).
  Это ловит синтаксис до деплоя — особенно строки с кавычками/«ёлочками».
  Затем `ruff check .` (правила F, E9, B, DTZ — в `pyproject.toml`) и тесты
  бэкенда; CI повторяет их на каждый push, в том числе на Postgres.
- Перед коммитом сверять имена импортов/зависимостей с уже существующими
  роутерами (не выдумывать API). Красный CI на main = прод не обновится.

## Как работать (поведение)

- **Общаться по-русски.**
- Перед предложением новых фич — **проверять существующие** страницы (`app/(app)/`)
  и `AppSidebar`. Не предлагать то, что уже реализовано.
- Когда юзер говорит «не загружается» / «сломалось» — **сначала просить логи**, не диагностировать вслепую.
- Коммитить/пушить — **только когда юзер попросит**.
- Заканчивать сообщения коммитов строкой:
  `Co-Authored-By: Claude <noreply@anthropic.com>`.

> Помимо этого файла у ассистента есть персональная файловая память
> (`~/.claude/projects/.../memory/`) — там факты и предпочтения вне репозитория.
> Этот `CLAUDE.md` — версионируемый компаньон с техническими конвенциями.
