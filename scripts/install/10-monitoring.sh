#!/usr/bin/env bash
# ء-حماية / e-Himaya — الأولوية 10: المراقبة والتنبيه في الإنتاج، الدليل §11.6.
#
# متى: بعد 09-production-deploy.sh. أين: على خادم الإنتاج.
#
# ما يفعله:
#   1. يكتب ملفي الأسرار اللذين يقرؤهما Prometheus من .env (METRICS_TOKEN و MEDIAMTX_API_PASSWORD) في
#      infra/monitoring/secrets بصلاحية 0400، دون طباعتهما؛
#   2. يكمل .env لـ Grafana (§11.6.1): GRAFANA_HOST (مبدئيا grafana.<نطاق اللوحة>)، GRAFANA_OAUTH_SECRET و
#      GRAFANA_ADMIN_PASSWORD (عشوائيان إن غابا)، و GRAFANA_PUBLIC_URL، دون طباعة الأسرار؛
#   3. يزامن Keycloak (العميل ehimaya-grafana)، يعيد بناء اللوحة (CSP تسمح بإطار Grafana)، ويحدّث api و worker
#      (GRAFANA_PUBLIC_URL)، و postgres و backup (سطر replication للنسخة الليلية)؛
#   4. يشغّل الملف monitoring: Prometheus و Alertmanager و backup-metrics و Grafana و node-exporter و cAdvisor؛
#   5. يذكّر بوجهة التنبيهات (infra/monitoring/alertmanager.yml) وبقواعدها (alerts.yml، منها WalArchiveLag و BaseBackupMissing).
#
# الاستعمال: scripts/install/10-monitoring.sh
# بعده: scripts/install/11-backup-check.sh (صباح اليوم التالي، بعد أول نسخة ليلية)
source "$(dirname "$0")/00-common.sh"
require_env_file

step "1/4 ملفات الأسرار"
dir=$ROOT/infra/monitoring/secrets
mkdir -p "$dir"
for pair in metrics_token:METRICS_TOKEN mediamtx_api_password:MEDIAMTX_API_PASSWORD; do
  f=$dir/${pair%%:*}
  [ -n "$(env_value "${pair#*:}")" ] || die "${pair#*:} فارغ في .env"
  # Prometheus runs as nobody (65534) in its container: the file is handed to that user, read-only (0400). A previous
  # run left it to that user, so it is removed first (guide §11.6: «unable to read authorization credentials»).
  [ -e "$f" ] && as_root rm -f "$f"
  (umask 077 && env_value "${pair#*:}" >"$f")
  chmod 0400 "$f"
  as_root chown 65534:65534 "$f"
done
ok "كُتبت بصلاحية 0400 للمستخدم 65534 (nobody، مستخدم Prometheus)"

step "2/4 إعداد Grafana في .env"
dash=$(env_value DASHBOARD_HOST)
[ -n "$dash" ] || die "DASHBOARD_HOST فارغ في .env (القسم 11.2)"
host=$(env_value GRAFANA_HOST)
if [ -z "$host" ]; then
  host="grafana.${dash#*.}"
  set_env GRAFANA_HOST "$host"
  warn "GRAFANA_HOST=$host: أضف سجل DNS له يشير إلى الخادم (تحت نطاق اللوحة نفسه)"
fi
for name in GRAFANA_OAUTH_SECRET GRAFANA_ADMIN_PASSWORD; do
  [ -n "$(env_value "$name")" ] || set_env "$name" "$(openssl rand -hex 32)"
done
set_env GRAFANA_PUBLIC_URL "https://$host"
ok "Grafana على https://$host (الأسرار في .env، لا تُطبع)"

step "3/4 Keycloak واللوحة والقاعدة"
# The images first: after a pull, postgres reads a file of its new image (hba_file), and keycloak-sync waits for a
# healthy postgres, so syncing before the build stopped the script («container ehimaya-postgres-1 is unhealthy», §11.7).
# api too: the route Grafana asks for the role (/api/v1/monitoring/grafana-user) is in the API image («IdP did not
# return a role attribute» while the old image answered 404).
"${COMPOSE_PROD[@]}" build dashboard postgres api
"${COMPOSE_PROD[@]}" up -d --wait postgres
"${COMPOSE_PROD[@]}" up -d keycloak-sync
"${COMPOSE_PROD[@]}" up -d dashboard api worker backup caddy

step "4/4 تشغيل المراقبة"
"${COMPOSE_PROD[@]}" --profile monitoring up -d --wait grafana
# Grafana keeps the admin password of its first start: one started before this script (an «up» with the monitoring
# profile) holds the default one, and grafana-init is then refused until Grafana blocks it. The password of .env is
# set on every run, passed through the environment so it is never printed nor put on a command line.
gf_ok=0
for _ in 1 2 3 4 5 6 7 8 9 10; do
  if GF_PW=$(env_value GRAFANA_ADMIN_PASSWORD) "${COMPOSE_PROD[@]}" --profile monitoring exec -T -e GF_PW grafana \
    sh -c 'grafana cli admin reset-admin-password "$GF_PW"' >/dev/null 2>&1; then gf_ok=1; break; fi
  sleep 3 # first start: Grafana is still creating its database
done
[ "$gf_ok" = 1 ] && ok "كلمة مرور مدير Grafana مطابقة لـ .env" || warn "كلمة مرور مدير Grafana لم تُضبط (§11.6.1)"
"${COMPOSE_PROD[@]}" --profile monitoring up -d --force-recreate grafana-init
"${COMPOSE_PROD[@]}" --profile monitoring up -d
"${COMPOSE_PROD[@]}" --profile monitoring ps --format 'table {{.Service}}\t{{.State}}' | grep -Ei 'prometheus|alertmanager|backup-metrics|grafana|node|cadvisor' || true
"${COMPOSE_PROD[@]}" logs --tail 5 keycloak-sync 2>&1 | grep -i grafana || warn "keycloak-sync لم يذكر العميل ehimaya-grafana: راجع سجله (logs keycloak-sync)"
warn "تأكد من وجهة التنبيهات (البريد أو الهاتف) في infra/monitoring/alertmanager.yml"
ok "افتح https://$host: الدخول بحساب المنظومة، ثم المجلد «ء-حماية» (§11.6.1)"
ok "التالي: scripts/install/11-backup-check.sh بعد أول نسخة ليلية"
