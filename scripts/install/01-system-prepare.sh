#!/usr/bin/env bash
# ء-حماية / e-Himaya — الأولوية 1: تهيئة نظام الخادم (Ubuntu Server 24.04 LTS)، الدليل التقني §3.
#
# متى: مرة واحدة، مباشرة بعد تثبيت Ubuntu 24.04 (الأولوية 2 في الدليل تُنجز يدويًا: تنزيل ISO والتحقق منه والتثبيت).
# أين: على الخادم، بحساب له sudo (وليس root مباشرة).
#
# ما يفعله بالترتيب:
#   1. تحديث النظام وتثبيت الأدوات الأساسية: curl و git و openssl و chrony (مزامنة الوقت) و ufw (الجدار الناري) و jq و python3؛
#   2. تفعيل تحديثات الأمان الآلية (unattended-upgrades)؛
#   3. ضبط المنطقة الزمنية Africa/Tunis (القاعدة تعمل بـ UTC داخليًا، والوقت الصحيح ضروري لسلسلة التدقيق ورموز TOTP)؛
#   4. تقوية SSH: منع الدخول بكلمة المرور ومنع root — فقط إن كان لحسابك مفتاح في ~/.ssh/authorized_keys،
#      وإلا يتجاوز الخطوة حتى لا تُغلق الباب على نفسك؛
#   5. الجدار الناري لمرحلة التطوير: كل الوارد ممنوع إلا SSH من شبكة الإدارة (المتغير ADMIN_CIDR، ويقبل عدة شبكات
#      مفصولة بفاصلة: أضف شبكة VPN إن كنت تدخل عن بعد، وإلا ينقطع SSH بـ «Connection timed out»، الدليل §3.4.1)؛
#   6. إعداد النواة vm.max_map_count=262144 الذي يحتاجه OpenSearch؛
#   7. (اختياري) قرص البيانات لـ /var/lib/docker (الدليل §3.6):
#      - DATA_DIR=/data: حجم بيانات مركّب مسبقا (مثل LVM على /data)، يُربط /data/docker بـ /var/lib/docker دون تهيئة؛
#      - DATA_DISK=/dev/sdX: قرص ثان فارغ يصبح مجموعة LVM «ehimaya-data» على /data ثم يُربط به Docker (يمسحه، يُسأل
#        قبله)، ويُرفض إن وُجد عليه قسم أو نظام ملفات أو LVM؛ حجم يمتد على القرصين يُصلح يدويا (الدليل §3.6 الحالة د).
#
# الاستعمال:
#   ADMIN_CIDR=10.20.0.0/24 scripts/install/01-system-prepare.sh
#   ADMIN_CIDR=10.20.0.0/24,10.1.3.0/24 scripts/install/01-system-prepare.sh            # شبكة الإدارة وشبكة VPN
#   ADMIN_CIDR=10.20.0.0/24 DATA_DIR=/data scripts/install/01-system-prepare.sh         # حجم /data مركّب مسبقا
#   ADMIN_CIDR=10.20.0.0/24 DATA_DISK=/dev/sdb scripts/install/01-system-prepare.sh     # قرص ثان فارغ
# بعده: أعد تشغيل الخادم إن طلب ذلك (/var/run/reboot-required)، ثم 02-docker-install.sh.
source "$(dirname "$0")/00-common.sh"

[ -r /etc/os-release ] && . /etc/os-release
[ "${ID:-}" = ubuntu ] || warn "النظام ليس Ubuntu (${ID:-?}); السكريبت مكتوب لـ Ubuntu 24.04 وقد تختلف الحزم"
[ "${VERSION_ID:-}" = 24.04 ] || warn "الإصدار ${VERSION_ID:-?}؛ الإصدار المعتمد 24.04 LTS"

