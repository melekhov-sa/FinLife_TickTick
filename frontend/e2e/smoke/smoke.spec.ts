import { expect, test, type APIRequestContext, type Cookie, type Page } from "@playwright/test";

// Главные сценарии: вход → дашборд → новая операция в форме → задача на
// сегодня видна в Плане. Вход настоящий: пароль smoke-пользователя задаёт CI
// (python -m app.auth_cli set-password). Только на стенде CI, не против прода.

const EMAIL = "smoke@ci.local";
const PASSWORD = process.env.SMOKE_PASSWORD ?? "smoke-ci-password";
const WALLET = "Смоук-кошелёк";
const CATEGORY = "Смоук-статья";

async function login(req: APIRequestContext) {
  const res = await req.post("/api/v2/auth/login", { data: { email: EMAIL, password: PASSWORD } });
  expect(res.ok(), `вход → ${res.status()} ${await res.text()}`).toBeTruthy();
}

async function api<T>(req: APIRequestContext, method: "get" | "post", path: string, data?: unknown): Promise<T> {
  const res = await req[method](`/api/v2${path}`, { data });
  expect(res.ok(), `${method.toUpperCase()} ${path} → ${res.status()} ${await res.text()}`).toBeTruthy();
  return res.json() as Promise<T>;
}

async function ensureRefs(request: APIRequestContext) {
  const wallets = await api<{ title: string }[]>(request, "get", "/wallets");
  if (!wallets.some((w) => w.title === WALLET)) {
    await api(request, "post", "/wallets", { title: WALLET, wallet_type: "REGULAR", currency: "RUB", initial_balance: "10000" });
  }
  const cats = await api<{ title: string }[]>(request, "get", "/fin-categories");
  if (!cats.some((c) => c.title === CATEGORY)) {
    await api(request, "post", "/fin-categories", { title: CATEGORY, category_type: "EXPENSE" });
  }
}

// На странице две раскладки (телефон и ПК) — берём видимую.
const quickAdd = (page: Page) =>
  page.getByPlaceholder("Быстро добавить на сегодня…").filter({ visible: true });

let pageErrors: string[] = [];
// Cookie сессии: входим один раз на воркер — у входа лимит 20 попыток в час с IP.
let sessionCookies: Cookie[] = [];
let netLog: string[] = []; // ответы 4xx/5xx и упавшие запросы — печатаются при падении

test.beforeAll(async ({ browser, baseURL }) => {
  // Предохранитель: сценарии создают данные — только на локальном стенде.
  const host = new URL(baseURL!).hostname;
  expect(["127.0.0.1", "localhost"], `смоук не для ${host}`).toContain(host);
  const ctx = await browser.newContext({ baseURL });
  await login(ctx.request);
  // Пользователь в CI каждый раз новый — без этого поверх всего висит
  // приветственный мастер (OnboardingModal) и перехватывает нажатия.
  // Тот же запрос шлёт кнопка завершения мастера.
  await api(ctx.request, "post", "/me/onboarding-done");
  sessionCookies = (await ctx.storageState()).cookies;
  await ctx.close();
});

test.beforeEach(async ({ context, page }) => {
  await context.addCookies(sessionCookies);
  pageErrors = [];
  netLog = [];
  page.on("pageerror", (e) => pageErrors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") netLog.push(`console: ${m.text()}`); });
  page.on("response", (r) => { if (r.status() >= 400) netLog.push(`${r.status()} ${r.request().method()} ${r.url()}`); });
  page.on("requestfailed", (r) => netLog.push(`FAILED ${r.method()} ${r.url()} ${r.failure()?.errorText ?? ""}`));
});

test.afterEach(async ({ page }, testInfo) => {
  if (testInfo.status !== testInfo.expectedStatus) {
    console.log(`URL: ${page.url()}\n${netLog.join("\n") || "(сетевых ошибок нет)"}`);
  }
  expect(pageErrors, "ошибки JS на странице").toEqual([]);
});

test("дашборд открывается", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.locator("main").first()).toBeVisible();
  await expect(quickAdd(page)).toBeVisible();
  // Видно — ещё не значит нажимается: пробный клик падает, если страницу
  // перекрывает слой (мастер, забытый оверлей, невидимая подложка).
  await quickAdd(page).click({ trial: true });
});

test("вход через форму", async ({ browser, baseURL }) => {
  const ctx = await browser.newContext({ baseURL });
  const p = await ctx.newPage();
  await p.goto("/dashboard");
  await expect(p).toHaveURL(/\/login/);
  await p.getByLabel("Email").fill(EMAIL);
  await p.getByLabel("Пароль").fill(PASSWORD);
  await p.getByRole("button", { name: "Войти" }).click();
  await expect(p).toHaveURL(/\/dashboard/);
  await ctx.close();
});

