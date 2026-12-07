#!/usr/bin/env bash
# ء-حماية / e-Himaya — الأولوية 9: النشر في الإنتاج (خادم التجربة الميدانية)، الدليل §11 و docs/deploy-production.md.
#
# متى: بعد 03 (والأفضل بعد تجربة 04 و 05). أين: على الخادم الذي تشير إليه أسماء DNS.
#
# قبل التشغيل: خمسة أسماء DNS تشير إلى الخادم، تُكتب في .env:
#   API_HOST (الواجهة البرمجية والرفع)، DASHBOARD_HOST (اللوحة)، PORTAL_HOST (بوابة المؤسسات)، AUTH_HOST (Keycloak)،
#   MEDIA_HOST (البث). و CADDY_TLS = بريد حساب ACME للشهادات العامة، أو internal للعرض دون أسماء حقيقية.
#
# ما يفعله:
#   1. يتحقق من الأسماء الخمسة ومن أنها تُحلّ إلى عنوان؛
#   2. يفرّغ قيم المحاكيات (STREAM_SIM_TOKEN و TELEPHONY_SIM_*): الواجهة البرمجية ترفض الإقلاع في الإنتاج بها؛
#   3. يضبط TUSD_CORS_ORIGIN_REGEX من اسمي اللوحة والبوابة، و ENVIRONMENT_BANNER (pilot لخادم التجربة: شريط كهرماني
#      يسمّي البيئة حتى لا تُخلط بيانات التجربة بالحقيقية؛ auto للإنتاج الفعلي دون شريط)؛
#   4. يفتح منافذ الإنتاج في الجدار الناري: 80 و 443 (TCP و UDP لـ HTTP/3) لـ Caddy، و 8189/UDP لوسائط WebRTC،
#      و RTSP/RTMP من شبكة الكاميرات CAMERA_CIDR فقط، والهاتف (SIP و RTP) من عنوان SBC المشغّل فقط إن حُدد SBC_IP؛
#   5. يبني ويشغّل بـ compose.prod.yml وينتظر الجاهزية (--wait). ترتيب الإقلاع: postgres، db-roles، migrate، api و worker، caddy؛
#   6. يحدّث في Keycloak روابط العودة (Valid redirect URIs و Web origins) لعميلي اللوحة والبوابة إلى أسماء الإنتاج؛
#   7. فحوص ما بعد النشر: /health/ready = 200، /docs = 404 (الوثائق مخفية)، /metrics = 404 من الخارج،
#      رأسا HSTS و CSP على اللوحة، ثم اختبار الدخان على العنوان العام.
#
# الاستعمال: BANNER=pilot CAMERA_CIDR=10.30.0.0/24 SBC_IP=41.x.x.x scripts/install/09-production-deploy.sh
#            LAN=1 ... (على شبكة الديوان دون إنترنت، مع الحساسات والكاميرات والدرون: يضيف compose.lan.yml)
# بعده: scripts/install/10-monitoring.sh
source "$(dirname "$0")/00-common.sh"
require_env_file

cmd=("${COMPOSE_PROD[@]}")
[ "${LAN:-0}" = 1 ] && cmd+=(-f "$ROOT/infra/compose.lan.yml" --profile sensors --profile vision --profile drones)

step "1/7 أسماء DNS"
for v in API_HOST DASHBOARD_HOST PORTAL_HOST AUTH_HOST MEDIA_HOST CADDY_TLS; do
  [ -n "$(env_value "$v")" ] || die "$v فارغ في .env (الدليل §11.1 و §11.2)"
done
for v in API_HOST DASHBOARD_HOST PORTAL_HOST AUTH_HOST MEDIA_HOST; do
  h=$(env_value "$v")
  getent hosts "$h" >/dev/null || warn "$h لا يُحلّ بعد (DNS): شهادة ACME ستفشل حتى يُحلّ"
done
ok "الأسماء مضبوطة"