step "1/7 تحديث النظام والأدوات الأساسية"
as_root apt-get update
as_root env DEBIAN_FRONTEND=noninteractive apt-get -y full-upgrade
as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y \
  ca-certificates curl gnupg git openssl unattended-upgrades chrony ufw jq htop python3
ok "الأدوات مثبتة: $(git --version), $(openssl version | cut -d' ' -f1-2)"

step "2/7 تحديثات الأمان الآلية"
# الملف 20auto-upgrades هو ما يكتبه «dpkg-reconfigure unattended-upgrades» عند الإجابة بنعم.
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' |
  as_root tee /etc/apt/apt.conf.d/20auto-upgrades >/dev/null
ok "مفعّلة"

step "3/7 المنطقة الزمنية ومزامنة الوقت"
as_root timedatectl set-timezone Africa/Tunis
as_root systemctl enable --now chrony >/dev/null 2>&1 || true
timedatectl | grep -E 'Time zone|synchronized' || true

step "4/7 تقوية SSH"
if [ -s "$HOME/.ssh/authorized_keys" ]; then
  as_root sed -i 's/^#\?PasswordAuthentication .*/PasswordAuthentication no/; s/^#\?PermitRootLogin .*/PermitRootLogin no/' \
    /etc/ssh/sshd_config
  as_root systemctl restart ssh
  ok "الدخول بالمفاتيح فقط، و root ممنوع"
else
  warn "لا مفتاح في ~/.ssh/authorized_keys: لم أمنع الدخول بكلمة المرور. انسخ مفتاحك (ssh-copy-id) ثم أعد السكريبت"
fi

step "5/7 الجدار الناري (مرحلة التطوير)"
# Docker يكتب قواعده في iptables مباشرة ولا يمر بـ ufw؛ لذلك كل منافذ التطوير مربوطة بـ 127.0.0.1 في compose.yml،
# ومنافذ الإنتاج (80 و 443 والوسائط والهاتف) يفتحها 09-production-deploy.sh.
if [ -n "${ADMIN_CIDR:-}" ]; then
  as_root ufw default deny incoming
  as_root ufw default allow outgoing
  for cidr in $(printf '%s' "$ADMIN_CIDR" | tr ',' ' '); do
    as_root ufw allow from "$cidr" to any port 22 proto tcp
  done
  as_root ufw --force enable
  as_root ufw status numbered
  ok "إن كنت تدخل عبر VPN فشبكته يجب أن تكون في ADMIN_CIDR (ipconfig على جهازك)؛ الإصلاح في الدليل §3.4.1"
else
  warn "ADMIN_CIDR غير محدد (مثلا 10.20.0.0/24): لم أفعّل الجدار الناري حتى لا ينقطع اتصال SSH الحالي"
fi

step "6/7 إعداد النواة لـ OpenSearch"
echo 'vm.max_map_count=262144' | as_root tee /etc/sysctl.d/99-ehimaya.conf >/dev/null
as_root sysctl --system >/dev/null
ok "vm.max_map_count=$(sysctl -n vm.max_map_count)"

step "7/7 قرص البيانات (اختياري)"
# يجب أن يسبق تثبيت Docker، حتى تُحفظ كل الأحجام (القاعدة، الوسائط، النسخ الاحتياطية) على قرص البيانات.
# يربط <dir>/docker بـ /var/lib/docker و <dir>/containerd بـ /var/lib/containerd (الدليل §3.6 الحالة أ):
# Docker 29 يحفظ الصور في مخزن containerd، فيبقى نحو 10G على قرص النظام إن رُبط الأول وحده.
# لا يتم الربط عند الإقلاع إلا بعد تركيب <dir>.
bind_one() {
  local dir=$1 name=$2 target=/var/lib/$2
  if findmnt -n "$target" >/dev/null; then
    ok "$target مركّب من قبل: $(findmnt -n -o SOURCE "$target")"
    return
  fi
  as_root mkdir -p "$dir/$name" "$target"
  grep -qE "^$dir/$name[[:space:]]+$target[[:space:]]" /etc/fstab ||
    echo "$dir/$name $target none bind,x-systemd.requires-mounts-for=$dir 0 0" |
      as_root tee -a /etc/fstab >/dev/null
}
bind_docker() {
  local dir=$1
  bind_one "$dir" docker
  bind_one "$dir" containerd
  as_root systemctl daemon-reload
  as_root mount -a
  findmnt /var/lib/docker
  findmnt /var/lib/containerd
  df -h /var/lib/docker /var/lib/containerd
}
if [ -n "${DATA_DIR:-}" ] && [ -n "${DATA_DISK:-}" ]; then
  die "DATA_DIR أو DATA_DISK، لا الاثنان"
