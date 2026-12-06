# الدليل الشامل لتنصيب ء-حماية وتشغيلها

دليل واحد يقرؤه أي طرف (مهندس النظم، المطوّر، مدير النظام، الشريك التقني) ليعرف ما في المنظومة، وأين يوجد كل جزء،
وبأي أمر يُنصَّب ويُشغَّل ويُحدَّث ويُنقل من التجربة إلى المعطيات الحقيقية. لا يكرر الأدلة التفصيلية: يرتّب المسار
ويحيل إلى الدليل الذي فيه الخطوة كاملة.

| البند | القيمة |
|---|---|
| تاريخ هذا الإصدار من الدليل | 2026-12-01 |
| المستودع | <https://github.com/mouhabouk/e-himaya> (الفرع `main`) |
| المرجع الأعلى للإصدارات | [`docs/versions.md`](versions.md): إذا اختلف رقم هنا عن رقم هناك فالمعتمد ما في `versions.md` |
| نظام الخادم | Ubuntu Server 24.04 LTS |
| الشارة **[SIM]** | محاكاة أو بيانات تجربة؛ تُرفع بالأداة في القسم 8 عند إدخال المعطيات الحقيقية |

## 0. اختر المسار

ء-حماية موجودة اليوم في شكلين، ولكل منهما تنصيبه:

| | **أ. المنظومة المتكاملة** | **ب. المنظومة المستقلة (المتجر)** |
|---|---|---|
| ما هي | المنظومة الكاملة الجارية: لوحة القيادة، البوابة، تطبيقا الهاتف، الخدمات (بث، هاتف، رؤية، ذكاء اصطناعي، طقس...) | منصة أم صغيرة على طريقة Odoo: نواة، و24 نظاما مستقلا تُثبَّت من متجر موقّع، كل نظام بمجلده وأيقونته |
| أين | هذا المستودع | مجلد «بناء منظومة ء-حماية المستقلة» في ملفات المشروع (ونسخته في الأرشيف على Drive) |
| التقنية | Docker Compose: PostgreSQL 17 + PostGIS + pgvector، Keycloak، NATS، Valkey، SeaweedFS، FastAPI، React، Flutter | Python 3.11+ و FastAPI و SQLAlchemy، على SQLite (تجربة) أو PostgreSQL 16 (إنتاج)، خلف nginx |
| الدخول | Keycloak: الهاتف (OTP) للمواطن، وكلمة مرور و TOTP إجباري للأعوان | كلمة مرور ثم رمز من 6 أرقام بالبريد أو الهاتف |
| متى تختاره | التجربة الميدانية والتشغيل الفعلي اليوم، بكل الواجهات | التثبيت حسب الحاجة، نظاما بنظام، أو «المنظومة الشاملة» دفعة واحدة |
| أول أمر | `scripts/install/01-system-prepare.sh` (القسم 3) | `./scripts/00-dev-setup.sh` (القسم 6) |

المجلد الثالث «متجر منظومة ء-حماية» هو **التصميم** الذي بُني عليه المسار ب (الرؤية، العقود، الإصدارات، 12 فصلا
وسكريبتات من 01 إلى 40): يُقرأ للفهم، ويُستعمل منه السكريبت `40-sync-with-development.sh` ليبقى المتجر تابعا لتطوير
المستودع (القسم 7.4).

## 1. خريطة المجلدات

### 1.1 المستودع (المسار أ)

