#!/usr/bin/env bash
# ء-حماية / e-Himaya — الأولوية 18: التركيز في منطقة DMZ (بوابة الإنترنت وجدار تطبيقات الويب وكشف التسلل)، الدليل §20.
#
# متى: بعد 09 على الخادم الداخلي، حين تُفتح المنظومة على الإنترنت (المواطنون والتطبيقات من خارج شبكة الديوان).
# أين: كل أمر على جهازه: «inner» على الخادم الداخلي، و«edge» و«ids» و«check» على خادم DMZ، من جذر المستودع.
#
# الأوامر:
#   inner   الخادم الداخلي: يكتب DMZ_PROXY_IP و KEYCLOAK_ADMIN_ALLOW (شبكة الإدارة وحدها) و CADDY_TLS=internal في .env،
#           ويعيد إنشاء caddy و api و worker و mediamtx بالإعداد الجديد، ويصدّر جذر Caddy الداخلي إلى /tmp/caddy-root.crt
#   edge    خادم DMZ: يتحقق من infra/dmz/.env و inner-root.crt، ومن أن الخادم الداخلي يجيب على 443 وحده، ويثبّت
#           حفظ السجلات 14 يوما، ومرحّل الفيديو المباشر إن طُلب (WEBRTC_RELAY=1)، ثم يبني البوابة ويشغّلها ويفحصها
#   ids     خادم DMZ: Suricata 7 (كشف التسلل، تنبيهات فقط) بقواعد ET Open وقواعد المنظومة، وتحديثها اليومي
#   check   خادم DMZ: الفحوص كلها (قراءة فقط): البوابة، الصفحات المرفوضة، جدار التطبيقات، المنافذ المغلقة نحو الداخل، IDS
#
# الاستعمال: DMZ_PROXY_IP=<عنوان خادم DMZ> ADMIN_CIDR=<شبكة الإدارة> scripts/install/18-dmz-edge.sh inner
#            DMZ_IF=<واجهة DMZ> scripts/install/18-dmz-edge.sh edge
#            DMZ_IF=<واجهة DMZ> ADMIN_CIDR=<شبكة الإدارة> scripts/install/18-dmz-edge.sh ids
#            scripts/install/18-dmz-edge.sh check
# متغيرات اختيارية: WEBRTC_PUBLIC_IP (inner: العنوان العام للبث المباشر)، WEBRTC_RELAY=1 (edge: مرحّل UDP 8189)،
# ASSUME_YES=1 (دون أسئلة).
# بعده: فحص من خارج الشبكة (§20.9)، ثم أسبوع WAF_MODE=DetectionOnly، ثم WAF_MODE=On (§20.5.3).
source "$(dirname "$0")/00-common.sh"

DMZ_DIR="$ROOT/infra/dmz"
DMZ_ENV="$DMZ_DIR/.env"
DMZ_COMPOSE=(docker compose --env-file "$DMZ_ENV" -f "$DMZ_DIR/compose.dmz.yml")
NAMES=(API_HOST DASHBOARD_HOST PORTAL_HOST AUTH_HOST MEDIA_HOST)

dmz_value() { grep -E "^$1=" "$DMZ_ENV" 2>/dev/null | tail -1 | cut -d= -f2- || true; }

# in_ranges <عنوان> <نطاقات مفصولة بفاصلة أو فراغ>: صحيح إن كان العنوان داخل أحدها.
in_ranges() {
  python3 - "$1" "$2" <<'PY'
import ipaddress, sys
ip = ipaddress.ip_address(sys.argv[1])
nets = [n for n in sys.argv[2].replace(",", " ").split() if n]
private = ("private_ranges" in nets)
sys.exit(0 if private and ip.is_private or any(ip in ipaddress.ip_network(n, strict=False) for n in nets if n != "private_ranges") else 1)
PY
}

