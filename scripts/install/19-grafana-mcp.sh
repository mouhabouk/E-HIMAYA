#!/usr/bin/env bash
# ء-حماية / e-Himaya — الأولوية 19: ربط Claude بـ Grafana عبر MCP (قراءة فقط)، الدليل §11.6.2.
#
# متى: بعد 10-monitoring.sh، وكلما انتهت صلاحية الرمز (90 يوما مبدئيا). أين: على خادم الإنتاج.
#
# ما يفعله:
#   on (المبدئي)
#     1. يكتب GRAFANA_MCP=on في .env ويعيد تشغيل grafana-init: ينشئ حساب الخدمة «ehimaya-claude-mcp» بدور Viewer
#        (قراءة فقط) ويفتح له المجلدين (التقني والعمليات)؛
#     2. يحذف رموز الحساب القديمة وينشئ رمزا جديدا صالحا TOKEN_DAYS يوما (90 مبدئيا)؛
#     3. يضع في ~/ehimaya-grafana-mcp/ (صلاحية 0700): الرمز، وعنوان Grafana، وجذر Caddy إن كان CADDY_TLS=internal،
#        وسكربت إعداد Windows؛ لا يطبع الرمز أبدا. ينقله الحاسوب بـ scp ثم يُحذف المجلد من الخادم (السكربت يذكّر بذلك).
#   off     يحذف كل رموز الحساب ويكتب GRAFANA_MCP=off (grafana-init يعطّل الحساب)، ويحذف المجلد إن بقي.
#   status  حالة الحساب وعدد رموزه وتاريخ انتهائها، دون أي سر.
#
# الاستعمال: scripts/install/19-grafana-mcp.sh [on|off|status]      (TOKEN_DAYS=30 لمدة أقصر)
# بعده: على حاسوب Windows، الخطوات في docs/monitoring/claude-mcp.md (scp ثم setup-grafana-mcp.ps1)
source "$(dirname "$0")/00-common.sh"
require_env_file
need python3 01-system-prepare.sh

SA=ehimaya-claude-mcp
BUNDLE=$HOME/ehimaya-grafana-mcp
MON=("${COMPOSE_PROD[@]}" --profile monitoring)

