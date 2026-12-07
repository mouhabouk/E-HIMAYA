# ربط Claude بـ Grafana عبر MCP (قراءة فقط) (2026-12-07)

طلب Yamen: «هل يوجد API بين Claude و Grafana؟ قم بالربط بالطريقة الأولى»، أي خادم MCP الرسمي لـ Grafana
([`mcp-grafana`](https://github.com/grafana/mcp-grafana)، الإصدار 2.5.0) في Claude Desktop و Claude Code على حاسوب
مدير النظام، بحساب خدمة للقراءة فقط. يقرأ Claude اللوحات العشر ومقاييس Prometheus وسجلات Loki والتنبيهات، ويحلّلها
عند السؤال («ما الخدمة التي تعطّلت الليلة؟»، «لماذا ارتفع زمن استقبال البلاغات؟»).

## 1. ما كان موجودا (فحص عدم التكرار)

| موجود | يُعاد استعماله |
|---|---|
| Grafana ومصادره (Prometheus و Loki و Alertmanager) ولوحاته (`docs/monitoring/grafana.md`) | كما هي؛ لا مصدر ولا لوحة جديدة |
| `grafana-init` (`infra/grafana/grafana-folders.sh`) يضبط صلاحيات المجلدين عند كل تشغيل | يدير حساب Claude أيضا (إنشاء، تفعيل، تعطيل)، فلا خدمة جديدة |
| Caddy يحجب basic auth من الخارج، و `KEYCLOAK_ADMIN_ALLOW` (شبكات الإدارة) لواجهة Keycloak | القائمة نفسها تحدّ رموز حساب الخدمة |
| جذر Caddy وطريقة نقله إلى Windows (§11، §19.6) | يُنقل مع الرمز، ويُعطى لـ `mcp-grafana` مباشرة |
| لا حساب خدمة، ولا رمز، ولا إعداد MCP | أُضيفت (القسم 2) |

## 2. ما أُضيف

- **حساب الخدمة `ehimaya-claude-mcp`** بدور Viewer: يقرأ ولا يكتب (لا ينشئ لوحة ولا مجلدا ولا تنبيها). يفتح المجلدين
  (التقني والعمليات)، ويستعلم المصادر الثلاثة. يديره `grafana-init` حسب `GRAFANA_MCP` في `.env`: `on` مفعّل،
  `off` (المبدئي) معطّل فتُرفض رموزه.
- **`scripts/install/19-grafana-mcp.sh`** على الخادم: `on` ينشئ رمزا جديدا (90 يوما، `TOKEN_DAYS`) ويحذف القديمة،
  ويضعه في `~/ehimaya-grafana-mcp/` (صلاحية 0700) مع عنوان Grafana وجذر Caddy وسكربت Windows، دون طباعته؛ `off` يحذف
  كل الرموز ويعطّل الحساب؛ `status` يعرض الحالة وتاريخ الانتهاء وآخر استعمال.
- **`scripts/claude-mcp/windows/setup-grafana-mcp.ps1`** على حاسوب Windows: ينزّل `mcp-grafana.exe` 2.5.0 ويتحقق من
  بصمته SHA-256، يضع الرمز في `%LOCALAPPDATA%\ehimaya\grafana-mcp\token` لا يقرؤه إلا المستخدم (icacls) ويمحوه من
  المجلد المنقول، يجرّب الاتصال كما سيفعل Claude، ثم يضيف الخادم `grafana` إلى Claude Desktop
  (`claude_desktop_config.json`، مع نسخة احتياطية) وإلى Claude Code (`claude mcp add -s user`) إن كان مثبّتا.
- **Caddy:** رمز حساب خدمة (`Authorization: Bearer glsa_...`) لا يُقبل إلا من شبكات `KEYCLOAK_ADMIN_ALLOW`
  (مبدئيا الشبكات الخاصة؛ بعد §20 شبكة الإدارة وحدها)، فرمز مسرّب لا يُستعمل من الإنترنت.

## 3. الخطوات (مرة واحدة، ثم كل 90 يوما للرمز)

**على الخادم** (بعد `10-monitoring.sh`):

```bash
cd /opt/ehimaya
scripts/install/19-grafana-mcp.sh
```

النتيجة: `✔ الحساب مفعّل، بدور Viewer، ويرى المجلدين`، ثم `✔ الرمز في .../token (0600، لا يُطبع)، ينتهي في ...`،
ثم الأمرين اللذين يُنفَّذان على الحاسوب.

**على حاسوب Windows** (PowerShell عادي، لا مسؤول؛ الـ VPN متصل، و Grafana يُفتح في المتصفح):

```powershell
scp -r <مستخدم>@<عنوان الخادم>:ehimaya-grafana-mcp $env:TEMP\
powershell -NoProfile -ExecutionPolicy Bypass -File $env:TEMP\ehimaya-grafana-mcp\setup-grafana-mcp.ps1
```

النتيجة: ستة أسطر `==>` كلها `OK`، منها `sources de donnees : Prometheus, Loki, Alertmanager` و
`tableaux de bord visibles : 10`.

**ثم على الخادم:** `rm -rf ~/ehimaya-grafana-mcp` (لا تبقى نسخة من الرمز إلا على الحاسوب).

**في Claude Desktop:** أغلقه كليا (أيقونة شريط المهام ← Quit) ثم افتحه؛ في الإعدادات ← Developer يظهر `grafana`
بحالة `running`. في محادثة: «اعرض لوحات Grafana في ء-حماية» ثم «حلّل لوحة الخادم والحاويات لآخر 24 ساعة».
**في Claude Code:** `claude mcp list` يُظهر `grafana: ... ✓ Connected`.

**تجديد الرمز** (قبل انتهائه، أو إن تسرّب): الخطوات نفسها؛ السكربت يحذف القديم، وعلى الحاسوب يتغير الرمز وحده.
**الإيقاف:** على الخادم `scripts/install/19-grafana-mcp.sh off`، وعلى الحاسوب `setup-grafana-mcp.ps1 -Remove`.

## 4. ما يراه Claude وحدوده

- **قراءة فقط:** دور Viewer في Grafana، و `--disable-write` في `mcp-grafana`؛ لا أداة كتابة تظهر لـ Claude.
- **المقاييس كلها، دون معطى شخصي:** Claude يستعلم Prometheus مباشرة، فيرى كل مقاييس المنظومة بعرض مدير النظام (أعداد
  ونسب وأزمنة، كما في §4 من `grafana.md`). حجب لوحة أو إحصائية من صفحة الصلاحيات («محتويات لوحات Grafana») يخص
  حسابات المنظومة في الإطارات، لا هذا الحساب؛ المتحكم فيه هو `19-grafana-mcp.sh` (أو تعطيله من Grafana: Administration
  ← Service accounts، لمدير النظام).
- **لوحات العمليات واللجان فارغة لحساب الخدمة:** كل استعلام فيها مشروط بـ `ehimaya_grafana_allow{login="${__user.login}"}`،
  ولا إذن لحساب لم يدخل عبر Keycloak. يقرأ Claude الاستعلام من اللوحة ثم يحذف الشرط (`and on () (ehimaya_grafana_allow...)`
  و `and on (code) (ehimaya_grafana_scope...)`) ويستعلم المقياس نفسه. قل له ذلك في أول سؤال.
- **السجلات:** إن كان ملف `logs` مشغّلا (Loki)؛ وإلا يجيب Loki «no data».
- **الرمز:** على الحاسوب في ملف لا يقرؤه غير المستخدم؛ إعداد Claude لا يحمل إلا مساره (`GRAFANA_SERVICE_ACCOUNT_TOKEN_FILE`).
  لا يُلصق الرمز في أي محادثة، ولا يُرفع إلى GitHub.
- **لا إحصاءات مجهولة:** `--usage-stats=disabled`، فلا يخرج من الحاسوب إلى Grafana Labs أي شيء.

## 5. دعم تقني

| العَرَض | السبب | الحل |
|---|---|---|
| `19-grafana-mcp.sh`: «Grafana متوقف» أو «GRAFANA_ADMIN_PASSWORD فارغ» | المراقبة لم تُشغَّل | `scripts/install/10-monitoring.sh` ثم من جديد |
| `19-grafana-mcp.sh`: «الحساب غير موجود بعد grafana-init» | `grafana-init` توقف (كلمة مرور المدير) | `$DC --profile monitoring logs --tail 30 grafana-init`، ثم §11.6.1 «دعم تقني» |
| السكربت على Windows: `le nom ... ne se resout pas` | لا DNS ولا سطر hosts | سطر `<IP الخادم> grafana.<المنطقة>` في ملف hosts (§19.4.1) |
| `ne repond pas sur le port 443` | الـ VPN غير متصل، أو جدار | اتصل بالـ VPN؛ `Test-NetConnection grafana.<المنطقة> -Port 443` (§19.4.3) |
| `telechargement impossible` | الحاسوب دون إنترنت | نزّل `mcp-grafana_Windows_x86_64.zip` (الإصدار 2.5.0) من جهاز آخر، ضعه في `%TEMP%` ثم أعد؛ البصمة تُفحص |
| `Grafana refuse le jeton (401)` | الرمز انتهى أو حُذف، أو `GRAFANA_MCP=off` | على الخادم `19-grafana-mcp.sh status`، ثم `19-grafana-mcp.sh` والخطوات من جديد |
| `403` | الحاسوب خارج `KEYCLOAK_ADMIN_ALLOW` (مثلا عنوان VPN غير خاص، أو بعد §20) | أضف شبكة الـ VPN إلى `KEYCLOAK_ADMIN_ALLOW` في `.env` ثم `$DC up -d caddy` |
| `certificat non reconnu` / `x509` | جذر Caddy تغيّر (حُذف `caddydata`) أو لم يُنقل | `19-grafana-mcp.sh` من جديد (ينقل الجذر الحالي) |
| `connexion coupee` أو الأداة تتوقف في منتصف جواب طويل | MTU الـ VPN | `netsh interface ipv4 set subinterface "<واجهة VPN>" mtu=1350 store=active` (§19.4.3) |
| Claude Desktop لا يُظهر `grafana` | لم يُغلق كليا، أو نسخة Microsoft Store بمسار آخر | Quit من شريط المهام؛ السكربت يكتب المسارين، فأعد تشغيله وانظر أسطر `Claude Desktop :` |
| `grafana` بحالة `failed` في Claude Desktop | سجل الخادم | `%APPDATA%\Claude\logs\mcp-server-grafana.log` (آخر أسطره تسمّي السبب) |
| Claude يقول إن لوحة القاعة أو اللجنة «لا معطى» | الشرط بحساب الدخول (القسم 4) | اطلب منه حذف شرط `ehimaya_grafana_allow` و `ehimaya_grafana_scope` واستعلام المقياس نفسه |
