import { describe, expect, it } from "vitest";
import {
  halfOf,
  halvesSummary,
  halvesTargetIndex,
  inheritedRule,
  otherPart,
  partForSave,
  rowPartSums,
  ruleFirst,
  splitCell,
} from "../budgetHalves";

type Cell = { plan: number; fact: number; plan_part1?: number | null };
type Row = { category_id: number | null; parent_id: number | null; cells: Cell[] };

const row = (id: number, cell: Cell, parent: number | null = null): Row => ({
  category_id: id,
  parent_id: parent,
  cells: [cell],
});

describe("splitCell — факт по частям по порядку", () => {
  it("не разбита — null", () => {
    expect(splitCell({ plan: 20000, fact: 0, plan_part1: null })).toBeNull();
    expect(splitCell({ plan: 20000, fact: 0 })).toBeNull();
    expect(splitCell(undefined)).toBeNull();
  });

  it("перерасход 1-й части уходит во 2-ю", () => {
    // Подарки: 5 000 + 0, потрачено 9 000
    expect(splitCell({ plan: 5000, fact: 9000, plan_part1: 5000 })).toEqual({
      p1: 5000, f1: 5000, o1: 0, p2: 0, f2: 4000, o2: -4000,
    });
  });

  it("пока факт меньше 1-й части, 2-я не тронута", () => {
    expect(splitCell({ plan: 20000, fact: 3000, plan_part1: 5000 })).toEqual({
      p1: 5000, f1: 3000, o1: 2000, p2: 15000, f2: 0, o2: 15000,
    });
  });

  it("1-я часть больше плана — урезается до плана", () => {
    expect(splitCell({ plan: 8000, fact: 0, plan_part1: 10000 })).toMatchObject({ p1: 8000, p2: 0 });
  });

  it("ноль в 1-й — всё во 2-й, факт тоже", () => {
    expect(splitCell({ plan: 8000, fact: 1000, plan_part1: 0 })).toEqual({
      p1: 0, f1: 0, o1: 0, p2: 8000, f2: 1000, o2: 7000,
    });
  });

  it("копейки не теряются", () => {
    expect(splitCell({ plan: 100.5, fact: 0, plan_part1: 50.25 })).toMatchObject({ p1: 50.25, p2: 50.25 });
  });
});

describe("rowPartSums — строка и группа", () => {
  it("не разбитая статья целиком в «не разбито»", () => {
    const food = row(3, { plan: 30000, fact: 12000 });
    expect(rowPartSums(food, [food], 0)).toMatchObject({
      p1: 0, p2: 0, unsplitPlan: 30000, unsplitFact: 12000, splitCount: 0,
    });
  });

  it("группа = подстатьи + собственный план группы как не разбитый", () => {
    const home = row(4, { plan: 12000, fact: 1700 });
    const utilities = row(5, { plan: 6000, fact: 1000, plan_part1: 6000 }, 4);
    const repair = row(6, { plan: 4000, fact: 500 }, 4);
    const rows = [home, utilities, repair];
    expect(rowPartSums(home, rows, 0)).toEqual({
      p1: 6000, f1: 1000, o1: 5000, p2: 0, f2: 0, o2: 0, o2Left: 0,
      unsplitPlan: 6000, unsplitFact: 700, splitCount: 1,
    });
    expect(rowPartSums(utilities, rows, 0)).toMatchObject({ p1: 6000, unsplitPlan: 0, splitCount: 1 });
  });
});

