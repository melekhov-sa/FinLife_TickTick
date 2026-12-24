import { describe, expect, it } from "vitest";
import {
  axisWidth, bucketTitle, changeTone, compareLabel, extremeIndexes, goalPlacement, labelAnchor, niceTicks, splitOffset, formatPct, formatPp, formatRub, formatRubShort, heatmapWeeks, rubAxisFormatter,
  byMonth, longDate, monthYear, parseAmount, parseISODate, pctChange, plural, progressBar, shortDate,
} from "@/lib/stats";

// Неразрывные пробелы и типографский минус — для сравнения сводим к обычным.
const plain = (s: string) => s.replace(/\u00a0/g, " ").replace(/\u2212/g, "-");

describe("formatRub", () => {
  it("разряды, рубли, минус", () => {
    expect(plain(formatRub(1050))).toBe("1 050 ₽");
    expect(plain(formatRub(-1050.4))).toBe("-1 050 ₽");
    expect(plain(formatRub(0, { sign: true }))).toBe("0 ₽");
  });
  it("плюс — только по просьбе", () => {
    expect(plain(formatRub(120, { sign: true }))).toBe("+120 ₽");
    expect(plain(formatRub(120))).toBe("120 ₽");
  });
  it("минус типографский, не дефис", () => {
    expect(formatRub(-5)).toContain("\u2212");
  });
});

describe("rubAxisFormatter — подписи оси не повторяются", () => {
  it("добавляет знак после запятой, когда соседние деления слились", () => {
    const ticks = [850_000, 900_000, 950_000, 1_000_000, 1_050_000, 1_100_000];
    const f = rubAxisFormatter(ticks);
    expect(ticks.map((t) => plain(f(t)))).toEqual(["850 тыс", "900 тыс", "950 тыс", "1 млн", "1,05 млн", "1,1 млн"]);
  });
  it("круглые деления оставляет короткими", () => {
    const f = rubAxisFormatter([0, 2_500, 5_000, 7_500, 10_000]);
    expect(plain(f(7_500))).toBe("7,5 тыс");
    expect(plain(f(10_000))).toBe("10 тыс");
  });
  it("12,5 тыс не превращается в 13 тыс рядом с 12 тыс", () => {
    const f = rubAxisFormatter([10_000, 12_500, 15_000, 17_500, 20_000]);
    expect(plain(f(12_500))).toBe("12,5 тыс");
  });
});

describe("formatRubShort — подписи осей", () => {
  it("тысячи и миллионы", () => {
    expect(plain(formatRubShort(12_400))).toBe("12 тыс");
    expect(plain(formatRubShort(1_250_000))).toBe("1,3 млн");
    expect(plain(formatRubShort(-800))).toBe("-800");
  });
  it("дробные тысячи не округляются в неправду: 2 500 — это 2,5 тыс, не 3", () => {
    expect(plain(formatRubShort(2_500))).toBe("2,5 тыс");
    expect(plain(formatRubShort(7_500))).toBe("7,5 тыс");
    expect(plain(formatRubShort(10_000))).toBe("10 тыс");
    expect(plain(formatRubShort(1_100_000))).toBe("1,1 млн");
  });
});

describe("formatPct / formatPp", () => {
  it("пример из постановки: −1000 → −1050 при цели 500 — это −3,3 %", () => {
    expect(plain(formatPct(-3.33))).toBe("-3,3 %");
    expect(plain(formatPct(6.67, { sign: true }))).toBe("+6,7 %");
  });
  it("целые — без «,0»", () => {
    expect(plain(formatPct(50))).toBe("50 %");
    expect(plain(formatPct(-0.04))).toBe("0 %");
  });
  it("пункты прогресса", () => {
    expect(plain(formatPp(1))).toBe("+1 п.п.");
    expect(plain(formatPp(-0.25))).toBe("-0,3 п.п.");
    expect(plain(formatPp(0.01))).toBe("0 п.п.");
  });
});

