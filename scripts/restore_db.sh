#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <path-to-backup.sql.gz>"
  exit 1
fi

BACKUP_FILE="$1"
PGUSER="${POSTGRES_USER:-careerforge}"
PGDB="${POSTGRES_DB:-careerforge}"

gunzip -c "$BACKUP_FILE" | docker compose exec -T db psql -U "$PGUSER" -d "$PGDB"
echo "Restore completed from: $BACKUP_FILE"
