import { describe, expect, it } from "vitest";
import { MONEY_TABS, moneyTabFor } from "../moneyTabs";

describe("moneyTabFor", () => {
  it("находит вкладку по началу адреса", () => {
    expect(moneyTabFor("/wallets")).toBe("/wallets");
    expect(moneyTabFor("/categories")).toBe("/categories");
    expect(moneyTabFor("/goals/12")).toBe("/goals");
    expect(moneyTabFor("/savings")).toBe("/savings");
  });

  it("по умолчанию — «Операции»", () => {
    expect(moneyTabFor("/money")).toBe("/money");
    expect(moneyTabFor("/money?wallet=3")).toBe("/money");
    expect(moneyTabFor(null)).toBe("/money");
    expect(moneyTabFor("/plan")).toBe("/money");
  });
});

describe("MONEY_TABS", () => {
  it("у каждой вкладки свой адрес, «Накопления» на месте", () => {
    const ids = MONEY_TABS.map((t) => t.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids).toContain("/savings");
  });
});