describe("pctChange / changeTone", () => {
  it("не с чем сравнивать — null и нейтрально", () => {
    expect(pctChange(100, 0)).toBeNull();
    expect(changeTone(null, "up")).toBe("neutral");
  });
  it("расходы вниз — хорошо, доходы вниз — плохо", () => {
    const ch = pctChange(1500, 3000);
    expect(ch).toBe(-50);
    expect(changeTone(ch, "down")).toBe("good");
    expect(changeTone(ch, "up")).toBe("bad");
  });
  it("мелочь в пределах порога — нейтрально", () => {
    expect(changeTone(2, "up", 3)).toBe("neutral");
  });
  it("от отрицательной базы знак считается от модуля", () => {
    // Было −1000, стало −900: рост на 10 %
    expect(pctChange(-900, -1000)).toBe(10);
  });
});

describe("progressBar", () => {
  it("ниже старта — пустая полоса и отметка минуса", () => {
    expect(progressBar(-3.3)).toEqual({ width: 0, negative: true });
  });
  it("перевыполнение обрезается до 100", () => {
    expect(progressBar(120)).toEqual({ width: 100, negative: false });
    expect(progressBar(null)).toEqual({ width: 0, negative: false });
  });
});

describe("даты и слова", () => {
  it("подписи дат", () => {
    expect(plain(shortDate("2026-12-14"))).toBe("14 дек");
    expect(plain(longDate("2027-01-10"))).toBe("10 января");
    expect(monthYear("2027-03-01")).toBe("март 2027");
    expect(byMonth("2027-05-02")).toBe("к\u00a0маю 2027");
  });
  it("множественное число", () => {
    expect(plural(1, "день", "дня", "дней")).toBe("день");
    expect(plural(3, "день", "дня", "дней")).toBe("дня");
    expect(plural(11, "день", "дня", "дней")).toBe("дней");
    expect(plural(22, "день", "дня", "дней")).toBe("дня");
  });
});

describe("подписи столбиков и календарь", () => {
  it("день, неделя квартала, месяц года", () => {
    expect(plain(bucketTitle("month", "2026-12-05", "2026-12-05"))).toBe("5 декабря");
    expect(plain(bucketTitle("quarter", "2026-12-07", "2026-12-13"))).toBe("7–13 дек");
    expect(plain(bucketTitle("quarter", "2026-11-30", "2026-12-06"))).toBe("30 ноя – 6 дек");
    expect(bucketTitle("year", "2026-03-01", "2026-03-31")).toBe("март 2026");
  });
  it("дата из ISO — локальная полночь, без сдвига пояса", () => {
    const d = parseISODate("2026-12-01");
    expect([d.getFullYear(), d.getMonth(), d.getDate(), d.getHours()]).toEqual([2026, 11, 1, 0]);
  });
  it("число недель календаря", () => {
    // Декабрь 2026: начинается во вторник, 31 день → 5 столбцов
    expect(heatmapWeeks("2026-12-01", "2026-12-31")).toBe(5);
    // Март 2027: с понедельника, 31 день → 5
    expect(heatmapWeeks("2027-03-01", "2027-03-31")).toBe(5);
    // Август 2027: с воскресенья → 6
    expect(heatmapWeeks("2027-08-01", "2027-08-31")).toBe(6);
  });
});

describe("parseAmount — сумма цели", () => {
  it("разряды, запятая, рубль", () => {
    expect(parseAmount("1 000 000")).toBe(1_000_000);
    expect(parseAmount("1\u00a0500,50 ₽")).toBe(1500.5);
  });
  it("минус любой: дефис, типографский, тире", () => {
    expect(parseAmount("-1000")).toBe(-1000);
    expect(parseAmount("\u2212100 000")).toBe(-100_000);
    expect(parseAmount("\u2013 300")).toBe(-300);
  });
  it("мусор и пусто — null", () => {
    expect(parseAmount("")).toBeNull();
    expect(parseAmount("abc")).toBeNull();
    expect(parseAmount("1-2")).toBeNull();
  });
});

describe("оси графиков", () => {
  it("круглые деления вместо 847 тыс / 907 тыс", () => {
    expect(niceTicks(847_000, 1_097_000)).toEqual([800_000, 900_000, 1_000_000, 1_100_000]);
    expect(niceTicks(0, 9_000)).toEqual([0, 2_500, 5_000, 7_500, 10_000]);
  });
  it("счётчики — целым шагом", () => {
    expect(niceTicks(0, 1, 4, true)).toEqual([0, 1]);
    expect(niceTicks(0, 3, 4, true)).toEqual([0, 1, 2, 3]);
  });
  it("ровная линия и отрицательные значения", () => {
    expect(niceTicks(0, 0, 4, true)).toEqual([0, 1]);
    const t = niceTicks(-1050, -900);
    expect(t[0]).toBeLessThanOrEqual(-1050);
    expect(t[t.length - 1]).toBeGreaterThanOrEqual(-900);
  });
  it("ширина оси растёт с длиной подписи", () => {
    expect(axisWidth(["1,1 млн"])).toBeGreaterThan(axisWidth(["4"]));
    expect(axisWidth([])).toBe(24);
  });
});

