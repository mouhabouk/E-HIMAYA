# دليل الإجراءات: من اليوم الأول إلى المنظومة في طور التشغيل

**الدليل الأول من أربعة.** يُقرأ من أول خطوة إلى آخرها، وفي كل خطوة: أين تُنفَّذ، وما الأمر، وما النتيجة المنتظرة، وماذا
تفعل إن جاءت نتيجة أخرى. هو «المساعد المحلي» لمن يركّز المنظومة: لا يحتاج إلى من يسأله، فكل مفترق طرق مكتوب فيه.

| الدليل | ما فيه |
|---|---|
| 1. دليل الإجراءات (هذا) | الخطوات بالترتيب، ونقاط القرار |
| 2. دليل المنظومة | ما هي المنظومة، المصطلحات، وبطاقة وصفية لكل مكوّن (Keycloak، PostgreSQL، Caddy...) |
| 3. مرجع الأوامر | كل الأوامر مرتّبة حسب المرحلة، مع ما تفعله والنتيجة المنتظرة |
| 4. دليل استكشاف الأعطال | الحالات المرقّمة: سؤال، أوامر، جدول قرار |

المرجع التفصيلي لكل خطوة هو `docs/install-guide.md`، ويُشار إلى أقسامه بالعلامة § (مثلا §11.1). إن اختلف شيء هنا عمّا
هناك فالمعتمد ما في `install-guide.md`، وأرقام الإصدارات في `docs/versions.md`.

## 0. كيف تستعمل هذا الدليل

### 0.1 القواعد الذهبية

1. **خطوة واحدة في كل مرة.** لا تنتقل إلى الخطوة التالية قبل أن تتحقق من «النتيجة المنتظرة».
2. **إن جاءت نتيجة أخرى** فابحث عنها في جدول «إن لم تكن كذلك» للخطوة نفسها. إن لم تجدها، فانتقل إلى الدليل 4 وابدأ
   بالفحص بالطبقات (§19.0): الطرفية، الشبكة، الأسماء، المنفذ، الحاويات، الواجهة البرمجية، المتصفح. أصلِح أول طبقة تفشل.
3. **انظر إلى السطر قبل كل أمر.** أوامر Linux تُكتب في جلسة الخادم، والسطر يبدأ بـ `ehimaya@srv-...:~$`. أوامر Windows
   تُكتب في PowerShell على الحاسوب، والسطر يبدأ بـ `PS C:\...>`. أغلب الأعطال الأولى سببها أمر كُتب في النافذة الخطأ.
4. **اكتب الأوامر أو انسخها من هذا الملف**، لا من رسالة عربية. النسخ من نص عربي يُدخل رموز اتجاه خفية فيُرفض الأمر.
5. **الأوامر الطويلة داخل `tmux`**: `tmux new -s install`، والعودة بعد انقطاع: `tmux attach -t install`.
6. **لا قيمة سرية في أي رسالة أو تذكرة**: لا كلمة مرور، ولا محتوى `.env`، ولا مفتاح. تُرسَل أسطر الحالة فقط (✔ ⚠ ✖).
7. **لقطة (snapshot) للآلة الافتراضية** قبل أي تغيير على الأقراص أو الشبكة.
8. **لا يُعدَّل أي ملف على الخادم إلا `.env`**: كل تعديل آخر يمرّ عبر GitHub ثم `git pull`.

### 0.2 سجلّ التركيز

احتفظ بسجل ورقي أو جدول بهذه الأعمدة، وسطر لكل خطوة. هو ما يُسلَّم مع المنظومة، وهو ما يُرجع إليه عند أي عطل لاحق:

| التاريخ والساعة | الخطوة | المنفّذ | النتيجة (✔ ⚠ ✖) | ملاحظة (دون أي سر) |
|---|---|---|---|---|
| | | | | |

### 0.3 الأسماء المستعملة في هذا الدليل

| في الدليل | معناه | مثال |
|---|---|---|
| `<SERVER_IP>` | عنوان الخادم على الشبكة الداخلية | — |
| `<AD_IP>` | عنوان خادم Active Directory الذي يحمل DNS | — |
| `<ADMIN_NET>` و `<VPN_NET>` | شبكة الإدارة وشبكة VPN بصيغة CIDR | `10.20.0.0/24` |
| `<NETWORK_DNS>` | خادم DNS الشبكة الذي يصل إلى الإنترنت | — |
| `onpc.himaya` | منطقة DNS المستقلة للمنظومة على خادم AD | الأسماء: `api.onpc.himaya`، `dashboard.onpc.himaya`... |
| `ehimaya` | مستخدم Linux على الخادم | `ehimaya@srv-ehimaya` |
| `/opt/ehimaya` | مجلد المنظومة على الخادم | كل أوامر `docker compose` تُنفَّذ منه |
| `DC` | اختصار أمر compose (الدليل 3، §0) | `$DC ps` |
| `<DMZ_HOST>` و `<INNER_IP>` و `<PUBLIC_IP>` | خادم DMZ، والخادم الداخلي (الحالي) كما يراه خادم DMZ، والعنوان العام (المرحلة 17) | `10.10.50.10`، `10.10.60.10`، `203.0.113.10` (أمثلة) |

## خريطة المراحل

