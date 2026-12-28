import { describe, expect, it } from "vitest";
import { planEntryOp, plannedOpInitialValues } from "../plannedOpExecute";

describe("plannedOpInitialValues — окно «Выполнить» из шаблона", () => {
  it("перевод в цель приходит с целями и кошельками", () => {
    expect(plannedOpInitialValues({
      kind: "TRANSFER", amount: 5000, wallet_id: 5, destination_wallet_id: 6,
      category_id: null, from_goal_id: null, to_goal_id: 71,
    })).toEqual({
      opType: "TRANSFER", amount: "5000", walletId: 5, fromWalletId: 5, toWalletId: 6,
      categoryId: undefined, fromGoalId: undefined, toGoalId: 71,
    });
  });

  it("сумма строкой (страница «Плановые») и без суммы", () => {
    expect(plannedOpInitialValues({ kind: "EXPENSE", amount: "1500.00" }).amount).toBe("1500.00");
    expect(plannedOpInitialValues({ kind: "EXPENSE", amount: null }).amount).toBeUndefined();
  });

  it("незнакомый вид — без типа, окно возьмёт свой", () => {
    expect(plannedOpInitialValues({ kind: "WHATEVER", amount: 1 }).opType).toBeUndefined();
  });
});

describe("planEntryOp — запись «Плана»", () => {
  it("берёт поля из meta и отбрасывает мусор", () => {
    expect(planEntryOp({
      op_kind: "TRANSFER", amount: 300, wallet_id: 1, destination_wallet_id: 2,
      category_id: "x", from_goal_id: 8, to_goal_id: null,
    })).toEqual({
      kind: "TRANSFER", amount: 300, wallet_id: 1, destination_wallet_id: 2,
      category_id: null, from_goal_id: 8, to_goal_id: null,
    });
  });
});
