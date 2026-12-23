import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// Главные сценарии: дашборд → новая операция в форме → задача на сегодня
// видна в Плане. Вход — настоящая проверка токена бэкендом, но против
// подставного Supabase (scripts/ci_fake_supabase.py), который подтверждает
// любой токен. Поэтому только на стенде CI, не против прода.

const EMAIL = "smoke@ci.local";
const WALLET = "Смоук-кошелёк";
const CATEGORY = "Смоук-статья";

const b64url = (s: string) => Buffer.from(s).toString("base64url");
const exp = Math.floor(Date.now() / 1000) + 6 * 3600;
const user = {
  id: "00000000-0000-4000-8000-0000000000aa", aud: "authenticated", role: "authenticated",
  email: EMAIL, app_metadata: { provider: "email" }, user_metadata: {},
};
const token = [
  b64url(JSON.stringify({ alg: "HS256", typ: "JWT" })),
  b64url(JSON.stringify({ sub: user.id, exp, iat: exp - 3600, aud: "authenticated", role: "authenticated", email: EMAIL })),
  b64url("ci"),
].join(".");
const session = { access_token: token, token_type: "bearer", expires_in: 3600, expires_at: exp, refresh_token: "ci", user };

async function api<T>(request: APIRequestContext, method: "get" | "post", path: string, data?: unknown): Promise<T> {
  const res = await request[method](`/api/v2${path}`, { headers: { Authorization: `Bearer ${token}` }, data });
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
let netLog: string[] = []; // ответы 4xx/5xx и упавшие запросы — печатаются при падении

test.beforeEach(async ({ context, page, baseURL, request }) => {
  // Предохранитель: сценарии создают данные — только на локальном стенде.
  const host = new URL(baseURL!).hostname;
  expect(["127.0.0.1", "localhost"], `смоук не для ${host}`).toContain(host);
  // Пользователь в CI каждый раз новый — без этого поверх всего висит
  // приветственный мастер (OnboardingModal) и перехватывает нажатия.
  // Тот же запрос шлёт кнопка завершения мастера.
  await api(request, "post", "/me/onboarding-done");
  await context.addCookies([
    { name: "sb-localhost-auth-token", value: "base64-" + b64url(JSON.stringify(session)), url: baseURL! },
  ]);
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

test("операция: создать в форме — видна в Деньгах", async ({ page, request }) => {
  await ensureRefs(request);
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

test("статистика: капитал на главной и все вкладки открываются", async ({ page, request }) => {
  await ensureRefs(request);

  await page.goto("/dashboard");
  await expect(page.getByText("Чистый капитал").filter({ visible: true }).first()).toBeVisible();

  await page.goto("/stats");
  for (const tab of ["Деньги", "Задачи", "События", "Привычки"]) {
    await page.getByRole("button", { name: tab, exact: true }).first().click();
    await expect(page.getByRole("heading", { name: "Главное" })).toBeVisible();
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
