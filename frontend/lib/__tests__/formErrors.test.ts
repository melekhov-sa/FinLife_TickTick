import { describe, expect, it } from "vitest";
import { z } from "zod";
import { errorMessage, mergeErrors, parseBackendErrors, validateWithSchema } from "@/lib/formErrors";

describe("parseBackendErrors", () => {
  it("422 от FastAPI — ошибки по полям (последний элемент loc)", () => {
    const data = { detail: [{ loc: ["body", "amount"], msg: "Сумма больше нуля" }] };
    expect(parseBackendErrors(422, data)).toEqual({ fieldErrors: { amount: "Сумма больше нуля" } });
  });
  it("422 без полей — текст первой ошибки", () => {
    expect(parseBackendErrors(422, { detail: [{ msg: "Плохо" }] })).toEqual({ message: "Плохо" });
  });
  it("обычная ошибка { detail: '...' }", () => {
    expect(parseBackendErrors(400, { detail: "Регистрация закрыта" })).toEqual({ message: "Регистрация закрыта" });
  });
  it("непонятный ответ — общий текст", () => {
    expect(parseBackendErrors(500, null)).toEqual({ message: "Произошла ошибка" });
  });
});

describe("errorMessage — текст для пользователя из ошибки api-клиента", () => {
  it("detail из тела ответа", () => {
    expect(errorMessage(new Error('API error 400: {"detail":"Нет такого кошелька"}'), "Не удалось"))
      .toBe("Нет такого кошелька");
  });
  it("422 — поля перечислены, а не «не удалось»", () => {
    const body = JSON.stringify({ detail: [{ loc: ["body", "title"], msg: "Пусто" }] });
    expect(errorMessage(new Error(`API error 422: ${body}`), "Не удалось")).toBe("title: Пусто");
  });
  it("ответ не в JSON — код и начало тела", () => {
    expect(errorMessage(new Error("API error 502: Bad Gateway"), "Не удалось"))
      .toBe("Ошибка сервера (502). Bad Gateway");
    expect(errorMessage(new Error("API error 404: <html>"), "Не удалось")).toBe("Не удалось (404). <html>");
  });
  it("не ошибка api — её текст или запасной", () => {
    expect(errorMessage(new Error("Сеть недоступна"), "Не удалось")).toBe("Сеть недоступна");
    expect(errorMessage("строка", "Не удалось")).toBe("Не удалось");
  });
});

describe("validateWithSchema / mergeErrors", () => {
  const schema = z.object({ title: z.string().min(1, "Введите название"), amount: z.number() });

  it("валидные данные — пусто", () => {
    expect(validateWithSchema(schema, { title: "Чай", amount: 1 })).toEqual({});
  });
  it("по первой ошибке на поле", () => {
    const errs = validateWithSchema(schema, { title: "", amount: "x" });
    expect(errs.title).toBe("Введите название");
    expect(errs.amount).toBeTruthy();
  });
  it("бизнес-правило перекрывает ошибку схемы", () => {
    expect(mergeErrors({ amount: "Число" }, { amount: "Не больше остатка" })).toEqual({ amount: "Не больше остатка" });
  });
});
