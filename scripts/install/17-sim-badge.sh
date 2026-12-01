#!/usr/bin/env bash
# ء-حماية / e-Himaya — الأولوية 17: إزالة وسم [SIM] جزئيا أو كليا عند إدخال المعطيات الحقيقية (Yamen 2026-12-01).
#
# متى: بعد التجربة، كلما دخلت معطيات حقيقية تعوّض معطيات المحاكاة (ملف الأرشيف، العتاد المعتمد، حساس مركّب، طقس حقيقي).
# أين: على الخادم، من جذر المستودع. الأداة نفسها: services/api/app/modules/simdata (الدليل: docs/guides/sim-badge.md).
#
# الأوامر:
#   report  [نطاق]   ما يحمل الوسم الآن، حسب النظام والجدول، وما يمكن فعله بكل وسم (قراءة فقط)
#   env              المحاكيات التي ما زالت مفعّلة في .env (الطقس، الدفع، البث، المكالمات، الرسائل)
#   unmark  [نطاق]   تثبيت سجلات راجعها صاحبها كمعطيات حقيقية: يُرفع الوسم وتبقى السجلات (قابل للتراجع بـ undo)
#   purge   [نطاق]   حذف سجلات المحاكاة بعد أن عوّضتها المعطيات الحقيقية (نسخة احتياطية كاملة للقاعدة قبل الحذف)
#   undo    <ملف>    التراجع عن تثبيت (unmark) بملف السجل الذي كُتب في backups/sim/
#
# النطاق (يُجمع، وبدونه = كل المنظومة، أي الإزالة الكلية):
#   --system weather,coastal   --table inv.kit_item   --gouvernorat 11,12   --id <uuid>,<uuid> (مع جدول واحد)
#
# كل أمر يكتب يُجرَّب أولا دون كتابة ويعرض العدد، ثم يسأل، ثم ينفّذ مع سبب يُكتب في سجل التدقيق (REASON="..." أو سؤال).
# ASSUME_YES=1 يجيب نعم. PROD=1 يعمل على الإنتاج (compose.prod.yml، الحاوية worker). SKIP_BACKUP=1 يتجاوز النسخة قبل الحذف
# (لا يُنصح به). السجلات والنسخ في backups/sim/ (خارج Git).
#
# أمثلة:
#   scripts/install/17-sim-badge.sh report
#   scripts/install/17-sim-badge.sh unmark --table inv.kit_standard,inv.kit_item
#   REASON="ملف أرشيف 2024 الحقيقي" scripts/install/17-sim-badge.sh purge --table snacr.dataset
#   scripts/install/17-sim-badge.sh purge --system weather          # بعد WEATHER_PROVIDER=open-meteo
#   scripts/install/17-sim-badge.sh purge                           # الإزالة الكلية لكل معطيات المحاكاة
source "$(dirname "$0")/00-common.sh"
require_env_file
need docker 02-docker-install.sh

if [ "${PROD:-0}" = 1 ]; then cmd=("${COMPOSE_PROD[@]}") svc=worker; else cmd=("${COMPOSE[@]}") svc=api; fi
OUT="$ROOT/backups/sim"
CLI=(python -m app.modules.simdata.cli)

cli() { # cli <وسائط...>: الأداة في صورة الواجهة البرمجية، و backups/sim مركّب في /sim بصلاحيات المستعمل الحالي
  mkdir -p "$OUT"
  "${cmd[@]}" run --rm -T --no-deps --user "$(id -u):$(id -g)" -v "$OUT:/sim" "$svc" "${CLI[@]}" "$@"
}

ask_reason() {
  if [ -z "${REASON:-}" ]; then
    if [ "${ASSUME_YES:-0}" = 1 ]; then REASON="إزالة وسم [SIM] عند إدخال معطيات حقيقية"; else read -r -p "السبب (يُكتب في سجل التدقيق): " REASON; fi
  fi
  [ -n "$REASON" ] || die "السبب إلزامي"
}

db_backup() {
  [ "${SKIP_BACKUP:-0}" = 1 ] && { warn "تجاوز النسخة الاحتياطية بطلب SKIP_BACKUP=1"; return 0; }
  local db user file
  db=$(env_value EHIMAYA_DB_NAME) user=$(env_value EHIMAYA_DB_USER)
  file="$OUT/before-purge-$(date +%Y%m%d-%H%M%S).dump"
  mkdir -p "$OUT"
  step "نسخة احتياطية كاملة للقاعدة قبل الحذف: $file"
  "${cmd[@]}" exec -T postgres pg_dump -U "${user:-ehimaya}" -d "${db:-ehimaya}" -Fc >"$file" || die "تعذّرت النسخة الاحتياطية"
  ok "النسخة: $(du -h "$file" | cut -f1). الاستعادة: pg_restore --clean --if-exists -d ${db:-ehimaya} $file"
}

action=${1:-report}
shift || true
case "$action" in
  report | env)
    cli "$action" "$@"
    ;;
  unmark | purge)
    step "$action: تجربة دون كتابة"
    cli "$action" "$@"
    if [ "$action" = purge ]; then
      warn "الحذف يزيل سجلات المحاكاة نهائيا من كل الواجهات (اللوحة والتطبيقات) عبر المزامنة."
      confirm "أحذف هذه السجلات بعد نسخة احتياطية كاملة؟" || exit 0
      db_backup
    else
      confirm "أثبّت هذه السجلات كمعطيات حقيقية (يُرفع عنها الوسم)؟" || exit 0
    fi
    ask_reason
    journal="$action-$(date +%Y%m%d-%H%M%S).json"
    cli "$action" "$@" --apply --reason "$REASON" --journal "/sim/$journal"
    ok "تم. السجل: backups/sim/$journal$([ "$action" = unmark ] && echo " (التراجع: $0 undo backups/sim/$journal)")"
    ;;
  undo)
    file=${1:?اذكر ملف السجل، مثلا backups/sim/unmark-20261201-101500.json}
    [ -f "$file" ] || die "الملف $file غير موجود"
    case "$(cd "$(dirname "$file")" && pwd)" in "$OUT") ;; *) cp "$file" "$OUT/" ;; esac
    cli undo "/sim/$(basename "$file")"
    confirm "أعيد الوسم على هذه السجلات؟" || exit 0
    cli undo "/sim/$(basename "$file")" --apply --reason "${REASON:-تراجع عن تثبيت}"
    ok "أُعيد الوسم"
    ;;
  *)
    die "أمر غير معروف: $action (report | env | unmark | purge | undo)"
    ;;
esac