| المجلد | ما فيه |
|---|---|
| `services/api/` | الخلفية (FastAPI، Python 3.12): `app/modules/<الوحدة>` لكل فكرة، `migrations/` (147 ترحيلا Alembic)، `tests/` |
| `services/api/app/modules/features/` | `catalogue.py` و `ideas.py` و `buttons.py`: كل فكرة وصفحة وزر في يد مدير النظام |
| `services/api/app/modules/sync/domain.py` | `JOURNAL_KINDS`: كل جدول يصل إلى كل الواجهات متزامنا |
| `services/api/app/modules/closed/rules.py` | قفل السجلات المغلقة في القاعدة نفسها |
| `services/api/app/modules/simdata/` | أداة رفع وسم [SIM] (القسم 8) |
| `services/ai/`، `services/vision/`، `services/telephony/`، `services/camera-bridge/`، `services/sensor-gateway/` | الذكاء الاصطناعي، الرؤية الحاسوبية، المقسم Asterisk، جسر الكاميرات، بوابة الحساسات |
| `services/notify-sim/` | **[SIM]** محاكي الإشعارات والرسائل القصيرة للتطوير فقط |
| `apps/dashboard/` | لوحة القيادة (React + Vite، Node 22) |
| `apps/portal/` | بوابة المؤسسات والشركاء |
| `apps/mobile/` | تطبيقا الهاتف من شيفرة واحدة (Flutter): المواطن `lib/main.dart`، والتدخل الميداني `lib/main_staff.dart` |
| `infra/` | `compose.yml` (الأساس) و `compose.prod.yml` و `compose.demo.yml` و `compose.lan.yml` و `compose.gpu.yml`، وصور postgres و keycloak و caddy، والنسخ الاحتياطي `backup/`، والمراقبة، و `smoke/` |
| `scripts/install/` | سكريبتات التنصيب المرقّمة 01 إلى 17 (القسم 3) |
| `scripts/demo.sh` | العرض أمام اللجنة على حاسوب واحد دون إنترنت |
| `scripts/refresh-all.sh` | إعادة بناء المراجع الحية (الأطلس، المتعقّب، الخرائط الذهنية، النموذج، الشبكة) |
| `scripts/buttons_audit.py` | جدول الأزرار الأربعة لكل صفحة |
| `data/` | بيانات تُحمَّل: طبقات OpenStreetMap (`data/osm`)، البرامج الموسمية |
| `docs/` | الأدلة والتقارير: `install-guide.md`، `install-guide-wsl.md`، `deploy-production.md`، `demo.md`، `versions.md`، `runbooks/`، `guides/`، `design-system.md`، تقارير المراحل |
| `.env.example` | قالب الإعدادات (قيم فارغة). `.env` نفسه لا يدخل Git أبدا |

### 1.2 مجلد المنظومة المستقلة (المسار ب)

| المجلد | ما فيه |
|---|---|
| `eh` | سطر الأوامر الوحيد للمنصة (`./eh --help`) |
| `ehimaya/` | النواة: `platform.py` (التثبيت، التحديث، الرجوع، الإزالة)، `store.py` (التحقق من التوقيع)، `auth.py`، `geo.py`، `server.py` |
| `addons_src/` | مصدر الأنظمة الـ24 (base، reports، fleet، hr، gis، coastal، decision، disasters...)، لكل نظام `manifest.toml` و `models.py` |
| `store/` | المتجر المنشور: `catalogue.json` و `catalogue.sig` (Ed25519) و `packages/<نظام>-<إصدار>.zip` |
| `keys/` | `store.pub` فقط على الخوادم؛ المفتاح السري يبقى على جهاز النشر |
| `scripts/` | `00-dev-setup.sh` إلى `07-platform-rollback.sh` (القسم 6.3) |
| `deploy/` | `Dockerfile` و `compose.yml` و `ehimaya.service` و `nginx-ehimaya.conf` و `ehimaya.env.example` |
| `tools/` | `db_report.py` (تقرير القاعدة)، `demo_data.py` (**[SIM]** بلاغات تجريبية)، `sim_badge.py` (رفعها، القسم 8.3) |
| `docs/` | `الدليل.md` و `الدليل.html` (18 قسما)، `db-crossings.md`، اللقطات |
| `var/` | تُنشأ عند التشغيل: القاعدة في التجربة، `backups/`، `outbox.log` |

### 1.3 على الخادم بعد التنصيب

| المسار أ | المسار ب |
|---|---|
| `/opt/ehimaya` (المستودع)، `.env` فيه، الحجوم في Docker، `backups/sim/` | `/opt/ehimaya` (الشيفرة)، `/etc/ehimaya/ehimaya.env`، `/var/lib/ehimaya`، `/var/backups/ehimaya`، الخدمة `ehimaya.service` |

