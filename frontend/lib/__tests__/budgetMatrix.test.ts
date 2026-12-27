import { describe, expect, it } from "vitest";
import { categoryRemainders, cellRemainder, hideCollapsedChildren, isFactAlarming, isPlanBelowUsual, monthState, periodKind } from "../budgetMatrix";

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

describe("periodKind — сколько колонок у месяца", () => {
  const now = new Date(2026, 11, 27, 12, 0); // 27 декабря 2026
  it("прошлый — Ф/Δ, текущий — П/Ф/Ост", () => {
    expect(periodKind({ year: 2026, month: 11, has_fact: true }, now)).toBe("past");
    expect(periodKind({ year: 2026, month: 12, has_fact: false }, now)).toBe("current");
  });
  it("следующий месяц с внесённым фактом — три колонки, без факта — только план", () => {
    expect(periodKind({ year: 2027, month: 1, has_fact: true }, now)).toBe("current");
    expect(periodKind({ year: 2027, month: 1, has_fact: false }, now)).toBe("future");
  });
  it("дальше следующего — только план, даже с фактом: доход, разнесённый на год вперёд, не раскрывает каждый месяц в три колонки", () => {
    expect(periodKind({ year: 2027, month: 2, has_fact: true }, now)).toBe("future");
    expect(periodKind({ year: 2027, month: 12, has_fact: true }, now)).toBe("future");
  });
  it("через границу года: в ноябре следующий — декабрь, январь уже дальше", () => {
    const nov = new Date(2026, 10, 5);
    expect(periodKind({ year: 2026, month: 12, has_fact: true }, nov)).toBe("current");
    expect(periodKind({ year: 2027, month: 1, has_fact: true }, nov)).toBe("future");
  });
});

