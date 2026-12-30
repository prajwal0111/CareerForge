#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"

PGUSER="${POSTGRES_USER:-careerforge}"
PGDB="${POSTGRES_DB:-careerforge}"
OUT_FILE="$BACKUP_DIR/careerforge_${TIMESTAMP}.sql.gz"

docker compose exec -T db pg_dump -U "$PGUSER" -d "$PGDB" | gzip > "$OUT_FILE"
echo "Backup created: $OUT_FILE"