## 2. الإصدارات والروابط

### 2.1 المسار أ

| المكون | الإصدار | الرابط |
|---|---|---|
| Ubuntu Server | 24.04 LTS | <https://releases.ubuntu.com/24.04/> |
| Docker Engine / Compose | 27+ / 2.24+ | <https://docs.docker.com/engine/install/ubuntu/> |
| PostgreSQL + PostGIS + pgvector | 17 + 3 + pgvector (PGDG) | <https://www.postgresql.org/> · <https://postgis.net/> |
| Keycloak | 26.8 | <https://www.keycloak.org/> |
| Valkey / NATS / SeaweedFS / tusd | 9.1 / 2.15 / 4.48 / 2.10.1 | `docs/versions.md` |
| MediaMTX / Asterisk | 1.21.2 / 22.11 LTS | <https://github.com/bluenviron/mediamtx> · <https://www.asterisk.org/> |
| Caddy (TLS في الإنتاج) | 2.11 | <https://caddyserver.com/> |
| OpenSearch / Valhalla / Ollama | 2.19.6 / 3.9.1 / 0.40.6 | ملفات اختيارية (القسم 3.2) |
| Python و uv | 3.12 و 0.13.4 | <https://docs.astral.sh/uv/> |
| Node.js | 22 LTS (npm 10+) | <https://nodejs.org> |
| Flutter / Dart / Java | 3.47.7 / 3.13.5 / OpenJDK 17 | <https://docs.flutter.dev/get-started/install> |
| التطبيقات | الهاتف 0.22.0، لوحة القيادة 0.2.0، البوابة 0.4.0 | `apps/*/pubspec.yaml`، `apps/*/package.json` |

### 2.2 المسار ب

| المكون | الإصدار المختبر |
|---|---|
| Python | 3.13 (3.11 فما فوق) |
| FastAPI / Uvicorn / SQLAlchemy | 0.165.0 / 0.55.0 / 2.1.9 |
| psycopg / cryptography | 3.3.9 / 50.0.2 |
| PostgreSQL / nginx | 16 / توزيعة Ubuntu |
| Docker (اختياري) | 24 فما فوق |

## 3. المسار أ: المنظومة المتكاملة

الدليل التفصيلي: [`docs/install-guide.md`](install-guide.md) (18 قسما، من تنزيل Ubuntu إلى قائمة التحقق). على Windows:
[`docs/install-guide-wsl.md`](install-guide-wsl.md). كل خطوة لها سكريبت مرقّم بأولويتها في
[`scripts/install/`](../scripts/install/README.md)، وفي أول كل سكريبت شرح ما يفعله.

### 3.1 الطريق الكامل لخادم التجربة الميدانية

```bash
# 1. الخادم (مرة واحدة)
ADMIN_CIDR=10.20.0.0/24 scripts/install/01-system-prepare.sh && sudo reboot   # أضف شبكة VPN بفاصلة إن وُجدت، و DATA_DIR=/data إن كان /data مركّبا
scripts/install/02-docker-install.sh                 # ثم اخرج وادخل من جديد (مجموعة docker)

# 2. المشروع والإعدادات
git clone https://github.com/mouhabouk/e-himaya.git /opt/ehimaya && cd /opt/ehimaya
WEATHER=open-meteo scripts/install/03-project-fetch.sh   # .env من القالب وتوليد الأسرار (لا يغيّر سرا موجودا)

# 3. التشغيل وأول مدير
scripts/install/04-stack-start.sh                    # البناء (10 إلى 30 دقيقة أول مرة) واختبار الدخان
ADMIN_USER=<المعرّف> scripts/install/05-first-admin.sh   # كلمة مؤقتة تُطبع مرة واحدة، و TOTP إجباري

# 4. حسب الحاجة
scripts/install/06-optional-profiles.sh ai vision search routing terrain
scripts/install/07-data-load.sh layers programmes

# 5. الإنتاج (بعد ضبط API_HOST و DASHBOARD_HOST و PORTAL_HOST و AUTH_HOST و MEDIA_HOST و CADDY_TLS في .env)
BANNER=pilot scripts/install/09-production-deploy.sh
scripts/install/10-monitoring.sh
PROD=1 scripts/install/07-data-load.sh knowledge
SMS_NUMBER=<الرقم> scripts/install/13-build-apk.sh
PROD=1 scripts/install/16-final-verify.sh

# 6. الانتقال إلى المعطيات الحقيقية
PROD=1 scripts/install/17-sim-badge.sh report        # القسم 8
```

