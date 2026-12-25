#!/usr/bin/env bash
# Выкладка прода: только «зелёный» коммит → дамп базы → сборка → проверка.
# Если что-то пошло не так — ./rollback_prod.sh (без пересборки, за минуту).
#
# Весь сценарий — в функции main, вызов в последней строке: так bash
# прочитает файл целиком до начала работы. Скрипт сам делает git merge и
# может обновить себя посреди выполнения — без этого bash дочитывал бы
# уже новую версию файла с середины.
set -euo pipefail

PROJECT_DIR="/opt/centricore"
COMPOSE_FILE="docker-compose.prod.yml"
HEALTH_URL="http://127.0.0.1:8000/ready"
VERSION_URL="http://127.0.0.1:8000/api/v2/system/version"
CI_WORKFLOW=".github/workflows/tests.yml"   # «Тесты и сборка»
CI_WAIT_MAX=24                              # × 30 с = до 12 минут ожидания CI
HISTORY="$PROJECT_DIR/deploy_history.log"   # журнал: время, версия, итог
KEEP_IMAGES=5                               # сколько прошлых версий хранить для отката
APP_REPO="centricore-app"                   # имена образов — как в docker-compose.prod.yml
FRONT_REPO="centricore-frontend"

# --skip-ci — выложить без проверки CI. Только для аварий (GitHub лежит,
# а прод надо срочно чинить): тесты в этом случае никто не проверял.
SKIP_CI=0

# ── Вспомогательное ──────────────────────────────────────────────────────

log_history() {  # $1 версия, $2 итог (ok|failed|baseline|rollback), $3 пояснение
  printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" "${3:-}" >> "$HISTORY"
}

running_version() {  # версия, которую отдаёт работающий бэкенд (пусто — не отвечает)
  curl -fsS --max-time 5 "$VERSION_URL" 2>/dev/null \
    | sed -nE 's/.*"version":"([^"]*)".*/\1/p' || true
}

tag_running() {  # $1 контейнер, $2 репозиторий образа, $3 тег
  local img
  img="$(docker inspect -f '{{.Image}}' "$1" 2>/dev/null || true)"
  [[ -n "$img" ]] && docker tag "$img" "$2:$3"
}

in_history_as_good() {  # $1 версия: была ли она когда-то рабочей
  [[ -f "$HISTORY" ]] && awk -F'\t' -v v="$1" \
    '$2 == v && $3 != "failed" { found = 1 } END { exit !found }' "$HISTORY"
}

prune_images() {  # $1 репозиторий, $2 тег, который нельзя удалять (работающий)
  # docker images выдаёт теги от новых к старым; :current — рабочий указатель.
  docker images "$1" --format '{{.Tag}}' \
    | grep -vxE "current|<none>|$2" \
    | tail -n +"$((KEEP_IMAGES + 1))" \
    | while read -r tag; do docker rmi "$1:$tag" >/dev/null 2>&1 || true; done \
    || true
}

prune_build_leftovers() {
  # Кэш сборки и безымянные слои прибавляются с каждым `up --build` и сами
  # не чистятся (раньше — только аварийной командой из RUNBOOK, когда место
  # уже кончилось). Кэш, которым пользовались за последнюю неделю, остаётся:
  # следующая сборка не начнёт npm ci и pip install с нуля. Образы версий
  # для отката помечены тегами — `image prune` без -a их не трогает.
  docker image prune -f >/dev/null 2>&1 || true
  docker builder prune -f --filter until=168h >/dev/null 2>&1 || true
}

smoke_frontend() {  # фронт поднялся и через свой прокси видит новый бэкенд
  local dc=(docker compose -f "$COMPOSE_FILE" exec -T frontend) out
  "${dc[@]}" wget -qO /dev/null http://127.0.0.1:3000/login 2>/dev/null || return 1
  out="$("${dc[@]}" wget -qO- http://127.0.0.1:3000/api/v2/system/version 2>/dev/null)" || return 1
  [[ "$out" == *"\"version\":\"$APP_VERSION\""* ]]
}

ci_status() {
  # Печатает: success | failure | pending | none | error
  local repo py
  repo="$(git remote get-url origin | sed -E 's#^.*github\.com[:/]##; s#\.git$##')"
  py="$(command -v python3 || command -v python || true)"
  if [[ -z "$py" ]]; then echo "error"; return; fi
  curl -fsS ${GITHUB_TOKEN:+-H "Authorization: Bearer $GITHUB_TOKEN"} \
    "https://api.github.com/repos/$repo/actions/runs?head_sha=$1&event=push&per_page=20" 2>/dev/null \
  | "$py" -c '
import json, sys
try:
    runs = [r for r in json.load(sys.stdin)["workflow_runs"] if r["path"] == sys.argv[1]]
except Exception:
    print("error"); sys.exit()
if not runs:
    print("none")
else:
    r = max(runs, key=lambda r: r["run_number"])   # последний перезапуск
    if r["status"] != "completed":
        print("pending")
    else:
        print("success" if r["conclusion"] == "success" else "failure")
' "$CI_WORKFLOW" || echo "error"
}

