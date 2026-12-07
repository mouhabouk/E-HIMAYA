# لوحات المراقبة Grafana (2026-12-07)

طلب Yamen: «تطوير Grafana وتعتمد فيه المعطيات المجمعة من قبل Prometheus»، بخلفيتين داكنة ونهارية، ومضمّنة كنافذة
للقائد وللشاشة الكبيرة وأينما تفيد.

## 1. ما كان موجودا (فحص عدم التكرار)

| موجود | يُعاد استعماله |
|---|---|
| Prometheus و Alertmanager في ملف `monitoring` (`infra/monitoring`)، أهداف api و worker و mediamtx و keycloak و backup | مصدر كل اللوحات، دون نسخة ثانية للمعطيات |
| Loki و Alloy في ملف `logs`، ونافذة «سجلات المنظومة» | مصدر لوحة أسطر الأخطاء فقط؛ تفاصيل السطور تبقى في النافذة (لا تكرار) |
| مقاييس `app/core/metrics.py` (زمن استقبال البلاغ، صناديق الإرسال، الطوابير، الإخفاقات) | مقروءة كما هي |
| لا Grafana، ولا مقياس لعدد الطلبات وزمنها حسب المجال، ولا عدد البلاغات حسب الصنف، ولا مقاييس الخادم والحاويات | أُضيفت (القسم 2) |

## 2. ما أُضيف

- **مقاييس:** `ehimaya_http_requests_total{area,method,code}` و `ehimaya_http_request_duration_seconds{area}` (المجال
  من قالب المسار، محدود)، و `ehimaya_reports_received_total{category,reporter_kind}`، و
  `ehimaya_backup_base_count` و `ehimaya_backup_archive_bytes`.
- **خدمات** في ملف `monitoring` (`infra/compose.prod.yml`): Grafana 13.2.7، node-exporter للخادم، cAdvisor للحاويات،
  وأهداف Prometheus `node` و `cadvisor` و `prometheus` و `alertmanager` و `grafana`.
- **سبع لوحات كرمز:** `infra/grafana/build.py` يكتب `infra/grafana/dashboards/*.json` (لا تُعدَّل باليد؛
  `tests/test_grafana.py` يفشل إن اختلفت):

| اللوحة | المعرّف | لمن |
|---|---|---|
| نبض المنظومة | `ehimaya-pulse` | القائد، شاشة القاعة، الشاشات الحائطية |
| استقبال البلاغات ونداءات الاستغاثة | `ehimaya-intake` | مدير النظام، مسؤول الأمن |
| الواجهة البرمجية والعامل | `ehimaya-api` | نفسه |
| البث المباشر (MediaMTX) | `ehimaya-streams` | نفسه |
| الهوية والدخول (Keycloak) | `ehimaya-identity` | نفسه |
| النسخ الاحتياطي | `ehimaya-backup` | نفسه |
| الخادم والحاويات | `ehimaya-host` | نفسه |

- **الخلفيتان:** كل لوحة تُعرض بخلفية Grafana الداكنة (مبدئيا، للشاشات الحائطية) أو النهارية (`theme=light`). في
  إطار اللوحة زرّا «داكنة» و«نهارية»، والمبدئي خلفية اللوحة نفسها (وشاشة القاعة داكنة).
- **الاستيراد في Grafana المكتب:** كل استعلام يسمّي مصدره بالمتغيرين `datasource` (Prometheus) و `loki`، فتُستورد
  الملفات نفسها في أي Grafana ويُختار المصدر عند الاستيراد.

## 3. التكامل مع المنظومة (لا صفحة مستقلة)

| المكان | مفتاح الصلاحيات | ما يظهر |
|---|---|---|
| «سجلات المنظومة» ← تبويب «لوحات المراقبة» | `system_logs.grafana` | اللوحات السبع، مدير النظام ومسؤول الأمن |
| «لوحة القيادة» (الوالي، الوزير، القاعات) | `command.grafana` | نبض المنظومة |
| «قاعة العمليات» (الشاشة الكبيرة للقاعة، `/map/room`) | `map.room_grafana` | نبض المنظومة، داكنا |

الثلاثة في الفكرة `idea.grafana` («لوحات المراقبة Grafana») في `ideas.py`: يحجبها مدير النظام لدور أو مجموعة أو حساب
أو للجميع من صفحة الصلاحيات. الخادم يرفض المكان المحجوب (`/api/v1/staff/monitoring/{technical,command,room}`)،
والواجهة تخفيه. لا جدول جديد (لا مزامنة ولا غلق ولا تصدير: اللوحات قراءة لمقاييس).

شاشة التلفاز المقترنة (`/screen`) لا يدخلها أي عون، فلا تحمل جلسة Grafana: الشاشة الكبيرة للقاعة هي «قاعة العمليات»،
وشاشة حائطية مستقلة تفتح `ehimaya-pulse?kiosk` بعد دخول مرة بحساب المنظومة.

## 4. الدخول والأمن

- Grafana على اسمه (`GRAFANA_HOST`) عبر Caddy، **تحت نطاق اللوحة نفسه** حتى تُرسَل جلسته داخل الإطار (same-site)،
  لا على مسار من أصل اللوحة (ثغرة في Grafana لا تصل إلى جلسة اللوحة).
- الدخول عبر Keycloak (الفضاء `ehimaya-staff`، العميل السري `ehimaya-grafana` الذي ينشئه `keycloak-sync`)، مع
  المصادقة الثنائية. Grafana يسأل `GET /api/v1/monitoring/grafana-user` بالرمز: Admin لمدير النظام صاحب المكان
  التقني، Viewer لمن له مكان آخر، و403 لمن لا مكان له فيُرفض الدخول (`role_attribute_strict`). يُعاد الحساب عند كل
  دخول؛ الجلسة 8 ساعات خمول ويوم على الأكثر.
- نموذج كلمة السر و basic auth مغلقان؛ `admin` المحلي للطوارئ فقط (`grafana cli admin reset-admin-password`).
- `frame-ancestors` لـ Grafana: اللوحة وحدها؛ CSP اللوحة: `frame-src` أصل Grafana وحده (`CSP_FRAME_SRC`).
- لا معطى شخصي في أي لوحة: أعداد ونسب وأزمنة فقط.

## 5. عطل كشفته لوحة النسخ الاحتياطي

على منظومة الاختبار رفض PostgreSQL اتصال `pg_basebackup` من حاوية `backup` («no pg_hba.conf entry for replication
connection»): لا سطر `replication` لعنوان غير محلي في ملف المصادقة المبدئي للصورة، فلا نسخة أساسية ليلية. الإصلاح:
`infra/postgres/pg_hba.conf` في الصورة و `-c hba_file=...` في الإنتاج (سطر `host replication postgres samenet
scram-sha-256`)، وسطر في الدليل §19.7.

## 6. منظومة الاختبار واللقطات

اللقطات في `additions/` من منظومة اختبار حقيقية (حاويات المنظومة نفسها) بحمل مولَّد [SIM]: بلاغات مجهولة بأصناف
متنوعة، دخول Keycloak ناجح وفاشل، ثلاثة بثوث RTSP. ليست معطيات خادم المكتب. في هذه البيئة لم يستطع cAdvisor قراءة
مجموعات التحكم (cgroups) للحاويات، فقرأت جسر اختبار الأرقام نفسها من Docker (`docker stats`) بأسماء مقاييس cAdvisor.