### 3.2 السكريبتات حسب الجزء

| # | السكريبت | الجزء | متى |
|---|---|---|---|
| 01 | `01-system-prepare.sh` | Ubuntu: التحديثات، الوقت، SSH، الجدار الناري، إعدادات النواة، قرص البيانات | مرة واحدة |
| 02 | `02-docker-install.sh` | Docker Engine و Compose | مرة واحدة |
| 03 | `03-project-fetch.sh` | الشيفرة، `.env`، الأسرار، مزود الطقس | مرة واحدة |
| 04 | `04-stack-start.sh` | المنظومة الأساسية + اختبار الدخان `infra/smoke/smoke_test.py` | كل تشغيل |
| 05 | `05-first-admin.sh` | أول مدير نظام في Keycloak | مرة واحدة |
| 06 | `06-optional-profiles.sh` | الملفات: `ai` `vision` `search` `routing` `terrain` `maps` `sensors` `drones` `camera` | حسب الحاجة |
| 07 | `07-data-load.sh` | `layers` `programmes` `snacr-sim` **[SIM]** `knowledge` | بعد 04 |
| 08 | `08-gpu-server.sh` | خادم GPU للنماذج الكبيرة | اختياري |
| 09 | `09-production-deploy.sh` | `compose.prod.yml`: TLS، Caddy، إيقاف المحاكيات، الجدار الناري | التجربة الميدانية |
| 10 | `10-monitoring.sh` | Prometheus و Alertmanager | الإنتاج |
| 11 | `11-backup-check.sh check\|drill` | التحقق من النسخة الليلية وتمرين الاستعادة | يوميا / كل 3 أشهر |
| 12 | `12-upgrade.sh` و `rollback` | الترقية والرجوع | كل إصدار |
| 13 | `13-build-apk.sh` | تطبيقا المواطن والتدخل الميداني، موقّعان | كل إصدار |
| 14 | `14-dev-tools.sh` | Python و uv، Node 22، Flutter و Java | جهاز المطوّر |
| 15 | `15-quality-checks.sh` | CI محليا، OWASP ZAP، تحصين الخادم | قبل كل إصدار |
| 16 | `16-final-verify.sh` | قائمة التحقق النهائية (قراءة فقط) | قبل التسليم |
| 17 | `17-sim-badge.sh` | رفع وسم [SIM] جزئيا أو كليا | عند دخول المعطيات الحقيقية |

قواعد مشتركة: كل سكريبت يتوقف عند أول خطأ ويذكر رقمه، ويُعاد تشغيله بأمان؛ كل خطوة لا رجعة فيها تسأل قبل التنفيذ
(`ASSUME_YES=1` للتنصيب الآلي)؛ `EHIMAYA_ENV_FILE` يغيّر ملف الإعدادات؛ `PROD=1` يعمل على ملفات الإنتاج.

### 3.3 العناوين بعد التشغيل

| الخدمة | محليا على الخادم | في الإنتاج |
|---|---|---|
| الواجهة البرمجية ووثائقها | <http://localhost:8000/docs> | `https://API_HOST` (الوثائق مخفية) |
| الجاهزية | <http://localhost:8000/health/ready> | `https://API_HOST/health/ready` |
| Keycloak | <http://localhost:8080/admin> | `https://AUTH_HOST` (من الشبكات الإدارية فقط) |
| لوحة القيادة / البوابة (تطوير) | <http://localhost:5173> / <http://localhost:5174> | `https://DASHBOARD_HOST` / `https://PORTAL_HOST` |
| صندوق الإشعارات **[SIM]** | <http://localhost:8090> | لا يُشغَّل |

