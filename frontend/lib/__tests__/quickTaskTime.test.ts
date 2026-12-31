import { describe, expect, it } from "vitest";
import { parseQuickTime, quickTimeLabel } from "@/lib/quickTaskTime";

// Строка быстрого добавления на главной (TodayBlock): время из текста —
// задача на сегодня в это время с напоминанием. Сейчас — 31.12, 15:07:40.
const NOW = new Date(2026, 11, 31, 15, 7, 40);
const at = (text: string, now = NOW) => parseQuickTime(text, now);

describe("время на сегодня", () => {
  it("«в 15:10» — время уходит из названия", () => {
    expect(at("Переключить аккаунт в 15:10")).toEqual({
      title: "Переключить аккаунт", date: "2026-12-31", time: "15:10", past: false,
    });
  });

  it("часы через точку и без «в», но с двоеточием", () => {
    expect(at("Созвон в 18.30")).toMatchObject({ title: "Созвон", time: "18:30" });
    expect(at("Купить хлеб 18:45")).toMatchObject({ title: "Купить хлеб", time: "18:45" });
  });

  it("«в 17» в конце и «в 14 часов» где угодно", () => {
    expect(at("Отчёт в 17")).toMatchObject({ title: "Отчёт", time: "17:00", past: false });
    expect(at("Позвонить в 14 часов маме")).toMatchObject({ title: "Позвонить маме", time: "14:00", past: true });
  });

  it("время в начале — название с заглавной", () => {
    expect(at("в 16 позвонить маме")).toMatchObject({ title: "Позвонить маме", time: "16:00" });
    expect(at("В 15:30 встреча")).toMatchObject({ title: "Встреча", time: "15:30" });
  });

  it("утреннее время уже прошло — значит, вечером: «в 4» в 15:00 — 16:00", () => {
    expect(at("Позвонить в 4")).toMatchObject({ time: "16:00", past: false });
    expect(at("в 9.30 созвон")).toMatchObject({ title: "Созвон", time: "21:30", past: false });
  });

  it("прошедшее время — задача без напоминания", () => {
    expect(at("Обед в 13:00")).toMatchObject({ time: "13:00", past: true });
    // та же минута — ещё не прошло
    expect(at("Сейчас в 15:07")).toMatchObject({ past: false });
  });

  it("«сегодня» перед временем тоже уходит, запятые не ломаются", () => {
    expect(at("Позвонить сегодня в 15:30, потом обед")).toMatchObject({
      title: "Позвонить, потом обед", time: "15:30",
    });
  });
});

describe("через сколько", () => {
  it("минуты и часы — от текущей минуты", () => {
    expect(at("Выключить духовку через 30 минут")).toMatchObject({ title: "Выключить духовку", time: "15:37" });
    expect(at("через 2 часа забрать посылку")).toMatchObject({ title: "Забрать посылку", time: "17:07" });
    expect(at("Проверить через час")).toMatchObject({ time: "16:07" });
    expect(at("Проверить почту через полчаса")).toMatchObject({ time: "15:37" });
    expect(at("Чайник через 5 мин")).toMatchObject({ title: "Чайник", time: "15:12" });
  });

  it("за полночь — на завтра", () => {
    const late = new Date(2026, 11, 31, 23, 50, 0);
    const q = at("Лечь спать через 30 минут", late)!;
    expect(q).toMatchObject({ date: "2027-01-01", time: "00:20", past: false });
    expect(quickTimeLabel(q, "2026-12-31")).toBe("Завтра в 00:20");
  });
});

describe("не время — задача как раньше", () => {
  it.each([
    "Сделать отчёт в 2 этапа",
    "Купить молоко за 9.30",
    "Смоук-задача 1767182400000",
    "Встреча в 25:00",
    "Переключить аккаунт",
    "в 15:10", // кроме времени ничего — пусть будет названием
    "Ждать через 0 минут",
  ])("%s", (text) => {
    expect(at(text)).toBeNull();
  });
});

describe("подпись под полем", () => {
  it("сегодня", () => {
    expect(quickTimeLabel(at("Отчёт в 17")!, "2026-12-31")).toBe("Сегодня в 17:00");
  });
});