test("операция: создать в форме — видна в Деньгах", async ({ page, context }) => {
  await ensureRefs(context.request);
  const note = `Смоук-операция ${Date.now()}`;

  await page.goto("/money");
  await page.getByRole("button", { name: "+ Операция" }).click();
  await expect(page.getByLabel("Сумма")).toBeFocused(); // курсор сразу в сумме
  await page.getByLabel("Сумма").fill("1234");
  await page.getByRole("button", { name: "— выберите кошелёк —" }).click();
  // Варианты кошелька — кнопки «Название · баланс»
  await page.getByRole("button", { name: new RegExp(`^${WALLET} ·`) }).click();
  await page.getByRole("button", { name: "Детали" }).click();   // описание — в свёрнутом блоке
  await page.getByPlaceholder("Необязательно").fill(note);
  await page.getByRole("button", { name: "Создать операцию" }).click();

  await expect(page.getByText(note).filter({ visible: true }).first()).toBeVisible();
});

test("задача: быстро добавить на сегодня — видна в Плане", async ({ page }) => {
  const title = `Смоук-задача ${Date.now()}`;

  await page.goto("/dashboard");
  const input = quickAdd(page);
  await input.fill(title);
  await input.press("Enter");
  await expect(page.getByText(title).filter({ visible: true }).first()).toBeVisible();

  await page.goto("/plan");
  await expect(page.getByText(title).filter({ visible: true }).first()).toBeVisible();
});

// «… в 23:59» в строке быстрого добавления — задача со временем и
// напоминанием в это время, время уходит из названия (lib/quickTaskTime.ts).
test("задача: время в строке быстрого добавления — со временем и напоминанием", async ({ page, context }) => {
  const title = `Смоук-напоминание ${Date.now()}`;

  await page.goto("/dashboard");
  const input = quickAdd(page);
  await input.fill(`${title} в 23:59`);
  await expect(page.getByText("Сегодня в 23:59").filter({ visible: true }).first()).toBeVisible();
  await input.press("Enter");
  await expect(page.getByText(title, { exact: true }).filter({ visible: true }).first()).toBeVisible();

  // В списке задач времени нет — его отдаёт карточка задачи.
  const found = (await api<{ task_id: number; title: string }[]>(context.request, "get", "/tasks"))
    .find((t) => t.title === title);
  expect(found, "задача с названием без «в 23:59»").toBeTruthy();
  const task = await api<{ due_kind: string | null; due_time: string | null }>(context.request, "get", `/tasks/${found!.task_id}`);
  expect(task.due_kind).toBe("DATETIME");
  expect(task.due_time).toBe("23:59");
  const reminders = await api<{ offset_minutes: number }[]>(context.request, "get", `/tasks/${found!.task_id}/reminders`);
  expect(reminders.map((r) => r.offset_minutes)).toEqual([0]);
});

test("статистика: капитал на главной и все вкладки открываются", async ({ page, context }) => {
  await ensureRefs(context.request);

  await page.goto("/dashboard");
  await expect(page.getByText("Чистый капитал").filter({ visible: true }).first()).toBeVisible();

  await page.goto("/stats");
  // У «Денег» наблюдения внизу и называются «Наблюдения» (Д-14), у остальных — «Главное» сверху.
  for (const [tab, heading] of [["Деньги", "Наблюдения"], ["Задачи", "Главное"], ["События", "Главное"], ["Привычки", "Главное"]]) {
    await page.getByRole("button", { name: tab, exact: true }).first().click();
    await expect(page.getByRole("heading", { name: heading, exact: true })).toBeVisible();
  }
  // Другой период и шаг назад — та же страница без ошибок
  await page.getByRole("button", { name: "Год", exact: true }).click();
  await page.getByRole("button", { name: "Назад", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Главное" })).toBeVisible();
});

// Телефон: «+» внизу → пункт меню. Форма должна сразу ставить курсор в
// главное поле. Невидимое поле, которое открывает клавиатуру iOS в момент
// нажатия (lib/primeKeyboard), должно отдать фокус форме и исчезнуть.
test.describe("телефон", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });

  for (const [item, field] of [
    ["Новая операция", "Сумма"],
    ["Новая задача", "Название задачи"],
  ] as const) {
    test(`«+» → «${item}»: курсор сразу в поле «${field}»`, async ({ page }) => {
      await page.goto("/dashboard");
      await page.getByRole("button", { name: "Создать", exact: true }).tap();
      await page.getByRole("button", { name: item, exact: true }).tap();

      await expect(page.getByLabel(field)).toBeFocused();
      await expect(page.locator("[data-keyboard-primer]")).toHaveCount(0);
    });
  }
});