كل المنافذ على `127.0.0.1`؛ من جهاز الإدارة: `ssh -L 8080:localhost:8080 -L 8000:localhost:8000 <المستعمل>@<الخادم>`.

### 3.4 أوامر يومية

```bash
C="docker compose --env-file .env -f infra/compose.yml"           # أضف -f infra/compose.prod.yml في الإنتاج
$C ps                                    # الحالة
$C logs -f --tail 100 api                # السجلات
$C up -d --build api                     # إعادة بناء خدمة بعد تحديث
$C exec api alembic upgrade head         # الترحيلات (تُطبَّق آليا عند الإقلاع)
python3 infra/smoke/smoke_test.py        # اختبار الدخان
scripts/install/11-backup-check.sh check # النسخ الاحتياطي
```

### 3.5 أدلة الأجزاء

| الجزء | الدليل |
|---|---|
| النشر في الإنتاج | [`docs/deploy-production.md`](deploy-production.md) |
| العرض أمام اللجنة دون إنترنت | [`docs/demo.md`](demo.md) و `scripts/demo.sh` |
| النسخ الاحتياطي والاستعادة، الحوادث | [`docs/runbooks/`](runbooks/) |
| الخرائط دون إنترنت | [`docs/offline-maps.md`](offline-maps.md) |
| الحساسات، الكاميرات، الإنذار المبكر، الطقس، التسجيل الصوتي، خادم الوسائط | [`docs/guides/`](guides/) |
| CI/CD والإصدار الموقّع | [`docs/cicd.md`](cicd.md) |
| رفع وسم [SIM] | [`docs/guides/sim-badge.md`](guides/sim-badge.md) |

## 4. تطبيقات الهاتف ولوحة القيادة

```bash
# تطبيقا الهاتف (بناء موقّع بعناوين الخادم): السكريبت 13، أو يدويا:
cd apps/mobile && flutter pub get
flutter build apk --flavor citizen --release --dart-define=API_BASE_URL=https://API_HOST ...
flutter build apk --flavor staff -t lib/main_staff.dart --release --dart-define=API_BASE_URL=https://API_HOST ...
flutter build apk --flavor partners -t lib/main_partners.dart --release --dart-define=API_BASE_URL=https://API_HOST ...
# لوحة القيادة والبوابة تُبنيان داخل صورهما في الإنتاج (compose.prod.yml)؛ للتطوير:
cd apps/dashboard && npm ci && npm run dev
```

القيم الكاملة لـ `--dart-define` ومفتاح التوقيع في [`docs/install-guide.md`](install-guide.md) §14. يمكن البناء من
GitHub Actions دون تثبيت (`.github/workflows/apk.yml`: Actions ← APK ← Run workflow)، فتُبنى التطبيقات الثلاثة موقّعة من أسرار
المستودع: `FIREBASE_API_KEY` و`FIREBASE_MESSAGING_SENDER_ID` و`FIREBASE_PROJECT_ID`، ومعرّف كل تطبيق في Firebase
(`FIREBASE_APP_ID` للمواطن، `FIREBASE_STAFF_APP_ID` للتدخل الميداني، `FIREBASE_PARTNERS_APP_ID` لـ«ء-حماية شريك»)، ومفتاح
التوقيع (`ANDROID_KEYSTORE_BASE64` و`ANDROID_KEYSTORE_PASSWORD` و`ANDROID_KEY_ALIAS` و`ANDROID_KEY_PASSWORD`).

## 5. التطوير والجودة (المسار أ)

```bash
scripts/install/14-dev-tools.sh                     # الأدوات
cd services/api && uv sync && uv run alembic upgrade head
uv run pytest -q && uv run ruff check . && uv run ruff format --check . && uv run mypy app
cd apps/dashboard && npm ci && npm run lint && npm run typecheck && npm test && npm run build
cd apps/mobile && flutter analyze && flutter test
scripts/ci-local.sh                                 # CI كاملا على الجهاز
scripts/refresh-all.sh                              # المراجع الحية (لا تُعدَّل باليد)
python3 scripts/buttons_audit.py                    # جدول الأزرار الأربعة
```