describe("compareLabel — с чем сравниваем", () => {
  const base = { prev_label: "Ноябрь 2026", end: "2026-12-31" };
  it("текущий месяц — тот же срок прошлого", () => {
    expect(plain(compareLabel({ ...base, is_current: true, to: "2026-12-24", prev_start: "2026-11-01", prev_to: "2026-11-24" })))
      .toBe("Сравнение с тем же сроком: 1–24 ноября 2026");
  });
  it("неделя через границу месяцев", () => {
    expect(plain(compareLabel({ ...base, is_current: true, to: "2026-12-02", prev_start: "2026-11-23", prev_to: "2026-11-25" })))
      .toBe("Сравнение с тем же сроком: 23–25 ноября 2026");
    expect(plain(compareLabel({ ...base, is_current: true, to: "2026-12-02", prev_start: "2026-11-30", prev_to: "2026-12-02" })))
      .toBe("Сравнение с тем же сроком: 30 ноября – 2 декабря 2026");
  });
  it("прошлый период — целиком", () => {
    expect(compareLabel({ ...base, is_current: false, to: "2026-11-30", prev_start: "2026-10-01", prev_to: "2026-10-31" }))
      .toBe("Сравнение: ноябрь 2026");
  });
});

describe("goalPlacement — линия цели на графике капитала", () => {
  it("цель среди значений — рисуем", () => {
    expect(goalPlacement([-35000, 35000, -31000], 1000)).toBe("in");
  });
  it("рядом с краем (не дальше размаха) — рисуем, график растянется", () => {
    expect(goalPlacement([-32000, -29000], -27000)).toBe("in");
    expect(goalPlacement([-32000, -29000], -35000)).toBe("in");
  });
  it("далеко — не рисуем, иначе линия капитала сплющится в полоску", () => {
    expect(goalPlacement([-32000, -29000], 1000)).toBe("above");
    expect(goalPlacement([100000, 120000], 10000)).toBe("below");
  });
  it("ровная линия: запас — 5 % от значения", () => {
    expect(goalPlacement([30000, 30000], 31000)).toBe("in");
    expect(goalPlacement([30000, 30000], 1000)).toBe("below");
  });
  it("нет точек — нечего показывать", () => {
    expect(goalPlacement([], 1000)).toBeNull();
  });
});

describe("splitOffset — где линия меняет цвет на уровне цели", () => {
  it("доля высоты от верха", () => {
    expect(splitOffset(100, 0, 75)).toBe(0.25);
    expect(splitOffset(35000, -35000, 0)).toBe(0.5);
  });
  it("цель за краем — один цвет на всю линию", () => {
    expect(splitOffset(100, 0, 500)).toBe(0); // всё ниже цели
    expect(splitOffset(100, 0, -500)).toBe(1); // всё выше цели
  });
  it("ровная линия: выше или на уровне цели — 1, ниже — 0", () => {
    expect(splitOffset(50, 50, 50)).toBe(1);
    expect(splitOffset(50, 50, 60)).toBe(0);
  });
});

describe("extremeIndexes — максимум и минимум на графике", () => {
  it("первое вхождение каждого", () => {
    expect(extremeIndexes([5, 9, 1, 9, 1])).toEqual({ max: 1, min: 2 });
  });
  it("ровная линия или одна точка — отмечать нечего", () => {
    expect(extremeIndexes([3, 3, 3])).toBeNull();
    expect(extremeIndexes([3])).toBeNull();
    expect(extremeIndexes([])).toBeNull();
  });
});

describe("labelAnchor — подпись не вылезает за край", () => {
  it("у левого края — вправо, у правого — влево, иначе по центру", () => {
    expect(labelAnchor(0, 91)).toBe("start");
    expect(labelAnchor(90, 91)).toBe("end");
    expect(labelAnchor(45, 91)).toBe("middle");
  });
});
