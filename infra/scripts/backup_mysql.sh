#!/usr/bin/env bash
set -euo pipefail

# Automated compressed MySQL backup script for SunView Hospitality ERP
# Usage: ./infra/scripts/backup_mysql.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"

if [ -f "${ROOT_DIR}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/.env"
  set +a
fi

BACKUP_DIR="${BACKUP_DIR:-${ROOT_DIR}/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/sunview_erp_${TIMESTAMP}.sql.gz"

mkdir -p "${BACKUP_DIR}"

echo "[Backup] Creating compressed logical backup: ${OUT_FILE}"
docker compose -f "${ROOT_DIR}/docker-compose.yml" exec -T mysql \
  sh -c 'mysqldump -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" --single-transaction --routines --triggers --databases "$MYSQL_DATABASE"' \
  | gzip -9 > "${OUT_FILE}"

echo "[Backup] Verifying archive integrity..."
gzip -t "${OUT_FILE}"

echo "[Backup] Pruning backups older than ${RETENTION_DAYS} days..."
find "${BACKUP_DIR}" -name "sunview_erp_*.sql.gz" -type f -mtime +"${RETENTION_DAYS}" -delete

echo "[Backup] Completed successfully: ${OUT_FILE}"
