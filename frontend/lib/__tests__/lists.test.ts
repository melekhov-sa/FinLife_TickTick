import { describe, expect, it } from "vitest";
import { getHolidayRU } from "@/lib/holidays";
import { sortWalletsByUsage } from "@/lib/walletOrder";
import type { WalletItem } from "@/types/api";

const w = (title: string, operations_count_90d?: number) =>
  ({ title, operations_count_90d }) as unknown as WalletItem;

describe("sortWalletsByUsage", () => {
  it("частые кошельки выше, равные — по алфавиту", () => {
    const sorted = sortWalletsByUsage([w("Наличные", 3), w("Сбер", 40), w("Альфа", 3), w("Т-Банк", 12)]);
    expect(sorted.map((x) => x.title)).toEqual(["Сбер", "Т-Банк", "Альфа", "Наличные"]);
  });
  it("счётчик undefined (старый кэш) — как ноль, порядок не случайный", () => {
    const sorted = sortWalletsByUsage([w("Б"), w("А", 0), w("В", 1)]);
    expect(sorted.map((x) => x.title)).toEqual(["В", "А", "Б"]);
  });
  it("исходный массив не меняется", () => {
    const src = [w("Б", 1), w("А", 2)];
    sortWalletsByUsage(src);
    expect(src.map((x) => x.title)).toEqual(["Б", "А"]);
  });
});

describe("getHolidayRU", () => {
  it("праздник по дате любого года", () => {
    expect(getHolidayRU("2027-05-09")?.name).toBe("День Победы");
    expect(getHolidayRU("2026-01-07")?.theme).toBe("christmas");
  });
  it("обычный день — null", () => {
    expect(getHolidayRU("2026-12-23")).toBeNull();
  });
});
