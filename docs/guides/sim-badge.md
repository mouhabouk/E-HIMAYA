# إزالة وسم [SIM] عند إدخال المعطيات الحقيقية

الشارة الكهرمانية **[SIM]** تعني أن المعلومة من المحاكاة أو من بيانات التجربة. تبقى ظاهرة ما دامت المعلومة غير حقيقية،
ولا تُخفى أبدا بتغيير في الواجهة: الوسم يُرفع من المعطيات نفسها، فيختفي آليا من اللوحة والبوابة وتطبيقات الهاتف
وشاشة المركز معا (قاعدة المزامنة).

| المنظومة | الأداة | الأمر من جذر المجلد |
|---|---|---|
| المنظومة المتكاملة (هذا المستودع) | `services/api/app/modules/simdata` عبر `scripts/install/17-sim-badge.sh` | `scripts/install/17-sim-badge.sh report` |
| المنظومة المستقلة (المتجر) | `tools/sim_badge.py` في مجلد «بناء منظومة ء-حماية المستقلة» | `EH_HOME=. .venv/bin/python tools/sim_badge.py report` |

## 1. أين يوجد الوسم في المنظومة المتكاملة

| نوع الوسم | أين | أمثلة |
|---|---|---|
| عمود `simulated` (أو `..._simulated`) | 29 عمودا تكتشفها الأداة من القاعدة نفسها، فلا يفوتها جدول جديد | العتاد الأدنى للعربات، الطقس، السنوات الإحصائية، الشواطئ |
| بادئة نصية `[SIM] ` | `training.lesson` (العنوان، الملخص، الكاتب) | مكتبة التكوين الأولى |
| مصدر `sim` | `reports.live_stream.source`، `telephony.call.source`، `org.camera_payment.provider` | بث ومكالمات ودفعات من المحاكيات |
| إعدادات `.env` | `WEATHER_PROVIDER`، `PAYMENT_PROVIDER`، `STREAM_SIM_TOKEN`، `TELEPHONY_SIM_TOKEN`، `SMS_HTTP_URL`، `SMS_PHONE_URL` | الطقس المحاكى، بوابة الرسائل notify-sim |

الجدول الكامل لكل وسم وما يسمح به في `services/api/app/modules/simdata/registry.py`، والاختبار
`services/api/tests/test_sim_badge.py` يفشل إذا ظهر عمود `simulated` جديد غير مصنّف.

## 2. إجراءان فقط

| الإجراء | الأمر | ما يحدث | متى | التراجع |
|---|---|---|---|---|
| **تثبيت** | `unmark` | يُرفع الوسم وتبقى السجلات كمعطيات حقيقية | راجع صاحب المعلومة السجل ووجده صحيحا (إدارة الصيانة للعتاد، المكتب للمخاطر الخاصة، مدرسة الحماية المدنية للدروس، مصالح المياه لعتبات الأودية) | `undo` بملف السجل |
| **حذف** | `purge` | تُحذف سجلات المحاكاة | دخلت المعطيات الحقيقية التي تعوّضها (ملف أرشيف السنة، طبقة حقيقية، طقس Open-Meteo) | استعادة النسخة الكاملة التي يأخذها السكريبت قبل الحذف |

المعطيات المخترعة (طقس محاكى، سنة أرشيف مولّدة، مكالمة أو بث من المحاكي) **لا تُثبَّت أبدا**: الأداة ترفض تثبيتها
وتقترح حذفها. والوسم الجزئي `thresholds_simulated` (عتبات وادٍ حقيقي) يُثبَّت ولا يحذف السجل.

تمارين المحاكاة (`drill`) وقناة التجربة مع الشركاء تحتفظ بوسمها عمدا: التمرين محاكاة بطبيعته.

## 3. النطاق: جزئي أو كلي

| الخيار | المعنى | مثال |
|---|---|---|
| (دون خيار) | كل المنظومة: **الإزالة الكلية** | `17-sim-badge.sh purge` |
| `--system` | نظام أو أكثر (اسم المخطط) | `--system weather,coastal` |
| `--table` | جدول أو أكثر | `--table inv.kit_standard,inv.kit_item` |
| `--gouvernorat` | ولاية أو أكثر (الجداول الوطنية دون عمود ولاية لا تدخل) | `--gouvernorat 11,61` |
| `--id` | سجلات بعينها، مع جدول واحد | `--table sensor.device --id 4b1e…,9c2a…` |

الخيارات تُجمع: `--system snacr --gouvernorat 61` يعني الإحصاء في صفاقس وحدها.

## 4. خطوة بخطوة على الخادم

