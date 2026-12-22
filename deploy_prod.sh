#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="/opt/centricore"
COMPOSE_FILE="docker-compose.prod.yml"
HEALTH_URL="http://127.0.0.1:8000/ready"
VERSION_URL="http://127.0.0.1:8000/api/v2/system/version"
CI_WORKFLOW=".github/workflows/tests.yml"   # «Тесты и сборка»
CI_WAIT_MAX=24                              # × 30 с = до 12 минут ожидания CI

# --skip-ci — выложить без проверки CI. Только для аварий (GitHub лежит,
# а прод надо срочно чинить): тесты в этом случае никто не проверял.
SKIP_CI=0
for arg in "$@"; do
  case "$arg" in
    --skip-ci) SKIP_CI=1 ;;
    *) echo "Неизвестный параметр: $arg (есть только --skip-ci)"; exit 2 ;;
  esac
done

cd "$PROJECT_DIR"

echo "==> 0) Current git"
git rev-parse --short HEAD || true
git status -sb || true

# ── Деплой только «зелёного» коммита ────────────────────────────────────
# Выкладываем ровно тот коммит, для которого CI прошёл: сначала узнаём,
# какой коммит на origin/main, проверяем его CI и потом переходим именно
# на него (а не на то, что окажется в main к моменту pull).
echo "==> 1) Fetch и проверка CI"
git fetch --all --prune
TARGET="$(git rev-parse origin/main)"
echo "    Кандидат: $(git log -1 --format='%h %s' "$TARGET")"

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

echo "==> 2) Backup PROD DB"
if [[ -x "/opt/centricore/backup_prod_db.sh" ]]; then
  /opt/centricore/backup_prod_db.sh
else
  echo "ERROR: /opt/centricore/backup_prod_db.sh not found or not executable"
  exit 1
fi

echo "==> 3) Переход на проверенный коммит"
# Запоминаем, где были, чтобы при провале было куда вернуться одной командой.
PREV_COMMIT="$(git rev-parse HEAD)"
git merge --ff-only "$TARGET"

echo "==> 4) Build & restart"
# Версия сборки: коммит и время. Попадает в бэкенд и в интерфейс (Настройки
# → «О приложении») и проверяется ниже — что отвечает именно новый контейнер.
export APP_VERSION="$(git rev-parse --short HEAD)"
export APP_BUILD_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "    версия $APP_VERSION, сборка $APP_BUILD_TIME"
docker compose -f "$COMPOSE_FILE" up -d --build

echo "==> 5) Wait health: $HEALTH_URL (+ версия $APP_VERSION)"
for i in {1..30}; do
  code="$(curl -sS -o /dev/null -w "%{http_code}" "$HEALTH_URL" || true)"
  if [[ "$code" == "200" ]]; then
    # 200 мог ответить и старый контейнер, пока новый поднимается.
    running="$(curl -sS "$VERSION_URL" || true)"
    if [[ "$running" == *"\"version\":\"$APP_VERSION\""* ]]; then
      echo "==> OK: healthy (200), работает версия $APP_VERSION"
      exit 0
    fi
    echo "==> 200, но отвечает другая версия ($running), retry $i/30..."
  else
    echo "==> not ready yet (code=$code), retry $i/30..."
  fi
  sleep 2
done

echo "==> ERROR: health check failed"
echo "==> Last logs (app):"
docker compose -f "$COMPOSE_FILE" logs --tail 200 app || true

# Откат НЕ делается автоматически, и это осознанно:
#   • миграции уже применились, а откатить их автоматически нельзя;
#   • Caddyfile изменён локально и не закоммичен — неаккуратный reset
#     уничтожил бы настройки сторонних сервисов.
# Поэтому даём готовую команду: ночью в панике не надо ничего вспоминать.
cat <<EOF

────────────────────────────────────────────────────────────────────
ОТКАТ на предыдущую версию (скопировать и вставить):

  cd $PROJECT_DIR
  git checkout $PREV_COMMIT
  APP_VERSION=\$(git rev-parse --short HEAD) APP_BUILD_TIME=\$(date -u +%Y-%m-%dT%H:%M:%SZ) \\
    docker compose -f $COMPOSE_FILE up -d --build

Потом вернуться на ветку: git checkout main

Что учесть:
  • Схема базы останется новой. Добавляющие миграции старому коду не
    мешают; если же миграция меняла существующее — восстанови дамп,
    он снят в начале этого запуска (backups/, и копия на Я.Диске).
  • Локальные правки Caddyfile сохранятся: эта команда их не трогает.
────────────────────────────────────────────────────────────────────
EOF
exit 1