| المرحلة | العنوان | أين | السكربت | مدة تقريبية |
|---|---|---|---|---|
| 0 | التحضير والقرارات | المكتب | — | يوم إلى أسبوع |
| 1 | الخادم ونظام Ubuntu | الخادم | — | ساعة |
| 2 | تهيئة النظام وقرص البيانات | الخادم | `01` | 30 دقيقة |
| 3 | Docker | الخادم | `02` | 15 دقيقة |
| 4 | المستودع والإعداد والأسرار | الخادم | `03` | 15 دقيقة |
| 5 | التشغيل الأساسي واختبار الدخان | الخادم | `04` | 20 إلى 40 دقيقة |
| 6 | المدير الأعلى والحسابات | الخادم والمتصفح | `05` | 30 دقيقة |
| 7 | الخدمات الاختيارية والبيانات | الخادم | `06`، `07` | ساعة إلى ثلاث |
| 8 | الأسماء (DNS) | خادم AD والخادم | — | ساعة |
| 9 | النشر في الإنتاج (HTTPS) | الخادم | `09` | 30 إلى 60 دقيقة |
| 10 | أجهزة المستعملين وأول دخول | الحواسيب | — | 15 دقيقة لكل حاسوب |
| 11 | المراقبة والسجلات | الخادم | `10` | 20 دقيقة |
| 12 | النسخ الاحتياطي وتمرين الاستعادة | الخادم | `11` | 30 دقيقة، ثم صباح الغد |
| 13 | تطبيقات الهاتف | GitHub والهواتف | Actions ← APK | ساعة |
| 14 | قنوات الاتصال: الرسائل، الإشعارات، البريد، الهاتف | الخادم والمزوّدون | — | حسب الاتفاقيات |
| 15 | التحقق النهائي والإطلاق | الخادم | `16` | ساعة |
| 16 | التشغيل اليومي والتحيين | الخادم | `11`، `12`، `17` | يوميا |
| 17 | الفتح على الإنترنت: DMZ، جدار التطبيقات، كشف التسلل (أو البقاء محليا) | الجداران وخادم DMZ والخادم | `18` | يوم، ثم أسبوع رصد |

## المرحلة 0: التحضير والقرارات (قبل لمس أي جهاز)

### الخطوة 0.1: ما يوفّره الديوان

| المُدخل | لماذا | الحالة |
|---|---|---|
| خادم أو آلة افتراضية: 8 vCPU و 32 GB ذاكرة موصى بهما (الحد الأدنى المقاس 4 vCPU و 16 GB)، قرص نظام 100 GB وقرص بيانات 500 GB SSD (§1)، و 8 vCPU و 32 GB إلزاميا مع الذكاء الاصطناعي | تشغيل المنظومة | ☐ |
| عنوان IP ثابت على الشبكة الداخلية | الأسماء والشهادة | ☐ |
| صلاحية على خادم DNS (Active Directory) لإنشاء منطقة | الأسماء الخمسة | ☐ |
| شبكة الإدارة وشبكة VPN (إن وُجدت) بصيغة CIDR، مثل `10.20.0.0/24` | الجدار الناري لا يفتح SSH إلا لها | ☐ |
| حساب GitHub له حق القراءة على المستودع، أو مفتاح نشر | جلب الشيفرة | ☐ |
| قائمة المستخدمين وأدوارهم وولاياتهم | الحسابات (المرحلة 6) | ☐ |
| مشروع Firebase | إشعارات التطبيقات (المرحلة 13) | ☐ |
| عقد مزوّد الرسائل القصيرة، أو هاتف أندرويد بشريحة للعرض | الرسائل (المرحلة 14) | ☐ |
| خط SIP من المشغّل (اختياري في البداية) | الخط الهاتفي (المرحلة 14) | ☐ |
| تصريح الهيئة الوطنية لحماية المعطيات الشخصية | تسجيل المكالمات ومعالجة المعطيات | ☐ |

### الخطوة 0.2: القرارات التي تُتّخذ مرة واحدة