```bash
cd /opt/ehimaya
scripts/install/17-sim-badge.sh report               # ما يحمل الوسم الآن، وما يمكن فعله بكل وسم
scripts/install/17-sim-badge.sh env                  # المحاكيات التي ما زالت مفعّلة في .env

# مثال 1: إدارة الصيانة اعتمدت قائمة العتاد: تثبيت
scripts/install/17-sim-badge.sh unmark --table inv.kit_standard,inv.kit_item

# مثال 2: وصل ملف أرشيف 2024 الحقيقي (حُمّل من قسم «الأرشيف»): حذف السنة التجريبية
REASON="ملف أرشيف 2024 من المكتب" scripts/install/17-sim-badge.sh purge --table snacr.dataset

# مثال 3: الانتقال إلى الطقس الحقيقي
#   في .env: WEATHER_PROVIDER=open-meteo ثم: docker compose --env-file .env -f infra/compose.yml up -d api
scripts/install/17-sim-badge.sh purge --system weather,forecast

# مثال 4: الإزالة الكلية قبل التشغيل الفعلي
scripts/install/17-sim-badge.sh unmark --table <ما اعتُمد>     # أولا ما راجعه أصحابه
scripts/install/17-sim-badge.sh purge                          # ثم كل ما بقي من المحاكاة
scripts/install/17-sim-badge.sh env                            # وأخيرا المحاكيات في .env (القسم 5)

# التراجع عن تثبيت
scripts/install/17-sim-badge.sh undo backups/sim/unmark-20261201-101500.json
```

كل أمر يكتب يمرّ بثلاث مراحل: **تجربة دون كتابة** تعرض العدد لكل جدول، ثم **سؤال** (`ASSUME_YES=1` يجيب نعم)، ثم
**تنفيذ** مع سبب يُكتب في سجل التدقيق (`sim.unmark` أو `sim.purge`). قبل الحذف يأخذ السكريبت نسخة كاملة للقاعدة
`backups/sim/before-purge-<التاريخ>.dump`، وسجلّ كل تنفيذ `backups/sim/<الإجراء>-<التاريخ>.json` (المجلد خارج Git).
في الإنتاج: `PROD=1 scripts/install/17-sim-badge.sh ...`.

الاستعادة بعد حذف خاطئ:

```bash
docker compose --env-file .env -f infra/compose.yml exec -T postgres \
  pg_restore --clean --if-exists -U ehimaya -d ehimaya < backups/sim/before-purge-<التاريخ>.dump
```

الأداة مباشرة (دون السكريبت، داخل صورة الواجهة البرمجية):

```bash
python -m app.modules.simdata.cli report  [--system ..] [--table ..] [--gouvernorat ..] [--json] [--all]
python -m app.modules.simdata.cli unmark  [نطاق] --apply --reason "..." --journal /sim/x.json
python -m app.modules.simdata.cli purge   [نطاق] --apply --reason "..."
python -m app.modules.simdata.cli undo    /sim/x.json --apply
python -m app.modules.simdata.cli env
```

## 5. الإزالة الكلية: إعدادات `.env`

الأداة لا تكتب في `.env` أبدا (قاعدة الأسرار). غيّر هذه القيم يدويا، ثم أعد تشغيل الواجهة البرمجية:

| المتغير | قيمة المحاكاة | القيمة الحقيقية |
|---|---|---|
| `WEATHER_PROVIDER` | `sim` أو فارغ في التطوير | `open-meteo` |
| `PAYMENT_PROVIDER` | `sim` | `clictopay` أو `konnect` أو `none` |
| `STREAM_SIM_TOKEN` | قيمة | فارغ، ولا يُشغَّل الملف `sim` |
| `TELEPHONY_SIM_TOKEN` | قيمة | فارغ |
| `SMS_HTTP_URL` | `http://notify-sim:...` | بوابة المشغّل |
| `SMS_PHONE_URL` و `SMS_PHONE_SIGNING_KEY` | للعرض بالهاتف | فارغان |

مع `APP_ENV=production` ترفض الواجهة البرمجية الإقلاع إذا بقي أحدها على المحاكاة، فلا يمكن أن يصل وسم [SIM] جديد إلى الإنتاج.

## 6. المنظومة المستقلة (المتجر)

البيانات التجريبية فيها بلاغات مرجعها `SIM-` مع تدخلاتها (`tools/demo_data.py`). هي مخترعة، فتُحذف ولا تُثبَّت:

```bash
EH_HOME=. .venv/bin/python tools/sim_badge.py report                         # العدد، والجداول المرتبطة
EH_HOME=. .venv/bin/python tools/sim_badge.py purge --governorate صفاقس        # تجربة دون كتابة
EH_HOME=. .venv/bin/python tools/sim_badge.py purge --kind fire --apply --by "الاسم"
EH_HOME=. .venv/bin/python tools/sim_badge.py purge --apply --by "الاسم"     # الإزالة الكلية
EH_HOME=. .venv/bin/python tools/sim_badge.py env                            # EH_DEV والبريد والرسائل
```

قبل الحذف نسخة آلية للقاعدة في `var/backups/<التاريخ>-before-sim-purge.(db|dump)`، والحذف معاملة واحدة تشمل كل جدول
يشير إلى البلاغات (من المفاتيح الأجنبية)، ويُسجَّل في سجل المنصة (`./eh status`). على الخادم: احذف `EH_DEV` من
`/etc/ehimaya/ehimaya.env` واضبط `EH_SMTP_*` و `EH_SMS_*` حتى لا يظهر رمز الدخول بشارة [SIM].
