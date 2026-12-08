#!/usr/bin/env bash
# Backup SQLite бази з контейнера на хост: ./scripts/backup.sh
set -euo pipefail

mkdir -p backups
FILE="backups/db_$(date +%Y%m%d_%H%M%S).sqlite"

docker cp flask_app:/app/data/db.sqlite "$FILE"
echo "Backup збережено: $FILE"