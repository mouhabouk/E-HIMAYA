#!/usr/bin/env bash
# 07 · Put back an earlier copy of the platform kept by 06-platform-update.sh, or delete old copies.
#   sudo ./scripts/07-platform-rollback.sh --list           the copies kept in /opt/ehimaya-prev
#   sudo ./scripts/07-platform-rollback.sh                  back to the newest kept copy
#   sudo ./scripts/07-platform-rollback.sh 1.0.0            back to that copy
#   sudo ./scripts/07-platform-rollback.sh --purge [N]      delete the kept copies but the N newest (default 1)
# The running copy is kept in turn, so the update can be put back the same way. The database is not touched:
# if the newer kernel added tables or columns, they stay unused. Restore a database copy only on the team's advice
# (scripts/05-restore.sh).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
DEST=/opt/ehimaya PREV=/opt/ehimaya-prev VAR=/var/lib/ehimaya
CUR=$(cd "$DEST" && .venv/bin/python -c 'import ehimaya; print(ehimaya.__version__)')
case "${1:-}" in
  --list) echo "running: $CUR"; ls -1 "$PREV" 2>/dev/null | sort -V | sed 's/^/kept:    /'; exit 0 ;;
  --purge) N=${2:-1}; ls -1d "$PREV"/*/ 2>/dev/null | sort -V | head -n -"$N" | tee /dev/stderr | xargs -r rm -rf
           echo "== kept: $(ls -1 "$PREV" 2>/dev/null | sort -V | tr '\n' ' ')"; exit 0 ;;
esac
TO=${1:-$(ls -1 "$PREV" 2>/dev/null | sort -V | tail -1)}
[ -n "$TO" ] && [ -d "$PREV/$TO" ] || { echo "no kept copy ${TO:-at all} in $PREV"; exit 1; }
echo "== $CUR -> $TO"
systemctl stop ehimaya
rm -rf "${PREV:?}/$CUR"; mv "$DEST" "$PREV/$CUR"
mv "$PREV/$TO" "$DEST"
ln -sfn "$VAR/var" "$DEST/var"
cp "$DEST/deploy/ehimaya.service" /etc/systemd/system/ehimaya.service && systemctl daemon-reload
systemctl start ehimaya
for _ in $(seq 30); do curl -fsS http://127.0.0.1:8069/api/session >/dev/null 2>&1 && { echo "== $TO answers; $CUR is kept in $PREV/$CUR"; exit 0; }; sleep 2; done
echo "== $TO does not answer: journalctl -u ehimaya"; exit 1