قواعد كل تطوير (من `CLAUDE.md`): كل فكرة في `catalogue.py` و `ideas.py` ليكشفها مدير النظام أو يحجبها؛ كل جدول في
المزامنة `JOURNAL_KINDS`؛ كل سجل مغلق مقفل في `closed/rules.py`؛ كل جدول يُصدَّر CSV و Excel و PDF؛ كل صفحة بأزرارها
الأربعة؛ لا ملف `.env` ولا سر في Git؛ الاختبارات `test_ideas` و `test_sync_registry` و `test_closed_records` و
`test_table_export` و `test_buttons` و `test_sim_badge` تفشل إذا نُسيت قاعدة.

## 6. المسار ب: المنظومة المستقلة (المتجر)

الدليل التفصيلي: `docs/الدليل.md` في مجلد «بناء منظومة ء-حماية المستقلة» (18 قسما: المكونات، البنية، قاعدة البيانات،
المتجر، دورة حياة النظام، التنصيب، الأوامر، التطوير، الاختبارات، النسخ، الأعطال). ودليل الخادم خطوة بخطوة:
`00-الدليل/12-دليل-التنصيب-خطوة-بخطوة.md` في مجلد «متجر منظومة ء-حماية».

### 6.1 جهاز تجربة (خمس دقائق)

```bash
cd "بناء منظومة ء-حماية المستقلة"
./scripts/00-dev-setup.sh        # بيئة Python، مفتاح المتجر، فحص العقود، النشر، الاختبارات
EH_DEV=1 ./eh serve              # ثم http://localhost:8069
# في المتصفح: إنشاء مدير النظام ← الدخول ← رمز التأكيد [SIM] ← المتجر ← «تثبيت» أو «المنظومة الشاملة»
EH_HOME=. .venv/bin/python tools/demo_data.py 400   # اختياري: بلاغات [SIM] للخريطة والتحليل
```

### 6.2 خادم الإنتاج

| الخطوة | الأمر |
|---|---|
| نقل المجلد | `scp -r "بناء منظومة ء-حماية المستقلة" admin@<الخادم>:~/ehimaya` |
| التنصيب | `cd ~/ehimaya && sudo EH_DOMAIN=ehimaya.pc.tn ./scripts/01-server-install.sh` (آخر رسالة `== ready`) |
| الإعدادات | `sudo nano /etc/ehimaya/ehimaya.env`: `EH_STORE`، `EH_SMTP_*`، `EH_SMS_*`، **دون** `EH_DEV` |
| إعادة التشغيل | `sudo systemctl restart ehimaya && systemctl status ehimaya` |
| الشهادة | `/etc/ssl/certs/ehimaya.crt` و `/etc/ssl/private/ehimaya.key` ثم `sudo systemctl reload nginx` |
| أول دخول | `https://ehimaya.pc.tn` ← إنشاء مدير النظام (أو `./eh create-admin`) |
| النسخ | `15 2 * * * /opt/ehimaya/scripts/04-backup.sh >> /var/log/ehimaya-backup.log 2>&1` في `sudo crontab -e` |
| بالحاويات بدل ذلك | `export EH_DB_PASSWORD=$(openssl rand -hex 24) && docker compose -f deploy/compose.yml up -d --build` |
| دون إنترنت | `./scripts/03-store-mirror.sh /media/usb/ehimaya-store` ثم `EH_STORE=/media/usb/ehimaya-store` |

### 6.3 السكريبتات وأوامر `./eh`