describe("halvesSummary — «Свободно» по частям", () => {
  const salary = row(1, { plan: 80000, fact: 40000, plan_part1: 40000 });
  const rent = row(10, { plan: 35000, fact: 35000, plan_part1: 35000 });
  const subs = row(11, { plan: 8000, fact: 0, plan_part1: 0 });
  const food = row(12, { plan: 30000, fact: 5000 });

  it("остаток 1-й части переходит во 2-ю; не разбитое не входит", () => {
    const gifts = row(13, { plan: 5000, fact: 3000, plan_part1: 5000 });
    const s = halvesSummary([salary], [rent, subs, food, gifts], 0, () => false);
    expect(s.free1).toBe(0); // 40 000 − 35 000 − 5 000
    expect(s.free2).toBe(32000); // 0 + 40 000 − 8 000
    expect(s.expense.unsplitPlan).toBe(30000);
    expect(s.income.unsplitPlan).toBe(0);
  });

  it("потратил на подарки больше — на подписки не хватает", () => {
    const gifts = row(13, { plan: 5000, fact: 45000, plan_part1: 5000 });
    const s = halvesSummary([salary], [rent, subs, food, gifts], 0, () => false);
    expect(s.free1).toBe(0);
    expect(s.free2).toBe(-8000); // 40 000 − 8 000 − перерасход 40 000
  });

  it("закрытая статья — по факту, без остатка плана", () => {
    const taxi = row(14, { plan: 10000, fact: 3000, plan_part1: 0 });
    const open = halvesSummary([salary], [taxi], 0, () => false);
    const closed = halvesSummary([salary], [taxi], 0, (id) => id === 14);
    expect(open.free2).toBe(40000 + 40000 - 10000);
    expect(closed.free2).toBe(40000 + 40000 - 3000);
  });

  it("Ост 2-й части раздела — без минусов", () => {
    const over = row(20, { plan: 1000, fact: 3000, plan_part1: 1000 }); // o2 = −2000
    const left = row(21, { plan: 5000, fact: 0, plan_part1: 0 }); // o2 = 5000
    const s = halvesSummary([], [over, left], 0, () => false);
    expect(s.expense.o2).toBe(3000);
    expect(s.expense.o2Left).toBe(5000);
  });

  it("итоги раздела не задваивают группу и подстатьи", () => {
    const home = row(4, { plan: 6000, fact: 0 });
    const utilities = row(5, { plan: 6000, fact: 0, plan_part1: 2000 }, 4);
    const s = halvesSummary([], [home, utilities], 0, () => false);
    expect(s.expense).toMatchObject({ p1: 2000, p2: 4000, unsplitPlan: 0, splitCount: 1 });
    expect(s.free1).toBe(-2000);
    expect(s.free2).toBe(-6000);
  });

  it("доход сверх плана 2-й части добавляет «Свободно»", () => {
    const bonus = row(2, { plan: 10000, fact: 25000, plan_part1: 10000 });
    const s = halvesSummary([bonus], [], 0, () => false);
    expect(s.free1).toBe(10000);
    expect(s.free2).toBe(25000);
  });
});

describe("halvesTargetIndex — какой месяц делится", () => {
  const now = new Date(2026, 11, 28);
  const p = (year: number, month: number) => ({ year, month });

  it("кнопка выключена — ничего", () => {
    expect(halvesTargetIndex([p(2026, 12)], false, now)).toBe(-1);
  });

  it("один месяц на экране — он, даже прошлый или будущий", () => {
    expect(halvesTargetIndex([p(2026, 3)], true, now)).toBe(0);
    expect(halvesTargetIndex([p(2027, 2)], true, now)).toBe(0);
  });

  it("несколько месяцев — только текущий", () => {
    expect(halvesTargetIndex([p(2026, 11), p(2026, 12), p(2027, 1)], true, now)).toBe(1);
  });

  it("текущего нет на экране — ничего", () => {
    expect(halvesTargetIndex([p(2027, 1), p(2027, 2)], true, now)).toBe(-1);
  });
});

describe("окно разбивки", () => {
  it("вторая часть получает остаток месяца", () => {
    expect(otherPart(20000, 5000)).toBe(15000);
    expect(otherPart(20000, 25000)).toBe(0);
    expect(otherPart(20000, -5)).toBe(20000);
    expect(otherPart(100.5, 50.25)).toBe(50.25);
  });

  it("поровну — до рубля, лишний рубль в 1-ю", () => {
    expect(halfOf(20000)).toBe(10000);
    expect(halfOf(15001)).toBe(7501);
    expect(otherPart(15001, halfOf(15001))).toBe(7500);
  });
});

describe("часть месяца по умолчанию у статьи", () => {
  it("1-я часть по правилу: весь план, ноль или пополам", () => {
    expect(ruleFirst(20000, "FIRST")).toBe(20000);
    expect(ruleFirst(20000, "SECOND")).toBe(0);
    expect(ruleFirst(1001, "EQUAL")).toBe(501);
    expect(ruleFirst(-50, "FIRST")).toBe(0);
  });

  it("сохраняем разбивку руками, только если она не совпадает с правилом", () => {
    expect(partForSave(20000, 10000, "EQUAL")).toBeNull();
    expect(partForSave(20000, 20000, "FIRST")).toBeNull();
    expect(partForSave(20000, 0, "SECOND")).toBeNull();
    expect(partForSave(20000, 5000, "EQUAL")).toBe(5000);
    expect(partForSave(20000, 10000, null)).toBe(10000);
  });

  it("унаследованная настройка — только когда своей нет", () => {
    expect(inheritedRule(null, "SECOND")).toBe("SECOND");
    expect(inheritedRule("FIRST", "FIRST")).toBeNull();
    expect(inheritedRule(null, null)).toBeNull();
  });
});