cmd_inner() {
  require_env_file
  need docker 02-docker-install.sh
  [ -n "${DMZ_PROXY_IP:-}" ] || die "DMZ_PROXY_IP فارغ: عنوان خادم DMZ كما يراه الخادم الداخلي (دون NAT بينهما)، الدليل §20.2"
  [ -n "${ADMIN_CIDR:-}" ] || die "ADMIN_CIDR فارغ: شبكة الإدارة و VPN التي تفتح إدارة Keycloak، الدليل §20.4.1"
  python3 -c "import ipaddress,sys; ipaddress.ip_address(sys.argv[1])" "$DMZ_PROXY_IP" 2>/dev/null || die "DMZ_PROXY_IP ليس عنوان IPv4: $DMZ_PROXY_IP"
  if in_ranges "$DMZ_PROXY_IP" "$ADMIN_CIDR"; then
    die "خادم DMZ ($DMZ_PROXY_IP) داخل ADMIN_CIDR: إدارة Keycloak ستُفتح للإنترنت عبره. اختر شبكة إدارة لا تضمّه"
  fi

  step "1/4 الإعداد في .env"
  set_env DMZ_PROXY_IP "$DMZ_PROXY_IP"
  set_env KEYCLOAK_ADMIN_ALLOW "${ADMIN_CIDR//,/ }"
  ok "DMZ_PROXY_IP و KEYCLOAK_ADMIN_ALLOW (شبكة الإدارة وحدها، لا private_ranges)"
  tls=$(env_value CADDY_TLS)
  if [ "$tls" != internal ]; then
    warn "CADDY_TLS=$tls: الخادم الداخلي لا يصله الإنترنت، فشهادة ACME تفشل هنا. الشهادة العامة على خادم DMZ وحده"
    confirm "كتابة CADDY_TLS=internal (أجهزة الشبكة الداخلية تثق بجذر Caddy، §10.2 من دليل الإجراءات)؟" || die "توقف"
    set_env CADDY_TLS internal
  fi
  if [ -n "${WEBRTC_PUBLIC_IP:-}" ]; then
    inner_ip=$(hostname -I | awk '{print $1}')
    set_env MEDIAMTX_WEBRTC_HOSTS "$WEBRTC_PUBLIC_IP,$inner_ip"
    ok "MEDIAMTX_WEBRTC_HOSTS=$WEBRTC_PUBLIC_IP,$inner_ip (الهواتف على الإنترنت عبر مرحّل DMZ، وأجهزة الداخل مباشرة)"
  fi

  step "2/4 إعادة إنشاء الخدمات التي تغيّر إعدادها (دون بناء)"
  "${COMPOSE_PROD[@]}" up -d --no-build caddy api worker mediamtx
  ok "caddy و api و worker و mediamtx بالإعداد الجديد"

  step "3/4 الإعداد كما تراه الحاويات"
  "${COMPOSE_PROD[@]}" exec -T api printenv FORWARDED_ALLOW_IPS | grep -q "$DMZ_PROXY_IP" \
    || die "FORWARDED_ALLOW_IPS في api لا يضم $DMZ_PROXY_IP: compose.prod.yml قديم؟ git pull --ff-only ثم أعد"
  ok "api يثق بخادم DMZ في X-Forwarded-For (حدود الطلبات لكل مستعمل لا لـ DMZ كله)"
  "${COMPOSE_PROD[@]}" exec -T caddy printenv DMZ_PROXY_IP | grep -qx "$DMZ_PROXY_IP" \
    || die "caddy لا يعرف DMZ_PROXY_IP: compose.prod.yml قديم؟ git pull --ff-only ثم أعد"
  ok "Grafana داخلي فقط: Caddy يرفض (403) كل طلب له يصل من خادم DMZ (docs/monitoring/grafana.md §8)"

  step "4/4 جذر Caddy الداخلي لخادم DMZ"
  "${COMPOSE_PROD[@]}" exec -T caddy cat /data/caddy/pki/authorities/local/root.crt > /tmp/caddy-root.crt
  openssl x509 -in /tmp/caddy-root.crt -noout -subject -enddate
  ok "/tmp/caddy-root.crt. انسخه إلى خادم DMZ (من جهاز الإدارة، الدليل §20.4.3):"
  echo "    scp $(id -un)@<INNER_IP>:/tmp/caddy-root.crt <مستخدم>@<DMZ_HOST>:/opt/ehimaya/infra/dmz/inner-root.crt"
}