describe("cellRemainder — сколько ещё ждать по клетке (прогноз)", () => {
  it("прошлый месяц остатка не имеет", () => {
    expect(cellRemainder({ plan: 17000, fact: 15850 }, "past")).toBe(0);
  });
  it("текущий — план минус факт", () => {
    expect(cellRemainder({ plan: 17000, fact: 15850 }, "current")).toBe(1150);
  });
  it("дальний месяц с заранее внесённым фактом — тоже план минус факт, хоть факт и не показан: иначе полученный доход задвоился бы в прогнозе", () => {
    expect(cellRemainder({ plan: 271565, fact: 500 }, "future")).toBe(271065);
    expect(cellRemainder({ plan: 9000, fact: 0 }, "future")).toBe(9000);
  });
  it("перевыполнение и пустая клетка — 0", () => {
    expect(cellRemainder({ plan: 3329, fact: 3527 }, "current")).toBe(0);
    expect(cellRemainder(undefined, "current")).toBe(0);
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

describe("categoryRemainders — «Ост» статей, групп и раздела", () => {
  // Остаток ячейки как на экране текущего месяца: план − факт, не меньше нуля
  const remOf = (c: { plan: number; fact: number }) => Math.max(0, c.plan - c.fact);
  const never = () => false;
  const one = (plan: number, fact: number) => [{ plan, fact }];

  it("статьи без групп: раздел — сумма положительных остатков, перерасход даёт 0", () => {
    const rows = [
      { category_id: 1, parent_id: null, cells: one(5000, 6604) },
      { category_id: 2, parent_id: null, cells: one(8000, 0) },
    ];
    const r = categoryRemainders(rows, 1, remOf, never);
    expect(r.byCategory[1]).toEqual([0]);
    expect(r.byCategory[2]).toEqual([8000]);
    expect(r.section).toEqual([8000]);
  });

  it("группа из подстатей: остаток — их сумма, в раздел без задвоения", () => {
    // С бэкенда строка группы = своё + подстатьи: 88 000 + 10 000 + 10 000
    const rows = [
      { category_id: 10, parent_id: null, is_group: true, cells: one(108000, 61869) },
      { category_id: 11, parent_id: 10, cells: one(88000, 44000) },
      { category_id: 12, parent_id: 10, cells: one(10000, 8809) },
      { category_id: 13, parent_id: 10, cells: one(10000, 9060) },
    ];
    const r = categoryRemainders(rows, 1, remOf, never);
    expect(r.byCategory[10]).toEqual([44000 + 1191 + 940]);
    expect(r.section).toEqual([44000 + 1191 + 940]);
  });

  it("план и факт на самой группе не теряются — ни в группе, ни в разделе", () => {
    // Был план 13 500 на «Дом и ЖКХ», потом появились подстатьи без плана
    const rows = [
      { category_id: 6, parent_id: null, is_group: true, cells: one(13500, 8900) },
      { category_id: 61, parent_id: 6, cells: one(0, 0) },
      { category_id: 62, parent_id: 6, cells: one(0, 0) },
    ];
    const r = categoryRemainders(rows, 1, remOf, never);
    expect(r.byCategory[6]).toEqual([4600]);
    expect(r.section).toEqual([4600]);
  });

  it("собственная часть группы и подстатьи считаются отдельно: перерасход одной не съедает другую", () => {
    // Своё у группы: план 2 000, факт 5 000 (перерасход → 0); подстатья: 10 000 / 1 000
    const rows = [
      { category_id: 20, parent_id: null, is_group: true, cells: one(12000, 6000) },
      { category_id: 21, parent_id: 20, cells: one(10000, 1000) },
    ];
    const r = categoryRemainders(rows, 1, remOf, never);
    expect(r.byCategory[20]).toEqual([9000]);
    expect(r.section).toEqual([9000]);
  });

  it("закрытая статья даёт 0; закрытая группа обнуляет только своё", () => {
    const rows = [
      { category_id: 30, parent_id: null, is_group: true, cells: one(7000, 0) },
      { category_id: 31, parent_id: 30, cells: one(4000, 0) },
      { category_id: 32, parent_id: null, cells: one(500, 0) },
    ];
    const closed = (id: number) => id === 30 || id === 32;
    const r = categoryRemainders(rows, 1, remOf, closed);
    expect(r.byCategory[30]).toEqual([4000]);
    expect(r.byCategory[32]).toEqual([0]);
    expect(r.section).toEqual([4000]);
  });

  it("копейки не дают ложного остатка в группе", () => {
    const rows = [
      { category_id: 40, parent_id: null, is_group: true, cells: one(0.1 + 0.2, 0) },
      { category_id: 41, parent_id: 40, cells: one(0.1, 0) },
      { category_id: 42, parent_id: 40, cells: one(0.2, 0) },
    ];
    const r = categoryRemainders(rows, 1, remOf, never);
    expect(r.section[0]).toBeCloseTo(0.3, 10);
    expect(r.byCategory[40][0]).toBeCloseTo(0.3, 10);
  });

  it("несколько периодов и строка без статьи", () => {
    const rows = [
      { category_id: 50, parent_id: null, cells: [{ plan: 100, fact: 30 }, { plan: 200, fact: 0 }] },
      { category_id: null, parent_id: null, cells: [{ plan: 999, fact: 0 }, { plan: 999, fact: 0 }] },
    ];
    const r = categoryRemainders(rows, 2, remOf, never);
    expect(r.byCategory[50]).toEqual([70, 200]);
    expect(r.section).toEqual([70, 200]);
  });
});

describe("isPlanBelowUsual — план заметно ниже того, что обычно уходит", () => {
  it("план меньше половины среднего — отметка (теннис: 3 000 при 17 483)", () => {
    expect(isPlanBelowUsual(3000, 17483, 3)).toBe(true);
  });
  it("план выше среднего или около него — без отметки", () => {
    expect(isPlanBelowUsual(9000, 1768, 3)).toBe(false);
    expect(isPlanBelowUsual(12000, 15000, 3)).toBe(false);
  });
  it("ровно половина — ещё без отметки", () => {
    expect(isPlanBelowUsual(5000, 10000, 3)).toBe(false);
  });
  it("план не задан — без отметки: иначе ей покрылись бы все пустые клетки", () => {
    expect(isPlanBelowUsual(0, 11555, 3)).toBe(false);
  });
  it("траты были в одном месяце из трёх — разовая покупка, не «обычно»", () => {
    expect(isPlanBelowUsual(1000, 7600, 1)).toBe(false);
    expect(isPlanBelowUsual(1000, 7600, 2)).toBe(true);
  });
  it("мелкие суммы не отмечаем: разница меньше 1 000 ₽", () => {
    expect(isPlanBelowUsual(200, 900, 3)).toBe(false);
  });
  it("нет среднего — без отметки; нет числа месяцев — считаем, что все три", () => {
    expect(isPlanBelowUsual(3000, null, 3)).toBe(false);
    expect(isPlanBelowUsual(3000, 17483, undefined)).toBe(true);
  });
});
