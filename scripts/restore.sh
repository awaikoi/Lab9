#!/usr/bin/env bash
# Відновлення бази з backup: ./scripts/restore.sh backups/db_XXXX.sqlite
set -euo pipefail

if [ $# -ne 1 ] || [ ! -f "$1" ]; then
  echo "Використання: $0 <шлях_до_backup.sqlite>"
  exit 1
fi

docker cp "$1" flask_app:/app/data/db.sqlite
docker compose restart web
echo "Базу відновлено з $1"