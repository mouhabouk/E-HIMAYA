#!/usr/bin/env bash
# 06 · Update the platform itself (kernel, web client, scripts) from the signed store, with automatic rollback.
#   sudo ./scripts/06-platform-update.sh            the release the store offers, if newer than the running one
#   sudo EH_KEEP_PLATFORM=2 ./scripts/06-platform-update.sh
# Steps: verify the release against the signed catalogue (signature, expiry, sequence, channel, SHA-256), back up
# the database and the installed systems, keep the running copy in /opt/ehimaya-prev/<version>, put the new one in
# place, start, check /api/session. If the new release does not answer within 60 s, the old copy is put back and
# started again, and the script fails. The systems (var/addons) and the database are shared by both copies: the
# kernel only adds tables and columns, so the old copy still runs on them.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
set -a; . /etc/ehimaya/ehimaya.env; set +a
DEST=/opt/ehimaya PREV=/opt/ehimaya-prev VAR=/var/lib/ehimaya KEEP=${EH_KEEP_PLATFORM:-2}
PY="$DEST/.venv/bin/python"
health() { for _ in $(seq 30); do curl -fsS http://127.0.0.1:8069/api/session >/dev/null 2>&1 && return 0; sleep 2; done; return 1; }

echo "== 1. the release offered by the signed store"
OUT=$(cd "$DEST" && runuser -u ehimaya -- "$PY" -m ehimaya platform-check --download)
echo "$OUT"
field() { echo "$OUT" | python3 -c "import json,sys; print(json.load(sys.stdin).get('$1') or '')"; }
[ "$(field update)" = "True" ] || { echo "== nothing to do: the platform is up to date"; exit 0; }
CUR=$(field running) NEW=$(field offered) FILE=$(field file)

echo "== 2. backup (database and installed systems)"
"$DEST/scripts/04-backup.sh"

echo "== 3. unpack $NEW (checked paths only) and prepare its Python environment"
STAGE=$(mktemp -d /opt/ehimaya-new.XXXX)
python3 - "$FILE" "$STAGE" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1]) as t:
    t.extractall(sys.argv[2], filter="data")  # refuses absolute paths, '..' and links out of the folder
PY
python3 -m venv "$STAGE/.venv"
"$STAGE/.venv/bin/python" -m pip install -q -r "$STAGE/requirements.txt"

echo "== 4. switch: $CUR -> $NEW"
systemctl stop ehimaya
mkdir -p "$PREV"; rm -rf "${PREV:?}/$CUR"
mv "$DEST" "$PREV/$CUR"
mv "$STAGE" "$DEST"
ln -sfn "$VAR/var" "$DEST/var"
cp "$DEST/deploy/ehimaya.service" /etc/systemd/system/ehimaya.service && systemctl daemon-reload
systemctl start ehimaya

if health; then
  echo "== 5. $NEW answers: done. The copy of $CUR stays in $PREV/$CUR (scripts/07-platform-rollback.sh)"
  ls -1d "$PREV"/*/ 2>/dev/null | sort -V | head -n -"$KEEP" | xargs -r rm -rf   # keep the $KEEP newest copies
  exit 0
fi
echo "== 5. $NEW does not answer: back to $CUR"
journalctl -u ehimaya -n 30 --no-pager || true
systemctl stop ehimaya
rm -rf "/opt/ehimaya-failed-$NEW"; mv "$DEST" "/opt/ehimaya-failed-$NEW"
mv "$PREV/$CUR" "$DEST"
cp "$DEST/deploy/ehimaya.service" /etc/systemd/system/ehimaya.service && systemctl daemon-reload
systemctl start ehimaya
health && echo "   $CUR is running again; the failed copy is kept in /opt/ehimaya-failed-$NEW for the team"
exit 1