# gf <METHOD> <PATH> [JSON]: Grafana's API from inside its container (Caddy refuses basic auth from outside). The admin
# password goes through the environment and curl's standard input (-K -), never a command line.
gf() {
  # shellcheck disable=SC2016 # the script runs in the container's sh, which expands it
  GF_PW=$(env_value GRAFANA_ADMIN_PASSWORD) GF_USER=$(env_value GRAFANA_ADMIN_USER) "${MON[@]}" exec -T -e GF_PW -e GF_USER \
    grafana sh -c 'printf "user = \"%s:%s\"\n" "${GF_USER:-admin}" "$GF_PW" | if [ -n "$3" ]; then
      curl -fsS -K - -X "$1" -H "Content-Type: application/json" --data "$3" "http://localhost:3000$2"
    else curl -fsS -K - -X "$1" "http://localhost:3000$2"; fi' sh "$1" "$2" "${3:-}"
}
sa_id() { gf GET "/api/serviceaccounts/search?query=$SA" | python3 -c '
import json, sys
print(next((str(a["id"]) for a in json.load(sys.stdin)["serviceAccounts"] if a["name"] == sys.argv[1]), ""))' "$SA"; }
tokens() { gf GET "/api/serviceaccounts/$1/tokens"; }
delete_tokens() {
  local t
  for t in $(tokens "$1" | python3 -c 'import json, sys; print(" ".join(str(t["id"]) for t in json.load(sys.stdin)))'); do
    gf DELETE "/api/serviceaccounts/$1/tokens/$t" >/dev/null
  done
}
apply_switch() { # on|off: grafana-init creates, enables or disables the account (infra/grafana/grafana-folders.sh)
  set_env GRAFANA_MCP "$1"
  "${MON[@]}" up -d --force-recreate grafana-init
  local i
  for i in $(seq 1 60); do
    grep -q 'ehimaya-ops in place' <<<"$("${MON[@]}" logs grafana-init 2>&1)" && break
    [ "$i" -lt 60 ] || die "grafana-init لم ينته: ${MON[*]} logs grafana-init (§11.6.1)"
    sleep 3
  done
  "${MON[@]}" logs grafana-init 2>&1 | grep "$SA" | tail -1 || true
}

[ -n "$(env_value GRAFANA_ADMIN_PASSWORD)" ] || die "GRAFANA_ADMIN_PASSWORD فارغ: شغّل أولا 10-monitoring.sh (§11.6.1)"
grep -qx grafana <<<"$("${MON[@]}" ps --status running --services 2>/dev/null)" || die "Grafana متوقف: شغّل أولا 10-monitoring.sh"

case "${1:-on}" in
on)
  host=$(env_value GRAFANA_HOST)
  [ -n "$host" ] || die "GRAFANA_HOST فارغ في .env: شغّل أولا 10-monitoring.sh"
  days=${TOKEN_DAYS:-90}
  [[ $days =~ ^[0-9]+$ ]] && [ "$days" -ge 1 ] && [ "$days" -le 365 ] || die "TOKEN_DAYS بين 1 و 365"

  step "1/3 حساب الخدمة $SA (Viewer، قراءة فقط)"
  apply_switch on
  id=$(sa_id)
  [ -n "$id" ] || die "الحساب $SA غير موجود بعد grafana-init: ${MON[*]} logs grafana-init"
  ok "الحساب مفعّل، بدور Viewer، ويرى المجلدين"

  step "2/3 رمز جديد صالح $days يوما (القديمة تُحذف)"
  delete_tokens "$id"
  rm -rf "$BUNDLE"
  (umask 077 && mkdir -p "$BUNDLE")
  gf POST "/api/serviceaccounts/$id/tokens" "{\"name\":\"claude-$(date +%Y%m%d-%H%M)\",\"secondsToLive\":$((days * 86400))}" |
    (umask 077 && python3 -c 'import json, sys; sys.stdout.write(json.load(sys.stdin)["key"] + "\n")' >"$BUNDLE/token")
  [ -s "$BUNDLE/token" ] || die "لم يُنشأ الرمز"
  ok "الرمز في $BUNDLE/token (0600، لا يُطبع)، ينتهي في $(date -d "+$days days" +%F)"

  step "3/3 ما ينقله الحاسوب"
  printf 'https://%s\n' "$host" >"$BUNDLE/grafana-url.txt"
  if [ "$(env_value CADDY_TLS)" = internal ] || [ -z "$(env_value CADDY_TLS)" ]; then
    "${COMPOSE_PROD[@]}" exec -T caddy cat /data/caddy/pki/authorities/local/root.crt >"$BUNDLE/caddy-root.crt"
    ok "جذر Caddy (CADDY_TLS=internal): caddy-root.crt"
  fi
  cp "$ROOT/scripts/claude-mcp/windows/setup-grafana-mcp.ps1" "$BUNDLE/"
  chmod 0600 "$BUNDLE"/*
  ok "على حاسوب Windows (PowerShell عادي، لا مسؤول):"
  # shellcheck disable=SC2016 # PowerShell's $env, printed as it is
  printf '    scp -r %s@<عنوان الخادم>:ehimaya-grafana-mcp $env:TEMP\\\n' "$(id -un)"
  # shellcheck disable=SC2016
  printf '    powershell -NoProfile -ExecutionPolicy Bypass -File $env:TEMP\\ehimaya-grafana-mcp\\setup-grafana-mcp.ps1\n'
  warn "بعد النقل احذف النسخة من الخادم: rm -rf ~/ehimaya-grafana-mcp (docs/monitoring/claude-mcp.md)"
  ;;
off)
  step "1/2 حذف كل رموز $SA"
  id=$(sa_id)
  if [ -n "$id" ]; then delete_tokens "$id" && ok "حُذفت"; else ok "لا حساب"; fi
  rm -rf "$BUNDLE"
  step "2/2 تعطيل الحساب (GRAFANA_MCP=off)"
  apply_switch off
  ok "Claude لا يصل إلى Grafana بعد الآن؛ احذف الإعداد من الحاسوب بـ setup-grafana-mcp.ps1 -Remove"
  ;;
status)
  echo "GRAFANA_MCP=$(env_value GRAFANA_MCP)"
  id=$(sa_id)
  if [ -z "$id" ]; then
    echo "لا حساب $SA"
  else
    gf GET "/api/serviceaccounts/$id" | python3 -c '
import json, sys
a = json.load(sys.stdin)
print("الحساب:", a["name"], "· الدور:", a["role"], "· معطّل" if a["isDisabled"] else "· مفعّل")'
    tokens "$id" | python3 -c '
import json, sys
t = json.load(sys.stdin)
print("الرموز:", len(t))
for k in t:
    print(" ", k["name"], "· ينتهي:", (k.get("expiration") or "أبدا")[:10], "· منتهٍ" if k.get("hasExpired") else "",
          "· آخر استعمال:", (k.get("lastUsedAt") or "لم يُستعمل")[:16])'
  fi
  [ -e "$BUNDLE" ] && warn "$BUNDLE ما زال على الخادم: احذفه بعد النقل (rm -rf ~/ehimaya-grafana-mcp)"
  true
  ;;
*) die "الاستعمال: $0 [on|off|status]" ;;
esac
