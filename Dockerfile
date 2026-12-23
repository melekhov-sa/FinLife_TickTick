FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# build deps (psycopg binary is pure python, but keep build-essential safe for future libs)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
  && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app

# Версия сборки (коммит и время) — передаёт deploy_prod.sh. Зашита в образ,
# а не в окружение compose: при откате на старый образ он сам показывает
# свою версию. Объявлена после COPY, чтобы не сбрасывать кэш pip-слоя.
ARG APP_VERSION=dev
ARG APP_BUILD_TIME=
ENV APP_VERSION=$APP_VERSION \
    APP_BUILD_TIME=$APP_BUILD_TIME

EXPOSE 8000
