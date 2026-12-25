#!/usr/bin/env bash
# Восстановление прод-БД FinLife/Centricore из бэкапа (.sql или .sql.gz).
# ВНИМАНИЕ: перезаписывает содержимое БД (DROP SCHEMA public).
#
#   ./restore_prod_db.sh backups/prod_YYYYmmdd-HHMMSS.sql.gz
#
# Перед тем как стереть базу, скрипт снимает страховочный дамп текущей —
# backups/prerestore_*.sql.gz: взяли не тот файл — им же можно вернуть всё
# как было. Если база испорчена так, что дамп не снимается:
#   SKIP_SAFETY_DUMP=1 ./restore_prod_db.sh <файл>
#
# На время заливки бэкенд (app) остановлен, чтобы ничего не писал в базу.
# После — запускается: при старте он сам догонит миграции, если дамп старее кода.
set -euo pipefail

PROJECT_DIR="/opt/centricore"
COMPOSE=(docker compose -f docker-compose.prod.yml)

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <backup файл: .sql | .sql.gz>"
  exit 1
fi
[[ -f "$1" ]] || { echo "Файл не найден: $1"; exit 1; }
SRC="$(realpath "$1")"   # ниже cd в папку проекта — относительный путь сломался бы

cd "$PROJECT_DIR"

# Битый архив заметить до того, как база стёрта, а не после.
if [[ "$SRC" == *.gz ]]; then
  gunzip -t "$SRC" || { echo "Архив повреждён: $SRC — базу не трогаю"; exit 1; }
fi

# Поток SQL в stdout (распаковка, если .gz)
decode() {
  case "$SRC" in
    *.gz) gunzip -c "$SRC" ;;
    *)    cat "$SRC" ;;
  esac
}

echo "==> Restore from: $SRC"
echo "==> Это перезапишет БД. Ctrl-C чтобы отменить."; sleep 5

SAFETY=""
if [[ "${SKIP_SAFETY_DUMP:-0}" != "1" ]]; then
  mkdir -p "$PROJECT_DIR/backups"
  SAFETY="$PROJECT_DIR/backups/prerestore_$(date +%Y%m%d-%H%M%S).sql.gz"
  echo "==> Страховочный дамп текущей базы → $SAFETY"
  if ! "${COMPOSE[@]}" exec -T db \
      pg_dump -U finlife -d finlife --no-owner --no-privileges | gzip -c > "$SAFETY"; then
    rm -f "$SAFETY"
    echo "!! Страховочный дамп не снялся — базу не трогаю."
    echo "   Если база и так испорчена: SKIP_SAFETY_DUMP=1 $0 $SRC"
    exit 1
  fi
  # Страховочные дампы не входят в ротацию бэкапов (та чистит только prod_*)
  # и копились бы вечно. Отбор по возрасту, не по числу: при нескольких
  # восстановлениях подряд самый ценный — первый, с базой до всех попыток,
  # и счётчик удалил бы именно его. Месяц спустя он уже не нужен.
  find "$PROJECT_DIR/backups" -maxdepth 1 -name 'prerestore_*.sql.gz' -mtime +30 -delete || true
fi

on_fail() {
  echo
  echo "!! Восстановление прервалось. Бэкенд остановлен, база может быть залита частично."
  if [[ -n "$SAFETY" ]]; then
    echo "   Вернуть как было до восстановления:  $0 $SAFETY"
  fi
  echo "   Или повторить с другим файлом. Потом бэкенд: ${COMPOSE[*]} start app"
}
trap on_fail ERR

echo "==> Останавливаю бэкенд на время заливки"
"${COMPOSE[@]}" stop app

# Чистая схема
"${COMPOSE[@]}" exec -T db psql -U finlife -d finlife -v ON_ERROR_STOP=1 <<'SQL'
DROP SCHEMA public CASCADE;
CREATE SCHEMA public;
SQL

# Заливка
decode | "${COMPOSE[@]}" exec -T db psql -U finlife -d finlife -v ON_ERROR_STOP=1 >/dev/null

trap - ERR
echo "==> Запускаю бэкенд (миграции догонят схему, если дамп старее кода)"
"${COMPOSE[@]}" start app

echo "==> Restore done. Проверка: curl -fsS http://127.0.0.1:8000/ready"
[[ -n "$SAFETY" ]] && echo "    Страховочный дамп можно удалить, когда убедишься, что всё на месте: $SAFETY"
exit 0