| السكريبت / الأمر | الجزء |
|---|---|
| `scripts/00-dev-setup.sh` | جهاز التجربة كاملا |
| `scripts/01-server-install.sh` | الخادم: Python، PostgreSQL، nginx، المستخدم، القاعدة، الخدمة المعزولة |
| `scripts/02-store-publish.sh [stable\|test]` | نشر المتجر: الفحص، الاختبارات، الحزم، الفهرس الموقّع |
| `scripts/03-store-mirror.sh <مجلد>` | نسخة المتجر لـ USB أو لخادم المتجر |
| `scripts/04-backup.sh` / `05-restore.sh <ملف>` | النسخ والاسترجاع |
| `scripts/06-platform-update.sh` / `07-platform-rollback.sh` | تحديث المنصة نفسها والرجوع |
| `./eh store` · `./eh plan <نظام>` · `./eh install <نظام>...` · `./eh full-suite` | المتجر والتثبيت |
| `./eh approve` · `./eh update` · `./eh rollback` · `./eh versions` · `./eh purge` | التحديث بموافقة المدير والرجوع |
| `./eh remove <نظام>` · `./eh reveal` · `./eh status` · `./eh backup` | الإزالة بالأرشفة، كشف اللوحة الأم، الحالة |
| `./eh keygen` · `./eh check` · `./eh publish` · `./eh scaffold` · `./eh prune` | فريق التطوير |

## 7. التحديث والرجوع والمزامنة

| | المسار أ | المسار ب |
|---|---|---|
| 7.1 تحديث | `scripts/install/12-upgrade.sh` (نسخة، سحب الإصدار، ترحيلات، فحص) | `./eh approve <نظام> <إصدار> "<الاسم>"` ثم `./eh update <نظام>` (نسخة القاعدة آليا قبله) |
| 7.2 رجوع | `scripts/install/12-upgrade.sh rollback` | `./eh rollback <نظام> [--to X]` دون فقد بيانات |
| 7.3 نسخ | الحاوية `backup` كل ليلة + `11-backup-check.sh` | `scripts/04-backup.sh` (cron) و `./eh backup` |
| 7.4 مواكبة التطوير | — | `EHIMAYA_REPO=/opt/ehimaya "متجر منظومة ء-حماية/03-السكريبتات/40-sync-with-development.sh"`: يعيد قراءة المستودع ويحدّث بيانات الأنظمة، ويفشل إذا ظهر ربط غير معلن بين نظامين |

## 8. من التجربة إلى المعطيات الحقيقية: رفع وسم [SIM]

الوسم لا يُخفى من الواجهة: يُرفع من المعطيات، فيختفي من كل الواجهات معا. الدليل الكامل:
[`docs/guides/sim-badge.md`](guides/sim-badge.md).

### 8.1 المنظومة المتكاملة

```bash
scripts/install/17-sim-badge.sh report                               # ما يحمل الوسم، حسب النظام والجدول
scripts/install/17-sim-badge.sh env                                  # المحاكيات المفعّلة في .env
scripts/install/17-sim-badge.sh unmark --table inv.kit_standard      # تثبيت ما راجعه صاحبه (قابل للتراجع)
scripts/install/17-sim-badge.sh purge --system weather --gouvernorat 61   # حذف جزئي بعد نسخة كاملة
scripts/install/17-sim-badge.sh purge                                # الإزالة الكلية
scripts/install/17-sim-badge.sh undo backups/sim/unmark-<التاريخ>.json
```

### 8.2 ما يُثبَّت وما يُحذف

| يُثبَّت إذا راجعه صاحبه | يُحذف فقط حين تعوّضه المعطيات الحقيقية |
|---|---|
| العتاد الأدنى وقطعه، الحساسات، أبراج المراقبة، نماذج التقارير، المخاطر الخاصة، عتبات الأودية، دروس التكوين الأولى | الطقس والتوقعات المحاكاة، السنوات الإحصائية المولّدة وخططها ودراساتها، الطبقات المخترعة، الشواطئ والإنذارات الساحلية المحسوبة، البث والمكالمات والدفعات من المحاكيات |

### 8.3 المنظومة المستقلة

```bash
EH_HOME=. .venv/bin/python tools/sim_badge.py report
EH_HOME=. .venv/bin/python tools/sim_badge.py purge --governorate صفاقس --kind fire       # تجربة
EH_HOME=. .venv/bin/python tools/sim_badge.py purge --apply --by "<الاسم>"                # الإزالة الكلية
```

