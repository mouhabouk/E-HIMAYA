#!/bin/sh
# Who may open each folder of dashboards in Grafana itself (service grafana-init, profile "monitoring"; Yamen,
# 2026-12-07: «لا نجد لمستعمل قاعة إظهار لحالة الخوادم»). Run at every start, after Grafana answers:
#   ehimaya-tech  «ء-حماية · تقني»              Admin (system administrator) and Editor (security administrator) only;
#   ehimaya-ops   «ء-حماية · العمليات واللجان»   Viewer too (rooms and committees, the role grafana-user gives them).
# Grafana's own permissions API, inside the compose network only: Caddy refuses a Basic Authorization header from
# outside (infra/caddy/Caddyfile), and the admin password stays in .env (GRAFANA_ADMIN_PASSWORD), never printed.
#
# Also the read-only account through which Claude reads Grafana (mcp-grafana, docs/monitoring/claude-mcp.md; Yamen,
# 2026-12-07): with GRAFANA_MCP=on in .env, the service account «ehimaya-claude-mcp» exists, enabled, role Viewer, and
# may open the technical folder as well; otherwise it is disabled (its tokens are refused). Its tokens are made by
# scripts/install/19-grafana-mcp.sh, never here.
set -eu
G=http://grafana:3000
[ -n "${GRAFANA_ADMIN_PASSWORD:-}" ] || { echo "grafana-folders: GRAFANA_ADMIN_PASSWORD is empty" >&2; exit 1; }
AUTH="Authorization: Basic $(printf '%s:%s' "${GRAFANA_ADMIN_USER:-admin}" "$GRAFANA_ADMIN_PASSWORD" | base64 | tr -d '\n')"

wait_folder() { # uid
  i=0
  until wget -q -O /dev/null --header "$AUTH" "$G/api/folders/$1"; do
    i=$((i + 1))
    [ "$i" -lt 60 ] || { echo "grafana-folders: folder $1 not provisioned after 5 minutes" >&2; exit 1; }
    sleep 5
  done
}

set_folder() { # uid, permissions JSON
  wait_folder "$1"
  wget -q -O /dev/null --header "$AUTH" --header "Content-Type: application/json" --post-data "$2" \
    "$G/api/folders/$1/permissions"
  echo "grafana-folders: $1 in place"
}

# The account of Claude (GRAFANA_MCP): JSON without spaces, read with sed (no jq in the image).
SA=ehimaya-claude-mcp
sa_api() { # method, path, [JSON]
  if [ -n "${3:-}" ]; then
    curl -fsS -X "$1" -H "$AUTH" -H "Content-Type: application/json" --data "$3" "$G$2"
  else
    curl -fsS -X "$1" -H "$AUTH" "$G$2"
  fi
}
sa_id() { sa_api GET "/api/serviceaccounts/search?query=$SA" | tr '{' '\n' | grep "\"name\":\"$SA\"" | sed -n 's/^"id":\([0-9]*\),.*/\1/p'; }
wait_folder ehimaya-tech
mcp_item=
id=$(sa_id)
if [ "${GRAFANA_MCP:-off}" = on ]; then
  [ -n "$id" ] || id=$(sa_api POST /api/serviceaccounts "{\"name\":\"$SA\",\"role\":\"Viewer\",\"isDisabled\":false}" |
    sed -n 's/^{"id":\([0-9]*\),.*/\1/p')
  [ -n "$id" ] || { echo "grafana-folders: service account $SA not created" >&2; exit 1; }
  sa_api PATCH "/api/serviceaccounts/$id" '{"role":"Viewer","isDisabled":false}' >/dev/null
  mcp_item=",{\"userId\":$id,\"permission\":1}"
  echo "grafana-folders: $SA on (Viewer, both folders)"
elif [ -n "$id" ]; then
  sa_api PATCH "/api/serviceaccounts/$id" '{"isDisabled":true}' >/dev/null
  echo "grafana-folders: $SA off (disabled)"
fi

set_folder ehimaya-tech "{\"items\":[{\"role\":\"Editor\",\"permission\":1}$mcp_item]}"
set_folder ehimaya-ops '{"items":[{"role":"Viewer","permission":1},{"role":"Editor","permission":1}]}'
