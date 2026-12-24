import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { renderApiTypes } from "../../scripts/gen-api-types.mjs";

// Страж контракта: TS-типы API должны совпадать с тем, что генератор
// выдаёт из schemas/openapi.json. Не совпали — запустите
// `python scripts/gen_api.py` в корне репозитория и закоммитьте.
describe("types/openapi.generated.ts", () => {
  it("свежий — собран из текущего schemas/openapi.json", async () => {
    const expected = await renderApiTypes();
    const actual = readFileSync(new URL("../../types/openapi.generated.ts", import.meta.url), "utf-8")
      .replace(/\r\n/g, "\n");
    // Без toEqual: при расхождении diff на 16 тысяч строк бесполезен.
    expect(actual === expected, "types/openapi.generated.ts устарел: python scripts/gen_api.py").toBe(true);
  }, 30_000);
});
