#!/usr/bin/env bash
# Забыл пароль: разовая ссылка «новый пароль» (30 минут) — в Telegram
# владельца и на экран. Запуск на сервере:
#   cd /opt/centricore; ./reset_password_link.sh
# Для другого пользователя: ./reset_password_link.sh --email почта
set -euo pipefail
cd "$(dirname "$0")"
docker compose -f docker-compose.prod.yml exec -T app python -m app.auth_cli reset-link "$@"
