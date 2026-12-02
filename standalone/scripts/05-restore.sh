#!/usr/bin/env bash
# 05 · Restore a backup made by 04-backup.sh (the service is stopped during the restore).
#   sudo ./scripts/05-restore.sh /var/backups/ehimaya/ehimaya-20261202-021500.dump
set -euo pipefail
F=${1:?backup file}; STAMP=$(basename "$F" | sed -E 's/^ehimaya-(.*)\.(dump|db)$/\1/')
set -a; . /etc/ehimaya/ehimaya.env; set +a
systemctl stop ehimaya
if [[ "$F" == *.dump ]]; then pg_restore --clean --if-exists -d "${EH_DATABASE_URL/+psycopg/}" "$F"
else cp "$F" "${EH_HOME:-/opt/ehimaya}/var/ehimaya.db"; fi
A=$(dirname "$F")/addons-$STAMP.tgz
[ -f "$A" ] && { rm -rf "${EH_HOME:-/opt/ehimaya}/var/addons"; tar -xzf "$A" -C "${EH_HOME:-/opt/ehimaya}/var"; }
chown -R ehimaya:ehimaya /var/lib/ehimaya
systemctl start ehimaya && echo "restored $F"