# Asterisk announces TELEPHONY_EXTERNAL_HOST in SDP and ICE and refuses a name: empty, compose.prod.yml would put
# API_HOST there and the telephony container stops («must be an IPv4 address»), holding back every service after it.
if [ -z "$(env_value TELEPHONY_EXTERNAL_HOST)" ]; then
  ip=$(getent ahostsv4 "$(env_value API_HOST)" | awk 'NR==1{print $1}')
  [ -n "$ip" ] || die "TELEPHONY_EXTERNAL_HOST فارغ و $(env_value API_HOST) لا يُحلّ: ضع عنوان IPv4 العام للخادم في .env"
  set_env TELEPHONY_EXTERNAL_HOST "$ip"
  ok "TELEPHONY_EXTERNAL_HOST=$ip (عنوان API_HOST)"
fi

step "2/7 إفراغ المحاكيات"
for v in STREAM_SIM_TOKEN TELEPHONY_SIM_PASSWORD TELEPHONY_SIM_TOKEN; do set_env "$v" ""; done
ok "لا محاكي في الإنتاج"

step "3/7 الأصول وشريط البيئة"
d=$(env_value DASHBOARD_HOST | sed 's/\./\\./g')
p=$(env_value PORTAL_HOST | sed 's/\./\\./g')
set_env TUSD_CORS_ORIGIN_REGEX "^https://($d|$p)\$"
set_env ENVIRONMENT_BANNER "${BANNER:-auto}"
ok "ENVIRONMENT_BANNER=${BANNER:-auto}"

step "4/7 الجدار الناري للإنتاج"
if command -v ufw >/dev/null 2>&1; then
  as_root ufw allow 80/tcp
  as_root ufw allow 443/tcp
  as_root ufw allow 443/udp
  as_root ufw allow 8189/udp
  if [ -n "${CAMERA_CIDR:-}" ]; then
    as_root ufw allow from "$CAMERA_CIDR" to any port 8554 proto tcp
    as_root ufw allow from "$CAMERA_CIDR" to any port 1935 proto tcp
  fi
  if [ -n "${SBC_IP:-}" ]; then
    as_root ufw allow from "$SBC_IP" to any port 5060,5061 proto tcp
    as_root ufw allow from "$SBC_IP" to any port 5060 proto udp
    as_root ufw allow 10000:10099/udp
  fi
  as_root ufw status numbered | head -30
else
  warn "ufw غير موجود؛ افتح المنافذ يدويًا"
fi

step "5/7 البناء والتشغيل"
# A server first run in development (§7) holds the network ehimaya_default without the production subnet; Docker does
# not change an existing network, so Caddy's fixed address is refused («no configured subnet contains IP address»).
# The containers are stopped and the network removed (volumes kept), then the optional services that ran come back.
net=ehimaya_default
want=$(env_value EDGE_SUBNET); want=${want:-172.31.250.0/24}
have=$(docker network inspect "$net" --format '{{range .IPAM.Config}}{{.Subnet}}{{end}}' 2>/dev/null || true)
extra=()
if [ -n "$have" ] && [ "$have" != "$want" ]; then
  warn "الشبكة $net بنطاق $have لا $want: إيقاف الحاويات وحذف الشبكة (الأحجام تبقى)"
  base=$("${cmd[@]}" config --services | sort)
  mapfile -t extra < <(comm -13 <(echo "$base") \
    <(docker ps --filter label=com.docker.compose.project=ehimaya --format '{{.Label "com.docker.compose.service"}}' | sort -u) |
    grep -vE '^(mailpit|notify-sim|stream-sim|call-sim)$' || true)
  all=(--profile ai --profile vision --profile routing --profile terrain --profile sensors --profile drones
    --profile dev-tools --profile sim --profile maps --profile monitoring --profile logs)
  "${cmd[@]}" "${all[@]}" down --remove-orphans
  docker network rm "$net" 2>/dev/null || true
fi
# --wait counts a one-shot service that no other service waits for (keycloak-sync) as failed once it exits, even with
# code 0 («container ehimaya-keycloak-sync-1 exited (0)»), and the script stopped before 6/7 (guide §11). The long-running
# services are waited for; the one-shot one runs after them and its exit code is checked.
mapfile -t svc < <("${cmd[@]}" config --services | grep -vx keycloak-sync)
"${cmd[@]}" up -d --build --wait "${svc[@]}"
"${cmd[@]}" up keycloak-sync --exit-code-from keycloak-sync >/dev/null || die "keycloak-sync لم ينجح: ${cmd[*]} logs keycloak-sync"
ok "كل الخدمات جاهزة، ومزامنة أسرار Keycloak تمت"
if [ "${#extra[@]}" -gt 0 ]; then
  prof=()
  for p in ai vision routing sensors drones maps; do prof+=(--profile "$p"); done
  "${cmd[@]}" "${prof[@]}" up -d "${extra[@]}"
  ok "عادت الخدمات الاختيارية: ${extra[*]}"
