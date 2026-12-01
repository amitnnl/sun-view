#!/usr/bin/env bash
set -euo pipefail

# Safe MySQL restore script for SunView Hospitality ERP
# Usage: ./infra/scripts/restore_mysql.sh ./backups/sunview_erp_YYYYMMDD_HHMMSS.sql.gz

if [ $# -lt 1 ]; then
  echo "Usage: $0 <path-to-backup.sql.gz>"
  exit 1
fi

BACKUP_FILE="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"

if [ ! -f "${BACKUP_FILE}" ]; then
  echo "Error: Backup file not found: ${BACKUP_FILE}"
  exit 1
fi

gzip -t "${BACKUP_FILE}"

echo "[Restore] Restoring ${BACKUP_FILE} into MySQL container..."
gunzip -c "${BACKUP_FILE}" | docker compose -f "${ROOT_DIR}/docker-compose.yml" exec -T mysql \
  sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD"'

echo "[Restore] Database restored. Running Alembic head verification..."
docker compose -f "${ROOT_DIR}/docker-compose.yml" exec -T backend alembic current
echo "[Restore] Done."
