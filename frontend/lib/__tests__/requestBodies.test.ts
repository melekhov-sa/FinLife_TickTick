import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";

// Страж: поля в теле запроса должны быть в модели запроса на сервере.
// FastAPI (Pydantic) лишние поля молча отбрасывает и отвечает 200 — кнопка
// «работает», а ничего не меняется. Так было с отметкой задачи в дашборде
// поездки: PATCH /tasks/{id} получал { status }, которого в модели нет.
//
// Проверяются вызовы api.post/put/patch(путь, { ...литерал... }), где путь —
// строка или шаблон, а у ручки в schemas/openapi.json есть модель тела с
// полями. Тело из переменной и «...spread» не проверить — пропускаются.

const ROOT = join(__dirname, "..", "..");
const DIRS = ["app", "components", "hooks", "lib"];

type Spec = {
  paths: Record<string, Record<string, { requestBody?: { content?: Record<string, { schema?: Schema }> } }>>;
  components: { schemas: Record<string, Schema> };
};
type Schema = { $ref?: string; properties?: Record<string, unknown>; anyOf?: Schema[] };

function bodyFieldsByRoute(spec: Spec) {
  const deref = (s: Schema | undefined): Schema | undefined => {
    while (s?.$ref) s = spec.components.schemas[s.$ref.split("/").pop()!];
    return s;
  };
  const routes: { method: string; path: string; re: RegExp; fields: Set<string> }[] = [];
  for (const [path, ops] of Object.entries(spec.paths)) {
    for (const [method, op] of Object.entries(ops)) {
      let schema = deref(op.requestBody?.content?.["application/json"]?.schema);
      if (schema?.anyOf) schema = deref(schema.anyOf.find((s) => deref(s)?.properties));
      if (!schema?.properties) continue;
      routes.push({
        method: method.toUpperCase(),
        path,
        re: new RegExp("^" + path.replace(/\{[^}]+\}/g, "[^/]+") + "$"),
        fields: new Set(Object.keys(schema.properties)),
      });
    }
  }
  return routes;
}

type Route = ReturnType<typeof bodyFieldsByRoute>[number];

/** Поля литерала тела, которых нет в модели запроса: «строка: МЕТОД путь поле». */
function unknownBodyFields(source: string, routes: Route[], fileName = "x.tsx"): string[] {
  const sf = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const found: string[] = [];
  const visit = (node: ts.Node) => {
    if (
      ts.isCallExpression(node) &&
      ts.isPropertyAccessExpression(node.expression) &&
      node.expression.expression.getText(sf) === "api" &&
      ["post", "put", "patch"].includes(node.expression.name.text) &&
      node.arguments.length >= 2
    ) {
      const [urlArg, body] = node.arguments;
      let url: string | null = null;
      if (ts.isStringLiteral(urlArg) || ts.isNoSubstitutionTemplateLiteral(urlArg)) url = urlArg.text;
      else if (ts.isTemplateExpression(urlArg))
        url = urlArg.head.text + urlArg.templateSpans.map((s) => "X" + s.literal.text).join("");
      if (url && ts.isObjectLiteralExpression(body)) {
        const method = node.expression.name.text.toUpperCase();
        const route = routes.find((r) => r.method === method && r.re.test(url!.split("?")[0]));
        for (const prop of route ? body.properties : []) {
          if (ts.isSpreadAssignment(prop) || !prop.name) continue;
          const key = ts.isIdentifier(prop.name) || ts.isStringLiteral(prop.name) ? prop.name.text : null;
          if (key && !route!.fields.has(key)) {
            const line = sf.getLineAndCharacterOfPosition(prop.getStart(sf)).line + 1;
            found.push(`${line}: ${method} ${route!.path} «${key}»`);
          }
        }
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return found;
}

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "__tests__" ? [] : sourceFiles(path);
    return /\.tsx?$/.test(name) ? [path] : [];
  });
}

describe("поля тела запроса есть в модели сервера", () => {
  const sample = bodyFieldsByRoute({
    paths: {
      "/api/v2/tasks/{task_id}": {
        patch: { requestBody: { content: { "application/json": { schema: { $ref: "#/components/schemas/U" } } } } },
      },
    },
    components: { schemas: { U: { properties: { title: {}, note: {} } } } },
  });

  it("эвристика ловит лишнее поле и пропускает spread, переменную и чужой путь", () => {
    expect(unknownBodyFields("api.patch(`/api/v2/tasks/${id}`, { status });", sample)).toEqual([
      "1: PATCH /api/v2/tasks/{task_id} «status»",
    ]);
    expect(unknownBodyFields(`api.patch("/api/v2/tasks/5", { title, note: "x" });`, sample)).toEqual([]);
    expect(unknownBodyFields("api.patch(`/api/v2/tasks/${id}`, { ...rest, title });", sample)).toEqual([]);
    expect(unknownBodyFields("api.patch(`/api/v2/tasks/${id}`, body);", sample)).toEqual([]);
    expect(unknownBodyFields(`api.post("/api/v2/other", { status: 1 });`, sample)).toEqual([]);
  });

  it("фронт не шлёт полей, которые сервер молча отбросит", () => {
    const spec = JSON.parse(readFileSync(join(ROOT, "schemas", "openapi.json"), "utf8")) as Spec;
    const routes = bodyFieldsByRoute(spec);
    const offenders = DIRS.flatMap((d) => sourceFiles(join(ROOT, d))).flatMap((file) =>
      unknownBodyFields(readFileSync(file, "utf8"), routes, file).map((hit) => `${relative(ROOT, file)}:${hit}`),
    );
    expect(offenders).toEqual([]);
  }, 30_000);
});
