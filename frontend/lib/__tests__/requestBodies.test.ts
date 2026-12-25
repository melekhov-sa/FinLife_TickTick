import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";

// Страж: поля в теле запроса должны быть в модели запроса на сервере.
// FastAPI (Pydantic) лишние поля молча отбрасывает и отвечает 200 — кнопка
// «работает», а ничего не меняется. Так было с отметкой задачи в дашборде
// поездки: PATCH /tasks/{id} получал { status }, которого в модели нет.
//
// Проверяются вызовы api.post/put/patch(путь, тело), где путь — строка или
// шаблон, а у ручки в schemas/openapi.json есть модель тела с полями. Тело —
// объектный литерал или переменная, объявленная литералом в том же файле
// (с её `x.поле = ...` до вызова): так на правке предмета коллекции уходили
// поля карточки покемона. Параметр функции и «...spread» не проверить.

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

const keyOf = (name: ts.PropertyName | undefined) =>
  name && (ts.isIdentifier(name) || ts.isStringLiteral(name)) ? name.text : null;

/** Поля тела, которых нет в модели запроса: «строка: МЕТОД путь «поле»». */
function unknownBodyFields(source: string, routes: Route[], fileName = "x.tsx"): string[] {
  const sf = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const found: string[] = [];

  // Переменные, объявленные объектным литералом, и их `x.поле = ...` / `x["поле"] = ...`.
  const decls: { name: string; pos: number; obj: ts.ObjectLiteralExpression }[] = [];
  const assigns: { name: string; key: string; pos: number }[] = [];
  const collect = (node: ts.Node) => {
    if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) && node.initializer) {
      let init: ts.Expression = node.initializer;
      while (ts.isAsExpression(init) || ts.isSatisfiesExpression(init) || ts.isParenthesizedExpression(init))
        init = init.expression;
      if (ts.isObjectLiteralExpression(init)) decls.push({ name: node.name.text, pos: node.getStart(sf), obj: init });
    }
    if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.EqualsToken) {
      const left = node.left;
      if (ts.isPropertyAccessExpression(left) && ts.isIdentifier(left.expression))
        assigns.push({ name: left.expression.text, key: left.name.text, pos: node.getStart(sf) });
      else if (ts.isElementAccessExpression(left) && ts.isIdentifier(left.expression) && ts.isStringLiteral(left.argumentExpression))
        assigns.push({ name: left.expression.text, key: left.argumentExpression.text, pos: node.getStart(sf) });
    }
    ts.forEachChild(node, collect);
  };
  collect(sf);

  /** Ключи тела: из литерала или из ближайшего объявления переменной выше вызова. */
  const bodyKeys = (body: ts.Expression, callPos: number): { key: string; node: ts.Node }[] | null => {
    const fromLiteral = (obj: ts.ObjectLiteralExpression) =>
      obj.properties.flatMap((p) => {
        const key = ts.isSpreadAssignment(p) ? null : keyOf(p.name);
        return key ? [{ key, node: p as ts.Node }] : [];
      });
    if (ts.isObjectLiteralExpression(body)) return fromLiteral(body);
    if (!ts.isIdentifier(body)) return null;
    const decl = decls.filter((d) => d.name === body.text && d.pos < callPos).pop();
    if (!decl) return null;
    const later = assigns.filter((a) => a.name === body.text && a.pos > decl.pos && a.pos < callPos);
    return [...fromLiteral(decl.obj), ...later.map((a) => ({ key: a.key, node: body as ts.Node }))];
  };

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
      const method = node.expression.name.text.toUpperCase();
      const route = url ? routes.find((r) => r.method === method && r.re.test(url!.split("?")[0])) : undefined;
      for (const { key, node: at } of (route && bodyKeys(body, node.getStart(sf))) || []) {
        if (!route!.fields.has(key)) {
          const line = sf.getLineAndCharacterOfPosition(at.getStart(sf)).line + 1;
          found.push(`${line}: ${method} ${route!.path} «${key}»`);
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

  it("тело из переменной: поля литерала и присвоенные до вызова", () => {
    const src = [
      `const payload: Record<string, unknown> = { title: t };`,
      `payload.status = "DONE";`,
      "api.patch(`/api/v2/tasks/${id}`, payload);",
      `payload.after = 1;`,
    ].join("\n");
    expect(unknownBodyFields(src, sample)).toEqual(["3: PATCH /api/v2/tasks/{task_id} «status»"]);
    expect(unknownBodyFields("function f(data: X) { api.patch(`/api/v2/tasks/${id}`, data); }", sample)).toEqual([]);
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
