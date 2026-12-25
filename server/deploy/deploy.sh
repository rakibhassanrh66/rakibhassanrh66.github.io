#!/usr/bin/env bash
# Runs on the server. First run creates .env with random secrets; later runs update in place.
#   API_HOST=api.example.com SITE_URL=https://example.com bash deploy.sh
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  : "${API_HOST:?Set API_HOST to the public host name of this server}" "${SITE_URL:?Set SITE_URL to the address of the website}"
  pw=$(openssl rand -hex 24)
  umask 077
  cat > .env <<ENV
SECRET_KEY=$(openssl rand -hex 48)
POSTGRES_USER=portfolio
POSTGRES_DB=portfolio
POSTGRES_PASSWORD=$pw
DATABASE_URL=postgres://portfolio:$pw@db:5432/portfolio
API_HOST=$API_HOST
API_URL=https://$API_HOST
SITE_URL=$SITE_URL
BEHIND_PROXY=1
COMPOSE_PROFILES=${COMPOSE_PROFILES-domain}
TELEGRAM_TOKEN=
TELEGRAM_CHAT=
VIRUSTOTAL_KEY=
ENV
  echo "Created .env"
fi
docker image inspect portfolio-server >/dev/null 2>&1 && docker tag portfolio-server portfolio-server:previous
healthy() {
  for _ in $(seq "$1"); do
    if curl -fs -H "Host: $(grep ^API_HOST= .env | cut -d= -f2)" http://127.0.0.1:8000/api/health >/dev/null; then return 0; fi
    sleep 3
  done
  return 1
}
docker compose up -d --build --remove-orphans || true
if healthy 40; then docker image prune -f >/dev/null; echo "Server is up"; exit 0; fi
docker compose logs --tail 40 web
docker image inspect portfolio-server:previous >/dev/null 2>&1 || exit 1
echo "New version failed. Going back to the previous one."
docker tag portfolio-server:previous portfolio-server
docker compose up -d --no-build
healthy 30 && echo "Previous version is running again"
exit 1
