#!/usr/bin/env bash
# ء-حماية / e-Himaya — الأولوية 19: مرآة محلية لصور Docker، لإعادة التثبيت والتحديث دون إنترنت، الدليل §13.5.
#
# متى: بعد 10-monitoring.sh (والملفات الاختيارية التي تشغّلها)، وبعد كل ترقية تغيّر صورة (12-upgrade.sh). أين: على
# الخادم، والإنترنت متاح (أو أسماء Docker Hub مفتوحة مؤقتا في الجدار، §20.8).
#
# ما يفعله:
#   setup  يشغّل المرآة (الحاوية ehimaya-mirror، صورة registry:3 مثبّتة بالبصمة، على 127.0.0.1:5000 وحده، الحجم
#          ehimaya-mirror تحت /var/lib/docker) في وضع «سحب عبر ذاكرة» لـ Docker Hub دون انتهاء (proxy.ttl 0)، ويضيفها
#          إلى registry-mirrors في /etc/docker/daemon.json (يسأل قبل إعادة تشغيل Docker: الحاويات تعود وحدها)؛
#   warm   يملأ المرآة بكل صورة مثبّتة بالبصمة في infra/compose*.yml (Grafana و Prometheus و Loki ... وكل صور Docker Hub
#          الأخرى): البيانات الوصفية وكل الطبقات لمنصة الخادم، لأن «docker pull» وحده يتخطى الطبقات الموجودة فلا تُحفظ؛
#   check  يسأل المرآة عن كل صورة وطبقة (يعمل دون إنترنت: هو فحص الاستعداد). يفشل إن نقص شيء.
# الصور خارج Docker Hub (cAdvisor على gcr.io، وأدوات الخرائط على ghcr.io) لا تمر بالمرآة: تبقى على الخادم (لا
# «docker image prune -a»)، وتنقل بملف إلى خادم آخر (§13.4).
#
# الاستعمال: scripts/install/19-image-mirror.sh setup && scripts/install/19-image-mirror.sh warm
#            scripts/install/19-image-mirror.sh check
# بعده: لا شيء؛ أعد warm بعد كل ترقية.
source "$(dirname "$0")/00-common.sh"

MIRROR_IMAGE=registry:3.1.3@sha256:29172d09b5bc18e830ee72cb587f969766f6305b479daacab52575e1bbc27469
MIRROR_URL=http://127.0.0.1:5000
TOOL=$(dirname "$0")/image-mirror.py

cmd_setup() {
  need docker 02-docker-install.sh
  need python3 01-system-prepare.sh
  step "1/3 المرآة ehimaya-mirror على 127.0.0.1:5000"
  if docker inspect ehimaya-mirror >/dev/null 2>&1; then
    docker start ehimaya-mirror >/dev/null
    ok "موجودة، تعمل"
  else
    docker run -d --name ehimaya-mirror --restart always -p 127.0.0.1:5000:5000 \
      -v ehimaya-mirror:/var/lib/registry \
      -e REGISTRY_PROXY_REMOTEURL=https://registry-1.docker.io -e REGISTRY_PROXY_TTL=0 \
      -e REGISTRY_STORAGE_DELETE_ENABLED=false -e OTEL_TRACES_EXPORTER=none \
      "$MIRROR_IMAGE" >/dev/null
    ok "شُغّلت (سحب عبر ذاكرة لـ Docker Hub، دون انتهاء)"
  fi
  wait_http "$MIRROR_URL/v2/" 30 || die "المرآة لا تجيب على $MIRROR_URL/v2/: docker logs --tail 30 ehimaya-mirror"

  step "2/3 registry-mirrors في /etc/docker/daemon.json"
  daemon=/etc/docker/daemon.json
  merged=$(mktemp)
  as_root cat "$daemon" 2>/dev/null >"$merged.in" || true
  python3 "$(dirname "$0")/docker-daemon-merge.py" "$merged.in" --mirror "$MIRROR_URL" >"$merged" ||
    die "تعذّر دمج $daemon (انظر الرسالة أعلاه)"
  if as_root cmp -s "$merged" "$daemon"; then
    ok "$daemon يذكر المرآة"
  else
    as_root dockerd --validate --config-file "$merged" >/dev/null || die "dockerd يرفض الإعداد المدمج؛ لم يُغيَّر $daemon"
    confirm "إعادة تشغيل Docker لتفعيل المرآة (الحاويات تتوقف لحظات ثم تعود)؟" || die "توقف: $daemon لم يتغيّر"
    as_root test -f "$daemon" && as_root cp -p "$daemon" "$daemon.bak.$(date +%Y%m%d%H%M%S)"
    as_root install -m 0644 "$merged" "$daemon"
    as_root systemctl restart docker
    ok "$daemon: $(tr -d '\n ' <"$merged")"
  fi
  rm -f "$merged" "$merged.in"

  step "3/3 ما يراه Docker"
  docker info --format '{{json .RegistryConfig.Mirrors}}' | grep -q "127.0.0.1:5000" ||
    die "Docker لا يذكر المرآة (docker info): راجع $daemon"
  ok "Docker يسحب صور Docker Hub عبر المرآة. التالي: $0 warm"
}

cmd_warm() {
  need python3 01-system-prepare.sh
  wait_http "$MIRROR_URL/v2/" 10 || die "المرآة متوقفة: $0 setup"
  step "ملء المرآة بالصور المثبّتة في infra/compose*.yml (قد يطول أول مرة: عدة GB)"
  python3 "$TOOL" warm --registry "$MIRROR_URL" || die "صور ناقصة (أعلاه): الإنترنت أو أسماء Docker Hub في الجدار (§20.8)، ثم أعد"
  docker system df --format '{{.Type}}\t{{.Size}}' | head -3
  ok "المرآة جاهزة؛ تحقق دون إنترنت: $0 check"
}

cmd_check() {
  need python3 01-system-prepare.sh
  wait_http "$MIRROR_URL/v2/" 10 || die "المرآة متوقفة: docker start ehimaya-mirror (أو $0 setup)"
  docker info --format '{{json .RegistryConfig.Mirrors}}' | grep -q "127.0.0.1:5000" ||
    warn "Docker لا يسحب عبر المرآة (registry-mirrors): $0 setup"
  python3 "$TOOL" check --registry "$MIRROR_URL" || die "المرآة ناقصة: $0 warm والإنترنت متاح (الحالة 19.3)"
  ok "كل الصور في المرآة: إعادة التثبيت والتحديث تعملان دون إنترنت (ما لم تتغيّر صورة)"
}

case "${1:-}" in
  setup) cmd_setup ;;
  warm) cmd_warm ;;
  check) cmd_check ;;
  *) die "الأمر: setup (تشغيل المرآة)، warm (ملؤها)، check (فحصها دون إنترنت). الدليل §13.5" ;;
esac
