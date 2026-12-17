#!/usr/bin/env bash
set -euo pipefail

# Nightly PostgreSQL backup script for Hostinger KVM4 VPS.
# Add to root/deploy crontab: 0 2 * * * /opt/creator-agent/infra/backup.sh

BACKUP_DIR="${BACKUP_DIR:-/var/backups/creator-agent}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
TIMESTAMP="$(date -u +%Y%m%d_%H%M%S)"
FILENAME="creator_agent_${TIMESTAMP}.sql.gz"

mkdir -p "$BACKUP_DIR"

docker compose -f "$(dirname "$0")/docker-compose.yml" exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-creator}" "${POSTGRES_DB:-creator_agent}" | gzip > "${BACKUP_DIR}/${FILENAME}"

find "$BACKUP_DIR" -name "creator_agent_*.sql.gz" -type f -mtime "+${RETENTION_DAYS}" -delete

echo "[backup] Created ${BACKUP_DIR}/${FILENAME}"
