// TS-типы API из frontend/schemas/openapi.json (его пишет scripts/gen_api.py).
// Запуск: node scripts/gen-api-types.mjs (из frontend/). Свежесть результата
// проверяет lib/__tests__/apiContract.test.ts — тем же renderApiTypes.
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const SCHEMA = new URL("../schemas/openapi.json", import.meta.url);
const OUTPUT = new URL("../types/openapi.generated.ts", import.meta.url);

const HEADER = `/**
 * AUTO-GENERATED из schemas/openapi.json — не править руками.
 * Перегенерировать: python scripts/gen_api.py (в корне репозитория).
 * Короткие имена для кода — в types/contract.ts.
 */

`;

export async function renderApiTypes(schemaText = readFileSync(SCHEMA, "utf-8")) {
  const ast = await openapiTS(JSON.parse(schemaText), { alphabetize: false });
  return HEADER + astToString(ast);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  writeFileSync(OUTPUT, await renderApiTypes(), "utf-8");
}
