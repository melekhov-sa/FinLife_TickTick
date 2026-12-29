import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// Страж: окна из меню «+» (задача, операция) приезжают вместе с оболочкой,
// а не отдельным файлом по сети. Ленивое окно, чей код ещё не догрузился,
// рисует пустоту: на iPhone клавиатура открывалась (её держит
// primeKeyboard), а окна не было — «нажимаю плюс, ничего не происходит»
// (29.12). Догрузка в простое после запуска не спасает: после каждой
// выкладки файл окна качается заново, и медленная сеть в этот момент
// оставляла кнопку немой.

const LAZY = readFileSync(join(__dirname, "..", "..", "components", "modals", "lazy.tsx"), "utf8");

describe("окна меню «+»", () => {
  it.each(["CreateTaskModal", "CreateOperationModal"])("%s — не ленивое", (name) => {
    expect(LAZY).not.toMatch(new RegExp(`export const ${name}\\s*=\\s*lazyComponent`));
    expect(LAZY).toMatch(new RegExp(`export \\{[^}]*\\b${name}\\b[^}]*\\} from "\\./${name}"`));
  });
});