fi
if command -v docker >/dev/null 2>&1 && { [ -n "${DATA_DIR:-}" ] || [ -n "${DATA_DISK:-}" ]; }; then
  die "Docker مثبت من قبل: انقل معطياته يدويا كما في الدليل §3.6 الحالة ج"
fi
if [ -n "${DATA_DIR:-}" ]; then
  # الحالة أ: حجم بيانات مركّب مسبقا على /data (على قرص البيانات وحده، الدليل §2.5)، لا تهيئة.
  findmnt -n "$DATA_DIR" >/dev/null || die "$DATA_DIR غير مركّب: لا أربط Docker بمجلد على قرص النظام"
  bind_docker "$DATA_DIR"
elif [ -n "${DATA_DISK:-}" ]; then
  # الحالة ب: قرص ثان فارغ.
  [ -b "$DATA_DISK" ] || die "$DATA_DISK ليس قرصًا"
  if grep -q 'LABEL=ehimaya-data' /etc/fstab; then
    ok "قرص البيانات مهيأ من قبل"
    bind_docker /data
  else
    # يُرفض القرص الذي يحمل قسما أو نظام ملفات أو عضوية LVM: تهيئته تمحو معطيات أو تعطّل حجما (مثل /data).
    if [ "$(lsblk -n -o NAME "$DATA_DISK" | wc -l)" -gt 1 ] || [ -n "$(lsblk -n -d -o FSTYPE "$DATA_DISK" | tr -d ' ')" ]; then
      lsblk -f "$DATA_DISK"
      die "$DATA_DISK ليس فارغا (قسم أو نظام ملفات أو LVM). إن كان حجم /data يمتد عليه وعلى قرص النظام فأصلحه بالدليل §3.6 الحالة د؛ وإن كان قرص بيانات مستقلا مركّبا فاستعمل DATA_DIR=/data"
    fi
    if confirm "سيُمسح كل ما في $DATA_DISK ويصبح مجموعة LVM «ehimaya-data» على /data، ويُربط به /var/lib/docker و /var/lib/containerd. أتابع؟"; then
      # مجموعة LVM مستقلة على قرص البيانات وحده (الدليل §2.5): تُكبَّر لاحقا بـ pvresize و lvextend -r.
      as_root pvcreate "$DATA_DISK"
      as_root vgcreate ehimaya-data "$DATA_DISK"
      as_root lvcreate -y -n data -l 100%FREE ehimaya-data
      as_root mkfs.ext4 -L ehimaya-data /dev/ehimaya-data/data
      as_root mkdir -p /data
      echo 'LABEL=ehimaya-data /data ext4 defaults,noatime 0 2' | as_root tee -a /etc/fstab >/dev/null
      as_root systemctl daemon-reload
      as_root mount /data
      bind_docker /data
    fi
  fi
else
  ok "لا قرص بيانات منفصل (DATA_DIR و DATA_DISK غير محددين)"
fi

[ -f /var/run/reboot-required ] && warn "النظام يطلب إعادة التشغيل: sudo reboot ثم 02-docker-install.sh"
ok "انتهت التهيئة. التالي: scripts/install/02-docker-install.sh"
