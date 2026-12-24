import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    rules: {
      // Имя с подчёркиванием (`_`, `_e`, `instanceId: _`) — осознанно
      // неиспользуемое: параметр нужен по сигнатуре, но не в теле.
      "@typescript-eslint/no-unused-vars": ["warn", {
        argsIgnorePattern: "^_",
        varsIgnorePattern: "^_",
        caughtErrorsIgnorePattern: "^_",
        destructuredArrayIgnorePattern: "^_",
      }],
      // React Compiler в сборке не включён (next.config без reactCompiler).
      // Правило лишь сообщает, что компилятор пропустил бы компонент, —
      // без компилятора это ни на что не влияет, а ручные useMemo нужны.
      "react-hooks/preserve-manual-memoization": "off",
    },
  },
  // Картинки с чужих и пользовательских адресов (карты Pokémon из внешнего
  // API, обложки Кинопоиска, загрузки и ссылки в списках) — обычный <img>:
  // next/image требует заранее известные домены и на незнакомом адресе
  // ломает страницу, а оптимизатор нагружал бы сервер ради 11 пользователей.
  {
    files: [
      "app/(app)/collection/[[]categoryId]/page.tsx",
      "app/(app)/lists/[[]id]/page.tsx",
      "app/(app)/media/page.tsx",
      "app/share/[[]slug]/page.tsx",
      "components/collection/ItemFormModal.tsx",
      "components/modals/MediaModal.tsx",
    ],
    rules: { "@next/next/no-img-element": "off" },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
]);

export default eslintConfig;