fi

step "6/7 روابط العودة في Keycloak"
kcadm() { "${cmd[@]}" exec -T keycloak /opt/keycloak/bin/kcadm.sh "$@"; }
kcadm config credentials --server http://localhost:8080 --realm master \
  --user "$(env_value KEYCLOAK_ADMIN)" --password "$(env_value KEYCLOAK_ADMIN_PASSWORD)" >/dev/null
for pair in "ehimaya-dashboard:DASHBOARD_HOST" "ehimaya-portal:PORTAL_HOST"; do
  client=${pair%%:*}
  host=$(env_value "${pair#*:}")
  realm=ehimaya-staff
  [ "$client" = ehimaya-portal ] && realm=ehimaya-public
  id=$(kcadm get clients -r "$realm" -q "clientId=$client" --fields id --format csv --noquotes || true)
  if [ -n "$id" ]; then
    kcadm update "clients/$id" -r "$realm" -s "redirectUris=[\"https://$host/*\"]" -s "webOrigins=[\"https://$host\"]"
    ok "$client → https://$host"
  else
    warn "العميل $client غير موجود في $realm: حدّث روابطه يدويًا"
  fi
done
# The citizen app returns to its own id after login (tn.ehimaya.citoyen since 2026-12-07); an install that
# imported the realm before then still holds the old address, so it is set here on every run.
id=$(kcadm get clients -r ehimaya-public -q "clientId=ehimaya-mobile" --fields id --format csv --noquotes || true)
if [ -n "$id" ]; then
  kcadm update "clients/$id" -r ehimaya-public -s 'redirectUris=["tn.ehimaya.citoyen:/oauth2redirect"]'
  ok "ehimaya-mobile → tn.ehimaya.citoyen:/oauth2redirect"
else
  warn "العميل ehimaya-mobile غير موجود في ehimaya-public: حدّث رابط عودته يدويًا"
fi

step "7/7 فحوص ما بعد النشر"
api=https://$(env_value API_HOST)
# CADDY_TLS=internal: Caddy signs with its own CA, which this server does not trust yet; the checks use that root
# (curl --cacert, and SSL_CERT_FILE for the smoke test) instead of failing with 000.
tls=()
if [ "$(env_value CADDY_TLS)" = internal ]; then
  ca=$(mktemp)
  "${cmd[@]}" exec -T caddy cat /data/caddy/pki/authorities/local/root.crt >"$ca" || die "جذر شهادات Caddy غير متاح"
  tls=(--cacert "$ca")
  export SSL_CERT_FILE=$ca
  ok "الفحوص بجذر Caddy الداخلي (الدليل §11.1، الشهادات)"
fi
code() { curl -s "${tls[@]}" -o /dev/null -w '%{http_code}' "$1"; }
[ "$(code "$api/health/ready")" = 200 ] && ok "/health/ready = 200" || die "/health/ready لا يجيب 200"
[ "$(code "$api/docs")" = 404 ] && ok "/docs مخفية" || warn "/docs ظاهرة في الإنتاج"
[ "$(code "$api/metrics")" = 404 ] && ok "/metrics مغلقة من الخارج" || warn "/metrics مفتوحة من الخارج"
headers=$(curl -sI "${tls[@]}" "https://$(env_value DASHBOARD_HOST)/")
grep -qi strict-transport <<<"$headers" && grep -qi content-security <<<"$headers" && ok "HSTS و CSP حاضران" ||
  warn "رأس HSTS أو CSP غائب"
# MediaMTX's HLS port is not published in production (compose.prod ports !override): the stream checks are skipped.
API_URL=$api TUS_URL=$api/api/v1/uploads/ NOTIFY_SIM_URL='' MEDIAMTX_HLS_URL='' python3 "$ROOT/infra/smoke/smoke_test.py"
ok "الإنتاج يعمل. التالي: scripts/install/10-monitoring.sh ثم 07-data-load.sh knowledge مع PROD=1"
