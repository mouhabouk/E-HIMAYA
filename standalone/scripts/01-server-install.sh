#!/usr/bin/env bash
# 01 · Production server (Ubuntu 24.04 LTS): user, folders, Python, PostgreSQL, service, nginx.
#   sudo ./scripts/01-server-install.sh                     (run from the unpacked platform folder)
#   sudo EH_DOMAIN=ehimaya.pc.tn ./scripts/01-server-install.sh
# Idempotent: running it again changes nothing that is already right.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
SRC=$(cd "$(dirname "$0")/.." && pwd)
DOMAIN=${EH_DOMAIN:-$(hostname -f)}
DEST=/opt/ehimaya ETC=/etc/ehimaya VAR=/var/lib/ehimaya
echo "== packages"
apt-get update -q
apt-get install -y -q python3 python3-venv postgresql postgresql-client nginx openssl
echo "== user and folders"
id ehimaya >/dev/null 2>&1 || useradd --system --home "$VAR" --shell /usr/sbin/nologin ehimaya
install -d -o ehimaya -g ehimaya -m 750 "$VAR" "$VAR/var"
install -d -m 750 -g ehimaya "$ETC"
rsync -a --delete --exclude .venv --exclude var --exclude keys/store-signing.key --exclude .git "$SRC/" "$DEST/"
ln -sfn "$VAR/var" "$DEST/var"
echo "== Python environment"
python3 -m venv "$DEST/.venv"
"$DEST/.venv/bin/python" -m pip install -q -r "$DEST/requirements.txt"
echo "== database"
if [ ! -f "$ETC/ehimaya.env" ]; then
  PW=$(openssl rand -hex 24)
  sudo -u postgres psql -qc "DO \$\$BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='ehimaya') THEN CREATE ROLE ehimaya LOGIN PASSWORD '$PW'; ELSE ALTER ROLE ehimaya PASSWORD '$PW'; END IF; END\$\$;"
  sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='ehimaya'" | grep -q 1 || sudo -u postgres createdb -O ehimaya ehimaya
  sed -e "s#@PASSWORD@#$PW#" "$DEST/deploy/ehimaya.env.example" > "$ETC/ehimaya.env"
  chmod 640 "$ETC/ehimaya.env"; chgrp ehimaya "$ETC/ehimaya.env"
  echo "   $ETC/ehimaya.env written: set EH_SMTP_* and EH_SMS_* there before the first sign-in"
fi
[ -f "$ETC/store.pub" ] || cp "$DEST/keys/store.pub" "$ETC/store.pub"
# the backup key of the store (it signs only if the signing key is lost or stolen: guide 8.4)
[ -f "$ETC/store-backup.pub" ] || [ ! -f "$DEST/keys/store-backup.pub" ] || cp "$DEST/keys/store-backup.pub" "$ETC/store-backup.pub"
echo "== service"
cp "$DEST/deploy/ehimaya.service" /etc/systemd/system/ehimaya.service
systemctl daemon-reload
systemctl enable --now ehimaya
echo "== nginx (TLS)"
if [ ! -f /etc/ssl/private/ehimaya.key ]; then
  openssl req -x509 -newkey rsa:3072 -nodes -days 825 -subj "/CN=$DOMAIN" \
    -keyout /etc/ssl/private/ehimaya.key -out /etc/ssl/certs/ehimaya.crt 2>/dev/null
  echo "   a temporary self-signed certificate was made: replace it with the Office's certificate"
fi
sed "s#@DOMAIN@#$DOMAIN#g" "$DEST/deploy/nginx-ehimaya.conf" > /etc/nginx/sites-available/ehimaya
ln -sfn /etc/nginx/sites-available/ehimaya /etc/nginx/sites-enabled/ehimaya
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
sleep 2
curl -fsS http://127.0.0.1:8069/api/session >/dev/null && echo "== ready: open https://$DOMAIN and create the administrator"
