#!/usr/bin/env bash
# Откат прода на прошлую версию — без пересборки, примерно за минуту.
#
#   ./rollback_prod.sh            на последнюю рабочую версию перед текущей
#   ./rollback_prod.sh <версия>   на конкретную (короткий коммит из --list)
#   ./rollback_prod.sh --list     какие версии есть для отката
#
# Как устроено: deploy_prod.sh ставит образам каждой версии тег (коммит) и
# хранит последние 5. Откат переставляет тег :current на нужную версию и
# пересоздаёт контейнеры app и frontend. База и Caddy не трогаются.
#
# Что учесть:
#   • База остаётся как есть. Если между версиями была миграция, старый код
#     пропустит её при старте (app/infrastructure/db/migrate.py). Если
#     миграция что-то удаляла или переименовывала — нужен дамп
#     (restore_prod_db.sh; дамп снимается в начале каждого деплоя —
#     backups/predeploy_*.sql.gz).
#   • Код в git остаётся новым: следующий ./deploy_prod.sh снова выложит
#     main — сначала исправь ошибку.
set -euo pipefail

PROJECT_DIR="/opt/centricore"
COMPOSE_FILE="docker-compose.prod.yml"
HEALTH_URL="http://127.0.0.1:8000/ready"
VERSION_URL="http://127.0.0.1:8000/api/v2/system/version"
HISTORY="$PROJECT_DIR/deploy_history.log"
APP_REPO="centricore-app"
FRONT_REPO="centricore-frontend"

log_history() {  # $1 версия, $2 итог, $3 пояснение — формат как в deploy_prod.sh
  printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" "${3:-}" >> "$HISTORY"
}

running_version() {
  curl -fsS --max-time 5 "$VERSION_URL" 2>/dev/null \
    | sed -nE 's/.*"version":"([^"]*)".*/\1/p' || true
}

has_images() {  # $1 версия: есть ли оба образа
  docker image inspect "$APP_REPO:$1" >/dev/null 2>&1 \
    && docker image inspect "$FRONT_REPO:$1" >/dev/null 2>&1
}

pick_previous() {  # $1 текущая версия → последняя рабочая, отличная от неё
  local v
  if [[ -f "$HISTORY" ]]; then
    while read -r v; do
      [[ -n "$v" && "$v" != "$1" ]] && has_images "$v" && { echo "$v"; return; }
    done < <(tac "$HISTORY" | awk -F'\t' '$3 != "failed" { print $2 }')
  fi
  # Журнала нет — берём самый свежий образ, кроме текущего.
  while read -r v; do
    [[ -n "$v" && "$v" != "$1" ]] && has_images "$v" && { echo "$v"; return; }
  done < <(docker images "$APP_REPO" --format '{{.Tag}}' | grep -vxE 'current|latest|<none>' || true)
}

list_versions() {
  local current tag created mark subject
  current="$(running_version)"
  echo "Версии для отката (новые сверху):"
  while IFS=$'\t' read -r tag created; do
    [[ "$tag" == "current" || "$tag" == "<none>" ]] && continue
    mark="  "; [[ "$tag" == "$current" ]] && mark="▶ "
    # Обрезает сам git: он считает символы, а `cut -c` — байты и рвал
    # русскую букву пополам («старо�»).
    subject="$(git log -1 --format='%<(60,trunc)%s' "$tag" 2>/dev/null | sed 's/ *$//' || true)"
    printf '  %s%-10s %-16s %s\n' "$mark" "$tag" "$created" "$subject"
  done < <(docker images "$APP_REPO" --format '{{.Tag}}\t{{.CreatedSince}}')
  echo "▶ — работает сейчас. Журнал выкладок: $HISTORY"
}

main() {
  cd "$PROJECT_DIR"

  case "${1:-}" in
    --list|-l) list_versions; exit 0 ;;
    --help|-h) sed -n '2,7p' "$0"; exit 0 ;;
  esac

  local current target
  current="$(running_version)"
  target="${1:-}"
  [[ -n "$target" ]] || target="$(pick_previous "$current")"
  if [[ -z "$target" ]]; then
    echo "❌ Не нашёл версию для отката. Посмотреть, что есть: ./rollback_prod.sh --list"
    exit 1
  fi
  if ! has_images "$target"; then
    echo "❌ Нет образов версии $target (app и frontend). Список: ./rollback_prod.sh --list"
    exit 1
  fi

  echo "==> Откат: ${current:-?} → $target"
  docker tag "$APP_REPO:$target" "$APP_REPO:current"
  docker tag "$FRONT_REPO:$target" "$FRONT_REPO:current"
  # --no-deps: базу, Caddy и прокси не трогаем — только код.
  docker compose -f "$COMPOSE_FILE" up -d --no-build --no-deps --force-recreate app frontend

  # Проверяем, что контейнер запущен именно из нужного образа и отвечает.
  # Версию по API не сверяем: образы до 12.2026 её не знают (отвечают "dev").
  local want_img code
  want_img="$(docker image inspect -f '{{.Id}}' "$APP_REPO:$target")"
  echo "==> Жду ответа бэкенда"
  for i in {1..30}; do
    code="$(curl -sS -o /dev/null -w '%{http_code}' "$HEALTH_URL" || true)"
    if [[ "$code" == "200" && "$(docker inspect -f '{{.Image}}' centricore_app)" == "$want_img" ]]; then
      log_history "$target" rollback "с ${current:-?}"
      echo "==> ✅ Откат выполнен: работает $target"
      echo "    Код в git остался новым — следующий ./deploy_prod.sh выложит main снова."
      exit 0
    fi
    echo "    ещё не готов (code=$code), $i/30..."
    sleep 2
  done

  echo "==> ❌ После отката бэкенд не ответил. Логи:"
  docker compose -f "$COMPOSE_FILE" logs --tail 100 app || true
  echo "Другие версии: ./rollback_prod.sh --list"
  exit 1
}

main "$@"
exit
