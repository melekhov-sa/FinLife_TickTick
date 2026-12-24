import { describe, expect, it } from "vitest";
import { hideCollapsedChildren, isFactAlarming, monthState } from "../budgetMatrix";

// Расширенный бюджет: когда факт красить красным, какой месяц прошёл или
// ещё не наступил, какие строки прятать у свёрнутой группы статей.

describe("isFactAlarming — красный факт только там, где уже ясно, что плохо", () => {
  it("расход сверх плана — красный", () => {
    expect(isFactAlarming("expense", 3527, 3329, false)).toBe(true);
  });
  it("расход в пределах плана или ровно по плану — обычный", () => {
    expect(isFactAlarming("expense", 1202, 20000, false)).toBe(false);
    expect(isFactAlarming("expense", 1900, 1900, true)).toBe(false);
  });
  it("доход меньше плана в середине месяца — обычный: месяц не кончился", () => {
    expect(isFactAlarming("income", 246315, 291800, false)).toBe(false);
  });
  it("доход меньше плана в закончившемся месяце — красный", () => {
    expect(isFactAlarming("income", 246315, 291800, true)).toBe(true);
  });
  it("доход больше плана — обычный", () => {
    expect(isFactAlarming("income", 300000, 291800, true)).toBe(false);
  });
  it("без плана или без факта — обычный", () => {
    expect(isFactAlarming("expense", 7404, 0, true)).toBe(false);
    expect(isFactAlarming("income", 0, 5000, true)).toBe(false);
  });
  it("накопления, «взять из отложенного», долги — без оценки", () => {
    expect(isFactAlarming("neutral", 75520, 62500, true)).toBe(false);
    expect(isFactAlarming("neutral", 100, 62500, true)).toBe(false);
  });
});

describe("monthState — по календарю", () => {
  const now = new Date(2026, 11, 24, 12, 0); // 24 декабря 2026
  it("прошлый месяц — over, и прошлый год тоже", () => {
    expect(monthState({ year: 2026, month: 11 }, now)).toBe("over");
    expect(monthState({ year: 2025, month: 12 }, now)).toBe("over");
  });
  it("текущий месяц — now", () => {
    expect(monthState({ year: 2026, month: 12 }, now)).toBe("now");
  });
  it("следующий месяц, в том числе в новом году, — upcoming", () => {
    expect(monthState({ year: 2027, month: 1 }, now)).toBe("upcoming");
    expect(monthState({ year: 2027, month: 5 }, now)).toBe("upcoming");
  });
});

describe("hideCollapsedChildren — свёрнутая группа прячет подстатьи", () => {
  const rows = [
    { category_id: 1, parent_id: null, title: "Квартира" },
    { category_id: 2, parent_id: 1, title: "Ипотека" },
    { category_id: 3, parent_id: 1, title: "Коммуналка" },
    { category_id: 4, parent_id: 3, title: "Свет" },
    { category_id: 5, parent_id: null, title: "Еда" },
    { category_id: null, parent_id: null, title: "Без статьи" },
  ];
  const titles = (rs: typeof rows) => rs.map((r) => r.title);

  it("ничего не свёрнуто — все строки", () => {
    expect(titles(hideCollapsedChildren(rows, new Set()))).toEqual(titles(rows));
  });
  it("свёрнута группа — сама она видна (в ней итог), подстатьи на всю глубину скрыты", () => {
    expect(titles(hideCollapsedChildren(rows, new Set([1])))).toEqual(["Квартира", "Еда", "Без статьи"]);
  });
  it("свёрнута вложенная группа — прячутся только её подстатьи", () => {
    expect(titles(hideCollapsedChildren(rows, new Set([3])))).toEqual(
      ["Квартира", "Ипотека", "Коммуналка", "Еда", "Без статьи"],
    );
  });
  it("id свёрнутой статьи, которой больше нет, ничего не ломает", () => {
    expect(titles(hideCollapsedChildren(rows, new Set([999])))).toEqual(titles(rows));
  });
  it("кольцо в родителях не зацикливает", () => {
    const loop = [
      { category_id: 7, parent_id: 8, title: "А" },
      { category_id: 8, parent_id: 7, title: "Б" },
    ];
    expect(titles(hideCollapsedChildren(loop, new Set([7])))).toEqual(["А"]);
  });
});
