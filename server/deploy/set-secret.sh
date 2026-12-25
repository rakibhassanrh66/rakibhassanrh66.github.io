#!/usr/bin/env bash
# Stores one secret without showing it: bash set-secret.sh TELEGRAM_TOKEN
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Name the setting, for example TELEGRAM_TOKEN}
case "$name" in TELEGRAM_TOKEN|TELEGRAM_CHAT|VIRUSTOTAL_KEY|INSTABOX_KEY|INSTABOX_MACHINE|OLLAMA_URL|OLLAMA_MODEL) ;; *) echo "Unknown setting $name"; exit 1 ;; esac
read -rsp "$name: " value; echo
{ grep -v "^$name=" .env; printf '%s=%s\n' "$name" "$value"; } > .env.new && chmod 600 .env.new && mv .env.new .env
docker compose up -d
