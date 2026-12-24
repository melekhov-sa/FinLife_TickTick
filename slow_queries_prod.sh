#!/usr/bin/env bash
# Медленные запросы и таблицы без нужных индексов — сводка с прод-базы.
#
#   ./slow_queries_prod.sh           сводка
#   ./slow_queries_prod.sh --reset   обнулить статистику (после добавления
#                                    индексов — чтобы мерить заново)
#
# Что показывает:
#   1. Таблицы, которые база читает целиком (seq_scan) вместо индекса, —
#      кандидаты на индекс. Эта статистика копится с запуска базы.
#   2. Самые тяжёлые запросы: по общему времени и по среднему. Нужно
#      расширение pg_stat_statements (включено в docker-compose.prod.yml);
#      цифры появляются после того, как приложением попользовались, —
#      смотреть через 2–3 дня после деплоя.
#
# Вывод можно присылать как есть: в текстах запросов нет значений, только
# шаблоны ($1, $2…), — ни сумм, ни названий, ни почты.
set -euo pipefail

DB_CONTAINER="centricore_db"
PSQL=(docker exec -i "$DB_CONTAINER" psql -U finlife -d finlife -X -q -P pager=off)

"${PSQL[@]}" -c "CREATE EXTENSION IF NOT EXISTS pg_stat_statements;" >/dev/null 2>&1 || true

if [[ "${1:-}" == "--reset" ]]; then
  "${PSQL[@]}" -c "SELECT pg_stat_statements_reset();" >/dev/null
  "${PSQL[@]}" -c "SELECT pg_stat_reset();" >/dev/null
  echo "Статистика обнулена."
  exit 0
fi

echo "== Таблицы, которые читаются целиком (больше всего строк прочитано без индекса)"
"${PSQL[@]}" <<'SQL'
SELECT relname                         AS "таблица",
       n_live_tup                      AS "строк",
       seq_scan                        AS "полных чтений",
       seq_tup_read                    AS "строк прочитано",
       coalesce(idx_scan, 0)           AS "по индексу",
       pg_size_pretty(pg_total_relation_size(relid)) AS "размер"
FROM pg_stat_user_tables
WHERE seq_scan > 0
ORDER BY seq_tup_read DESC
LIMIT 15;
SQL

if ! "${PSQL[@]}" -c "SELECT 1 FROM pg_stat_statements LIMIT 1;" >/dev/null 2>&1; then
  echo
  echo "pg_stat_statements ещё не работает: база запущена без него."
  echo "Он включается деплоем (docker-compose.prod.yml) — после ./deploy_prod.sh"
  echo "подождать 2–3 дня обычного пользования и запустить скрипт снова."
  exit 0
fi

echo
echo "== Статистика запросов копится с:"
"${PSQL[@]}" -t -c "SELECT stats_reset FROM pg_stat_statements_info;"

echo "== Больше всего времени в сумме"
"${PSQL[@]}" <<'SQL'
SELECT round(total_exec_time)::bigint            AS "всего, мс",
       calls                                     AS "вызовов",
       round(mean_exec_time::numeric, 1)         AS "среднее, мс",
       round(max_exec_time::numeric)::bigint     AS "макс, мс",
       left(regexp_replace(query, '\s+', ' ', 'g'), 220) AS "запрос"
FROM pg_stat_statements
WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
ORDER BY total_exec_time DESC
LIMIT 20;
SQL

echo "== Самые медленные в среднем (не реже 5 вызовов)"
"${PSQL[@]}" <<'SQL'
SELECT round(mean_exec_time::numeric, 1)         AS "среднее, мс",
       calls                                     AS "вызовов",
       round(max_exec_time::numeric)::bigint     AS "макс, мс",
       left(regexp_replace(query, '\s+', ' ', 'g'), 220) AS "запрос"
FROM pg_stat_statements
WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
  AND calls >= 5
ORDER BY mean_exec_time DESC
LIMIT 15;
SQL
