#!/bin/sh
# Who may open each folder of dashboards in Grafana itself (service grafana-init, profile "monitoring"; Yamen,
# 2026-12-07: «لا نجد لمستعمل قاعة إظهار لحالة الخوادم»). Run at every start, after Grafana answers:
#   ehimaya-tech  «ء-حماية · تقني»              Admin (system administrator) and Editor (security administrator) only;
#   ehimaya-ops   «ء-حماية · العمليات واللجان»   Viewer too (rooms and committees, the role grafana-user gives them).
# Grafana's own permissions API, inside the compose network only: Caddy refuses a Basic Authorization header from
# outside (infra/caddy/Caddyfile), and the admin password stays in .env (GRAFANA_ADMIN_PASSWORD), never printed.
set -eu
G=http://grafana:3000
[ -n "${GRAFANA_ADMIN_PASSWORD:-}" ] || { echo "grafana-folders: GRAFANA_ADMIN_PASSWORD is empty" >&2; exit 1; }
AUTH="Authorization: Basic $(printf '%s:%s' "${GRAFANA_ADMIN_USER:-admin}" "$GRAFANA_ADMIN_PASSWORD" | base64 | tr -d '\n')"

set_folder() { # uid, permissions JSON
  i=0
  until wget -q -O /dev/null --header "$AUTH" "$G/api/folders/$1"; do
    i=$((i + 1))
    [ "$i" -lt 60 ] || { echo "grafana-folders: folder $1 not provisioned after 5 minutes" >&2; exit 1; }
    sleep 5
  done
  wget -q -O /dev/null --header "$AUTH" --header "Content-Type: application/json" --post-data "$2" \
    "$G/api/folders/$1/permissions"
  echo "grafana-folders: $1 in place"
}

set_folder ehimaya-tech '{"items":[{"role":"Editor","permission":1}]}'
set_folder ehimaya-ops '{"items":[{"role":"Viewer","permission":1},{"role":"Editor","permission":1}]}'