check_dmz_env() {
  [ -f "$DMZ_ENV" ] || die "infra/dmz/.env غير موجود: cp infra/dmz/.env.example infra/dmz/.env ثم املأه (§20.4.2)"
  for v in "${NAMES[@]}" INNER_IP CADDY_TLS; do
    [ -n "$(dmz_value "$v")" ] || die "$v فارغ في infra/dmz/.env (§20.4.2)"
  done
  mode=$(dmz_value WAF_MODE)
  case "${mode:-DetectionOnly}" in On | DetectionOnly) ;; *) die "WAF_MODE=$mode: القيم المقبولة On أو DetectionOnly" ;; esac
  [ -s "$DMZ_DIR/inner-root.crt" ] || die "infra/dmz/inner-root.crt غير موجود: أخرجه بـ «18-dmz-edge.sh inner» على الخادم الداخلي وانسخه (§20.4.3)"
  openssl x509 -in "$DMZ_DIR/inner-root.crt" -noout 2>/dev/null || die "inner-root.crt ليس شهادة: انسخه من جديد (scp، لا نسخ ولصق نص)"
}

cmd_edge() {
  need docker 02-docker-install.sh
  need curl 01-system-prepare.sh
  step "1/6 الإعداد"
  check_dmz_env
  inner=$(dmz_value INNER_IP)
  api=$(dmz_value API_HOST)
  ok "infra/dmz/.env و inner-root.crt (WAF_MODE=$(dmz_value WAF_MODE))"

  step "2/6 الطريق إلى الخادم الداخلي ($inner:443)"
  timeout 5 bash -c "</dev/tcp/$inner/443" 2>/dev/null \
    || die "لا يصل خادم DMZ إلى $inner:443: قاعدة الجدار الداخلي (§20.3.2، السطر 1)، أو INNER_IP خاطئ"
  code=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 10 --cacert "$DMZ_DIR/inner-root.crt" \
    --resolve "$api:443:$inner" "https://$api/health/ready" || true)
  [ "$code" = 200 ] || die "https://$api/health/ready عبر $inner أجاب «$code» لا 200 (000: شهادة أو اسم، الدليل §20.13)"
  ok "الخادم الداخلي يجيب 200 بشهادته الداخلية"

  step "3/6 السجلات (14 يوما)"
  as_root mkdir -p /var/log/ehimaya-dmz/coraza
  as_root chmod 0750 /var/log/ehimaya-dmz /var/log/ehimaya-dmz/coraza
  as_root install -m 0644 "$DMZ_DIR/logrotate.conf" /etc/logrotate.d/ehimaya-dmz
  ok "/var/log/ehimaya-dmz/coraza، و /etc/logrotate.d/ehimaya-dmz"

  step "4/6 مرحّل الفيديو المباشر (WEBRTC_RELAY=${WEBRTC_RELAY:-0})"
  if [ "${WEBRTC_RELAY:-0}" = 1 ]; then
    [ -n "${DMZ_IF:-}" ] || die "DMZ_IF فارغ: الواجهة التي يصل منها الإنترنت (ip -br a)"
    as_root mkdir -p /etc/ehimaya
    sed -e "s/@INNER_IP@/$inner/g" -e "s/@DMZ_IF@/$DMZ_IF/g" "$DMZ_DIR/nftables/dmz-webrtc-relay.nft" \
      | as_root tee /etc/ehimaya/dmz-webrtc-relay.nft >/dev/null
    as_root nft -c -f /etc/ehimaya/dmz-webrtc-relay.nft
    as_root tee /etc/systemd/system/ehimaya-dmz-relay.service >/dev/null <<EOF
