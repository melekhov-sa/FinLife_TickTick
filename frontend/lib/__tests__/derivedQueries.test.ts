import { afterEach, describe, expect, it, vi } from "vitest";
import { QueryClient } from "@tanstack/react-query";
import { AppQueryClient, derivedKeys } from "../derivedQueries";

const CAPITAL = ["capital-goal"];
const capitalState = (qc: QueryClient) => qc.getQueryState(CAPITAL);

afterEach(() => vi.restoreAllMocks());

describe("derivedKeys — что сбрасывать вслед за источником", () => {
  it("деньги тянут за собой капитал", () => {
    expect(derivedKeys(["wallets"])).toEqual([CAPITAL]);
    expect(derivedKeys(["transactions", { page: 2 }])).toEqual([CAPITAL]);
    expect(derivedKeys(["debts"])).toEqual([CAPITAL]);
    expect(derivedKeys(["collection-items"])).toEqual([CAPITAL]);
  });

  it("остальное капитал не трогает", () => {
    expect(derivedKeys(["tasks"])).toEqual([]);
    expect(derivedKeys(["dashboard"])).toEqual([]);
    expect(derivedKeys(CAPITAL)).toEqual([]);
    expect(derivedKeys(undefined)).toEqual([]);
  });
});

describe("AppQueryClient", () => {
  it("операция сбросила кошельки — капитал тоже устарел", async () => {
    const qc = new AppQueryClient();
    qc.setQueryData(CAPITAL, { current_capital: 100 });
    await qc.invalidateQueries({ queryKey: ["wallets"] });
    expect(capitalState(qc)?.isInvalidated).toBe(true);
  });

  it("и при второй операции подряд — тоже", async () => {
    const qc = new AppQueryClient();
    qc.setQueryData(CAPITAL, { current_capital: 100 });
    await qc.invalidateQueries({ queryKey: ["wallets"] });
    // Карточка перезапросила капитал, а кошельки так и остались «устаревшими».
    qc.setQueryData(CAPITAL, { current_capital: 90 });
    expect(capitalState(qc)?.isInvalidated).toBe(false);
    await qc.invalidateQueries({ queryKey: ["wallets"] });
    expect(capitalState(qc)?.isInvalidated).toBe(true);
  });

  it("пачка сбросов за раз — капитал сбрасывается один раз", async () => {
    const spy = vi.spyOn(QueryClient.prototype, "invalidateQueries");
    const qc = new AppQueryClient();
    qc.setQueryData(CAPITAL, { current_capital: 100 });
    void qc.invalidateQueries({ queryKey: ["dashboard"] });
    void qc.invalidateQueries({ queryKey: ["transactions"] });
    await qc.invalidateQueries({ queryKey: ["wallets"] });
    await Promise.resolve();
    const capitalCalls = spy.mock.calls.filter(([f]) => f?.queryKey?.[0] === "capital-goal");
    expect(capitalCalls).toHaveLength(1);
  });

  it("чужие ключи — без лишних сбросов", async () => {
    const spy = vi.spyOn(QueryClient.prototype, "invalidateQueries");
    const qc = new AppQueryClient();
    await qc.invalidateQueries({ queryKey: ["tasks"] });
    expect(spy).toHaveBeenCalledTimes(1);
  });
});