# ── Сценарий ─────────────────────────────────────────────────────────────

main() {
  for arg in "$@"; do
    case "$arg" in
      --skip-ci) SKIP_CI=1 ;;
      *) echo "Неизвестный параметр: $arg (есть только --skip-ci)"; exit 2 ;;
    esac
  done

  cd "$PROJECT_DIR"

  echo "==> 0) Сейчас"
  git rev-parse --short HEAD || true
  git status -sb || true

  # ── Деплой только «зелёного» коммита ──────────────────────────────────
  # Выкладываем ровно тот коммит, для которого CI прошёл: сначала узнаём,
  # какой коммит на origin/main, проверяем его CI и потом переходим именно
  # на него (а не на то, что окажется в main к моменту pull).
  echo "==> 1) Fetch и проверка CI"
  git fetch --all --prune
  local TARGET status=""
  TARGET="$(git rev-parse origin/main)"
  echo "    Кандидат: $(git log -1 --format='%h %s' "$TARGET")"

  if [[ "$SKIP_CI" == "1" ]]; then
    echo "    ⚠️  Проверка CI пропущена (--skip-ci)."
  else
    for i in $(seq 1 "$CI_WAIT_MAX"); do
      status="$(ci_status "$TARGET")"
      case "$status" in
        success)
          echo "    ✅ CI зелёный"; break ;;
        pending)
          echo "    … CI ещё идёт, жду ($i/$CI_WAIT_MAX)"; sleep 30 ;;
        failure)
          echo "    ❌ CI для этого коммита упал — выкладывать нельзя."
          echo "       Подробности: GitHub → Actions. Прод не тронут."
          exit 1 ;;
        none)
          echo "    ❌ Для коммита нет запуска CI (может, ещё не стартовал?)."
          echo "       Подожди минуту и повтори. Прод не тронут."
          exit 1 ;;
        *)
          echo "    ❌ Не удалось узнать статус CI (сеть / лимит GitHub API / нет python3)."
          echo "       Повтори позже. В крайнем случае: ./deploy_prod.sh --skip-ci"
          exit 1 ;;
      esac
    done
    if [[ "$status" != "success" ]]; then
      echo "    ❌ CI не закончился за $((CI_WAIT_MAX / 2)) мин. Прод не тронут — повтори позже."
      exit 1
    fi
  fi

  # Свой дамп, не ночной бэкап: тот хранит 14 последних копий, и в день с
  # десятком выкладок дампы деплоев вытесняли ночные и на сервере, и на
  # Я.Диске. Этот лежит только на сервере (5 последних, predeploy_*).
  echo "==> 2) Дамп базы перед деплоем"
  local PREDEPLOY_DUMP=""
  if [[ -x "/opt/centricore/backup_prod_db.sh" ]]; then
    /opt/centricore/backup_prod_db.sh --predeploy
    PREDEPLOY_DUMP="$(ls -1t "$PROJECT_DIR"/backups/predeploy_*.sql.gz 2>/dev/null | head -1 || true)"
  else
    echo "ERROR: /opt/centricore/backup_prod_db.sh not found or not executable"
    exit 1
  fi

  # ── Точка отката ──────────────────────────────────────────────────────
  # Образы работающей версии получают тег её версии — к ним откатывается
  # rollback_prod.sh. Обычно тег уже стоит с прошлого деплоя; здесь он
  # гарантирован и для версий, выложенных до появления отката.
  echo "==> 3) Точка отката"
  local PREV_COMMIT PREV_VERSION
  PREV_COMMIT="$(git rev-parse HEAD)"
  PREV_VERSION="$(running_version)"
  if [[ -z "$PREV_VERSION" || "$PREV_VERSION" == "dev" ]]; then
    PREV_VERSION="$(git rev-parse --short HEAD)"
  fi
  if tag_running centricore_app "$APP_REPO" "$PREV_VERSION" \
     && tag_running centricore_frontend "$FRONT_REPO" "$PREV_VERSION"; then
    if curl -fsS -o /dev/null --max-time 5 "$HEALTH_URL" && ! in_history_as_good "$PREV_VERSION"; then
      log_history "$PREV_VERSION" baseline "работала до деплоя"
    fi
    echo "    Текущая версия $PREV_VERSION сохранена — к ней можно откатиться"
  else
    echo "    ⚠️  Контейнеры не запущены — откатываться будет не на что"
  fi

  # Загрузки раньше жили внутри контейнера (тома не было) и терялись при
  # пересоздании. Пока работает контейнер старой схемы — забираем файлы.
  mkdir -p uploads
  local mounts
  mounts="$(docker inspect -f '{{range .Mounts}}{{.Destination}} {{end}}' centricore_app 2>/dev/null || echo none)"
  if [[ "$mounts" != "none" && "$mounts" != *"/app/uploads"* ]]; then
    echo "    Файлы загрузок внутри контейнера — переношу в ./uploads"
    docker cp centricore_app:/app/uploads/. ./uploads/ || echo "    ⚠️  Не удалось скопировать загрузки"
  fi

  echo "==> 4) Переход на проверенный коммит"
  git merge --ff-only "$TARGET"

  echo "==> 5) Сборка и перезапуск"
  # Версия сборки: коммит и время. Зашивается в образы (Настройки → «О
  # приложении») и проверяется ниже — что отвечает именно новый контейнер.
  export APP_VERSION APP_BUILD_TIME
  APP_VERSION="$(git rev-parse --short HEAD)"
  APP_BUILD_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "    версия $APP_VERSION, сборка $APP_BUILD_TIME"
  echo "    Что входит:"
  if [[ "$PREV_COMMIT" == "$(git rev-parse HEAD)" ]]; then
    echo "      (тот же коммит — пересборка)"
  else
    git log --no-merges --format='      • %s' "$PREV_COMMIT..HEAD" | head -40
  fi

  if ! docker compose -f "$COMPOSE_FILE" up -d --build; then
    log_history "$APP_VERSION" failed "сборка или запуск"
    echo "==> ERROR: сборка или запуск не удались"
    echo "    Если сайт не работает — ./rollback_prod.sh (вернёт $PREV_VERSION)"
    exit 1
  fi
  docker tag "$APP_REPO:current" "$APP_REPO:$APP_VERSION"
  docker tag "$FRONT_REPO:current" "$FRONT_REPO:$APP_VERSION"

  echo "==> 6) Проверка: бэкенд $HEALTH_URL (+ версия $APP_VERSION)"
  local ok_backend=0 ok_front=0 code running
  for i in {1..30}; do
    code="$(curl -sS -o /dev/null -w "%{http_code}" "$HEALTH_URL" || true)"
    if [[ "$code" == "200" ]]; then
      # 200 мог ответить и старый контейнер, пока новый поднимается.
      running="$(curl -sS "$VERSION_URL" || true)"
      if [[ "$running" == *"\"version\":\"$APP_VERSION\""* ]]; then
        echo "    ✅ бэкенд: 200, версия $APP_VERSION"
        ok_backend=1
        break
      fi
      echo "    200, но отвечает другая версия ($running), retry $i/30..."
    else
      echo "    not ready yet (code=$code), retry $i/30..."
    fi
    sleep 2
  done

  if [[ "$ok_backend" == "1" ]]; then
    echo "==> 7) Проверка: фронт (страница входа и прокси к API)"
    for i in {1..15}; do
      if smoke_frontend; then
        echo "    ✅ фронт отвечает и видит бэкенд $APP_VERSION"
        ok_front=1
        break
      fi
      echo "    фронт ещё не готов, retry $i/15..."
      sleep 2
    done
  fi

  if [[ "$ok_backend" == "1" && "$ok_front" == "1" ]]; then
    log_history "$APP_VERSION" ok
    prune_images "$APP_REPO" "$APP_VERSION"
    prune_images "$FRONT_REPO" "$APP_VERSION"
    prune_build_leftovers
    echo "==> OK: работает версия $APP_VERSION. Откат при необходимости: ./rollback_prod.sh"
    exit 0
  fi

  log_history "$APP_VERSION" failed "проверка после запуска"
  echo "==> ERROR: проверка после запуска не прошла"
  echo "==> Последние логи (app):"
  docker compose -f "$COMPOSE_FILE" logs --tail 100 app || true
  echo "==> Последние логи (frontend):"
  docker compose -f "$COMPOSE_FILE" logs --tail 50 frontend || true

  # Откат НЕ делается автоматически, и это осознанно: сбой бывает и
  # временным (медленный старт), а решение «вернуть старое» лучше принять
  # глазами. Но команда — одна.
  cat <<EOF

────────────────────────────────────────────────────────────────────
ОТКАТ на предыдущую версию ($PREV_VERSION) — одна команда, без пересборки:

  cd $PROJECT_DIR && ./rollback_prod.sh

Что учесть:
  • База останется новой. Старый код при старте пропустит неизвестные
    ему миграции; если миграция что-то удаляла или переименовывала —
    восстанови дамп, снятый в начале этого запуска:
      ./restore_prod_db.sh ${PREDEPLOY_DUMP:-backups/predeploy_<время>.sql.gz}
  • Код в git останется новым: следующий ./deploy_prod.sh снова выложит
    main — сначала исправь ошибку.
────────────────────────────────────────────────────────────────────
EOF
  exit 1
}

main "$@"
exit