## 9. الأمن قبل التسليم

- لا `.env` ولا مفتاح ولا كلمة مرور في Git (`.gitignore` يحجبها؛ `git status` قبل كل حفظ).
- في الإنتاج `APP_ENV=production` ترفض الإقلاع إذا بقي محاكٍ مفعّلا أو سر من القالب.
- التحقق الثنائي TOTP إجباري للأعوان؛ واجهة Keycloak الإدارية من الشبكات الإدارية فقط.
- المتجر (المسار ب): لا يُنسخ إلى الخوادم إلا `store.pub`؛ كل حزمة تُفحص ببصمتها وتوقيع الفهرس قبل التثبيت.
- احفظ خارج الخادم: `.env`، الأسرار الثلاثة الحرجة (`FIELD_ENCRYPTION_KEY`، `ANON_PSEUDONYM_SECRET`، مفتاح توقيع
  التطبيق)، ونسخة قاعدة Keycloak.

## 10. الأعطال الشائعة

| العَرَض | السبب الغالب | الحل |
|---|---|---|
| `api` لا يقلع في الإنتاج | محاكٍ مفعّل أو سر من القالب | اقرأ `docker compose logs api`، ثم القسم 8 (`17-sim-badge.sh env`) |
| ping يجيب و `ssh` ينتهي بـ `Connection timed out` (عبر VPN) | الجدار الناري لا يسمح بالمنفذ 22 من شبكة VPN | من شاشة الآلة الافتراضية: `sudo ufw allow from <شبكة VPN> to any port 22 proto tcp` (`install-guide.md` §3.4.1) |
| `ufw` يرفض الأمر بـ `Invalid token` | رموز اتجاه خفية نُسخت من نص عربي | اكتب الأمر بيدك |
| `lsblk` يُظهر حجم `/data` تحت قرص النظام والقرص الثاني معا | القرص الثاني أُضيف إلى مجموعة النظام عند التثبيت | لا `mkfs` على `sdb`: أصلح التركيبة قبل Docker (`install-guide.md` §3.6 الحالة د)، والتقسيم الصحيح في §2.5 |
| `df -h /` يبقى مرتفعا (نحو 22G) رغم ربط `/var/lib/docker` بـ `/data` | Docker 29 يحفظ الصور في `/var/lib/containerd` على قرص النظام | انقله إلى `/data/containerd` وأضف سطر ربطه في fstab (`install-guide.md` §3.6 الحالة ج و«دعم تقني») |
| بعد إعادة التشغيل `/data` غير مركّب وأسطره غائبة من `/etc/fstab` | أمر `sed -i` للحالة د أُعيد من سجل الأوامر | أعد الأسطر الثلاثة، ثم `sudo findmnt --verify` و `mount -a` (`install-guide.md` §3.6 «دعم تقني») |
| OpenSearch يتوقف | `vm.max_map_count` | `01-system-prepare.sh` يضبطه؛ أو `sudo sysctl -w vm.max_map_count=262144` |
| الهاتف لا يصل إلى الخادم | العناوين أو الشهادة | أعد البناء بـ `13-build-apk.sh` بعناوين `*_HOST` الصحيحة |
| `docker build` يتوقف عند تنزيل الصور | حدود Docker Hub أو DNS | `DOCKER_DNS` في `02-docker-install.sh`، أو حزمة الصور دون إنترنت (`install-guide.md` §13.4) |
| المسار ب: «signature» عند التثبيت | الفهرس لا يطابق `store.pub` | أعد النشر بالمفتاح الصحيح (`02-store-publish.sh`) |
| المسار ب: الرمز لا يصل | `EH_SMTP_*` أو `EH_SMS_*` فارغة | اضبطها؛ دونها يُكتب الرمز في `var/outbox.log` [SIM] |

قسم الأعطال الكامل: `docs/install-guide.md` §19 (سؤال، أوامر، جدول قرار: الدخول، compose، DNS، رموز HTTP من 000 إلى 504، الشهادات) وقسم 16 من دليل المنظومة المستقلة.