[Unit]
Description=e-Himaya DMZ relay of WebRTC media (UDP 8189) to the internal server (install guide §20.7)
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStartPre=-/usr/sbin/nft delete table ip ehimaya_relay
ExecStart=/usr/sbin/nft -f /etc/ehimaya/dmz-webrtc-relay.nft
# Docker drops forwarded traffic that is not for a container: open the relay in DOCKER-USER.
ExecStart=/bin/sh -c 'iptables -C DOCKER-USER -p udp -d $inner --dport 8189 -j ACCEPT 2>/dev/null || iptables -I DOCKER-USER -p udp -d $inner --dport 8189 -j ACCEPT'
ExecStart=/bin/sh -c 'iptables -C DOCKER-USER -p udp -s $inner --sport 8189 -j ACCEPT 2>/dev/null || iptables -I DOCKER-USER -p udp -s $inner --sport 8189 -j ACCEPT'
ExecStop=/usr/sbin/nft delete table ip ehimaya_relay

[Install]
WantedBy=multi-user.target
EOF
    as_root systemctl daemon-reload
    as_root systemctl enable --now ehimaya-dmz-relay.service
    ok "UDP 8189 ← $DMZ_IF → $inner:8189 (أعد «inner» بـ WEBRTC_PUBLIC_IP على الخادم الداخلي)"
  else
    ok "دون مرحّل: البث المباشر من الهواتف داخل الشبكة فقط (§20.7)"
  fi

  step "5/6 بناء البوابة وتشغيلها (أول مرة: بضع دقائق، Caddy مع Coraza)"
  "${DMZ_COMPOSE[@]}" up -d --build --wait
  ok "ehimaya-dmz-edge-1 يعمل"

  step "6/6 الفحوص"
  cmd_check
}