| القرار | الخيارات | الموصى به | لماذا |
|---|---|---|---|
| اسم منطقة DNS | `onpc.himaya` أو غيره | منطقة مستقلة، **ليست** `.local`، ولا يُمسّ اسم نطاق AD | `.local` محجوز لـ mDNS ويُربك Linux |
| الشهادة | `CADDY_TLS=internal` (سلطة Caddy الداخلية) أو بريد ACME (Let's Encrypt) | `internal` لشبكة داخلية دون أسماء عامة | Let's Encrypt لا يصدر شهادة لاسم داخلي |
| الشريط | `pilot` (تجربة)، `training` (تدريب)، `auto` (إنتاج فعلي دون شريط) | `pilot` في التجربة الميدانية | لا يخلط المشغّل بين بيانات التجربة والحقيقية |
| الخدمات الاختيارية | `ai`، `vision`، `search`، `routing`، `terrain`، `maps` | `search` دائما في الإنتاج؛ الباقي حسب الحاجة والعتاد | كل ملف يستهلك ذاكرة وقرصا |
| محلي أم على الإنترنت | محلي معزول، أو مفتوح عبر DMZ | محلي للتجربة والعرض؛ DMZ قبل أي فتح للمواطنين (المرحلة 17) | الخادم الذي يحمل المعطيات لا يصله الإنترنت أبدا (§20.1) |
| مكان حفظ الأسرار الثلاثة | مدير كلمات مرور أو مظروف مختوم في خزنة | الاثنان | ضياع `FIELD_ENCRYPTION_KEY` = بيانات لا تُقرأ أبدا |

### الخطوة 0.3: جهاز الإدارة

على حاسوب Windows الذي ستعمل منه: PowerShell، و OpenSSH (موجود في Windows 10 و 11)، ومتصفح.

```powershell
ssh -V                                   # OpenSSH_for_Windows_...
ssh-keygen -t ed25519                    # مرة واحدة، إن لم يكن لك مفتاح
```

**النتيجة المنتظرة:** رقم إصدار OpenSSH، والملف `C:\Users\<you>\.ssh\id_ed25519.pub`.

## المرحلة 1: الخادم ونظام Ubuntu

### الخطوة 1.1: الآلة الافتراضية

قرصان منفصلان: قرص للنظام (100 GB) وقرص للبيانات (500 GB أو أكثر). خذ لقطة قبل التثبيت.

### الخطوة 1.2: تثبيت Ubuntu Server 24.04 LTS (§2)

1. نزّل ISO من `releases.ubuntu.com/24.04/` وتحقق من بصمته: `sha256sum -c SHA256SUMS --ignore-missing`.
2. في المثبّت: اللغة English، لوحة المفاتيح حسب الجهاز، عنوان IP ثابت، **OpenSSH server** مفعّل مع استيراد مفتاحك.
3. **الأقراص (الشاشة الأهم):** «Custom storage layout». مجموعة LVM لكل قرص: `ubuntu-vg` على قرص النظام، و `ehimaya-data`
   على قرص البيانات مركّبة على `/data`. **لا** تُضِف قرص البيانات إلى مجموعة النظام.
4. اسم المستخدم `ehimaya`، واسم الخادم مثل `srv-ehimaya`.

**النتيجة المنتظرة:** من PowerShell: `ssh ehimaya@<SERVER_IP>` يدخل دون كلمة مرور، والسطر يبدأ بـ `ehimaya@srv-ehimaya:~$`.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `Connection timed out` | الشبكة أو الجدار الناري | الدليل 4، §19.1.1 |
| `Permission denied (publickey)` | المفتاح لم يُستورد | ادخل من شاشة الآلة، وأضف مفتاحك إلى `~/.ssh/authorized_keys` |
| `/data` يمتد على القرصين | خطأ في شاشة الأقراص | §3.6 «الحالة د» قبل أي خطوة أخرى |

## المرحلة 2: تهيئة النظام وقرص البيانات (السكربت 01)

### الخطوة 2.1: الجلب الأول للسكربتات

السكربتات في المستودع، والمستودع لم يُجلب بعد. أسهل طريق: اجلب المستودع الآن (المرحلة 4 تكمل الإعداد):

```bash
sudo apt update && sudo apt install -y git tmux
sudo mkdir -p /opt/ehimaya && sudo chown $USER: /opt/ehimaya
git clone https://github.com/mouhabouk/e-himaya.git /opt/ehimaya    # أو بمفتاح النشر، الخطوة 4.1
cd /opt/ehimaya
```

### الخطوة 2.2: تشغيل 01

```bash
tmux new -s install
ADMIN_CIDR=<ADMIN_NET>,<VPN_NET> DATA_DIR=/data scripts/install/01-system-prepare.sh
sudo reboot
```

`DATA_DIR=/data` إن كان `/data` مركّبا من المثبّت، أو `DATA_DISK=/dev/sdb` إن كان القرص الثاني فارغا. السكربت يربط
`/var/lib/docker` و `/var/lib/containerd` بقرص البيانات **قبل** تثبيت Docker.

**النتيجة المنتظرة** بعد إعادة التشغيل (أمر واحد في كل سطر):

```bash
findmnt /data
findmnt /var/lib/docker
findmnt /var/lib/containerd
sudo ufw status
timedatectl | grep 'synchronized'
```

الثلاثة الأولى تُظهر `ehimaya--data-data`، والجدار الناري `active` ويسمح بـ 22 من شبكة الإدارة فقط، والوقت `yes`.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| انقطع SSH بعد تفعيل الجدار الناري | شبكة VPN ليست في `ADMIN_CIDR` | من شاشة الآلة: §3.4.1 |
| `ufw: Invalid token` | أمر منسوخ من نص عربي | اكتب الأمر باليد |
| `findmnt` لا يُظهر شيئا بعد الإقلاع | أسطر fstab ناقصة | §3.6، ولا تُعِد أوامر «الحالة د» من سجل الأوامر |

## المرحلة 3: Docker (السكربت 02)

```bash
cd /opt/ehimaya
scripts/install/02-docker-install.sh
exit                                       # اخرج وادخل من جديد لتأخذ مجموعة docker
```

**النتيجة المنتظرة:**

```bash
docker compose version                     # 2.24 أو أحدث
docker run --rm hello-world                # Hello from Docker!
docker run --rm busybox:1.37 nslookup github.com     # عنوان
```

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `permission denied ... docker.sock` | لم تخرج وتدخل بعد التثبيت | `exit` ثم `ssh` من جديد |
| `nslookup` يفشل داخل الحاوية والخادم يحلّ الأسماء | DNS الحاويات | `DOCKER_DNS=<AD_IP>` ثم 02 من جديد (§5، الدليل 4 §19.4.2) |

## المرحلة 4: المستودع والإعداد والأسرار (السكربت 03)

### الخطوة 4.1: مفتاح النشر (إن كان المستودع خاصا)

```bash
ssh-keygen -t ed25519 -C "srv-ehimaya deploy" -f ~/.ssh/ehimaya_deploy -N ""
cat ~/.ssh/ehimaya_deploy.pub
```

في GitHub: Settings ← Deploy keys ← Add deploy key، **دون** Allow write access. ثم §6 «مفتاح النشر».

### الخطوة 4.2: تشغيل 03

```bash
cd /opt/ehimaya
WEATHER=open-meteo scripts/install/03-project-fetch.sh
```

يُنشئ `.env` بصلاحية 600، ويولّد كل الأسرار، ويتحقق من مفتاحي التشفير والتوقيع، ويختبر خدمة الطقس.

**النتيجة المنتظرة:** `25 سرًا جديدًا`، و `Open-Meteo يجيب`، و `لا قيمة مثال متبقية`.

### الخطوة 4.3: الأسرار الثلاثة إلى الخزنة (إلزامي قبل أي معطيات حقيقية)

```bash
grep -E '^(FIELD|CERT|ANON)' /opt/ehimaya/.env
```

انسخ الأسطر الثلاثة إلى مدير كلمات مرور ومظروف مختوم. **لا** بريد ولا رسالة ولا GitHub. ثم `clear`.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `Permission denied (publickey)` عند الجلب | مفتاح النشر غير مضاف أو `~/.ssh/config` ناقص | §6 |
| `ssh -T git@github.com` ينتهي بمهلة | المنفذ 22 مغلق نحو الخارج | `HostName ssh.github.com` و `Port 443` في `~/.ssh/config` |
| `Open-Meteo لا يجيب` | لا مخرج إلى الإنترنت أو DNS | لا يمنع المتابعة؛ الطقس يعمل حين يعود الاتصال |

## المرحلة 5: التشغيل الأساسي واختبار الدخان (السكربت 04)

```bash
tmux attach -t install || tmux new -s install
cd /opt/ehimaya
scripts/install/04-stack-start.sh
```

البناء الأول من 10 إلى 30 دقيقة. الشاشة الواقفة على `Starting` ليست عطلا: افتح نافذة ثانية (`Ctrl+b` ثم `c`) وتابع
بـ `docker compose --env-file .env -f infra/compose.yml ps -a`.

**النتيجة المنتظرة:** كل الخدمات `running` أو `healthy`، وخدمات التهيئة `Exited (0)`، وفي الآخر `smoke test passed`.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `لم تصبح جاهزة في 20 دقيقة` و `api` بحالة `healthy` | الإقلاع الأول تجاوز المهلة | أعد 04 (سريع هذه المرة) |
| خدمة `Exited (1)` أو `Restarting` | خطأ في تلك الخدمة | `$DC logs --tail 80 <service>` ثم الدليل 4، §19.3.3 |
| `couldn't find env file` | لست في `/opt/ehimaya` | `cd /opt/ehimaya` |
| `no space left on device` | القرص ممتلئ | الدليل 4، §19.3.6 |

**نقطة تحقق:** `curl -sS http://127.0.0.1:8000/health/ready` يجيب `"status":"ok"`.

## المرحلة 6: المدير الأعلى والحسابات (السكربت 05)

### الخطوة 6.1: حساب المدير الأعلى `superadmin`

```bash
cd /opt/ehimaya
s=scripts/install/05-first-admin.sh
ROLES="sysadmin security_admin ai_admin regional_account_admin content_editor org_auditor medical_coordinator personnel_officer maintenance_officer auditor inspector_general" ADMIN_USER=superadmin $s
```

يطبع كلمة مرور مؤقتة **مرة واحدة**: تُكتب في الخزنة ولا تُرسَل. الاسم بحروف صغيرة دائما.

### الخطوة 6.2: الحسابات العملياتية

`sysadmin` دور تقني لا يرى العمليات (فصل المهام). من يحتاج البلاغات والقرار يأخذ حسابا ثانيا:

```bash
ROLES="ops_manager central_committee" ADMIN_USER=ops.national $s
GOUVERNORAT=61 ROLES=operator ADMIN_USER=operator.61 $s
```

بقية الأوامر الجاهزة (الوالي، الوزير، الإسناد...) في §8 وفي الدليل 3. بعد الإعداد الأول تُنشأ الحسابات من صفحة
«الحسابات» في اللوحة، لا بالسكربت. أعوان الميدان (`team_leader`، `field_agent`، `inspector`) يُنشؤون من تلك الصفحة فقط.

**النتيجة المنتظرة:** `✔` في الخطوات الأربع للسكربت، وكلمة مرور مؤقتة مطبوعة.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `User not found for username` | الاسم بحروف كبيرة في نسخة قديمة | أعد السكربت الحالي؛ `RESET_PASSWORD=1` لكلمة جديدة |
| `invalidPasswordMinSpecialCharsMessage` | سياسة كلمة المرور | كلمة تنتهي بـ `-Aa7` (§8) |

أول دخول يكون بعد النشر (المرحلة 10). لتجربته الآن عبر نفق: §8 «أول دخول قبل لوحة القيادة».

## المرحلة 7: الخدمات الاختيارية والبيانات (السكربتان 06 و 07)

```bash
cd /opt/ehimaya
scripts/install/06-optional-profiles.sh search          # دائم في الإنتاج
scripts/install/06-optional-profiles.sh ai vision terrain   # حسب القرار 0.2
scripts/install/07-data-load.sh layers programmes
```

إن كان للمنظومة خادم ثان ببطاقة NVIDIA للنماذج الكبيرة: `scripts/install/08-gpu-server.sh` عليه (مرتين: قبل إعادة التشغيل وبعدها، §10).

`routing` يحتاج أولا ملف خريطة مؤرّخا وبصمته في `.env` (§9 «المسارات»). `ai` ينزّل نحو 6 GB من النماذج أول مرة.

**النتيجة المنتظرة:**

```bash
$DC exec api python -m app.modules.knowledge.cli status      # "backend": "opensearch"
```

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `"backend": "postgres"` | `OPENSEARCH_URL` فارغ | أعد `06 search` |
| `routing-prepare` يرفض البناء | بصمة الخريطة ناقصة | §9 «المسارات: بصمة الخريطة أولا» |

## المرحلة 8: الأسماء (DNS) على خادم Active Directory

**قبل** النشر: الأسماء الخمسة يجب أن تُحلّ إلى `<SERVER_IP>` من الخادم ومن الحواسيب.

### الخطوة 8.1: المنطقة والسجلات (DNS Manager على خادم AD)

Forward Lookup Zones ← New Zone ← Primary، مخزّنة في AD، الاسم `onpc.himaya`، **دون** تحديثات ديناميكية. ثم خمسة
سجلات A: `api`، `dashboard`، `portal`، `auth`، `media` إلى `<SERVER_IP>`.

### الخطوة 8.2: الأسماء الخارجية عبر الموجّه (forwarder)

في PowerShell بصفة المسؤول على خادم AD، إن لم يكن له مخرج مباشر:

```powershell
Set-DnsServerForwarder -IPAddress <NETWORK_DNS>
Clear-DnsServerCache -Force
Resolve-DnsName github.com -Server 127.0.0.1
```

### الخطوة 8.3: الخادم يستعمل خادم AD

```bash
nslookup api.onpc.himaya <AD_IP>             # <SERVER_IP>
nslookup github.com <AD_IP>                  # أي عنوان
```

إن نجح الاثنان: netplan (§11.1، البند 4) بـ `nameservers: addresses: [<AD_IP>]` و `search: [onpc.himaya]`، ثم
`sudo netplan try`، ثم `sudo systemctl restart docker`.

**النتيجة المنتظرة:** `getent hosts dashboard.onpc.himaya` يُرجع `<SERVER_IP>`.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `NXDOMAIN` | المنطقة أو السجل غير موجود، أو الخادم لا يسأل AD | الدليل 4، §19.4.1 |
| `SERVFAIL` أو مهلة على `github.com` | خادم AD دون موجّه | الخطوة 8.2 |
| الخادم يحلّ والحاويات لا | DNS الحاويات | §19.4.2 |

## المرحلة 9: النشر في الإنتاج (السكربت 09)

### الخطوة 9.1: الإعداد في `.env`

```bash
cd /opt/ehimaya && nano .env
```

```dotenv
API_HOST=api.onpc.himaya
DASHBOARD_HOST=dashboard.onpc.himaya
PORTAL_HOST=portal.onpc.himaya
AUTH_HOST=auth.onpc.himaya
MEDIA_HOST=media.onpc.himaya
CADDY_TLS=internal
KEYCLOAK_ADMIN_ALLOW=<ADMIN_NET>
TELEPHONY_EXTERNAL_HOST=<SERVER_IP>
```

### الخطوة 9.2: تشغيل 09

```bash
tmux attach -t install || tmux new -s install
BANNER=pilot scripts/install/09-production-deploy.sh
```

السكربت سبع خطوات: الأسماء، إفراغ المحاكيات، CORS والشريط، الجدار الناري، البناء والتشغيل، روابط Keycloak، الفحوص.

**النتيجة المنتظرة:** حتى `7/7`، ومنها `✔ ehimaya-dashboard → https://dashboard.onpc.himaya/*` في الخطوة 6، و
`/health/ready = 200` و `/docs = 404` واختبار الدخان في الخطوة 7.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `no configured subnet contains IP address 172.31.250.10` | شبكة Docker من التشغيل التطويري | 09 الحالي يعيد إنشاءها؛ وإلا §11 «دعم تقني» |
| `telephony-1 is unhealthy` و `must be an IPv4 address` | `TELEPHONY_EXTERNAL_HOST` فارغ | ضع `<SERVER_IP>` ثم 09 من جديد |
| يتوقف عند `3/7` بـ `unknown option to s` | نسخة قديمة من `set_env` | `git pull --ff-only` ثم 09 من جديد |
| يعود إلى السطر بعد `5/7` دون `6/7` | نسخة قديمة تعدّ خروج `keycloak-sync` فشلا | `git pull --ff-only` ثم 09 من جديد |
| `/health/ready لا يجيب 200` مع `internal` | `curl` لا يثق بجذر Caddy | 09 الحالي يفحص بالجذر؛ الخطوة 9.3 |
| `check_streams ... Connection refused` | منفذ HLS غير منشور في الإنتاج | 09 الحالي يتجاوزه؛ ما قبله نجح |

### الخطوة 9.3: جذر شهادة Caddy

مع `CADDY_TLS=internal` تُصدر Caddy شهادات من سلطتها الداخلية. استخرج الجذر مرة واحدة، فهو ما تثق به الحواسيب والهواتف:

```bash
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml exec -T caddy \
  cat /data/caddy/pki/authorities/local/root.crt > /tmp/caddy-root.crt
curl --cacert /tmp/caddy-root.crt -sS https://api.onpc.himaya/health/ready
```

**النتيجة المنتظرة:** `"status":"ok"`.

## المرحلة 10: أجهزة المستعملين وأول دخول

لكل حاسوب سيفتح اللوحة، في PowerShell **بصفة المسؤول** على الحاسوب (لا في جلسة الخادم):

### الخطوة 10.1: الأسماء

الحل الدائم: DHCP يوزّع `<AD_IP>` خادمَ DNS (يشمل الهواتف على Wi-Fi). الحل المؤقت لحاسوب واحد، ملف `hosts`:

```powershell
Add-Content C:\Windows\System32\drivers\etc\hosts "<SERVER_IP> api.onpc.himaya dashboard.onpc.himaya portal.onpc.himaya auth.onpc.himaya media.onpc.himaya"
ping -n 1 dashboard.onpc.himaya
```

### الخطوة 10.2: الثقة بجذر Caddy

```powershell
scp ehimaya@<SERVER_IP>:/tmp/caddy-root.crt $env:USERPROFILE\Downloads\
Import-Certificate -FilePath $env:USERPROFILE\Downloads\caddy-root.crt -CertStoreLocation Cert:\LocalMachine\Root
```

ثم أغلق المتصفح كليا. Firefox له مخزنه الخاص: الإعدادات ← الشهادات ← استيراد.

### الخطوة 10.3: أول دخول

افتح `https://dashboard.onpc.himaya` في نافذة خاصة: اسم المستخدم، كلمة المرور المؤقتة، كلمة جديدة، ثم رمز QR في تطبيق
المصادقة (Google أو Microsoft Authenticator)، ثم الرمز من 6 أرقام.

**النتيجة المنتظرة:** اللوحة مفتوحة باسم `superadmin`، دون تحذير شهادة، وصفحة «الصلاحيات» ظاهرة.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `Non-existent domain` في `ping` | الحاسوب لا يسأل خادم AD | الخطوة 10.1 |
| تحذير الشهادة | الجذر غير مستورد، أو المتصفح لم يُغلق | الخطوة 10.2 |
| `Paramètre invalide : redirect_uri` | الخطوة 6/7 من 09 لم تُنفَّذ | 09 من جديد حتى `6/7` |
| كل بطاقة: «يجب تأكيد الدخول بالرمز المؤقت» | الرمز الأول صدر أثناء تفعيل TOTP | نافذة خاصة جديدة: كلمة المرور ثم الرمز |
| «دورك لا يسمح بهذا الإجراء» بحساب `sysadmin` | فصل المهام | ادخل بحساب عملياتي (الخطوة 6.2) |

## المرحلة 11: المراقبة والسجلات (السكربت 10)

```bash
cd /opt/ehimaya
scripts/install/10-monitoring.sh
grep -q '^LOKI_URL=' .env || echo 'LOKI_URL=http://loki:3100' >> .env
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile monitoring --profile logs up -d
```

**النتيجة المنتظرة:** كل أهداف Prometheus بحالة `up` (أمر التحقق في الدليل 3، المرحلة 11)، ونافذة «سجلات المنظومة»
في اللوحة تعرض أسطرا.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| `unable to read authorization credentials` على `api` و `worker` | ملفات الأسرار لا يقرؤها المستخدم 65534 | `sudo chown 65534:65534 infra/monitoring/secrets/*`؛ 10 الحالي يفعلها |
| لا يظهر `node-exporter` | الخدمة اسمها `backup-metrics` | لا شيء |
| النافذة تقول إن الجمع غير مشغّل | `LOKI_URL` غير مضبوط أو `api` لم تقرأه | `up -d api worker` بعد ضبطه |

لوحات Grafana في الملف `monitoring` نفسه (§11.6.1): داخلية فقط (Caddy الداخلي، الشبكات الخاصة، لا من DMZ) ولا تتصل
بأي جهة خارج الخادم.

**مرآة الصور (السكربت 19، §13.5):** بعد المراقبة، ثم بعد كل تحيين يغيّر صورة، تُحفظ الصور المثبّتة على الخادم نفسه
فتعمل إعادة التثبيت والتحديث دون إنترنت:

```bash
scripts/install/19-image-mirror.sh setup     # يسأل قبل إعادة تشغيل Docker
scripts/install/19-image-mirror.sh warm
scripts/install/19-image-mirror.sh check     # «0 missing»، ولو انقطع الإنترنت
```

## المرحلة 12: النسخ الاحتياطي وتمرين الاستعادة (السكربت 11)

في `.env`: `BACKUP_HOUR=01` (بتوقيت UTC) و `BACKUP_KEEP=7`، و `BACKUP_REMOTE` لموقع ثان مشفّر إن وُجد.

صباح اليوم التالي لأول نشر:

```bash
scripts/install/11-backup-check.sh check
```

كل ثلاثة أشهر، على جهاز تجربة:

```bash
scripts/install/11-backup-check.sh drill       # ينتهي بـ DRILL PASSED
```

**النتيجة المنتظرة:** نسخة الليلة في السجل، ولا تنبيه `WalArchiveLag` أو `BaseBackupMissing`.

احفظ خارج الخادم أيضا: `.env`، والأسرار الثلاثة، ونسخة من قاعدة Keycloak (هي في القاعدة نفسها، فتشملها النسخة).

## المرحلة 13: تطبيقات الهاتف

### الخطوة 13.1: Firebase وأسرار GitHub (مرة واحدة، §14.4)

في Firebase: ثلاثة تطبيقات أندرويد بالمعرّفات `tn.ehimaya.citoyen` و `tn.ehimaya.staff` و `tn.ehimaya.partners`. في
GitHub ← Settings ← Secrets ← Actions: `FIREBASE_APP_ID` و `FIREBASE_STAFF_APP_ID` و `FIREBASE_PARTNERS_APP_ID` و
`FIREBASE_MESSAGING_SENDER_ID` و `FIREBASE_PROJECT_ID` و `FIREBASE_API_KEY`، وأسرار مفتاح التوقيع الأربعة.

### الخطوة 13.2: البناء

GitHub ← Actions ← APK ← Run workflow: `api_base_url = https://api.onpc.himaya`، و `auth_base_url = https://auth.onpc.himaya`،
و `trust_user_ca` مؤشَّر (شهادة داخلية). من 20 إلى 40 دقيقة. التنزيل من «Artifacts» ← `e-himaya-apk` بمتصفح حاسوب مسجَّل الدخول.

### الخطوة 13.3: التثبيت على كل هاتف

1. الهاتف على Wi-Fi يحلّ أسماء `onpc.himaya`.
2. شهادة الجذر: انقل `caddy-root.crt` إلى الهاتف، ثم الإعدادات ← الأمان ← تثبيت شهادة ← «شهادة CA».
3. افتح ملف APK ← السماح بالتثبيت من هذا المصدر ← «Installer» (و «Installer quand même» إن نبّه Play Protect).

**النتيجة المنتظرة:** بلاغ تجريبي من تطبيق المواطن يظهر في اللوحة خلال ثوان.

| إن لم تكن كذلك | المعنى | الفعل |
|---|---|---|
| التطبيق: «تعذّر الاتصال» | الهاتف لا يحلّ الأسماء أو لا يثق بالشهادة | الخطوتان 1 و 2؛ الدليل 4، §19.10 |
| رابط Artifacts «لا يعمل» | المتصفح غير مسجَّل في GitHub | §19.10 |

## المرحلة 14: قنوات الاتصال

كل قناة اختيارية: دون إعدادها تُسجَّل الإرسالات «متجاوزة» وتعمل البقية.

| القناة | ما يلزم | في `.env` | المرجع |
|---|---|---|---|
| الرسائل القصيرة للعرض | هاتف أندرويد بشريحة وتطبيق SMS Gateway | `SMS_PHONE_*` | `docs/sms-phone-gateway.md` |
| الرسائل القصيرة في الاستغلال | عقد مزوّد، والمسار `/internal/sms/inbound` | `SMS_HTTP_URL`، `SMS_HTTP_TOKEN`، `SMS_SENDER`، `SMS_INBOUND_SECRET` | §12 |
| إشعارات الدفع | حساب خدمة Firebase | `FCM_SERVICE_ACCOUNT` (base64) | §12 |
| البريد | خادم SMTP | `SMTP_HOST`، `SMTP_USERNAME`، `SMTP_PASSWORD` | §12 |
| الخط الهاتفي | خط SIP من المشغّل وعنوان SBC | `TELEPHONY_TRUNK_*`، ثم `TELEPHONY_TRUNK_ENABLED=true` | `docs/telephony.md` |

بعد أي تغيير في `.env`: `$DC up -d api worker` (لا `restart`: لا يقرأ `.env` من جديد).

**قيود قائمة لا تُرفع إلا بقرار مكتوب:** تسجيل المكالمات (`TELEPHONY_RECORDING_ENABLED`)، والتحويل إلى 198
(`TELEPHONY_TRANSFER_198_ENABLED`)، وتفريغ المكالمات (`TELEPHONY_LIVE_TRANSCRIPTION`): كلها `false` حتى التصريح والاتفاقية.

## المرحلة 15: التحقق النهائي والإطلاق

```bash
PROD=1 scripts/install/16-final-verify.sh
```

لا يغيّر شيئا: يقرأ ويحكم. ثم القائمة اليدوية (§18):

- [ ] Ubuntu محدّث، الوقت متزامن، SSH بالمفاتيح فقط، الجدار الناري مفعّل.
- [ ] `findmnt /var/lib/docker` على قرص البيانات.
- [ ] `.env` بصلاحية 600، ولا `change-me`، ولا قيمة محاكٍ، والأسرار الثلاثة في الخزنة.
- [ ] `/health/ready` = 200، `/docs` = 404، رأسا HSTS و CSP حاضران.
- [ ] المدير الأعلى دخل وفعّل TOTP، وحساب عملياتي يرى البلاغات.
- [ ] كل أهداف Prometheus `up`، والسجلات تظهر في اللوحة.
- [ ] نسخة الليلة الأولى موجودة، و `DRILL PASSED`.
- [ ] التطبيقات الثلاثة مثبتة على هاتف تجربة، وبلاغ تجريبي وصل إلى اللوحة.

**قرار الإطلاق:** حين تكتمل القائمة، يوقّع المسؤول في سجل التركيز، وتُفتح المنظومة للمستعملين مع الشريط `pilot`.

## المرحلة 16: التشغيل اليومي والتحيين

| المتى | ماذا | الأمر |
|---|---|---|
| كل صباح (دقيقتان) | النسخة والتنبيهات | `scripts/install/11-backup-check.sh check` |
| كل صباح | الخدمات | `$DC ps` (لا `Restarting` ولا `unhealthy`) |
| عند كل إصدار معتمد | التحيين | `REF=v1.x.y scripts/install/12-upgrade.sh`، والرجوع: `12-upgrade.sh rollback` |
| بعد كل تحيين | التحقق | `PROD=1 scripts/install/16-final-verify.sh` |
| بعد كل تحيين يغيّر صورة | مرآة الصور | `scripts/install/19-image-mirror.sh warm` ثم `check` (§13.5) |
| عند دخول معطيات حقيقية | رفع وسم [SIM] | `scripts/install/17-sim-badge.sh` (`docs/guides/sim-badge.md`) |
| كل ثلاثة أشهر | تمرين الاستعادة | `scripts/install/11-backup-check.sh drill` |
| قبل كل إصدار يُنشر | فحوص الجودة والأمن (على جهاز المطوّر، والتحصين على الخادم) | `scripts/install/15-quality-checks.sh ci`، ثم `ADMIN_NET=<ADMIN_NET> scripts/install/15-quality-checks.sh harden` |
| عند أي عطل | الفحص بالطبقات | الدليل 4، §19.0 |

**قبل الإنتاج الفعلي** (خادم التجربة ما زال يتبع `main`): `git pull --ff-only` ثم `$DC up -d --build` ثم اختبار الدخان.
بعد التجربة يأخذ الخادم وسما معتمدا (`REF=v1.x.y`) لا آخر `main`.

## المرحلة 17: الفتح على الإنترنت عبر منطقة DMZ (السكربت 18)

**القرار أولا (§20.1):** ما دامت المنظومة للتجربة والعرض داخل الديوان تبقى **محلية معزولة**: الضوابط الستة في §20.11 تكفي،
ولا خادم ثان. وحين يُفتح التبليغ للمواطنين من الإنترنت: ثلاث مناطق (الإنترنت، DMZ، الداخل) وجداران، والخادم الحالي يبقى كما
هو ويصبح «الخادم الداخلي»؛ يُضاف خادم صغير في DMZ لا معطيات فيه ولا أسرار. المخطط ومصفوفة الحركة في §20.2.

### الخطوة 17.1: الجداران (§20.3)

يطبّق مسؤول الشبكة جدولي §20.3.1 (الخارجي: 80 و 443 نحو خادم DMZ فقط) و §20.3.2 (الداخلي: من DMZ إلى الخادم الداخلي
443 وحده، **دون NAT**؛ الإدارة من شبكة الإدارة فقط؛ خروج الخادم الداخلي إلى قائمة §20.8 وحدها). على جدار Linux:
`infra/dmz/nftables/outer-fw.nft` و `inner-fw.nft`، ثم `sudo nft -c -f <الملف>` (لا ناتج = سليم).

| إن لم تكن كذلك | ما تفعله |
|---|---|
| `nft -c`: `syntax error` | سطر `define` (عنوان أو واجهة) |
| انقطع SSH بعد التطبيق | ادخل من وحدة الجدار، `sudo nft flush ruleset`، وصحّح شبكة الإدارة |

### الخطوة 17.2: الخادم الداخلي (§20.4.1)

```bash
cd /opt/ehimaya && git pull --ff-only
DMZ_PROXY_IP=<DMZ_HOST> ADMIN_CIDR=<ADMIN_NET> scripts/install/18-dmz-edge.sh inner
```

**النتيجة المنتظرة:** أربع خطوات ✔، وآخرها `subject=CN = Caddy Local Authority` وأمر `scp` لنسخ الجذر.

| إن لم تكن كذلك | ما تفعله |
|---|---|
| `✖ خادم DMZ داخل ADMIN_CIDR` | شبكة الإدارة لا تضم عنوان DMZ، وإلا فُتحت إدارة Keycloak للإنترنت |
| سؤال عن `CADDY_TLS=internal` | نعم: الشهادة العامة على خادم DMZ وحده |
| `✖ FORWARDED_ALLOW_IPS` | `git pull --ff-only` ثم أعد |

### الخطوة 17.3: خادم DMZ (§20.4.2 إلى §20.4.4)

آلة 2 vCPU و 4 GB وقرص 40 GB، بطاقة واحدة في DMZ، DNS عام (لا خادم AD). ثم:

```bash
sudo git clone https://github.com/mouhabouk/e-himaya.git /opt/ehimaya && sudo chown -R "$USER": /opt/ehimaya && cd /opt/ehimaya
ADMIN_CIDR=<ADMIN_NET> scripts/install/01-system-prepare.sh && sudo reboot
scripts/install/02-docker-install.sh                       # ثم خروج ودخول
cp infra/dmz/.env.example infra/dmz/.env && nano infra/dmz/.env   # الأسماء الخمسة، INNER_IP، CADDY_TLS=<بريد>، WAF_MODE=DetectionOnly
# من جهاز الإدارة: جذر Caddy الداخلي إلى infra/dmz/inner-root.crt (أمر scp من الخطوة 17.2)
DMZ_IF=<واجهة DMZ> scripts/install/18-dmz-edge.sh edge
DMZ_IF=<واجهة DMZ> ADMIN_CIDR=<ADMIN_NET> scripts/install/18-dmz-edge.sh ids
```

**النتيجة المنتظرة:** `edge` ينتهي بـ `✔ كل الفحوص ناجحة`، و `ids` بـ `✔ Suricata يعمل`.

| إن لم تكن كذلك | ما تفعله |
|---|---|
| `2/6`: `لا يصل إلى <INNER_IP>:443` | الجدار الداخلي، السطر 1 |
| `2/6`: `أجاب «000»` | الجذر أو `INNER_IP` (§20.13) |
| `5/6`: انتظار طويل ثم `timeout` | خروج 443 من DMZ (الجدار الخارجي، السطر 4) |
| فحص ✖ في `6/6` | الجدول §20.9.1، والحالة 19.12 |

### الخطوة 17.4: الأسماء العامة (§20.4.5)

خمسة سجلات A في DNS العام إلى `<PUBLIC_IP>`، وسجل CAA. منطقة خادم AD لا تتغير: داخل الديوان تبقى الأسماء على الخادم الداخلي
(DNS مزدوج)، فلا يتوقف العمل الداخلي إن انقطع الإنترنت. **النتيجة المنتظرة** من هاتف على 4G:
`curl -sI https://<API_HOST>/health/ready` ← `HTTP/2 200`، وفي سجل البوابة `certificate obtained successfully`.

### الخطوة 17.5: أسبوع الرصد، ثم الحجب (§20.5.3)

كل يوم: أكثر قواعد الجدار تسجيلا (`jq` في §20.5.3) وتنبيهات Suricata (§20.6.3). مسار من المنظومة يتكرر عند مستعملين عاديين
= إيجابي كاذب ← استثناء ضيّق في `infra/dmz/waf/ehimaya-after.conf` عبر طلب دمج. بعد أسبوع نظيف: `WAF_MODE=On`، ثم
`scripts/install/18-dmz-edge.sh check` ← `✔ طلب XSS تجريبي محجوب: 403`.

### الخطوة 17.6: الإدارة بعاملين (§20.10)

VPN الديوان بحساب AD ورمز مؤقت، و SSH بالمفتاح والرمز المؤقت على الخادمين (أوامر §20.10، بنافذة ثانية للتجربة). لا SSH ولا
إدارة Keycloak من الإنترنت.

### الخطوة 17.7: الفحص من الخارج والتدقيق (§20.9.2 و §20.12)

من حاسوب على 4G: `nmap -Pn -p 1-10000 <PUBLIC_IP>` ← 80 و 443 وحدهما مفتوحان، و `/docs` = 404، و `/admin` = 403. ثم ملف
التدقيق (14 بندا، §20.12) يُسلَّم للمدقق المعتمد لدى الوكالة الوطنية للسلامة السيبرنية (ANCS).

**قرار الفتح:** حين تكتمل الخطوات 17.1 إلى 17.7 ويصدر تقرير التدقيق دون ملاحظة مانعة، يوقّع المسؤول في سجل التركيز.

