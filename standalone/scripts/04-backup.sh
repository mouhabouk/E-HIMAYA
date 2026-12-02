#!/usr/bin/env bash
# 04 · Back up the database and the installed code. Daily from cron (as root):
#   15 2 * * * /opt/ehimaya/scripts/04-backup.sh >> /var/log/ehimaya-backup.log 2>&1
# Keeps 30 days. Restore: scripts/05-restore.sh <file>
set -euo pipefail
set -a; [ -f /etc/ehimaya/ehimaya.env ] && . /etc/ehimaya/ehimaya.env; set +a
DIR=${EH_BACKUP_DIR:-/var/backups/ehimaya}; mkdir -p "$DIR"; chmod 700 "$DIR"
STAMP=$(date +%Y%m%d-%H%M%S)
if [[ "${EH_DATABASE_URL:-}" == postgresql* ]]; then
  URL=${EH_DATABASE_URL/+psycopg/}
  pg_dump -Fc -f "$DIR/ehimaya-$STAMP.dump" "$URL"
else
  sqlite3 "${EH_HOME:-/opt/ehimaya}/var/ehimaya.db" ".backup '$DIR/ehimaya-$STAMP.db'"
fi
tar -czf "$DIR/addons-$STAMP.tgz" -C "${EH_HOME:-/opt/ehimaya}/var" addons
find "$DIR" -type f -mtime +30 -delete
echo "$(date -Is) backup ok: $DIR/*-$STAMP.*"