cmd_ids() {
  [ -n "${DMZ_IF:-}" ] || die "DMZ_IF فارغ: الواجهة التي يراقبها Suricata (ip -br a)"
  [ -n "${ADMIN_CIDR:-}" ] || die "ADMIN_CIDR فارغ: شبكة الإدارة (قاعدة SSH من خارجها)"
  [ -f "$DMZ_ENV" ] || die "infra/dmz/.env غير موجود: «edge» أولا"
  dmz_host=$(ip -4 -o addr show dev "$DMZ_IF" | awk '{print $4}' | cut -d/ -f1 | head -1)
  [ -n "$dmz_host" ] || die "لا عنوان IPv4 على $DMZ_IF"
  inner=$(dmz_value INNER_IP)

  step "1/4 Suricata 7 من مستودع Ubuntu"
  as_root apt-get install -y suricata
  suricata -V

  step "2/4 إعداد المنظومة (تنبيهات فقط، 14 يوما)"
  sed -e "s/@DMZ_IF@/$DMZ_IF/g" -e "s/@DMZ_HOST@/$dmz_host/g" -e "s/@INNER_IP@/$inner/g" -e "s#@ADMIN_CIDR@#${ADMIN_CIDR//,/, }#g" \
    "$DMZ_DIR/suricata/ehimaya.yaml" | as_root tee /etc/suricata/ehimaya.yaml >/dev/null
  as_root mkdir -p /etc/suricata/rules
  as_root install -m 0644 "$DMZ_DIR/suricata/ehimaya.rules" /etc/suricata/rules/ehimaya.rules
  grep -q '^include: /etc/suricata/ehimaya.yaml' /etc/suricata/suricata.yaml \
    || echo 'include: /etc/suricata/ehimaya.yaml' | as_root tee -a /etc/suricata/suricata.yaml >/dev/null
  # The package rotates weekly: daily and 14 days, like the WAF audit log.
  as_root tee /etc/logrotate.d/suricata >/dev/null <<'EOF'
/var/log/suricata/*.log
/var/log/suricata/*.json
{
	daily
	rotate 14
	maxage 14
	missingok
	compress
	copytruncate
	sharedscripts
	postrotate
		/bin/kill -HUP $(cat /run/suricata.pid 2>/dev/null) 2>/dev/null || true
	endscript
}
EOF
  ok "HOME_NET=$dmz_host، INNER_SERVER=$inner، ADMIN_NET=$ADMIN_CIDR"

  step "3/4 القواعد (ET Open) وتحديثها اليومي"
  as_root suricata-update
  as_root tee /etc/cron.d/ehimaya-suricata-update >/dev/null <<'EOF'
# e-Himaya (install guide §20.6): daily rules update, then reload without restart.
17 4 * * * root /usr/bin/suricata-update -q && /usr/bin/suricatasc -c reload-rules >/dev/null
EOF
  as_root suricata -T -c /etc/suricata/suricata.yaml
  ok "القواعد محمّلة"

  step "4/4 التشغيل"
  as_root systemctl enable suricata
  as_root systemctl restart suricata
  sleep 5
  systemctl is-active --quiet suricata || die "suricata لا يعمل: sudo journalctl -u suricata -n 50"
  ok "Suricata يعمل. التنبيهات: sudo tail -f /var/log/suricata/eve.json | grep '\"event_type\":\"alert\"'"
}

cmd_check() {
  need curl 01-system-prepare.sh
  check_dmz_env
  local fail=0 inner api auth media dash ca=() code
  inner=$(dmz_value INNER_IP) api=$(dmz_value API_HOST) auth=$(dmz_value AUTH_HOST) media=$(dmz_value MEDIA_HOST)
  dash=$(dmz_value DASHBOARD_HOST)
  bad() { warn "✖ $*"; fail=$((fail + 1)); }
  good() { ok "$*"; }

  step "البوابة"
  [ "$(docker inspect -f '{{.State.Health.Status}}' ehimaya-dmz-edge-1 2>/dev/null)" = healthy ] \
    && good "ehimaya-dmz-edge-1 healthy" || bad "ehimaya-dmz-edge-1 ليس healthy: ${DMZ_COMPOSE[*]} logs --tail 50 edge"
  if [ "$(dmz_value CADDY_TLS)" = internal ]; then
    docker exec ehimaya-dmz-edge-1 cat /data/caddy/pki/authorities/local/root.crt > /tmp/edge-root.crt 2>/dev/null
    ca=(--cacert /tmp/edge-root.crt)
  fi
  # get <اسم> <مسار> [خيارات curl]: رمز HTTP عبر البوابة نفسها (127.0.0.1).
  get() {
    local host=$1 path=$2
    shift 2
    curl -sS -o /dev/null -w '%{http_code}' --max-time 15 "${ca[@]}" --resolve "$host:443:127.0.0.1" "$@" "https://$host$path" 2>/dev/null || true
  }
  expect() {
    local want=$1 what=$2 got=$3
    [ "$got" = "$want" ] && good "$what: $got" || bad "$what: «$got» والمنتظر $want"
  }
  expect 200 "https://$api/health/ready" "$(get "$api" /health/ready)"
  expect 200 "https://$dash/" "$(get "$dash" /)"
  expect 200 "https://$auth/realms/ehimaya/.well-known/openid-configuration" "$(get "$auth" /realms/ehimaya/.well-known/openid-configuration)"

  step "ما لا يُفتح من الإنترنت أبدا"
  expect 404 "/docs" "$(get "$api" /docs)"
  expect 404 "/metrics" "$(get "$api" /metrics)"
  expect 404 "/internal/tusd-hooks" "$(get "$api" /internal/tusd-hooks -X POST)"
  expect 403 "إدارة Keycloak /admin/" "$(get "$auth" /admin/master/console/)"
  expect 403 "/realms/master" "$(get "$auth" /realms/master/protocol/openid-connect/auth)"
  expect 405 "الكتابة على $media" "$(get "$media" /x -X PUT --data x)"
  # Grafana stays internal (docs/monitoring/grafana.md §8): this gateway does not carry its name (the request falls on
  # no site), and the inner Caddy refuses it even when asked straight from this host (403).
  local grafana=${GRAFANA_HOST:-grafana.${dash#*.}}
  code=$(get "$grafana" /login)
  case "$code" in 200 | 302) bad "Grafana ($grafana) يُفتح عبر البوابة: احذف اسمه من infra/dmz/Caddyfile" ;; *) good "Grafana ليس على البوابة ($code)" ;; esac
  code=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 15 --cacert "$DMZ_DIR/inner-root.crt" \
    --resolve "$grafana:443:$inner" "https://$grafana/login" 2>/dev/null || true)
  case "$code" in
    403) good "Grafana من خادم DMZ مباشرة إلى $inner: 403" ;;
    200 | 302) bad "Grafana يُفتح من خادم DMZ ($code): DMZ_PROXY_IP في .env الخادم الداخلي ثم «18-dmz-edge.sh inner» (19.12)" ;;
    *) warn "Grafana على $inner: «$code» (المراقبة غير مثبّتة، أو GRAFANA_HOST=<الاسم> قبل الأمر)" ;;
  esac

  step "جدار تطبيقات الويب (WAF_MODE=$(dmz_value WAF_MODE))"
  probe="ehimaya_waf_probe_$(date +%s)"
  code=$(get "$api" "/health/ready?$probe=%3Cscript%3Ealert(1)%3C%2Fscript%3E")
  if [ "$(dmz_value WAF_MODE)" = On ]; then
    expect 403 "طلب XSS تجريبي محجوب" "$code"
  else
    sleep 1
    as_root grep -q "$probe" /var/log/ehimaya-dmz/coraza/audit.log 2>/dev/null \
      && good "طلب XSS تجريبي مسجّل دون حجب (DetectionOnly)، الرمز $code" \
      || bad "الطلب التجريبي غير مسجّل في /var/log/ehimaya-dmz/coraza/audit.log"
  fi
  expect 200 "بلاغ عادي بالعربية لا يُحجب" "$(get "$api" "/health/ready?q=%D8%AD%D8%B1%D9%8A%D9%82%20%D9%81%D9%8A%20%D8%BA%D8%A7%D8%A8%D8%A9")"

  step "الطريق نحو الداخل: 443 وحده"
  timeout 5 bash -c "</dev/tcp/$inner/443" 2>/dev/null && good "$inner:443 مفتوح (المنتظر)" || bad "$inner:443 مغلق"
  local open=0
  for p in 22 5432 8000 8080 8088 8333 3100 9090 6379 4222 5060 8554 1935; do
    if timeout 3 bash -c "</dev/tcp/$inner/$p" 2>/dev/null; then
      bad "$inner:$p مفتوح من DMZ: يُغلق في الجدار الداخلي (§20.3.2)"
      open=$((open + 1))
    fi
  done
  [ "$open" = 0 ] && good "المنافذ الأخرى نحو الداخل مغلقة (13 منفذا)"

  step "كشف التسلل"
  if command -v suricata >/dev/null; then
    systemctl is-active --quiet suricata && good "suricata يعمل" || bad "suricata متوقف: sudo journalctl -u suricata -n 50"
  else
    warn "Suricata غير مثبّت بعد: DMZ_IF=<الواجهة> ADMIN_CIDR=<شبكة الإدارة> $0 ids"
  fi

  if [ "$fail" = 0 ]; then
    ok "كل الفحوص ناجحة. بقي فحص من خارج الشبكة (§20.9.2)"
  else
    die "$fail فحص فاشل: الحالة 19.12 من الدليل"
  fi
}

case "${1:-}" in
  inner) cmd_inner ;;
  edge) cmd_edge ;;
  ids) cmd_ids ;;
  check) cmd_check ;;
  *) die "الأمر: inner (الخادم الداخلي) أو edge أو ids أو check (خادم DMZ). الدليل §20" ;;
esac
