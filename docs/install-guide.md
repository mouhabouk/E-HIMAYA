# الدليل التقني لتنصيب ء-حماية وتشغيلها

من تنزيل Ubuntu إلى أول بلاغ على خادم التجربة. يجمع هذا الدليل ما تفرّق في `README.md` و `docs/versions.md` و
`docs/deploy-production.md` و `docs/runbooks/` في مسار واحد مرتّب حسب أولوية التنصيب.

| البند | القيمة |
|---|---|
| الإصدار | 1.7 (2026-12-08: تحصين Grafana (لا اتصال خارجي، داخلي فقط، §11.6.1)، ومرآة الصور المحلية للتثبيت دون إنترنت (§13.5، السكربت 19)، والحالة 19.3.7؛ 1.6، 2026-12-07: القسم 20 «التركيز في منطقة DMZ»: محلي أم متصل، الجداران، WAF و IDS، الفحوص، المتغيّر المعزول، تدقيق ANCS، والحالة 19.12؛ 1.5: التحقق الثنائي بالتطبيق أو رمز بالبريد أو SMS، §8 و§11.2 و§19.11؛ 1.4، 2026-12-06: القسم 19 «دليل استكشاف الأعطال»: سؤال، أوامر، جدول قرار، من الدخول إلى رموز HTTP والشهادات؛ 1.3: «المسار الثابت» §0.2، ربط `/var/lib/containerd` بقرص البيانات، البحث والمسارات في §9، وفقرتا «دعم تقني» للقسمين 3.6 و 9؛ 1.2: فقرات «دعم تقني» في كل مرحلة من أول تنصيب فعلي على خادم افتراضي؛ 1.1: تقسيم الأقراص، الجدار الناري عبر VPN، قرص البيانات) |
| يعتمد على | الفرع `main` بعد دمج طلب الدمج #374 (تطبيق الهاتف 0.22.0، 173 ترحيلا حتى `0171_formal_arabic`) |
| الجمهور | مهندس النظم الذي يجهّز الخادم، والمطوّر الذي يجهّز جهازه |
| المرجع الأعلى للإصدارات | [`docs/versions.md`](versions.md): إذا اختلف رقم هنا عن رقم هناك فالمعتمد ما في `versions.md` |

> للعمل على حاسوب Windows عبر WSL2 انظر [`docs/install-guide-wsl.md`](install-guide-wsl.md).
> الصورة الكاملة (المنظومة المتكاملة والمنظومة المستقلة والمتجر، ورفع وسم [SIM]): [`docs/operations-guide.md`](operations-guide.md).
> أدلة التشغيل الخمسة (الإجراءات، المنظومة والمصطلحات، الأوامر، الأعطال، العرض على الحاسوب الشخصي) بصيغتي PDF و Word: [`docs/operator-guides/`](operator-guides/README.md).
>
> الأوامر مكتوبة لـ Ubuntu Server 24.04 LTS. ما يحمل الشارة **[SIM]** محاكاة للتجربة فقط، ولا يُشغَّل في الإنتاج
> (الواجهة البرمجية ترفض الإقلاع إذا وجدت محاكيا مفعّلا مع `APP_ENV=production`).

## 0. خريطة الطريق

| الأولوية | الخطوة | إلزامي؟ | أين يُنفَّذ | القسم |
|---|---|---|---|---|
| 1 | تجهيز العتاد واختيار نوع الخادم | نعم | — | 1 |
| 2 | تنزيل Ubuntu 24.04 والتحقق منه وتثبيته | نعم | الخادم | 2 |
| 3 | تهيئة النظام: التحديثات، المستخدم، SSH، الجدار الناري، الوقت | نعم | الخادم | 3 |
| 4 | Git و OpenSSL و curl | نعم | الخادم وجهاز المطوّر | 4 |
| 5 | Docker Engine 27+ و Compose 2.24+ | نعم | الخادم وجهاز المطوّر | 5 |
| 6 | جلب المشروع وإعداد `.env` والأسرار | نعم | الخادم | 6 |
| 7 | تشغيل المنظومة الأساسية واختبار الدخان | نعم | الخادم | 7 |
| 8 | أول مستخدم إداري في Keycloak | نعم | المتصفح | 8 |
| 9 | الملفات الاختيارية: الذكاء الاصطناعي، الرؤية، البحث، التوجيه، التضاريس | حسب الحاجة | الخادم | 9 |
| 10 | خادم GPU (النماذج الكبيرة) | اختياري | خادم GPU | 10 |
| 11 | النشر في الإنتاج: DNS، TLS، `compose.prod.yml`، المراقبة | للتجربة الميدانية | الخادم | 11 |
| 12 | الهاتف والرسائل القصيرة والإشعارات | بعد الاتفاقيات | الخادم | 12 |
| 13 | النسخ الاحتياطي، تمرين الاستعادة، الترقية | نعم في الإنتاج | الخادم | 13 |
| 14 | بناء تطبيق الهاتف للتوزيع | نعم | جهاز البناء | 14 |
| 15 | أدوات التطوير: Python و uv، Node.js، Flutter | للمطوّر فقط | جهاز المطوّر | 15 |
| 16 | فحوص الجودة والأمن محليا (CI، ZAP، k6) | قبل كل إصدار | جهاز المطوّر | 16 |
| 17 | التركيز في منطقة DMZ: الجداران، بوابة WAF، كشف التسلل، الفحوص والتدقيق (أو المتغيّر المحلي المعزول) | قبل الفتح على الإنترنت | خادم DMZ والجداران والخادم | 20 |

**قبل البدء:** اقرأ §0.1 (قواعد تنفيذ الأوامر) و§0.2 (المسار الثابت، خلاصة أول تنصيب فعلي).

**عند أي عطل:** ابدأ بالقسم 19 (الفحص بالطبقات §19.0، ثم السؤال الذي يطابق ما تراه: رسالة، أو رمز HTTP مثل 200 و 401 و 502، أو شهادة).

القسم 17 يلخّص المتطلبات الوظيفية (الأدوار والمكونات)، والقسم 18 قائمة التحقق النهائية، والقسم 19 دليل استكشاف الأعطال،
والقسم 20 التركيز في منطقة DMZ (هل يبقى الخادم محليا أم يُفتح على الإنترنت، وكيف).

كل خطوة من هذه الخطوات لها سكريبت مرقّم بالأولوية نفسها في [`scripts/install/`](../scripts/install/README.md)، من
`01-system-prepare.sh` إلى `16-final-verify.sh` (و `18-dmz-edge.sh` للقسم 20)، مع شرح ما يفعله في أول كل سكريبت.

### 0.1 دعم تقني: قواعد تنفيذ الأوامر

في آخر كل قسم فقرة **«دعم تقني»** تجمع المشاكل التي ظهرت في التنصيب الفعلي وحلولها. تُضاف إليها كل مشكلة جديدة
وحلها حين تُحلّ، فيبقى الدليل مطابقا لما يحدث على الخادم. وهذه قواعد عامة تمنع أكثر الأخطاء تكرارا:

| القاعدة | لماذا |
|---|---|
| **تحقّق من السطر قبل الأمر**: يجب أن يبدأ بـ `ehimaya@srv-...:~$` لا بـ `PS C:\Users\...>` | أوامر Linux على PowerShell (Windows) ترجع `Sudo est désactivé` أو `n'est pas reconnu`. ادخل أولا بـ `ssh ehimaya@<عنوان الخادم>` |
| **اكتب الأوامر بيدك، أو انسخها من هذا الملف**، لا من رسالة أو صفحة عربية | النسخ من نص عربي يُدخل رموز اتجاه خفية، فيرفض البرنامج الأمر (مثلا `ufw`: `Invalid token`) |
| **سطر واحد ثم Enter**، خصوصا بعد أمر يفتح شاشة جديدة (`tmux`، `ssh`) | لصق عدة أسطر معا يجعل ما بعد السطر الأول يضيع في الشاشة الجديدة |
| **الأوامر الطويلة داخل `tmux`**: `tmux new -s install`، والعودة بعد انقطاع: `tmux attach -t install`، والخروج دون إيقاف: `Ctrl+b` ثم `d` | انقطاع SSH لا يوقف ما يجري داخل `tmux`. الشاشة تحتفظ بالأسطر القديمة: رسالة خطأ قديمة ظاهرة فيها ليست خطأ جديدا (امسحها بـ `clear`) |
| **لا تُرسَل قيمة سرية** (كلمة مرور، مفتاح، محتوى `.env`) في رسالة أو تذكرة أو بريد | تُرسَل أسطر الحالة فقط (✔ ⚠ ✖)، بعد حذف أي قيمة طويلة تشبه كلمة مرور |
| **لقطة (snapshot) للآلة الافتراضية** قبل أي تغيير على الأقراص أو الشبكة، وتُحذف بعد التأكد (يوم أو يومين) | تراجع كامل إن ساء شيء؛ واللقطات القديمة تكبر وتبطّئ القرص |

### 0.2 المسار الثابت: الخطوات المجرّبة دون إشكال

خلاصة أول تنصيب فعلي (خادم افتراضي، ديسمبر 2026). كل سطر يمنع مشكلة وقعت، والتفصيل في القسم المذكور وفقرة «دعم تقني»
فيه. تُحدَّث هذه القائمة مع كل مشكلة جديدة تُحلّ.

| # | الخطوة | ما يجب فعله بالضبط | ما تمنعه | القسم |
|---|---|---|---|---|
| 1 | قبل التثبيت | قرصان افتراضيان (نظام وبيانات)، ولقطة (snapshot) قبل كل تغيير على الأقراص أو الشبكة | فقدان العمل عند خطأ | 1، 0.1 |
| 2 | مثبّت Ubuntu | «Custom storage layout»: مجموعة LVM لكل قرص (`ubuntu-vg` على قرص النظام، `ehimaya-data` على قرص البيانات)، لا تُضِف القرص الثاني إلى مجموعة النظام | حجم `/data` يمتد على القرصين (الحالة د) | 2.5 |
| 3 | الدخول | من PowerShell: `ssh ehimaya@<العنوان>`، والسطر يبدأ بـ `ehimaya@srv-...:~$` قبل أي أمر | أوامر Linux على Windows | 0.1 |
| 4 | الجدار الناري | `ADMIN_CIDR=<شبكة الإدارة>,<شبكة VPN> scripts/install/01-system-prepare.sh`؛ الأوامر تُكتب باليد لا تُنسخ من نص عربي | SSH ينقطع عبر VPN، و `Invalid token` | 3.4 |
| 5 | قرص البيانات | `DATA_DIR=/data` (مركّب) أو `DATA_DISK=/dev/sdb` (فارغ) **قبل Docker**؛ السكربت يربط `/var/lib/docker` و `/var/lib/containerd` معا | الصور (10G) على قرص النظام | 3.6 |
| 6 | التحقق من الأقراص | بعد `sudo reboot`: `findmnt /data` ثم `findmnt /var/lib/docker` ثم `findmnt /var/lib/containerd` (مجلد واحد في كل أمر)، كلها من `ehimaya--data-data`؛ وأوامر الحالة د لا تُعاد من سجل الأوامر | أسطر fstab مفقودة بعد الإقلاع | 3.6 |
| 7 | Docker | `daemon.json` بحدود السجلات فقط؛ `dns` فقط إن فشل `docker run --rm busybox:1.37 nslookup github.com` | بطء البناء، امتلاء القرص بالسجلات | 5 |
| 8 | المستودع | مفتاح نشر للقراءة فقط (`~/.ssh/ehimaya_deploy`)، ولا يُرسَل `.env` ولا كلمة مرور في أي رسالة | تسريب الأسرار | 6، 0.1 |
| 9 | التشغيل | داخل `tmux`، ومن `/opt/ehimaya` دائما؛ أول إقلاع حتى 20 دقيقة؛ العرض الواقف ليس عطلا: نافذة ثانية و `ps -a` | مهلة أول إقلاع، `couldn't find env file` | 7، 9 |
| 10 | الاختبار | `python3 infra/smoke/smoke_test.py` بعد كل تشغيل أو نقل، وقبل حذف أي نسخة `.old` | حذف معطيات قبل التأكد | 7 |
| 11 | المدير الأول | `ADMIN_USER` بأحرف صغيرة (Keycloak يحفظه هكذا)؛ إعادة السكربت آمنة، و `RESET_PASSWORD=1` لكلمة مرور جديدة | `User not found`، سياسة كلمة المرور | 8 |
| 12 | البحث | `06-optional-profiles.sh search` ثم `knowledge.cli backfill` و `status`: `"backend": "opensearch"` | api تبقى على PostgreSQL | 9 |
| 13 | المسارات | ملف خريطة مؤرَّخ وبصمته في `.env` مع `ROUTING_URL`، ثم `routing-prepare` | رفض البناء دون بصمة | 9 |
| 14 | الأسماء | منطقة DNS مستقلة على خادم AD (مثل `onpc.himaya`، لا `.local`)، وموجّه (forwarder) إن لم يكن له إنترنت | NXDOMAIN و SERVFAIL | 11.1 |
| 15 | التحديث | قبل النشر: `git pull --ff-only` ثم `up -d --build` ثم اختبار الدخان (`12-upgrade.sh` لخادم الإنتاج فقط)؛ لا يُعدَّل على الخادم إلا `.env` | خادم لا يطابق المستودع | 13.3 |
| 16 | عند أي عطل | الطبقات بالترتيب (§19.0): الطرفية، الشبكة، الأسماء، المنفذ، الحاويات، الواجهة البرمجية، المتصفح؛ تُصلَح أول طبقة تفشل | إعادة أوامر عشوائيا، و `restart` بدل `up -d` بعد تغيير `.env` | 19 |
| 17 | تطبيقات الهاتف | تُبنى على GitHub (Actions ← APK ← Run workflow بعناوين الخادم، و`trust_user_ca` للشهادة الداخلية) بعد أسرار Firebase، وتُنزَّل من «Artifacts» بمتصفح حاسوب مسجَّل الدخول | تنصيب أدوات Android على حاسوب، ورابط تنزيل «لا يعمل» | 14.4 |
| 18 | أجهزة المستعملين (الإنتاج الداخلي) | تأخذ DNS خادم AD من DHCP (أو سطر `hosts` مؤقتا)، وتثق بجذر Caddy (`Cert:\LocalMachine\Root`)، ثم 09 كاملا حتى «6/7» قبل فتح اللوحة | `Non-existent domain`، تحذير الشهادة، `redirect_uri` غير صالح | 11 |
| 19 | التحقق الثنائي بالبريد أو SMS | `OTP_SMS_SECRET` و `SMTP_*` في `.env`، ثم `up -d --build keycloak api` و `run --rm keycloak-sync` حتى سطر `flow «ehimaya second factor»` | «تعذّر إرسال الرمز الآن»، ومسار دخول قديم بلا خيار | 8 |
| 20 | المراقبة | `grafana.<النطاق>` تحت نطاق اللوحة نفسه، ثم `scripts/install/10-monitoring.sh` (يكتب أسرار Grafana إن غابت ويعيد بناء اللوحة) | إطار Grafana فارغ في اللوحة، ونسخ ليلية مرفوضة دون أن يُرى | 11.6.1 |
| 21 | الفتح على الإنترنت | خادم DMZ منفصل لا معطيات فيه، والخادم الداخلي لا يصله الإنترنت؛ `18-dmz-edge.sh inner` (بـ `DMZ_PROXY_IP` و `ADMIN_CIDR`) قبل `edge`، وأسبوع `WAF_MODE=DetectionOnly` قبل `On` | حدّ طلبات واحد لكل المواطنين، إدارة Keycloak مفتوحة عبر DMZ، حجب المستعملين بإيجابيات كاذبة | 20 |
| 22 | مرآة الصور | بعد 10 (وبعد كل ترقية): `scripts/install/19-image-mirror.sh setup` ثم `warm`، ثم `check` والإنترنت مقطوع | إعادة تثبيت أو تحديث يتوقف عند تنزيل صورة على خادم بلا إنترنت | 13.5 |

## 1. العتاد

| الاستعمال | المعالج | الذاكرة | القرص | ملاحظة |
|---|---|---|---|---|
| جهاز تطوير (المنظومة الأساسية) | 4 أنوية | 16 GB | 100 GB SSD | يكفي لكل شيء عدا الذكاء الاصطناعي الكامل |
| خادم التجربة (الأساسية + البحث + المراقبة) | 4 vCPU (مقاس) إلى 8 vCPU (موصى به) | 16 GB (مقاس 15 GiB) إلى 32 GB | 500 GB SSD | القياس في `infra/loadtest/RESULTS.md`: نحو 16 بلاغ SOS في الثانية، p95 = 328 ms على 4 vCPU |
| مع الذكاء الاصطناعي على المعالج (ملف `cpu`) | 8 vCPU | 32 GB | + 10 GB للنماذج | Whisper medium و Qwen3 4B؛ التنزيل الأول نحو 6 GB |
| خادم GPU (ملف `prod` للنماذج) | 8 vCPU | 32 GB | + 30 GB | بطاقة NVIDIA بذاكرة 24 GB موصى بها لـ Whisper large-v3 و Qwen3 8B معا (تقدير، غير مقاس في المشروع) |

- الوسائط (الصور والفيديو والتسجيلات) تكبر مع الاستعمال: خصّص لمجلد `s3data` قرصا منفصلا قابلا للتوسعة.
- النسخ الاحتياطي يحتاج مساحة تساوي سبع نسخ قاعدية على الأقل (`BACKUP_KEEP=7`)، ويُستحسن موقع ثان مشفر.
- الخادم يحتاج اتصالا بالإنترنت عند البناء الأول (الصور، حزم Maven، النماذج، بيانات الطقس من Open-Meteo).

## 2. تنزيل Ubuntu وتثبيته

### 2.1 الإصدار

**Ubuntu Server 24.04 LTS (Noble Numbat)**، آخر إصدار نقطي متاح (24.04.x)، معمارية amd64. هو الإصدار الذي بُنيت عليه
أوامر المشروع واختبارات CI (حزم PostgreSQL 16 لتمرين الاستعادة مأخوذة منه)، ودعمه الأمني إلى 2029. الإصدار 26.04 LTS
لم يُختبر مع المشروع بعد: لا تستعمله للتجربة الأولى.

| المصدر | الرابط |
|---|---|
| صفحة التنزيل الرسمية | <https://ubuntu.com/download/server> |
| أرشيف الإصدارات وبصمات SHA256 | <https://releases.ubuntu.com/24.04/> |
| دليل التثبيت الرسمي | <https://ubuntu.com/tutorials/install-ubuntu-server> |

### 2.2 التحقق من الملف

```bash
# في مجلد التنزيل، بعد تنزيل ملف ISO و SHA256SUMS من releases.ubuntu.com/24.04/
sha256sum -c SHA256SUMS --ignore-missing      # يجب أن يطبع: ubuntu-24.04.x-live-server-amd64.iso: OK
```

على Windows: `certutil -hashfile ubuntu-24.04.x-live-server-amd64.iso SHA256` وقارن بالسطر المقابل في `SHA256SUMS`.

### 2.3 مفتاح USB للإقلاع (خادم فعلي)

| النظام | الأداة | المصدر |
|---|---|---|
| Windows | Rufus (مخطط GPT، الوضع UEFI) | <https://rufus.ie> |
| Windows / macOS / Linux | balenaEtcher | <https://etcher.balena.io> |
| Linux | `dd` | مدمج |

```bash
lsblk                                   # حدّد اسم المفتاح بدقة (مثلا /dev/sdX) — الأمر التالي يمحو محتواه
sudo dd if=ubuntu-24.04.x-live-server-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

على خادم افتراضي (VMware، Proxmox، Hyper-V، سحابة): حمّل ملف ISO مباشرة في المحطة، أو اختر صورة Ubuntu 24.04 الجاهزة
عند المزوّد.

### 2.4 خيارات المثبّت

| الشاشة | الاختيار |
|---|---|
| اللغة ولوحة المفاتيح | English (لسهولة قراءة رسائل الخطأ)، لوحة مفاتيح حسب الجهاز |
| نوع التثبيت | Ubuntu Server (ليس minimized) |
| الشبكة | عنوان IP ثابت للخادم (من مسؤول الشبكة)، و DNS الداخلي |
| التخزين | قرص النظام وحده مع LVM، والقرص الثاني لا يُلمس: القسم 2.5 |
| الحساب | مستخدم إداري باسم وظيفي (مثلا `ehimaya`)، وليس `root` |
| SSH | **Install OpenSSH server**، واستيراد المفتاح العام إن وُجد |
| Featured snaps | **لا تختر docker** ولا أي شيء آخر: Docker يُثبَّت من مستودعه الرسمي في القسم 5 (نسخة snap لا تدعم ما يحتاجه المشروع) |

بعد انتهاء التثبيت أزل المفتاح وأعد التشغيل، ثم ادخل بـ SSH من جهاز الإدارة: `ssh ehimaya@<عنوان الخادم>`.

### 2.5 تقسيم الأقراص (شاشة Storage configuration)

التركيبة المعتمدة: **قرص للنظام وقرص للبيانات، لكلٍّ منهما مجموعة LVM مستقلة**. لا يُجمع القرصان في مجموعة واحدة ولا
يُوزَّع حجم واحد عليهما: تعطّل أحدهما يُسقط حينها الحجم كله، ولا يمكن تكبير البيانات أو نقلها وحدها.

| القرص | الحجم المقترح (خادم التجربة) | التركيبة | التركيب |
|---|---|---|---|
| الأول (`sda`) | 100 إلى 150 GB | قسم الإقلاع، `/boot` بـ 2 GB، ومجموعة `ubuntu-vg` فيها `ubuntu-lv` بـ 100 GB، والباقي حرّ | `/` |
| الثاني (`sdb`) | 500 GB (القسم 1)، قابل للتكبير | مجموعة `ehimaya-data` فيها حجم `data` بكل المساحة | `/data`، ويُربط به `/var/lib/docker` (القسم 3.6) |

على خادم افتراضي اطلب من مسؤول المحطة قرصين افتراضيين منفصلين بهذين الحجمين، ويُستحسن أن يكون قرص البيانات على تخزين
مكرّر (RAID أو SAN).

**الطريقة الموصى بها (الأبسط):** في شاشة التخزين اختر **Use an entire disk**، وحدّد **القرص الأول فقط** (`sda`)،
وأبقِ **Set up this disk as an LVM group** مفعّلا. المثبّت ينشئ `ubuntu-vg` و `/` على `sda` ولا يلمس `sdb`. في
شاشة الملخّص (Storage configuration) تأكد أن `sdb` يظهر في **AVAILABLE DEVICES** دون أي قسم، وأن `ubuntu-lv` لا
يتجاوز حجم `sda`. قرص البيانات يُجهَّز بعد التثبيت بأوامر القسم 3.6، الحالة ب.

**أو من المثبّت مباشرة (Custom storage layout):**

1. اختر **Custom storage layout** ثم Done.
2. على `sda`: **Use As Boot Device** (ينشئ قسم الإقلاع)، ثم **Add GPT Partition** بحجم 2G، Format `ext4`، Mount `/boot`.
3. **Create volume group (LVM)**: الاسم `ubuntu-vg`، والجهاز: المساحة الحرة الباقية من `sda` فقط.
4. على المساحة الحرة لـ `ubuntu-vg`: **Create Logical Volume**: الاسم `ubuntu-lv`، الحجم `100G`، Format `ext4`، Mount `/`.
5. **Create volume group (LVM)** ثانية: الاسم `ehimaya-data`، والجهاز: `sdb` وحده.
6. على المساحة الحرة لـ `ehimaya-data`: **Create Logical Volume**: الاسم `data`، الحجم كامل المساحة، Format `ext4`،
   Mount: Other، ثم `/data`.
7. راجع الملخّص: `/` على `ubuntu-vg`، و `/data` على `ehimaya-data`، ولا حجم يمتد على القرصين. ثم Done و Continue.

بعد التثبيت يكفي ربط Docker بـ `/data` (القسم 3.6، الحالة أ). وإن اكتشفت بعد التثبيت أن حجما واحدا يمتد على القرصين
(`lsblk` يُظهر الحجم نفسه تحت `sda3` و `sdb`) فأصلحه بالقسم 3.6، الحالة د، قبل تثبيت Docker.

## 3. تهيئة النظام

### 3.1 التحديثات والأدوات الأساسية

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y ca-certificates curl gnupg git openssl unattended-upgrades chrony ufw jq htop python3
sudo dpkg-reconfigure -plow unattended-upgrades     # تحديثات الأمان الآلية: Yes
sudo reboot
```

### 3.2 المنطقة الزمنية والوقت

```bash
sudo timedatectl set-timezone Africa/Tunis
timedatectl                                          # System clock synchronized: yes
```

قاعدة البيانات والتطبيقات تعمل بتوقيت UTC داخليا؛ ضبط الوقت مهم لسلسلة التدقيق والشهادات ورموز TOTP.

### 3.3 SSH

```bash
# من جهاز الإدارة: انسخ مفتاحك إن لم تفعل أثناء التثبيت
ssh-copy-id ehimaya@<عنوان الخادم>
# على الخادم: امنع الدخول بكلمة المرور ودخول root
sudo sed -i 's/^#\?PasswordAuthentication .*/PasswordAuthentication no/; s/^#\?PermitRootLogin .*/PermitRootLogin no/' /etc/ssh/sshd_config
sudo systemctl restart ssh
```

### 3.4 الجدار الناري (مرحلة التطوير)

قبل التفعيل اعرف **كل** الشبكات التي ستدخل منها إلى الخادم بـ SSH: شبكة الإدارة المحلية، **وشبكة VPN** إن كنت تتصل
عن بعد. عنوان جهازك عبر VPN ليس من شبكة الخادم: شغّل `ipconfig` (Windows) أو `ip -4 addr` (Linux) وأنت متصل، وانظر
عنوان محوّل VPN (مثلا `10.1.3.115`، فالشبكة `10.1.3.0/24`). اسأل مدير VPN عن مجال العناوين الممنوح للمتصلين، لأن
العنوان الأخير قد يتغيّر من اتصال إلى آخر.

```bash
sudo ufw default deny incoming && sudo ufw default allow outgoing
sudo ufw allow from <شبكة الإدارة>/24 to any port 22 proto tcp
sudo ufw allow from <شبكة VPN>/24 to any port 22 proto tcp        # إن كنت تدخل عبر VPN
sudo ufw enable && sudo ufw status numbered
```

- **اكتب أوامر `ufw` بيدك أو انسخها من ملف نصي**، لا من صفحة أو رسالة بالعربية: النسخ منها يُدخل رموز اتجاه خفية حول
  العناوين، فيرفض `ufw` الأمر برسالة `ERROR: Invalid token`.
- قاعدة شبكة VPN تفتح المنفذ 22 لكل مستعملي VPN، وهذا مقبول لأن الدخول بالمفتاح فقط (القسم 3.3). لحصره في جهاز
  واحد اطلب من مدير VPN عنوانا ثابتا لحسابك، وضع العنوان وحده بدل الشبكة.
- السكربت `01-system-prepare.sh` يقبل عدة شبكات مفصولة بفاصلة: `ADMIN_CIDR=172.20.10.0/24,10.1.3.0/24`.

منافذ الإنتاج تُفتح في القسم 11.3. تنبيه: Docker يكتب قواعده في iptables مباشرة ولا يمر بـ ufw، لذلك المشروع يربط كل
منافذ التطوير بـ `127.0.0.1` فقط، وفي الإنتاج لا يُنشر إلا Caddy ومنافذ الوسائط والهاتف.

#### 3.4.1 إصلاح: ping يجيب و SSH ينتهي بـ `Connection timed out`

العَرَض: `ping <عنوان الخادم>` ينجح (وقد يظهر `TTL=63`، أي أن الطلب مرّ بموجّه مثل بوابة VPN)، و
`ssh ehimaya@<عنوان الخادم>` ينتهي بـ `connect to host ... port 22: Connection timed out`. السبب في الغالب أن
الجدار الناري لا يسمح بالمنفذ 22 من الشبكة التي تتصل منها، فيُسقط الطلب بصمت. **لا تعطّل الجدار الناري**؛ صحّح القاعدة:

1. ادخل من شاشة الآلة الافتراضية مباشرة (console في لوحة المحطة: VMware، Proxmox، Hyper-V)، لا عبر SSH.
2. شخّص:

   ```bash
   sudo ufw status numbered                          # من أي شبكة يُسمح بالمنفذ 22؟
   systemctl status ssh --no-pager | head -5         # الخدمة active (running)؟
   sudo fail2ban-client status sshd 2>/dev/null      # لا شيء إن لم يكن fail2ban مثبتا
   ```

3. على جهازك: `ipconfig` وانظر عنوان IPv4 تحت محوّل VPN. إن لم يكن ضمن شبكة مسموح بها في `ufw status`، أضفها
   (بيدك، لا بالنسخ):

   ```bash
   sudo ufw allow from 10.1.3.0/24 to any port 22 proto tcp     # مثال: شبكة VPN
   sudo ufw status numbered
   ```

4. أعد `ssh`. إن بقي `timed out` فبوابة VPN تغيّر عنوانك (NAT) قبل وصوله: شغّل على الخادم
   `sudo tcpdump -ni any tcp port 22` وأعد المحاولة، فيظهر العنوان الذي يصل فعلا، واسمح به هو.
5. إن ظهر عنوانك محظورا في fail2ban: `sudo fail2ban-client set sshd unbanip <عنوانك>`.
6. لحذف قاعدة خاطئة: `sudo ufw delete <رقمها في status numbered>`.

### 3.5 إعدادات النواة لـ OpenSearch

```bash
echo 'vm.max_map_count=262144' | sudo tee /etc/sysctl.d/99-ehimaya.conf
sudo sysctl --system
```

### 3.6 قرص البيانات (اختياري، موصى به في الإنتاج)

الهدف أن يحفظ Docker كل معطياته على قرص البيانات لا على قرص النظام، وهي في مجلدين: `/var/lib/docker` (الأحجام:
قاعدة البيانات، الوسائط، النسخ الاحتياطية) و `/var/lib/containerd` (الصور والحاويات، نحو 10G: Docker 29 وما بعده يحفظها
في مخزن containerd، و`docker info` يُظهر `driver-type: io.containerd.snapshotter.v1`). يُربط المجلدان معا. نفّذ هذا **قبل تثبيت Docker** (القسم 5). ابدأ دائما بالفحص، ولا تنفّذ `mkfs` قبله:

```bash
lsblk -f                                            # الأقراص والأقسام وأنظمة الملفات و LVM
findmnt /data; grep -E '/data|docker|containerd' /etc/fstab   # هل يوجد حجم بيانات مركّب مسبقا؟
docker info 2>/dev/null | grep -i 'root dir'        # هل Docker مثبت ويحفظ معطيات؟
```

| ما يظهر في الفحص | الحالة |
|---|---|
| `/data` مركّب على قرص البيانات وحده (حجم LVM مثل `ehimaya--data-data`، أو قسم جاهز) | أ: ربط `/data` |
| `/data` مركّب على حجم يظهر في `lsblk` تحت القرصين معا (مثل `ubuntu--vg-data` تحت `sda3` و `sdb`) | د: إصلاح التركيبة، ثم ب و أ |
| قرص ثان فارغ تماما: لا قسم تحته، و `FSTYPE` فارغ، وغير مركّب | ب: تهيئة القرص |
| Docker مثبت من قبل وفيه معطيات | ج: النقل، ثم أ أو ب |

**تحذير:** لا تنفّذ `mkfs` على قرص يحمل قسما أو نظام ملفات أو يظهر `LVM2_member`: يُمحى ما عليه، وإن كان جزءا من
حجم LVM (مثل `/data`) يتعطّل الحجم كله.

#### الحالة أ: حجم بيانات مركّب مسبقا على `/data` (ربط bind)

لا تهيئة: يُربط `/data/docker` بـ `/var/lib/docker`، و `/data/containerd` بـ `/var/lib/containerd`.

```bash
sudo mkdir -p /data/docker /var/lib/docker /data/containerd /var/lib/containerd
echo '/data/docker /var/lib/docker none bind,x-systemd.requires-mounts-for=/data 0 0' | sudo tee -a /etc/fstab
echo '/data/containerd /var/lib/containerd none bind,x-systemd.requires-mounts-for=/data 0 0' | sudo tee -a /etc/fstab
sudo systemctl daemon-reload && sudo mount -a
findmnt -l -o TARGET,SOURCE | grep -E '^(/data|/var/lib/docker|/var/lib/containerd) '   # ثلاثة أسطر: [/docker] و [/containerd]
df -h /var/lib/docker /var/lib/containerd           # حجم /data لا حجم قرص النظام
```

الخيار `x-systemd.requires-mounts-for=/data` يضمن ألا يتم الربط إلا بعد تركيب `/data` عند الإقلاع. تحقّق بإعادة
تشغيل واحدة (`sudo reboot` ثم `findmnt -l -o TARGET,SOURCE | grep -E '^(/data|/var/lib/docker|/var/lib/containerd) '`، والمنتظر ثلاثة أسطر). بالسكربت: `DATA_DIR=/data scripts/install/01-system-prepare.sh`.

#### الحالة ب: قرص ثان فارغ

يُجهَّز القرص مجموعة LVM مستقلة (تسمح بتكبيره لاحقا دون إعادة تهيئة)، ثم يُربط به Docker كما في الحالة أ:

```bash
lsblk -f /dev/sdb                                   # تأكد: لا أقسام، FSTYPE فارغ
sudo pvcreate /dev/sdb                              # يمحو القرص
sudo vgcreate ehimaya-data /dev/sdb
sudo lvcreate -n data -l 100%FREE ehimaya-data
sudo mkfs.ext4 -L ehimaya-data /dev/ehimaya-data/data
sudo mkdir -p /data
echo 'LABEL=ehimaya-data /data ext4 defaults,noatime 0 2' | sudo tee -a /etc/fstab
sudo systemctl daemon-reload && sudo mount /data && df -h /data
```

ثم أوامر الحالة أ (ربط `/data/docker` و `/data/containerd`). بالسكربت، الخطوتان معا:
`DATA_DISK=/dev/sdb scripts/install/01-system-prepare.sh` (يرفض القرص إن وجد عليه قسما أو نظام ملفات أو LVM).

**تكبير قرص البيانات لاحقا:** بعد أن يكبّر مسؤول المحطة القرص الافتراضي:
`sudo pvresize /dev/sdb && sudo lvextend -r -l +100%FREE ehimaya-data/data` (دون إيقاف ولا إعادة تهيئة).

#### الحالة ج: Docker مثبت من قبل

المنظومة تتوقف بضع دقائق. يُنقل المجلدان كلاهما (نفّذ داخل `tmux`، سطرا سطرا):

```bash
sudo systemctl stop docker docker.socket containerd
sudo mkdir -p /data/docker /data/containerd
sudo rsync -aHAX /var/lib/docker/ /data/docker/
sudo rsync -aHAX /var/lib/containerd/ /data/containerd/
sudo mv /var/lib/docker /var/lib/docker.old && sudo mkdir /var/lib/docker
sudo mv /var/lib/containerd /var/lib/containerd.old && sudo mkdir /var/lib/containerd
# ثم سطرا fstab للحالة أ، و daemon-reload و mount -a، ثم:
sudo systemctl start containerd docker && docker info | grep -i 'root dir'
cd /opt/ehimaya && docker compose --env-file .env -f infra/compose.yml up -d
# بعد أن ينجح اختبار الدخان (القسم 7): sudo rm -rf /var/lib/docker.old /var/lib/containerd.old
```

إن كان `/var/lib/docker` مربوطا من قبل ولم يبق على قرص النظام إلا `/var/lib/containerd`، فانقل هذا وحده بالأوامر نفسها.

#### الحالة د: حجم بيانات يمتد على القرصين (إصلاح التركيبة)

العَرَض: `lsblk` يُظهر حجم البيانات (مثلا `ubuntu--vg-data` على `/data`) تحت `sda3` وتحت `sdb` معا، أي أن القرص
الثاني أُضيف إلى مجموعة النظام. الإصلاح يحذف حجم البيانات ويعيد إنشاءه على `sdb` وحده، فلا يُنفَّذ إلا و**`/data`
فارغ وDocker غير مثبت** (وإلا انقل المعطيات أولا كما في الحالة ج). خذ لقطة (snapshot) للآلة الافتراضية قبله.

**أوامر هذه الحالة تُنفَّذ مرة واحدة.** السطر `sed -i ... /etc/fstab` في الخطوة 2 يحذف أسطر `/data` والربط: إن أُعيد
لاحقا من سجل الأوامر (السهم ↑ أو `Ctrl+r`) يمحو أسطر التركيبة الصحيحة، ولا يظهر الأثر إلا بعد إعادة التشغيل (انظر
«دعم تقني» أسفله).

```bash
# 1. فحص: sdb لا يحمل إلا حجم البيانات، و /data فارغ (أو فيه docker/ فارغ فقط)
sudo pvs && sudo lvs -a -o +devices
ls -A /data /data/docker

# 2. فكّ التركيب وحذف السطرين من fstab (مع نسخة احتياطية)
sudo umount /var/lib/containerd /var/lib/docker 2>/dev/null; sudo umount /data
sudo cp /etc/fstab /etc/fstab.bak
sudo sed -i -e '\#[[:space:]]/data[[:space:]]#d' -e '\#[[:space:]]/var/lib/docker[[:space:]]#d' -e '\#[[:space:]]/var/lib/containerd[[:space:]]#d' /etc/fstab

# 3. حذف حجم البيانات وإخراج sdb من مجموعة النظام
sudo lvremove ubuntu-vg/data
sudo vgreduce ubuntu-vg /dev/sdb
sudo pvremove /dev/sdb
sudo pvs                                            # ubuntu-vg على sda3 وحده، و sdb خارج كل مجموعة
```

ثم أوامر الحالة ب (مجموعة `ehimaya-data` على `sdb`)، ثم الحالة أ (ربط Docker)، ثم `sudo reboot` والتحقق:
`lsblk` يُظهر `ehimaya--data-data` تحت `sdb` وحده، و `findmnt -l -o TARGET,SOURCE | grep -E '^(/data|/var/lib/docker|/var/lib/containerd) '` يُظهر الثلاثة. (`findmnt` يقبل مجلدا واحدا: مجلدان في سطر واحد يُفهمان مصدرا ووجهة، فلا يظهر شيء.)
المساحة التي تحرّرت في `ubuntu-vg` تبقى حرة لتوسيع النظام عند الحاجة: `sudo lvextend -r -L +20G ubuntu-vg/ubuntu-lv`.

**التكرار:** حجم LVM الموزّع على قرصين دون RAID (مثل `ubuntu--vg-data` على `sda3` و `sdb`) يفقد معطياته كلها إن
تعطّل أحد القرصين. في هذه الحالة النسخ الاحتياطي اليومي إلى موقع ثان (القسم 13.1) إلزامي، أو اطلب من مسؤول المحطة
أقراصا افتراضية على تخزين مكرّر.

#### دعم تقني (القسم 3.6)

| العَرَض | السبب | الحل |
|---|---|---|
| قرص النظام ممتلئ أكثر من المتوقع (`df -h /` نحو 22G) رغم ربط `/var/lib/docker` | Docker 29 يحفظ الصور في `/var/lib/containerd` (نحو 10G)، وهو على قرص النظام. الفحص: `sudo du -xhd1 /var \| sort -h` ثم `docker info \| grep -i driver-type` (`io.containerd.snapshotter.v1`) | انقل `/var/lib/containerd` إلى `/data/containerd` بأوامر الحالة ج، وأضف سطره في fstab (الحالة أ). المنتظر: `/` ينزل نحو 10G |
| `docker compose up -d` يقف عند «up 11/16» بعد النقل | العرض وحده توقف، والحاويات تعمل | `Ctrl+C` (آمن، الحاويات تبقى تعمل)، ثم من `/opt/ehimaya`: `docker compose --env-file .env -f infra/compose.yml ps -a`. الخدمات الدائمة `Up`، والمهام التي تعمل مرة واحدة (migrate، db-roles، keycloak-sync، `*-init`) `Exited (0)`: هذه حالتها الطبيعية. خدمة `unhealthy` أو `Exited (1)`: `logs <الخدمة>` |
| بعد إعادة التشغيل `/data` غير مركّب، و `grep -E '/data\|docker' /etc/fstab` لا يُظهر شيئا | أسطر fstab حُذفت: غالبا أعيد أمر `sed -i` للحالة د من سجل الأوامر | `ls -l /etc/fstab*` (تاريخ التعديل، والنسخة `fstab.bak`)، ثم أعد الأسطر: `LABEL=ehimaya-data /data ext4 defaults,noatime 0 2` وسطرا الربط (الحالة أ)، ثم `sudo findmnt --verify` (0 أخطاء) و `sudo systemctl daemon-reload && sudo mount -a` |

## 4. Git و OpenSSL

مثبتة في القسم 3.1. تحقق:

```bash
git --version && openssl version                    # OpenSSL 3.x
```

## 5. Docker Engine و Compose

| المكون | الإصدار المطلوب | المصدر |
|---|---|---|
| Docker Engine | 27 أو أحدث | <https://docs.docker.com/engine/install/ubuntu/> |
| Docker Compose (الإضافة v2) | 2.24 أو أحدث (يدعم `!reset` و `!override` في `compose.prod.yml`) | تُثبَّت مع الحزمة `docker-compose-plugin` |

التثبيت من مستودع Docker الرسمي (الطريقة الموصى بها للخوادم):

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER                       # ثم اخرج وادخل من جديد
docker --version && docker compose version
docker run --rm hello-world
```

على جهاز تطوير يكفي السكربت المختصر `curl -fsSL https://get.docker.com | sh`. على Windows: Docker Desktop مع WSL2
(<https://docs.docker.com/desktop/setup/install/windows-install/>)، وكل أوامر هذا الدليل تُنفَّذ داخل WSL2.

حدود السجلات وخادم الأسماء (DNS) للحاويات، في الملف `/etc/docker/daemon.json`. **لا يُكتب هذا الملف من جديد إن كان
موجودا:** يُدمج فيه ما يلزم دون حذف أي إعداد، بالسكربت (نسخة احتياطية، ثم تحقق `dockerd --validate`، ثم إعادة تشغيل):

```bash
# شبكة محلية للديوان: خادم الأسماء الداخلي أولا (هنا 10.0.0.1)، ثم خادم عام فقط إن كان للخادم مخرج إلى الإنترنت
DOCKER_DNS=10.0.0.1,1.1.1.1 DOCKER_DNS_CHECK=api.ehimaya.lan scripts/install/02-docker-install.sh
# دون DOCKER_DNS لا يُلمس المفتاح dns، وتأخذ الحاويات خوادم المضيف
```

النتيجة مثلا، مع الإبقاء على ما كان في الملف:

```json
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "50m", "max-file": "3" },
  "dns": ["10.0.0.1", "1.1.1.1"]
}
```

| القاعدة | السبب |
|---|---|
| الخادم الداخلي **أولا** | الخادم العام (1.1.1.1، 8.8.8.8) يجيب «الاسم غير موجود» عن الأسماء الداخلية مثل `api.ehimaya.lan`، ولا تُسأل الخوادم التالية بعد هذا الجواب. فيفشل الاتصال بين الخدمات وبـ Keycloak |
| لا خادم عام دون إنترنت | كل طلب ينتظر مهلة الخادم غير الموصول قبل الانتقال، فيبطؤ البناء والتشغيل |
| لا `127.0.0.53` | عنوان systemd-resolved على المضيف، لا تصله الحاويات |
| `dns` لا يغيّر أسماء الحاويات | الأسماء بين الخدمات (`postgres`، `keycloak`...) يحلّها DNS المدمج في Docker (`127.0.0.11`)، و`dns` لا يُستعمل إلا للأسماء الخارجية |

التحقق: `docker run --rm busybox:1.37 nslookup api.ehimaya.lan` (يحتاج صورة busybox، تُجلب مرة أو تُحمَّل من الأرشيف
دون إنترنت).

#### دعم تقني (القسم 5)

| العَرَض | السبب | الحل |
|---|---|---|
| السكربت `02-docker-install.sh` غير موجود بعد | المشروع يُجلب في القسم 6، بعد Docker | اكتب `daemon.json` يدويا (أسفله)، أو عد إلى السكربت بعد القسم 6 |
| لا أعرف هل أحتاج `dns` في `daemon.json` | — | اختبر قبل الكتابة: `resolvectl status \| grep -i 'dns servers'` ثم `docker run --rm busybox:1.37 nslookup github.com`. إن ظهر عنوان لـ github.com فالحاويات تصل وحدها: **لا `dns`**، حدود السجلات فقط |

كتابة الملف يدويا عندما لا يوجد (`cat /etc/docker/daemon.json` يجيب `No such file`):

```bash
echo '{ "log-driver": "json-file", "log-opts": { "max-size": "50m", "max-file": "3" } }' | sudo tee /etc/docker/daemon.json
sudo dockerd --validate --config-file /etc/docker/daemon.json      # configuration OK
sudo systemctl restart docker
docker info | grep -iE 'logging driver|root dir'                   # json-file و /var/lib/docker
```

يُضاف `"dns": ["<خادم DNS الداخلي>"]` لاحقا فقط إن صارت للمنظومة أسماء داخلية (مثل `api.ehimaya.lan`) لا يعرفها خادم
DNS الشبكة.

## 6. جلب المشروع وإعداد `.env`

```bash
sudo mkdir -p /opt/ehimaya && sudo chown $USER: /opt/ehimaya
git clone https://github.com/mouhabouk/E-HIMAYA.git /opt/ehimaya && cd /opt/ehimaya
git checkout main                                   # أو وسم الإصدار المعتمد للتجربة
cp .env.example .env && chmod 600 .env
```

المستودع خاص: يحتاج المستعمل حساب GitHub له صلاحية القراءة، أو مفتاح نشر (Deploy key) للقراءة فقط على الخادم.

#### دعم تقني: مفتاح النشر للقراءة فقط (المستودع خاص)

```bash
ssh-keygen -t ed25519 -C "srv-ehimaya deploy" -f ~/.ssh/ehimaya_deploy -N ""
cat ~/.ssh/ehimaya_deploy.pub                       # السطر العام فقط يُنسخ
```

في GitHub: المستودع ← **Settings ← Deploy keys ← Add deploy key**، العنوان `srv-ehimaya`، والصق السطر، و**دون** Allow write
access. ثم على الخادم:

```bash
printf 'Host github.com\n  HostName github.com\n  User git\n  IdentityFile ~/.ssh/ehimaya_deploy\n  IdentitiesOnly yes\n' >> ~/.ssh/config
chmod 600 ~/.ssh/config
ssh -T git@github.com                               # Hi mouhabouk/E-HIMAYA! You've successfully authenticated
git clone git@github.com:mouhabouk/E-HIMAYA.git /opt/ehimaya
cd /opt/ehimaya && WEATHER=open-meteo scripts/install/03-project-fetch.sh
```

إن انتهى `ssh -T` بـ `Connection timed out` فالشبكة تمنع المنفذ 22 نحو الخارج: أضف إلى `~/.ssh/config` السطرين
`HostName ssh.github.com` و `Port 443` بدل `HostName github.com`.

### 6.1 توليد الأسرار

كل كلمة مرور وكل سر قيمة عشوائية جديدة؛ لا تُترك أبدا قيمة من `.env.example`:

```bash
for v in POSTGRES_PASSWORD EHIMAYA_DB_PASSWORD EHIMAYA_DB_RUNTIME_PASSWORD KEYCLOAK_DB_PASSWORD KEYCLOAK_ADMIN_PASSWORD \
         VALKEY_PASSWORD NATS_APP_PASSWORD S3_SECRET_KEY TUSD_HOOK_SECRET AI_SERVICE_TOKEN METRICS_TOKEN \
         MEDIAMTX_HOOK_TOKEN MEDIAMTX_API_PASSWORD VISION_API_TOKEN VISION_CALLBACK_TOKEN VISION_READ_PASSWORD \
         OPENSEARCH_ADMIN_PASSWORD OPENSEARCH_PASSWORD TELEPHONY_ARI_PASSWORD; do
  sed -i "s|^$v=.*|$v=$(openssl rand -hex 24)|" .env
done
sed -i "s|^ANON_PSEUDONYM_SECRET=.*|ANON_PSEUDONYM_SECRET=$(openssl rand -hex 32)|" .env
sed -i "s|^FIELD_ENCRYPTION_KEY=.*|FIELD_ENCRYPTION_KEY=$(openssl rand -base64 32)|" .env
sed -i "s|^CERTIFICATE_SIGNING_KEY=.*|CERTIFICATE_SIGNING_KEY=$(openssl rand -base64 32)|" .env
sed -i "s|^SMS_INBOUND_SECRET=.*|SMS_INBOUND_SECRET=$(openssl rand -hex 32)|" .env
sed -i "s|^KEYCLOAK_ADMIN_CLIENT_SECRET=.*|KEYCLOAK_ADMIN_CLIENT_SECRET=$(openssl rand -hex 32)|" .env
grep -n 'change-me' .env | grep -v '_SIM_\|STREAM_SIM' || echo "لا قيمة مثال متبقية"
```

**المفتاحان `FIELD_ENCRYPTION_KEY` و `CERTIFICATE_SIGNING_KEY`** صيغتهما base64 لـ 32 بايت بالضبط (`openssl rand -base64 32`،
44 حرفا ينتهي بـ `=`). ترفض الواجهة البرمجية الإقلاع بغير ذلك، وتسمّي السبب دون طباعة القيمة: نص المثال باق، أو قيمة من
`openssl rand -hex` (تُفكّ إلى 48 بايت)، أو لصق ناقص. نهاية سطر Windows (CRLF) أو مسافة زائدة تُقبلان وتُحذفان. السكربت
`scripts/install/03-project-fetch.sh` يتحقق منهما ويولّد مفتاحا جديدا إن كانت القيمة غير صالحة. هذا آمن لأن الخادم لا يقلع
بقيمة غير صالحة، فلا شيء مشفَّر بها. أما مفتاح صالح فلا يُغيَّر أبدا بعد أول بيانات (التدوير بـ `FIELD_ENCRYPTION_KEYS` كما في `.env.example`).

تبقى ثلاث قيم مثال مقصودة لمحاكيات التطوير **[SIM]**: `STREAM_SIM_TOKEN` و `TELEPHONY_SIM_PASSWORD` و
`TELEPHONY_SIM_TOKEN`. تُترك في جهاز التطوير، وتُفرَّغ على خادم التجربة والإنتاج (القسم 11.2).

| السر | لماذا هو حرج |
|---|---|
| `FIELD_ENCRYPTION_KEY` | يفك تشفير الحقول الحساسة في قاعدة البيانات (الأسماء، الهواتف، الأرقام المهنية). ضياعه = بيانات غير قابلة للقراءة |
| `CERTIFICATE_SIGNING_KEY` | يوقّع شهادات السلامة والمكافآت (Ed25519). تغييره يُبطل التحقق من الشهادات السابقة |
| `ANON_PSEUDONYM_SECRET` | يولّد الأسماء المستعارة للمبلّغين المجهولين. تغييره يقطع الربط بين بلاغات المبلّغ نفسه |

**`KEYCLOAK_ADMIN_CLIENT_SECRET`** سر العميل `ehimaya-account-admin` الذي تمرّ به صفحة «الحسابات» في اللوحة، وله صلاحية
إدارة كل حسابات الموظفين. الخدمة الأحادية `keycloak-sync` تكتبه في Keycloak عند كل تشغيل، فتغييره هو: قيمة جديدة في
`.env` ثم `up -d`. خادم نُصّب قبل هذا الإصلاح (2026-11-08) كان سرّه النص الحرفي `${KEYCLOAK_ADMIN_CLIENT_SECRET}` المنشور في
المستودع: أضف المتغير إلى `.env` (أو أعد `03-project-fetch.sh`) ثم `up -d`، وتحقق من السطر
`keycloak-sync: ehimaya-account-admin secret updated from .env` في `docker compose logs keycloak-sync`.

انسخ هذه الأسرار الثلاثة إلى خزنة خارج الخادم (مظروف مختوم أو مدير أسرار) قبل أي بيانات حقيقية.

#### دعم تقني (القسم 6)

- **«انسخ الأسرار الثلاثة إلى خزنة خارج الخادم»** معناه نسخة ثانية في مكان غير الخادم: إن تعطّل الخادم أو مُسح `.env`
  يصبح ما شُفّر بـ `FIELD_ENCRYPTION_KEY` غير قابل للقراءة إلى الأبد، حتى من نسخة احتياطية للقاعدة. اعرضها بـ
  `grep -E '^(FIELD|CERT|ANON)' /opt/ehimaya/.env`، وانسخها إلى مدير كلمات مرور (Bitwarden، KeePass...) أو ورقة في
  مظروف مختوم في خزنة المؤسسة. لا بريد ولا رسالة ولا GitHub ولا ملف نصي على الحاسوب.
- النتيجة السليمة للسكربت: `25 سرًا جديدًا`، `Open-Meteo يجيب`، `لا قيمة مثال متبقية`.

## 7. تشغيل المنظومة الأساسية

```bash
cd /opt/ehimaya
docker compose --env-file .env -f infra/compose.yml up -d --build
docker compose --env-file .env -f infra/compose.yml ps        # كل الخدمات running أو healthy
python3 infra/smoke/smoke_test.py                            # بلاغ مجهول + رفع بالاستئناف + تحقق البصمة
```

البناء الأول يستغرق من 10 إلى 30 دقيقة (صورة قاعدة البيانات مع PostGIS و pgvector، مزود Keycloak بـ Maven، الواجهة
البرمجية). تطبّق الخدمة `migrate` كل ترحيلات القاعدة آليا (172 في 2026-12)، ويستورد Keycloak الفضاءين `ehimaya-public` و `ehimaya-staff`.

| الخدمة | العنوان المحلي (على الخادم نفسه) |
|---|---|
| الواجهة البرمجية ووثائقها | http://localhost:8000/docs |
| فحص الجاهزية | http://localhost:8000/health/ready |
| Keycloak (الإدارة) | http://localhost:8080/admin |
| رفع الوسائط (tus) | http://localhost:1080/api/v1/uploads/ |
| صندوق المحاكاة للإشعارات والرسائل **[SIM]** | http://localhost:8090 |

كل المنافذ على `127.0.0.1`. للاطلاع عليها من جهاز الإدارة استعمل نفق SSH:
`ssh -L 8080:localhost:8080 -L 8000:localhost:8000 ehimaya@<الخادم>`.

الخدمات التي تقوم عليها المنظومة الأساسية:

| الخدمة | الدور |
|---|---|
| PostgreSQL 17 + PostGIS 3.5 + pgvector | كل البيانات، أمان مستوى الصفوف، سلسلة التدقيق |
| Valkey 9.1 | الذاكرة المؤقتة وحدود الطلبات |
| NATS 2.15 JetStream | ناقل الأحداث بين الخدمات |
| SeaweedFS 4.48 | تخزين الوسائط المتوافق مع S3 |
| tusd 2.10.1 | رفع الوسائط بالاستئناف من الهاتف |
| Keycloak 26.8 (صورة `ehimaya/keycloak`) | الهوية: الدخول بالهاتف (OTP)، MFA إجباري للموظفين |
| الواجهة البرمجية (FastAPI، Python 3.12) | منطق العمل، والحلقات الخلفية (`worker`) |
| MediaMTX 1.21.2 | البث المباشر WHIP/WHEP و RTSP و RTMP و HLS |
| Asterisk 22.11 | المقسم الهاتفي (يتصل بالمشغّل في القسم 12) |

#### دعم تقني (القسم 7)

شغّل `04-stack-start.sh` داخل `tmux` (القسم 0.1): البناء الأول طويل.

| العَرَض | السبب | الحل |
|---|---|---|
| `✖ لم تصبح جاهزة في 10 دقائق` (أو 20 في النسخ الحالية) في الإقلاع الأول | ترحيلات القاعدة كلها وتهيئة Keycloak تتجاوز المهلة؛ المنظومة تكمل الإقلاع بعدها | افحص كما في الأسفل؛ إن كانت `api` بحالة `healthy` أعد `scripts/install/04-stack-start.sh` (سريع هذه المرة) فيكمل اختبار الدخان |
| خدمات بحالة `Exited (0)` | خدمات تهيئة تعمل مرة واحدة (`migrate`، `db-roles`، `keycloak-sync`، `*-init`) | طبيعي: `0` = نجاح. الخطأ هو `Exited (1)` أو `Restarting` |
| `http://<عنوان الخادم>:8000/docs` لا يفتح من الحاسوب | الخلفية تستمع على `127.0.0.1` فقط، والجدار الناري لا يفتح إلا SSH (مقصود) | نفق SSH، ثم `http://localhost:8000/docs` |
| النفق مفتوح و `localhost:8000` لا يفتح | أمر `ssh -L` كُتب داخل جلسة الخادم (نفق من الخادم إلى نفسه) | يُكتب في PowerShell على الحاسوب (`PS C:\...>`) مباشرة، لا بعد الدخول إلى الخادم |
| `glofas.fetch_failed ... http_429` في السجل | خدمة توقعات الفيضان تطلب التمهّل | تحذير عادي؛ النقاط الناقصة تُجلب في الدورة التالية آليا |

الفحص:

```bash
cd /opt/ehimaya
docker compose --env-file .env -f infra/compose.yml ps -a --format 'table {{.Service}}\t{{.Status}}'
curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8000/health/ready      # HTTP 200 و "status":"ok"
docker compose --env-file .env -f infra/compose.yml logs --tail 40 migrate api db-roles 2>&1 | grep -iE 'error|fail|fatal|exception' | tail -30
python3 infra/smoke/smoke_test.py                                            # smoke test passed
```

**رؤية نتائج الاختبار قبل لوحة القيادة** (اللوحة تظهر بعد النشر، القسم 11): من PowerShell على جهاز الإدارة
`ssh -L 8000:localhost:8000 -L 8090:localhost:8090 -L 8025:localhost:8025 -L 8080:localhost:8080 ehimaya@<عنوان الخادم>`
واترك النافذة مفتوحة، ثم في المتصفح: `localhost:8090` (الإشعارات والرسائل المحاكاة [SIM])، `localhost:8000/docs`
(الواجهة البرمجية)، `localhost:8025` (البريد التجريبي)، `localhost:8080/admin` (Keycloak). والبلاغ التجريبي في القاعدة:

```bash
docker compose --env-file .env -f infra/compose.yml exec postgres psql -U ehimaya -d ehimaya \
  -c "select tracking_code, category, status, created_at from reports.report order by created_at desc limit 5;"
```

## 8. أول مستخدم إداري

1. ادخل إلى http://localhost:8080/admin بحساب `KEYCLOAK_ADMIN` وكلمة مروره من `.env`.
2. اختر الفضاء `ehimaya-staff` ثم Users ثم Add user.
3. حدّد السمة `gouvernorat_code` (مثلا `61` لصفاقس) أو `scope_level = national` للنطاق الوطني.
4. أسند الدور: `sysadmin` لمدير النظام، ثم يُنشئ هو بقية الحسابات (القسم 17.1).
5. في تبويب Credentials عيّن كلمة مرور مؤقتة (Temporary = On).
6. عند أول دخول يغيّر المستخدم كلمة المرور ويفعّل التحقق الثنائي TOTP (Google Authenticator، FreeOTP، Microsoft
   Authenticator).

لا تُنشأ حسابات المواطنين يدويا: يسجّلون من التطبيق برقم الهاتف في الفضاء `ehimaya-public`.

#### دعم تقني (القسم 8)

بالسكربت: `ADMIN_USER=<الاسم> ADMIN_EMAIL=<البريد> scripts/install/05-first-admin.sh`. يطبع كلمة مرور مؤقتة مرة واحدة: تُحفظ
ولا تُرسل.

**أوامر جاهزة لبقية الحسابات** (من `/opt/ehimaya`؛ كل أمر ينشئ حسابا بكلمة مرور مؤقتة تُطبع مرة واحدة، وTOTP إجباري عند أول
دخول؛ `GOUVERNORAT=<رمز الولاية>` لحساب جهوي، ودونه نطاق وطني؛ إعادة الأمر على حساب موجود تضيف الأدوار فقط). الأدوار في §17.1.
`sysadmin` دور تقني لا يرى العمليات (الوحدات، البلاغات، القرار): من يحتاجها يأخذ حسابا عملياتيا ثانيا (فصل المهام).

```bash
s=scripts/install/05-first-admin.sh
# المدير الأعلى: كل الأدوار الإدارية والتقنية والإسنادية، دون العمليات
ROLES="sysadmin security_admin ai_admin regional_account_admin content_editor org_auditor medical_coordinator personnel_officer maintenance_officer auditor inspector_general" ADMIN_USER=superadmin $s
# العمليات الوطنية
ROLES="ops_manager central_committee" ADMIN_USER=ops.national $s
# غرفة عمليات جهوية (61 = صفاقس)
GOUVERNORAT=61 ROLES=operator ADMIN_USER=operator.61 $s
GOUVERNORAT=61 ROLES=ops_manager ADMIN_USER=opsmanager.61 $s
GOUVERNORAT=61 ROLES=field_commander ADMIN_USER=commander.61 $s
GOUVERNORAT=61 ROLES=local_committee ADMIN_USER=committee.61 $s
# السلطة: الوالي (جهوي) والوزير (وطني)
GOUVERNORAT=61 ROLES=governor ADMIN_USER=governor.61 $s
ROLES=minister ADMIN_USER=minister $s
# الإسناد
GOUVERNORAT=61 ROLES=regional_account_admin ADMIN_USER=accounts.61 $s
GOUVERNORAT=61 ROLES=personnel_officer ADMIN_USER=personnel.61 $s
GOUVERNORAT=61 ROLES=maintenance_officer ADMIN_USER=maintenance.61 $s
GOUVERNORAT=61 ROLES=medical_coordinator ADMIN_USER=medical.61 $s
ROLES=content_editor ADMIN_USER=content $s
ROLES=org_auditor ADMIN_USER=orgaudit $s
ROLES=auditor ADMIN_USER=auditor $s
ROLES=inspector_general ADMIN_USER=inspection $s
ROLES="security_admin ai_admin" ADMIN_USER=security $s
```

قادة الفرق والأعوان والمتفقدون (`team_leader`، `field_agent`، `inspector`) يعملون من تطبيقات الهاتف ولا يفتحون اللوحة: يُنشئهم
مسؤول الحسابات من صفحة «الحسابات» لربطهم بوحدتهم. بعد الإعداد الأول تُنشأ الحسابات من تلك الصفحة لا بالسكربت.

| العَرَض | السبب | الحل |
|---|---|---|
| `Created new user` ثم `User not found for username: BoukhrisMohamed...` | Keycloak يحفظ الاسم بحروف صغيرة؛ نسخ السكربت قبل 2026-12-06 بحثت بالاسم الأصلي | النسخة الحالية تحوّل الاسم إلى حروف صغيرة؛ إعادة تشغيلها تكمل الدور، و `RESET_PASSWORD=1` يعطي كلمة مرور مؤقتة. أو يدويا كما في الأسفل |
| `invalidPasswordMinSpecialCharsMessage` (أو نص عربي مشوّه) | سياسة الفضاء: 8 أحرف، رقم، حرف كبير، رمز خاص | كلمة المرور تنتهي بـ `-Aa7` كما في الأسفل |

الإكمال يدويا (الاسم **بحروف صغيرة**):

```bash
cd /opt/ehimaya
KC="docker compose --env-file .env -f infra/compose.yml exec -T keycloak /opt/keycloak/bin/kcadm.sh"
$KC config credentials --server http://localhost:8080 --realm master \
  --user "$(grep ^KEYCLOAK_ADMIN= .env | cut -d= -f2)" --password "$(grep ^KEYCLOAK_ADMIN_PASSWORD= .env | cut -d= -f2)"
$KC add-roles -r ehimaya-staff --uusername <الاسم> --rolename sysadmin
P="$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-16)-Aa7"
$KC set-password -r ehimaya-staff --username <الاسم> --new-password "$P" --temporary && echo "TEMP PASSWORD: $P"
```

**أول دخول قبل لوحة القيادة:** نفق `ssh -L 8080:localhost:8080 ehimaya@<عنوان الخادم>`، ثم
`http://localhost:8080/realms/ehimaya-staff/account`: كلمة مرور جديدة، ثم رمز QR في تطبيق المصادقة (Google أو Microsoft
Authenticator).

**مهلة الخمول (2026-12-07):** المصادقة الثنائية تُطلب عند الدخول فقط. بعد مدة دون نشاط (20 دقيقة مبدئيًا) تُغلق اللوحة
الجلسة، ويُطلب رمز المصادقة الثنائية من جديد. يغيّر مدير النظام أو مسؤول الأمن المدة من «الإعدادات» ← «مهلة الخمول قبل الخروج
الآلي» (من دقيقتين إلى 8 ساعات). تطبّق اللوحة القيمة في كل الحالات. ولكي يغلق Keycloak أيضًا جلسة تُرك تبويبها مغلقًا، يحتاج
حساب الخدمة `ehimaya-account-admin` الدور `manage-realm`. هذا الدور غير ممنوح في ملف الفضاء لأنه أوسع من إدارة الحسابات،
فيُمنح بقرار من المسؤول (اختياري):

```bash
$KC add-roles -r ehimaya-staff --uusername service-account-ehimaya-account-admin \
  --cclientid realm-management --rolename manage-realm
```

دون هذا الدور تُحفظ القيمة وتظهر في البطاقة ملاحظة «Keycloak لم يقبل تغييرها»، ويبقى Keycloak على مهلته (20 دقيقة في ملف
الفضاء).

**طرق التحقق الثنائي (2026-12-07): التطبيق، أو رمز بالبريد، أو رمز SMS.** تطبيق المصادقة يبقى مفعّلًا للجميع ويُضبط عند
أول دخول كما سبق (يعمل دون إنترنت على الهاتف). بعد ذلك يختار الموظف عند كل دخول، من الرابط «طريقة أخرى» تحت حقل الرمز:

| الطريقة | ما يحتاجه الموظف | ما تحتاجه المنظومة |
|---|---|---|
| تطبيق المصادقة | هاتف ذكي، دون إنترنت | لا شيء (الافتراضي) |
| رمز عبر البريد الإلكتروني | بريد يُقرأ على حاسوب أو هاتف متصل | `SMTP_HOST` وما يليه في `.env`، و `OTP_SMS_SECRET` |
| رمز عبر رسالة قصيرة SMS | أي هاتف جوال، دون إنترنت | مزود SMS (`SMS_HTTP_URL`، القسم 12)، و `OTP_SMS_SECRET`، ورقم الجوال في الحساب |

الرمز من 6 أرقام، صالح 5 دقائق، 3 محاولات، رمز واحد في الدقيقة وخمسة في الساعة. Keycloak يطلب من الخادم إرساله
(`POST /internal/auth/staff-code`، موقّع بـ `OTP_SMS_SECRET`)، والخادم يقرأ البريد أو الرقم من الحساب نفسه. رقم الجوال
يُكتب من صفحة «الحسابات» (زر «تعديل الأدوار والهاتف»، أو عند إنشاء الحساب). مدير النظام يحجب البريد أو SMS للجميع أو لدور
أو لحساب من صفحة الصلاحيات («الدخول والتحقق الثنائي»، الفكرة «التحقق الثنائي برمز عبر البريد أو SMS»)؛ الطريقة المحجوبة
تجيب «هذه الطريقة غير متاحة لحسابك» وتبقى الطرق الأخرى. التطبيق لا يُحجب (حدّ أمني).

على منظومة مثبّتة قبل هذا التاريخ (مرة واحدة، من `/opt/ehimaya`):

```bash
grep -q '^OTP_SMS_SECRET=.\+' .env || { sed -i '/^OTP_SMS_SECRET=/d' .env; echo "OTP_SMS_SECRET=$(openssl rand -hex 32)" >> .env; }
grep -E '^SMTP_(HOST|PORT|USERNAME|FROM|STARTTLS)=' .env     # خادم SMTP للديوان؛ كلمة المرور في SMTP_PASSWORD (لا تُطبع)
git pull --ff-only && docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml up -d --build keycloak api
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml run --rm keycloak-sync
```

`keycloak-sync` يضيف المسار الجديد إلى الفضاء `ehimaya-staff` ويحتفظ بتطبيق كل موظف، ويضيف السمة `phone_number`، ويكتب
خادم SMTP نفسه في Keycloak (لإعادة تعيين كلمة المرور وتأكيد البريد). السطور المنتظرة:
`flow «ehimaya second factor»: the app, a code by e-mail or a code by SMS` و `SMTP server from .env`.

## 9. الملفات الاختيارية

كل ملف يُضاف بـ `--profile` إلى أمر التشغيل نفسه:

| الملف | ما يشغّله | متى تحتاجه | الكلفة |
|---|---|---|---|
| `ai` | خدمة الذكاء الاصطناعي و Ollama | تفريغ المكالمات الصوتية، الترجمة، القراءة المهيكلة للبلاغ، البحث الدلالي | نحو 6 GB نماذج في ملف `cpu`، تُنزَّل مرة واحدة |
| `vision` | خدمة الرؤية (YOLOX، ONNX Runtime) | كشف الحريق والدخان والأشخاص في الصور والبث | معالج فقط |
| `search` | OpenSearch 3.10.0 | البحث في مكتبة الأحداث والذاكرة الوطنية (دائم في الإنتاج) | 1 إلى 2 GB ذاكرة |
| `routing` | Valhalla 3.9.1 + خريطة تونس (Geofabrik) | حساب المسارات والوقت إلى الموقع | تنزيل الخريطة وبناؤها مرة واحدة |
| `terrain` | نموذج التضاريس Copernicus GLO-90 | انتشار الحرائق واتجاه الجريان | نحو 115 MB |
| `sim` **[SIM]** | محاكيات البث والمكالمات | العروض والتجارب فقط | — |
| `monitoring` | Prometheus 3.16 و Alertmanager 0.35 و Grafana 13.2 و node-exporter 1.13 و cAdvisor 0.55 و `backup-metrics` (node-exporter لمقاييس النسخ الاحتياطي) | الإنتاج (القسم 11.6) | نحو 600 MB ذاكرة |

```bash
docker compose --env-file .env -f infra/compose.yml --profile ai up -d
docker compose --env-file .env -f infra/compose.yml --profile vision up -d
docker compose --env-file .env -f infra/compose.yml --profile search up -d            # ثم ربط البحث أسفله
docker compose --env-file .env -f infra/compose.yml --profile terrain run --rm terrain   # مرة واحدة، ثم restart api
# routing: بعد بصمة الخريطة فقط (أسفله)
docker compose --env-file .env -f infra/compose.yml --profile sim up -d          # [SIM] للتجربة فقط
```

**ربط الذكاء والرؤية بـ api:** العناوين `AI_SERVICE_URL` و `OLLAMA_URL` و `VISION_SERVICE_URL` فارغة في `.env.example`،
فلا تستعمل `api` الخدمتين رغم تشغيلهما. السكربت `06-optional-profiles.sh ai vision` يضبطها؛ ويدويا:

```bash
sed -i -e 's#^AI_SERVICE_URL=$#AI_SERVICE_URL=http://ai:8100#' -e 's#^OLLAMA_URL=$#OLLAMA_URL=http://ollama:11434#' \
  -e 's#^VISION_SERVICE_URL=$#VISION_SERVICE_URL=http://vision:8100#' .env
docker compose --env-file .env -f infra/compose.yml --profile ai --profile vision up -d --build \
  ollama ai-models ai vision-models vision                                       # 20 إلى 40 دقيقة أول مرة
docker compose --env-file .env -f infra/compose.yml logs -f ai-models                             # تنزيل النماذج
docker compose --env-file .env -f infra/compose.yml up -d api                                     # لتقرأ api العناوين الجديدة
```

**ربط البحث بـ api:** دون الإنتاج يبقى `OPENSEARCH_URL` فارغا في `.env` (في الإنتاج يضبطه `compose.prod.yml`)، فتبقى
`api` على بحث PostgreSQL رغم أن OpenSearch يعمل. السكربت `06-optional-profiles.sh search` يضبطه؛ ويدويا:

```bash
sed -i 's#^OPENSEARCH_URL=$#OPENSEARCH_URL=https://opensearch:9200#' .env
docker compose --env-file .env -f infra/compose.yml --profile search up -d
docker compose --env-file .env -f infra/compose.yml exec api python -m app.modules.knowledge.cli backfill   # فهرسة المكتبة
docker compose --env-file .env -f infra/compose.yml exec api python -m app.modules.knowledge.cli status
```

النماذج وأصولها ورخصها في `docs/versions.md` (طبقة الذكاء الاصطناعي، الرؤية الحاسوبية). كل النماذج تعمل على خوادمنا ولا
تُرسل أي معطيات إلى خدمة خارجية.

### المسارات (`routing`): بصمة الخريطة أولا

المحرّك لا يُبنى دون بصمة SHA-256 لملف خريطة تونس المؤرَّخ (لا `tunisia-latest`)، حتى لا تُبنى المسارات على ملف غير الذي
اختير. التفاصيل في `docs/decision-support.md`. أمرا أمرا:

```bash
cd /tmp && curl -fLO https://download.geofabrik.de/africa/tunisia-260901.osm.pbf     # نحو 100 MB
sha256sum tunisia-260901.osm.pbf                                                  # البصمة: 64 حرفا (ليست سرا)
cd /opt/ehimaya
sed -i 's#^ROUTING_OSM_SHA256=$#ROUTING_OSM_SHA256=<البصمة>#' .env
sed -i 's#^ROUTING_URL=$#ROUTING_URL=http://routing:8002#' .env
grep -E '^ROUTING_(URL|OSM_SHA256)=' .env                                         # السطران بقيمتيهما
docker compose --env-file .env -f infra/compose.yml --profile routing run --rm routing-prepare   # بضع دقائق، 2 GB ذاكرة
docker compose --env-file .env -f infra/compose.yml --profile routing up -d
docker compose --env-file .env -f infra/compose.yml ps routing api                # الاثنان healthy
```

دون `ROUTING_URL` تعمل المنظومة بتقدير خط مستقيم (`"engine":"fallback"`). لتحديث الخريطة: ملف مؤرَّخ أحدث، وبصمته، ثم
`routing-prepare` من جديد.

#### دعم تقني (القسم 9)

| العَرَض | السبب | الحل |
|---|---|---|
| OpenSearch `healthy` لكن `knowledge.cli status` يُظهر `"backend": "postgres"` | `OPENSEARCH_URL` فارغ في `.env` خارج الإنتاج | الأوامر أعلاه (ربط البحث بـ api)، أو `06-optional-profiles.sh search` |
| `knowledge.cli backfill` يتوقف بـ `KeyError: <Kind.REGISTER: 'register'>` | خلل في الكود قبل PR 386: نوع «المخططات والتعليمات» بلا استعلام | بعد التحديث يعمل الأمر كاملا. قبله: `backfill --kinds memory,report_doc,incident,report,transcript,procedure` |
| `status` يُظهر `unembedded` لكل العناصر | البحث الدلالي يحتاج خدمة `ai` | طبيعي قبل تشغيل الملف `ai`؛ بعده `backfill` من جديد |
| `couldn't find env file: /home/ehimaya/.env` | الأمر نُفّذ من المجلد الرئيسي | `cd /opt/ehimaya` أولا: كل أوامر compose تُنفَّذ من هناك |
| `up -d` يقف عند `Starting` لمهام `*-init` و `Ctrl+C` لا يستجيب | العرض وحده واقف؛ الحاويات تعمل. في Windows Terminal يصير `Ctrl+C` نسخا إن كان نص محدَّد | نافذة ثانية (`Ctrl+b` ثم `c` في `tmux`، أو `ssh` جديد) و `ps -a`: المهام `Exited (0)` والخدمات `healthy` |
| نموذج التضاريس مثبّت (`terrain: installed 9600x6000 cells`) لكن التوقعات تقول «الانحدار 0» | `api` تفحص النموذج مرة واحدة عند تشغيلها | `docker compose --env-file .env -f infra/compose.yml restart api` (و `worker` في الإنتاج) |
| `up -d --build` يبني Asterisk (`libhttp-message-perl`...) أو postgres بدل `ai` و `vision`، ثم يبدو واقفا | `--build` دون أسماء خدمات يعيد بناء كل الصور القابلة للبناء | أوقفه (`Ctrl+C`) وسمِّ الخدمات: `up -d --build ollama ai-models ai vision-models vision`؛ السكربت 06 يسمّيها آليا |
| `ai` و `vision` في حالة `healthy` لكن `api` لا تستعملهما (`printenv AI_SERVICE_URL` فارغ) | `api` شُغّلت قبل إضافة العناوين إلى `.env`، وتسمية الخدمات في `up` لا تعيد إنشاءها | `up -d api` (يعيد إنشاءها بـ `.env` الجديد)؛ السكربت 06 يفعله آليا |
| `routing-prepare` يطبع عشرات `WARN ... is degenerate and will be skipped` (الجزائر، ليبيا) و `ERROR sqlite3_step() ... admin_access.admin_id` | ملف تونس يحوي حدود الجيران ناقصة، وجدول الدول لخريطة العالم | طبيعي، يقول المحرّك نفسه «Ignore if not using a planet extract». المهم آخر سطر: `routing graph ready: <البصمة>` |
| `routing-prepare` يرفض: `ROUTING_OSM_SHA256 must be 64 lowercase hex characters` أو `checksum mismatch` | البصمة غائبة أو منسوخة ناقصة، أو الملف تغيّر | أعد `sha256sum` وانسخ الحروف الـ64 كاملة؛ ملف `curl` بـ `404`: اختر تاريخا أحدث من صفحة Geofabrik |

### بيانات الطبقات (أماكن الخدمات على الخريطة)

```bash
python3 scripts/osm_layers.py --out build/osm      # من OpenStreetMap، يحتاج اتصالا بـ overpass-api.de
```

ثم استورد كل ملف في طبقته من لوحة التحكم؛ الأماكن تصل معلَّمة «للتثبت».

منذ المرحلة L1a تُحمَّل طبقات OpenStreetMap المستكملة (`data/osm`، 31 طبقة) دفعة واحدة **مسوداتٍ** لا يراها إلا المدير،
ثم يراجع المدير أسماءها وينشر كل طبقة من صفحة «الطبقات»:

```bash
docker compose --env-file .env -f infra/compose.yml run --rm -v "$PWD/data/osm:/data/osm:ro" worker \
  python -m app.modules.layers.cli load-osm /data/osm --dry-run      # العدّ دون كتابة
docker compose --env-file .env -f infra/compose.yml run --rm -v "$PWD/data/osm:/data/osm:ro" worker \
  python -m app.modules.layers.cli load-osm /data/osm                # أو --only hospitals,beaches
```

الطبقتان الحساستان (الثكنات، النفط والغاز) ليستا في المستودع ولا يحمّلهما الأمر؛ يرفعهما المدير من اللوحة ويوسمهما
«حساسة» فلا يراهما إلا اللجنة الوطنية. الطبقة أو المكان المحذوف يبقى `RETENTION_LAYER_DELETED_DAYS` يومًا (30 افتراضيًا)
قابلا للاسترجاع، ثم تمحوه مهمة الاحتفاظ. قبل وصول القوائم الرسمية يمكن استيراد ملفات
`data/sim-layers` في طبقات معلَّمة «بيانات تقريبية **[SIM]**».

### تصريف الأودية ومؤشر الجفاف (المرحلة OS23)

بعد `alembic upgrade head` (0127) يجلب الخادم توقّع تصريف الأودية (GloFAS) وأرشيف المطر لمؤشر الجفاف SPI. المفاتيح
(Open-Meteo التجاري اختياريا، و Copernicus EWDS) يُدخلها مدير النظام من لوحة القيادة. التنصيب والإعدادات والأوامر
(`python -m app.modules.forecast.sources_cli status | refresh | test`) في `docs/guides/forecast-sources.md`.

### السلامة الساحلية (المرحلة L1b)

بعد `alembic upgrade head` (0054) ونشر طبقة الشواطئ `osm_beaches`، يحسب العامل خطر الغرق لكل شاطئ كل ساعة من الطقس
البحري. القيم الافتراضية في `.env.example` تكفي:

```bash
MARINE_API_URL=https://marine-api.open-meteo.com   # Open-Meteo Marine، دون مفتاح (CC BY 4.0)
COASTAL_LAYER_KEY=osm_beaches                       # الطبقة التي تُعدّ شواطئ
COASTAL_REFRESH_INTERVAL_S=3600                     # دورة التحديث
COASTAL_MAX_BEACHES_PER_CYCLE=300
RETENTION_COASTAL_PRESENCE_HOURS=24                 # محو «أنا في الشاطئ» المجهول
```

يحتاج الخادم الوصول إلى `marine-api.open-meteo.com` (HTTPS). دون ذلك، أو مع `WEATHER_PROVIDER=sim`، يعمل المحاكي وتظهر
الشاشات بشارة **[SIM]**. تُعدَّل قواعد الخطر وعتباتها من صفحة «السلامة الساحلية» في اللوحة (اللجنة المركزية).

### القائمة الرئيسية ومجلدات الطبقات (المرحلتان UI-3 و UI-3b)

بعد `alembic upgrade head` (0058) تظهر طبقات الخريطة في مجلدات، وتُصنَّف الطبقات الموجودة آليا. يدير مدير المنظومة
المجلدات من صفحة «طبقات بيانات الخريطة»، تبويب «مجلدات الخريطة». شكل القائمة وموضعها يختارهما كل مستخدم من «حسابي
والإعدادات» ويُحفظان في متصفحه. لا خدمة ولا متغير ولا دور جديد.

### مخططات التدخل والبرمجة (المرحلة PL)

بعد `npm ci` في `apps/dashboard` (الحزمة `pdfjs-dist`) و `alembic upgrade head` (0061 و 0062) تظهر صفحتا «مخططات التدخل»
(مجموعة الأزمات والقيادة) و«البرمجة اليومية والأسبوعية والشهرية» (مجموعة العمليات اليومية). تضبط القاعة المركزية
ألوان المخاطر من تبويب «المخاطر وألوانها»، وتُرفع المخططات ملفات PDF من السجل. يعمل عارض PDF في عامل من الموقع نفسه،
فلا تتغير سياسة أمن المحتوى. يختار رئيس قاعة كل ولاية طريقة اعتماد برمجتها من تبويب «طريقة الاعتماد»
(الافتراضية: اعتماد رئيس القاعة). لا خدمة ولا متغير ولا دور جديد.

### العرض أمام اللجنة والتطبيقات (المرحلة D)

بعد `alembic upgrade head` (0088 ثم 0093) يعمل التنبيه المسبق لكاميرات المؤسسات مع العامل الموجود: مسؤول السلامة أولا
(`orgs.prealert_seconds`، 60 ثانية)، ثم صاحب المؤسسة (`orgs.prealert_owner_seconds`، 60 ثانية)، ثم القاعة آليا، والمهلتان
في «الإعدادات». الكاميرا التي تتابعها الحماية المدنية تُسجَّل باختيار «الحماية المدنية» فتذهب إلى القاعة مباشرة. الإملاء الصوتي وتفريغ الرسائل الصوتية للفرق يستعملان خدمة التفريغ المحلية نفسها (faster-whisper)؛
دونها تبقى الكتابة باليد. ترتيب القائمة من «الإعدادات › ترتيب القائمة» لمدير النظام. العرض على حاسوب واحد دون إنترنت
موصوف في [demo.md](demo.md) (`scripts/demo.sh up` ثم `users` ثم `seed` ثم `ca`). لا خدمة ولا متغير ولا دور جديد.

### الاستراتيجيات وتحليل المخاطر وتغطيتها (المرحلة S)

بعد `alembic upgrade head` (0084 و 0085) تظهر مجموعة «الاستراتيجيات» في القائمة وصفحة «تحليل المخاطر وتغطيتها». لتجربتها
قبل وصول ملفات الديوان، ولّد السنوات التجريبية مرة واحدة (نحو دقيقة):

```
docker compose --env-file .env -f infra/compose.yml exec api python -m app.modules.snacr.simulate --years 2023 2024 2025
```

ملف السنة الحقيقي يُحمَّل من قسم «الأرشيف» (القاعة المركزية أو اللجنة الوطنية) ويعوّض السنة التجريبية. الملفات الخام
للديوان لا توضع في المستودع. الأهداف والكثافات ومدة المراجعة في «الإعدادات ← العتبات». لا خدمة ولا متغير ولا دور جديد.

**سجلّ التدخلات للولايات كلها من سطر الأوامر.** الملفات المصحَّحة («الولاية-مصحح.xlsx»، يكتبها الأمر `clean`) تُنسخ إلى
حاوية الخلفية، ثم تُعايَن، ثم تُحمَّل، ثم تُحذف النسخة من الحاوية. ابدأ بملف ولاية واحدة وتحقّق منه في الصفحة قبل البقية:

```
docker compose --env-file .env -f infra/compose.yml cp ~/interventions/corrected api:/tmp/interventions
docker compose --env-file .env -f infra/compose.yml exec api python -m app.modules.snacr.cli load "/tmp/interventions/أريانة-مصحح.xlsx"
docker compose --env-file .env -f infra/compose.yml exec api python -m app.modules.snacr.cli load "/tmp/interventions/أريانة-مصحح.xlsx" --apply
docker compose --env-file .env -f infra/compose.yml exec api python -m app.modules.snacr.cli load /tmp/interventions --apply
docker compose --env-file .env -f infra/compose.yml exec -u 0 api rm -rf /tmp/interventions
```

المعاينة (دون `--apply`) لا تكتب شيئا، وتقول لكل ملف: الأسطر المقروءة والمنقولة، والوصول المقدَّر `arrival_estimated`
(الخروج + 10 دقائق)، والأسماء التي تحتاج ربطا بمعتمدية. التحميل يعوّض التدخل ذا الرقم نفسه (`NUM_SEQUENTIEL`)، فإعادة
الأمر لا تكرّر شيئا. الوصول المقدَّر يُعدّ في عدد التدخلات ولا يدخل مؤشرات زمن الوصول (قرار Yamen، 2026-12-21)، والملف
المصحَّح يحفظ هذا الوسم في ورقة «الأسطر المصلحة»: حمّل الملف المصحَّح كما خرج من `clean`، دون حذف تلك الورقة.

### مساعد القائد ومركز التدريب (المرحلة AI5)

بعد `alembic upgrade head` (من 0076 إلى 0078):

- **مساعد القائد (AI5a و AI5b):** لوحة القائد في صفحة الحادث، يعمل بالنموذج اللغوي المحلي (Ollama) إن وُجد، وإلا يقرأ
  المعجم وحده. الرسالة الصوتية تحتاج خدمة الذكاء `ai` بإصدارها الجديد (حقل `prompt` في `/v1/transcribe`): أعد بناءها
  بـ `docker compose --env-file .env -f infra/compose.yml --profile ai build ai`. الصوت لا يُحفظ. المفتاح «مساعد القائد»
  (`assist.commander`) في إعدادات الذكاء الاصطناعي مفعّل افتراضيا، والزر `incidents.commander` في «الصلاحيات» يمنحه
  مدير المنظومة لمن يقرّر إضافة إلى مدير العمليات الجهوي وقاعة العمليات المركزية.
- **مركز التدريب (`/settings/ai/learning`) وترتيب القائد (AI5c):** العامل `learning` يعمل مع بقية العمال؛ كل التدريبات
  موقوفة حتى يطلقها مدير المنظومة أو يبرمجها. تدريب الحرائق والدخان يحتاج خادم GPU منفصلا
  (`services/vision/training`). لا خدمة ولا متغير ولا دور جديد.

### العملية البيضاء والحساسات والأبراج والدرون وبطاقات النماذج (المرحلة L5، ومعها R3 و R4)

بعد `alembic upgrade head` (من 0066 إلى 0075):

- **العملية البيضاء (L5a):** صفحة «العملية البيضاء» محجوبة عن الجميع حتى يمنحها مدير المنظومة من صفحة «الصلاحيات»
  (الصفحة، التخطيط، السيناريو، الموافقة، البدء، الإيقاف، المولّد، التقييم). اختبار الضغط بآلاف البلاغات والحمولات
  الهجومية يجري على **النسخة المعزولة وحدها**: `infra/loadtest/drill.js` يرفض الانطلاق دون `ISOLATED=yes`
  (`infra/loadtest/README.md`)، ثم تُسجَّل نتيجته في التمرين.
- **قراءة المخطط (AI2) والأنشطة المقترحة (AI3) ورصد الشذوذ (AI4):** تستعمل النموذج اللغوي المحلي المضبوط (AI2 وحدها)
  والإحصاء (AI3 و AI4)، ولكل منها مفتاح في إعدادات الذكاء الاصطناعي.
- **الحساسات والأبراج والدرون (L5b):** خدمة جديدة `sensor-gateway` (الملف الشخصي `sensors`) وقارئ مواقع الدرون
  `drone-telemetry` (الملف الشخصي `drones`، صورة الرؤية نفسها). متغيرات جديدة في `.env`:

  ```
  SENSOR_GATEWAY_TOKEN=...   # openssl rand -hex 24؛ فارغ: يرفض الخادم كل قراءة
  SIM_SENSORS=               # حساسات [SIM] يشغّلها "python -m gateway simulate"
  ```

  وعلى الشبكة المحلية: `-f infra/compose.lan.yml` بالعناوين `SENSORS_LAN_IP` و `DEVICES_LAN_IP` و `STAFF_LAN_IP`
  و `GATEWAY_ALLOW`، كما في `docs/field-guide-sensors.md` و `docs/sensor-gateway.md`. مفاتيح الحساسات والأبراج
  تُعرض مرة واحدة عند التسجيل. لا يوجد أي طريق يرسل أمرا إلى درون.
- **بطاقات النماذج (L5c):** صفحة «بطاقات النماذج» في إعدادات الذكاء الاصطناعي لمدير الذكاء الاصطناعي واللجنة المركزية.
  كاشف النار والدخان صار 3.0.0 (L5d): `python services/vision/models/fetch_models.py` يتحقق من بصمته.
- **اللغات الأخرى والفصحى (نهاية مرحلة إدارة الأزمة، #373):** خدمة `ai-models` تنزّل في الملفين `prod` و`cpu` النموذج
  المحلي M2M-100 418M (`facebook/m2m100_418M`، رخصة MIT) مع بقية النماذج في الحجم `ehimaya_aimodels`، ولا ينزّله الملف `ci`
  (`--only multilingual` لتنزيله وحده). الصياغة بالفصحى محجوبة للجميع حتى يكشفها مدير النظام (`ai_settings.formal_ar`). لا متغير جديد.
- **R3 و R4:** نقل الأعوان بين الولايات في «سجل الموارد»، والعدّاد (− قيمة +) بدل الأرقام المكتوبة، واستيراد
  JSON بربط الأعمدة. لا متغير ولا خدمة.

### نافذة أصحاب القرار والروزنامة (المرحلة L4)

بعد `alembic upgrade head` (0063 و 0064 و 0065) تظهر صفحة «نافذة القرار» في مجموعة الأزمات والقيادة للقاعة
المركزية ولرئيس قاعة كل ولاية، ولمن فُوِّض له من اللجنة الجهوية أو اللجنة الوطنية أو اللجنة. وتصبح روزنامة مكتبة الأحداث بستة مستويات
(يوم، أسبوع، شهر، ثلاثي، سداسي، سنة) مع مؤشرات الفترة، ويضاف تبويب «الموارد في الحيّز» إلى لوحة المحور. الملخص المكتوب
يستعمل النموذج اللغوي المحلي المضبوط في إعدادات الذكاء الاصطناعي؛ إن لم يكن مضبوطا يظهر أنه غير متاح. ويضبط مدير
المنظومة ما يمنحه أو يخفيه من صفحة «الصلاحيات»، تحت السقف الأمني الثابت. لا خدمة ولا متغير ولا دور جديد.

### سجل الموارد والبحث الموحّد وخلفية القمر الصناعي (المرحلة R)

بعد `alembic upgrade head` (0059 و 0060) تظهر صفحة «سجل الموارد» في مجموعة العمليات اليومية. تملأ كل قاعة جهوية سجلها
من نموذج الاستيراد (تبويب الاستيراد: تحميل النموذج، المعاينة، ثم الحفظ بسبب)، والقاعة المركزية تضبط دليل الأصناف.
تبويب «البحث عبر الولايات» يرسل النتيجة إلى الخريطة في مجلد «موارد الحماية المدنية».

خلفية القمر الصناعي تعمل دون إعداد بالمصدر المفتوح، بشرط أن تصل متصفحات الأعوان إلى `tiles.maps.eox.at` و
`*.basemaps.cartocdn.com` (أضفهما إلى قائمة السماح في الجدار الناري إن وُجدت). المزوّد المدفوع يُدخله مدير المنظومة
الوطني من صفحة الطبقات، تبويب «خلفية الخريطة»: المسار ومفتاح الترخيص، ثم «تجربة الاتصال»، ثم التفعيل. يجب أن تصل
الخلفية (حاوية `api`) إلى مسار المزوّد. المفتاح يُشفَّر بمفتاح `FIELD_ENCRYPTION_KEY` الموجود. لا خدمة ولا متغير جديد.

### السجل والتوجيهات (المرحلة L3b)

بعد `alembic upgrade head` (0057) تظهر صفحتا «المخططات والتوصيات» و«التوجيهات والردود» في اللوحة. الملفات المرفقة تُحفظ
في مستودع الكائنات الموجود (المتغيرات `S3_*` نفسها)، حتى 20 م.ب للملف. لا خدمة ولا منفذ ولا دور جديد.

### محاور الكوارث وواجهات القيادة (المرحلة L3)

بعد `alembic upgrade head` (0056) يعمل العامل `crisis` مع بقية العمال. يحتاج فضاء الأعوان الدورين `governor` و `minister`:
يُستورد `infra/keycloak/realms/ehimaya-staff-realm.json` من جديد، أو يُضافان من إدارة Keycloak (Realm roles)، ثم يمنحهما
مسؤول الحسابات من صفحة «الحسابات» مع ولاية للجنة الجهوية ونطاق وطني للجنة الوطنية. تواتر تقرير الوضع في الإعدادات الوطنية
(`crisis.sitrep_hours`). لا خدمة ولا منفذ جديد.

### البرامج الموسمية وحماية الدخول (المرحلة L2)

بعد `alembic upgrade head` (0055) تُحمَّل برامج 2026 مسودات، ثم يعتمد مدير العمليات كل برنامج من صفحة «البرامج» فيظهر
على الخريطة بين تاريخيه فقط:

```bash
docker compose --env-file .env -f infra/compose.yml run --rm -v "$PWD/data/programmes:/data/programmes:ro" api \
  python -m app.modules.programmes.cli load /data/programmes/2026/programmes_2026.json --dry-run   # العدّ دون كتابة
docker compose --env-file .env -f infra/compose.yml run --rm -v "$PWD/data/programmes:/data/programmes:ro" api \
  python -m app.modules.programmes.cli load /data/programmes/2026/programmes_2026.json
```

أسماء المشرفين وهواتفهم ليست في الملفات؛ تُدخلها القاعات من اللوحة ولا يراها إلا قاعات العمليات.

حماية الدخول جزء من صورة Keycloak: `docker compose --env-file .env -f infra/compose.yml build keycloak` ثم إعادة تشغيله.
في الفضاءات المستوردة سابقا يُستورد الملفان `infra/keycloak/realms/*.json` من جديد (أو يُختار نموذج
`ehimaya-guarded-password-form` في مسار الدخول وتُضبط «Max login failures» على 10 من إدارة Keycloak). التحقق:
`python3 infra/keycloak/check_login_guard.py http://localhost:8080`.

## 10. خادم GPU (اختياري)

| المكون | المصدر |
|---|---|
| مشغّل NVIDIA (الفرع الموصى به لبطاقتك) | `sudo ubuntu-drivers install` أو <https://www.nvidia.com/Download/index.aspx> |
| NVIDIA Container Toolkit | <https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html> |

```bash
sudo ubuntu-drivers install && sudo reboot
nvidia-smi                                         # يجب أن تظهر البطاقة
# ثبّت NVIDIA Container Toolkit حسب الرابط أعلاه، ثم:
sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker
docker compose --env-file .env -f infra/compose.yml -f infra/compose.gpu.yml --profile ai up -d
```

## 11. النشر في الإنتاج (خادم التجربة الميدانية)

التفاصيل الكاملة في [`docs/deploy-production.md`](deploy-production.md). هذا ملخص الخطوات بالترتيب.

### 11.1 أسماء DNS

خمسة أسماء تشير إلى عنوان الخادم العمومي (أو الداخلي إذا كانت التجربة على شبكة الديوان فقط):

| الاسم (مثال) | الدور |
|---|---|
| `api.ehimaya.tn` | الواجهة البرمجية، رفع الوسائط، هاتف المشغّل عبر WebSocket |
| `dashboard.ehimaya.tn` | لوحة التحكم المركزية والجهوية |
| `portal.ehimaya.tn` | بوابة المؤسسات والتحقق من الشهادات |
| `auth.ehimaya.tn` | Keycloak |
| `media.ehimaya.tn` | البث المباشر |

#### دعم تقني: الأسماء الخمسة على خادم DNS في Active Directory (شبكة داخلية)

حين تكون التجربة على شبكة المؤسسة وحدها، تكفي منطقة DNS داخلية على خادم AD. لا يُغيَّر **اسم نطاق AD** نفسه أبدا؛
تُنشأ منطقة مستقلة للمنظومة. ويُتجنَّب `.local` (محجوز لـ mDNS ويُربك حلّ الأسماء على Linux): مثلا `site.himaya`.

1. **المنطقة والسجلات** (DNS Manager على خادم AD): Forward Lookup Zones ← New Zone ← Primary، مخزّنة في AD، مكرّرة على
   كل خوادم DNS في النطاق، الاسم `site.himaya`، **دون** تحديثات ديناميكية. ثم خمسة New Host (A): `api` و `dashboard` و
   `portal` و `auth` و `media` إلى عنوان الخادم، **دون** PTR ودون «Autoriser tout utilisateur identifié à mettre à jour».
2. **الأسماء الخارجية** (GitHub، Docker Hub، Open-Meteo): خادم AD بلا مخرج إلى الإنترنت يجيب `SERVFAIL` أو ينتهي
   `timed out`. يُمرّرها إلى خادم DNS الشبكة الذي يعمل (PowerShell كمسؤول على خادم AD):

   ```powershell
   Resolve-DnsName github.com -Server <DNS الشبكة>        # الطريق سليم؟
   Set-DnsServerForwarder -IPAddress <DNS الشبكة>
   Clear-DnsServerCache -Force
   Resolve-DnsName github.com -Server 127.0.0.1           # يجيب بعنوان
   ```

   لا يُضاف `8.8.8.8` إن لم يكن لخادم AD مخرج: كل طلب ينتظر مهلته قبل الانتقال.
3. **التحقق من خادم Ubuntu قبل أي تغيير** (إن فشل أحدهما فلا تغيير):
   `nslookup api.site.himaya <AD_IP>` (عنوان الخادم) و `nslookup github.com <AD_IP>` (أي عنوان).
4. **خادم Ubuntu يستعمل خادم AD** (netplan، لا `/etc/resolv.conf` الذي يُعاد كتابته):

   ```bash
   sudo cp /etc/netplan/*.yaml ~/                          # نسخة للرجوع: sudo cp ~/<الملف>.yaml /etc/netplan/ && sudo netplan apply
   sudo nano /etc/netplan/*.yaml                           # nameservers: addresses: [<AD_IP>]، search: [site.himaya]
   sudo netplan try                                        # Enter للتأكيد؛ يرجع وحده بعد 120 ثانية إن انقطع SSH
   resolvectl status | grep -i 'dns servers'               # <AD_IP>
   nslookup api.site.himaya && nslookup github.com
   sudo systemctl restart docker                           # الحاويات تأخذ DNS الجديد
   ```

   يُحذف من `nameservers` كل خادم عام (`8.8.8.8`): لا يعرف الأسماء الداخلية، فيجيب أحيانا «الاسم غير موجود».
5. **جهاز الإدارة خارج النطاق** (عبر VPN): `nslookup api.site.himaya <AD_IP>`؛ ولفتح اللوحة بالأسماء: أن يدفع خادم VPN
   عنوان DNS الخاص بـ AD، أو سطر واحد في `C:\Windows\System32\drivers\etc\hosts` (Notepad كمسؤول) بالأسماء الخمسة.
6. **الشهادات:** أسماء داخلية لا تأخذ شهادة Let's Encrypt: `CADDY_TLS=internal` (القسم 11.2)، أو شهادة من سلطة
   الشهادات الداخلية للمؤسسة.

### 11.2 إعدادات `.env` الإضافية

```dotenv
# APP_ENV=production يضبطه compose.prod.yml نفسه
API_HOST=api.ehimaya.tn
DASHBOARD_HOST=dashboard.ehimaya.tn
PORTAL_HOST=portal.ehimaya.tn
AUTH_HOST=auth.ehimaya.tn
MEDIA_HOST=media.ehimaya.tn
CADDY_TLS=ops@ehimaya.tn                     # بريد ACME؛ أو internal لعرض دون أسماء حقيقية
TUSD_CORS_ORIGIN_REGEX=^https://(dashboard|portal)\.ehimaya\.tn$
KEYCLOAK_ADMIN_ALLOW=10.20.0.0/16             # الشبكات التي تفتح إدارة Keycloak
STREAM_SIM_TOKEN=                             # المحاكاة ممنوعة في الإنتاج
TELEPHONY_SIM_PASSWORD=
TELEPHONY_SIM_TOKEN=
TELEPHONY_EXTERNAL_HOST=<IPv4 العام للخادم>   # Asterisk يرفض الاسم (ICE)
ENVIRONMENT_BANNER=auto                       # لا شريط في الإنتاج؛ pilot لخادم التجربة، training للتدريب
SMTP_HOST=<خادم SMTP للديوان>                  # رمز التحقق بالبريد، وبريد Keycloak (القسم 8)
SMTP_PORT=587
SMTP_USERNAME=<الحساب>
SMTP_PASSWORD=<كلمة المرور>                    # في .env فقط، لا تُرسل في أي رسالة
SMTP_FROM=e-Himaya <no-reply@<النطاق>>
SMTP_STARTTLS=true
OTP_SMS_SECRET=<openssl rand -hex 32>         # يولّده 03-project-fetch.sh؛ دونه يبقى تطبيق المصادقة وحده
```

`ENVIRONMENT_BANNER` يُظهر شريطا كهرمانيا **[SIM]** أعلى اللوحة والبوابة والتطبيق يسمّي البيئة، حتى لا يخلط المشغّل
بين بيانات التجربة والبيانات الحقيقية. على خادم التجربة الميدانية ضع `pilot`، وعلى خادم التدريب `training`.

في Keycloak حدّث Valid redirect URIs و Web origins للعميلين `ehimaya-dashboard` و `ehimaya-portal` إلى
`https://DASHBOARD_HOST/*` و `https://PORTAL_HOST/*`.

### 11.3 الجدار الناري للإنتاج

> هذه قواعد الخادم الواحد على شبكة الديوان. حين تُفتح المنظومة على الإنترنت لا يُعرض هذا الخادم مباشرة: الإنترنت
> يصل إلى خادم DMZ وحده (القسم 20).

```bash
sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw allow 443/udp     # Caddy، HTTP/3
sudo ufw allow 8189/udp                                                       # وسائط WebRTC
sudo ufw allow from <شبكة الكاميرات والطائرات> to any port 8554 proto tcp     # RTSP
sudo ufw allow from <شبكة الكاميرات والطائرات> to any port 1935 proto tcp     # RTMP
# الهاتف (القسم 12)، من عناوين SBC المشغّل فقط:
sudo ufw allow from <SBC المشغّل> to any port 5060,5061 proto tcp
sudo ufw allow from <SBC المشغّل> to any port 5060 proto udp
sudo ufw allow 10000:10099/udp                                                # RTP
```

### 11.4 التشغيل

```bash
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml up -d --build --wait
```

على الشبكة المحلية للديوان، بلا إنترنت، ومع الحساسات والكاميرات والدرون: يُضاف `-f infra/compose.lan.yml` والملفات
الشخصية `sensors` و `vision` و `drones`، كما في `docs/field-guide-sensors.md` §6.

ترتيب الإقلاع: `postgres` ثم `db-roles` ثم `migrate` ثم `api` و `worker` ثم `caddy`. الواجهة البرمجية ترفض الإقلاع إذا
بقي أي سر قيمة مثال أو أقصر من 16 حرفا، وتسمّي الإعداد المعني دون أن تطبع قيمته.

#### دعم تقني (القسم 11)

| العَرَض | السبب | الحل |
|---|---|---|
| `Container ehimaya-caddy-1 Error ... no configured subnet contains IP address 172.31.250.10` | الشبكة `ehimaya_default` أنشأها التشغيل التطويري (القسم 7) دون نطاق الإنتاج، وDocker لا يغيّر شبكة موجودة | السكربت 09 يكتشفها ويعيد إنشاءها (الأحجام تبقى). يدويا: `down --remove-orphans` بكل الملفات الشخصية (دون `-v`)، ثم `docker network ls \| grep ehimaya` فارغ، ثم 09 من جديد، ثم `up -d` للملفات `ai` و `vision` و `routing` |
| `dependency failed to start: container ehimaya-telephony-1 is unhealthy`، وفي سجله `TELEPHONY_EXTERNAL_HOST must be an IPv4 address (ICE candidates)` | الحقل فارغ في `.env`، فيضع ملف الإنتاج اسم `API_HOST` مكانه، وAsterisk يشترط عنوانا | `TELEPHONY_EXTERNAL_HOST=<عنوان IPv4 للخادم>` في `.env` (السكربت 09 يضعه من `API_HOST`)، ثم 09 من جديد |
| الخطوة 7/7 تتوقف بـ «/health/ready لا يجيب 200» مع `CADDY_TLS=internal` | `curl` على الخادم لا يثق بشهادة Caddy الداخلية | السكربت 09 الحالي يفحص بجذر Caddy؛ يدويا: `docker compose ... exec -T caddy cat /data/caddy/pki/authorities/local/root.crt > /tmp/caddy-root.crt` ثم `curl --cacert /tmp/caddy-root.crt https://<API_HOST>/health/ready` |
| الشاشة مجمّدة أثناء البناء، وساعة شريط `tmux` واقفة | اتصال SSH انقطع؛ البناء مستمر داخل `tmux` | `ssh` من جديد ثم `tmux attach -t <الجلسة>` (لا `tmux new`: يجيب `duplicate session`) |
| إعادة 09 تتوقف عند «3/7» بـ ``sed: -e expression #1, char NN: unknown option to `s'`` | قيمة `TUSD_CORS_ORIGIN_REGEX` تحتوي `\|`، وكان `set_env` يعوّض السطر بـ sed بالفاصل نفسه (التشغيل الأول يضيف السطر فلا يظهر الخلل) | `set_env` الحالي (00-common.sh) يكتب القيمة كما هي. على نسخة قديمة: `cp .env .env.bak` ثم `sed -i '/^TUSD_CORS_ORIGIN_REGEX=/d' .env` ثم 09 من جديد |
| `command not found` لأمر Windows (`Resolve-DnsName` أو `Test-NetConnection` أو `Import-Certificate`) | الأمر كُتب داخل جلسة الخادم (Linux) | نافذة PowerShell جديدة على الحاسوب (السطر يبدأ بـ `PS C:\`)، ويُلصق الأمر وحده دون رسالة الخطأ السابقة |
| `nslookup dashboard.<المنطقة>` من الحاسوب: `Non-existent domain`، والخادم المسؤول هو الموجّه لا خادم AD | DHCP يوزّع الموجّه كخادم DNS، والموجّه لا يعرف المنطقة | دائما: DHCP يوزّع عنوان خادم AD، أو الموجّه يحيل المنطقة إليه (يشمل الهواتف على Wi-Fi). مؤقتا لحاسوب واحد، من PowerShell بصفة المسؤول: `Add-Content C:\Windows\System32\drivers\etc\hosts "<IP الخادم> api.<المنطقة> dashboard.<المنطقة> portal.<المنطقة> auth.<المنطقة> media.<المنطقة>"` ثم `ping -n 1 dashboard.<المنطقة>` يُظهر عنوان الخادم |
| عبر VPN (حاسوب أو هاتف): `DNS_PROBE_FINISHED_NXDOMAIN` مع أن `nslookup <الاسم> <AD_IP>` من الخادم يعطي العنوان الصحيح | مجمّع عناوين الـ VPN يوزّع خادم AD لكن بعد الموجّه (`Get-DnsClientServerAddress -InterfaceAlias <واجهة VPN>`)، والموجّه يجيب `NXDOMAIN` فلا يُسأل الثاني | مسؤول الجدار الناري يجعل خادم AD أول خادم DNS في مجمّع عناوين الـ VPN (ترتيب فقط)، بعد التحقق أن AD يحيل أسماء الإنترنت (`Resolve-DnsName google.com -Server <AD_IP>`)، ثم إعادة اتصال الـ VPN. الهاتف لا يقبل سطر `hosts` |
| بعد حذف موجّه AD للاعتماد على Root Hints وحدها: `Resolve-DnsName google.com -Server 127.0.0.1` يعطي `Défaillance du serveur DNS` / `RCODE_SERVER_FAILURE` | الجدار الناري يمنع AD من سؤال خوادم الجذر مباشرة (المنفذ 53 نحو الإنترنت)، فلا يعرف أي جهاز يعتمد عليه أسماء الإنترنت | سجّل الموجّه قبل أي تغيير (`Get-DnsServerForwarder`) وأرجعه فورا: `Set-DnsServerForwarder -IPAddress <الجدار الناري> -UseRootHint $true` ثم `Clear-DnsServerCache -Force`. خوادم عامة (`1.1.1.1`) فقط إن نجح `Resolve-DnsName google.com -Server 1.1.1.1` من AD |
| تحذير الشهادة في المتصفح مع `CADDY_TLS=internal` | الحاسوب لا يثق بجذر Caddy | من PowerShell بصفة المسؤول: `scp <مستخدم>@<IP الخادم>:/tmp/caddy-root.crt $env:USERPROFILE\Downloads\` ثم `Import-Certificate -FilePath $env:USERPROFILE\Downloads\caddy-root.crt -CertStoreLocation Cert:\LocalMachine\Root`، ثم إغلاق المتصفح كليا (Firefox له مخزنه الخاص) |
| صفحة Keycloak «Paramètre invalide : redirect_uri» عند فتح اللوحة | الخطوة 6/7 من 09 لم تُنفَّذ (توقف السكربت قبلها)، فعميل اللوحة لا يعرف إلا روابط التطوير | 09 من جديد حتى «6/7» و `✔ ehimaya-dashboard → https://...`، ثم إعادة تحميل الصفحة |
| بعد الدخول، كل بطاقة: «يجب تأكيد الدخول بالرمز المؤقت (المصادقة الثنائية)» | الرمز الأول صدر أثناء تفعيل TOTP (دون `otp`)، واللوحة تعيد الدخول آليا مرة واحدة في التبويب | إغلاق التبويب، ثم نافذة خاصة جديدة: كلمة المرور ثم رمز التطبيق |
| بعد الدخول بحساب `sysadmin`: «دورك لا يسمح بهذا الإجراء» في صفحات العمليات | `sysadmin` دور تقني لا يرى العمليات (فصل المهام، §17.1) | حساب عملياتي ثان (أوامر §8)، أو إضافة دور عملياتي للتجربة: `ROLES="ops_manager central_committee" ADMIN_USER=<الحساب> scripts/install/05-first-admin.sh` ثم دخول جديد |
| 09 يعود إلى السطر بعد «5/7» مباشرة، وآخر ما يظهر `container ehimaya-keycloak-sync-1 exited (0)`، دون «6/7» | `up --wait` يعدّ خروج الخدمة القصيرة `keycloak-sync` (بالرمز 0) فشلا، فيتوقف السكربت قبل روابط Keycloak والفحوص | 09 الحالي ينتظر الخدمات الدائمة وحدها ثم يشغّل `keycloak-sync`. على نسخة قديمة، الخطوتان 6 و7 وحدهما دون بناء: `{ sed -n '1,/^\[ "\${LAN/p' scripts/install/09-production-deploy.sh; sed -n '/^step "6\/7/,$p' scripts/install/09-production-deploy.sh; } \| sed 's\|\$(dirname "\$0")\|scripts/install\|' > /tmp/09-6-7.sh && bash /tmp/09-6-7.sh` |
| اختبار الدخان في «7/7» ينتهي بـ `check_streams` و `URLError: [Errno 111] Connection refused` | في الإنتاج لا يُنشر منفذ HLS لـ MediaMTX على الخادم (8888)، والاختبار يطرقه افتراضيا؛ ما قبله (البلاغ والرفع) نجح | 09 الحالي يمرّر `MEDIAMTX_HLS_URL=` فيُتجاوز فحص البث. يدويا: نفس الأمر مع `MEDIAMTX_HLS_URL=` |

### 11.5 فحوص بعد النشر

```bash
curl -fsS https://api.ehimaya.tn/health/ready                                   # 200 و "status": "ok"
curl -s -o /dev/null -w '%{http_code}\n' https://api.ehimaya.tn/docs           # 404 (الوثائق مخفية في الإنتاج)
curl -s -o /dev/null -w '%{http_code}\n' https://api.ehimaya.tn/metrics        # 404 من الخارج
curl -sI https://dashboard.ehimaya.tn/ | grep -iE 'strict-transport|content-security'
API_URL=https://api.ehimaya.tn TUS_URL=https://api.ehimaya.tn/api/v1/uploads/ NOTIFY_SIM_URL= MEDIAMTX_HLS_URL= \
  python3 infra/smoke/smoke_test.py
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml run --rm worker \
  python -m app.modules.knowledge.cli backfill --rebuild                        # فهرسة مكتبة الأحداث أول مرة
```

### 11.6 المراقبة

بالسكربت: `scripts/install/10-monitoring.sh`. يدويا:

```bash
mkdir -p infra/monitoring/secrets
grep '^METRICS_TOKEN=' .env | cut -d= -f2- > infra/monitoring/secrets/metrics_token
grep '^MEDIAMTX_API_PASSWORD=' .env | cut -d= -f2- > infra/monitoring/secrets/mediamtx_api_password
chmod 0400 infra/monitoring/secrets/*
sudo chown 65534:65534 infra/monitoring/secrets/*      # Prometheus يعمل بالمستخدم nobody داخل حاويته
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile monitoring up -d
```

التحقق: كل أهداف Prometheus بحالة `up` (الخدمات `prometheus` و `alertmanager` و `backup-metrics`):

```bash
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile monitoring exec -T prometheus \
  wget -qO- http://localhost:9090/api/v1/targets | python3 -c 'import json,sys; [print(t["labels"]["job"], t["health"], t["lastError"][:80]) for t in json.load(sys.stdin)["data"]["activeTargets"]]'
```

#### دعم تقني (القسم 11.6)

| العَرَض | السبب | الحل |
|---|---|---|
| أهداف `api` و `worker`: `unable to read authorization credentials`، و `mediamtx`: `unable to read basic auth password` | ملفا الأسرار 0400 يملكهما مستخدم الخادم، وPrometheus يعمل بالمستخدم `nobody` (65534) | `sudo chown 65534:65534 infra/monitoring/secrets/*` (تبقى 0400)، وبعد نصف دقيقة الأهداف `up`؛ السكربت 10 الحالي يفعل ذلك |
| السكربت 10 لا يُظهر `node-exporter` | الخدمة اسمها `backup-metrics` (مقاييس النسخ الاحتياطي فقط) | لا شيء: تُفحص بـ `ps backup-metrics` |

قواعد التنبيه في `infra/monitoring/alerts.yml` (منها `WalArchiveLag` و `BaseBackupMissing`)، ووجهة الإشعار في
`infra/monitoring/alertmanager.yml`.

#### 11.6.1 لوحات المراقبة Grafana (`docs/monitoring/grafana.md`)

Grafana في ملف `monitoring` نفسه، يقرأ Prometheus (وLoki إن شُغّل ملف `logs`)، ولوحاته العشر كرمز في
`infra/grafana/dashboards` (مجلدا `tech` و `ops`). يصل إليه الناس عبر Caddy على اسم خاص به، ويدخلون بحسابات المنظومة (Keycloak مع المصادقة
الثنائية)، ولا يُفتح أي منفذ جديد.

1. **DNS:** سجل `grafana.<النطاق>` يشير إلى الخادم، **تحت النطاق نفسه للوحة القيادة** (مثلا `dashboard.himaya.tn` و
   `grafana.himaya.tn`) حتى تبقى الجلسة داخل الإطار في اللوحة.
2. **`.env`:** ثلاثة أسطر (السكربت يكتبها إن غابت):

   ```bash
   GRAFANA_HOST=grafana.himaya.tn
   GRAFANA_OAUTH_SECRET=$(openssl rand -hex 32)
   GRAFANA_ADMIN_PASSWORD=$(openssl rand -hex 24)
   ```

3. **التشغيل:** `scripts/install/10-monitoring.sh`. يكتب `GRAFANA_PUBLIC_URL=https://$GRAFANA_HOST`، يشغّل
   `keycloak-sync` (ينشئ العميل `ehimaya-grafana`)، يعيد بناء اللوحة (سياسة CSP تسمح بإطار Grafana)، ويشغّل الملف.
4. **التحقق:** افتح `https://grafana.<النطاق>`: يحوّلك إلى صفحة دخول المنظومة، ثم مجلدان: «ء-حماية · تقني» (سبع لوحات)
   و«ء-حماية · العمليات واللجان» (ثلاث). الخدمة `grafana-init` تضبط من يفتح كل مجلد ثم تتوقف:
   `$DC --profile monitoring logs grafana-init` يقول `ehimaya-tech in place` و `ehimaya-ops in place`. في اللوحة: «سجلات
   المنظومة» ← تبويب «لوحات المراقبة»، و«لوحة القيادة» (حوصلة اللجنة حسب الولاية والعمليات) و«قاعة العمليات».

من يرى ماذا: مدير النظام (Admin في Grafana) يرى كل اللوحات؛ مسؤول الأمن (Editor) شاشة مدير النظام في الخدمات والحسابات
والدخول والتنبيهات، ولوحة الهوية؛ الوالي حوصلة اللجنة الجهوية لولايته والعمليات؛ الوزير حوصلة اللجنة الوطنية؛ القاعات
لوحة العمليات بولاياتها، ولا لوحة تقنية لهم. مدير النظام يحجب أي لوحة أو إحصائية لدور أو حساب أو ولاية من صفحة
الصلاحيات («محتويات لوحات Grafana»). يحجب مدير النظام أيّا من الأماكن الثلاثة من صفحة الصلاحيات (الفكرة «لوحات
المراقبة Grafana»)، فيُرفض الدخول إلى Grafana نفسه لمن لم يبق له أي مكان. حساب `admin` المحلي لـ Grafana للطوارئ فقط
(نموذج الدخول بكلمة السر مغلق، و basic auth لا يقبله Caddy من الخارج: يخدم `grafana-init` داخل الشبكة فقط).

**التحصين (2026-12-08، `docs/monitoring/grafana.md` §8):** Grafana لا يتصل بأي جهة خارج الخادم: لا إحصاءات استعمال، ولا
فحص تحديثات له ولإضافاته، ولا أخبار، ولا Gravatar، ولا Grafana Cloud (اللقطات الخارجية ومساعد الترحيل)، ولا كتالوج
إضافات ولا تنزيل ولا تثبيت ولا تحديث آلي لها، ولا لوحات عامة (كل عرض يمرّ بدخول Keycloak)؛ و CSP تمنع المتصفح من
الاتصال بـ grafana.com. Grafana و Prometheus داخليان: Prometheus بلا منفذ منشور، و Grafana عبر Caddy الداخلي وحده،
من الشبكات الخاصة (`GRAFANA_ALLOW`، مبدئيا `private_ranges`)، ولا يُفتح أبدا من خادم DMZ (`DMZ_PROXY_IP`، 403)، واسمه
ليس في بوابة DMZ (§20). `18-dmz-edge.sh check` يتحقق من الأمرين. صورهما مثبّتة بالبصمة، وتُحفظ في المرآة المحلية (§13.5).

**الشاشات الحائطية:** متصفح الشاشة يفتح `https://grafana.<النطاق>/d/ehimaya-operations?kiosk` بعد الدخول مرة بحساب
المنظومة. الخلفية النهارية بإضافة `&theme=light`، والداكنة `&theme=dark`.

**Grafana المكتب القائم:** نفس ملفات `infra/grafana/dashboards/*.json` تُستورد فيه (Dashboards ← New ← Import)، ويختار
عند الاستيراد مصدر Prometheus الذي يجمع مقاييس المنظومة (متغير `datasource`).

#### دعم تقني

- **الإطار في اللوحة يعرض صفحة دخول فارغة أو «refused to connect»:** صفحة دخول Keycloak لا تُعرض داخل إطار (حماية).
  اضغط «الدخول إلى Grafana» فوق الإطار مرة واحدة، ثم ارجع: يعيد الإطار التحميل بجلستك.
- **«Login failed: user not found / no role»:** حساب بلا أي مكان من الثلاثة (أو حجبه مدير النظام). تحقق من دور الحساب ومن
  صفحة الصلاحيات (الفكرة «لوحات المراقبة Grafana»).
- **لوحة لجنة أو قاعة تقول «محجوب أو لا معطى» في كل خاناتها:** الإذن يُنشر بعد أول دخول بنحو 30 ثانية (الحلقة
  `statistics`)؛ أعد التحميل. إن بقي: الحلقة موقوفة (صفحة الصلاحيات، الفكرة «لوحات المراقبة Grafana») أو الإحصائية
  محجوبة عن الحساب («محتويات لوحات Grafana»).
- **`grafana-init` يتوقف بـ `folder ehimaya-tech not provisioned`:** Grafana لم يقرأ `provisioning/dashboards`؛ تحقق من
  تركيب `infra/grafana/dashboards` في الحاوية ثم `$DC --profile monitoring up -d grafana grafana-init`.
- **`keycloak-sync` يقول `GRAFANA_OAUTH_SECRET must be at least 16`:** أعد توليده بـ `openssl rand -hex 32` في `.env` ثم
  `docker compose ... up -d keycloak-sync grafana`.
- **لوحة «الخادم والحاويات» دون حاويات:** cAdvisor يقرأ `/sys` و `/var/lib/docker`؛ تحقّق من
  `docker compose ... logs cadvisor`. على Docker بـ cgroup v2 يكفي التركيب الموجود.

### 11.7 السجلات وسجل التغييرات (`docs/phase-h/design-h5.md`)

```bash
grep -q '^LOKI_URL=' .env || echo 'LOKI_URL=http://loki:3100' >> .env
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile monitoring --profile logs up -d --build
```

بعد `git pull` يلزم `--build` دائما (§0.2 السطر 15): صور المشروع (postgres، اللوحة، api) تُبنى من المستودع، و `up -d` وحده
يعيد إنشاء الحاويات بالصورة القديمة مع إعدادات جديدة.
- **صفحة `/login` فارغة (شعار Grafana فقط)، وفي وحدة تحكم المتصفح `ERR_HTTP2_PING_FAILED` على ملف `.css`، والحاسوب يمر عبر VPN** (`Test-NetConnection` يذكر واجهة الـ VPN): الملفات الكبيرة تضيع في الـ VPN (حجم الحزمة MTU)، والخادم سليم (`curl --resolve <الاسم>:443:127.0.0.1 ...` يجيب 200 في أجزاء من الثانية). من PowerShell بصفة المسؤول: `netsh interface ipv4 set subinterface "<واجهة الـ VPN>" mtu=1350 store=active` (يزول بإعادة التشغيل)، أو من شبكة المكتب مباشرة؛ دائما: يضبط مسؤول الـ VPN MSS/MTU.
- **«Login failed: IdP did not return a role attribute»، وفي سجل api `404` على `/api/v1/monitoring/grafana-user`:** صورة api قديمة (بُنيت قبل لوحات Grafana). `... build api worker` ثم `... up -d api worker`؛ السكربت 10 الحالي يبنيها.
- **سجل grafana: `too many consecutive incorrect login attempts` لطلبات `/api/folders/ehimaya-tech`:** Grafana أُقلع قبل أن تُكتب `GRAFANA_ADMIN_PASSWORD` في `.env` فحفظ كلمة المرور الافتراضية، و `grafana-init` يُرفض. السكربت 10 الحالي يضبطها على قيمة `.env` في كل تشغيل؛ يدويا: `... --profile monitoring exec -T grafana grafana cli admin reset-admin-password "$(grep '^GRAFANA_ADMIN_PASSWORD=' .env | cut -d= -f2-)"`، ثم بعد 5 دقائق (رفع الحجب) `... --profile monitoring up -d --force-recreate grafana-init`.

#### دعم تقني (القسم 11.7)

| العَرَض | السبب | الحل |
|---|---|---|
| بعد `git pull` ثم `up -d`: `postgres` و `backup` في حالة `restarting`، و api و keycloak و caddy لا تُقلع؛ في سجل postgres ملف `ehimaya_hba.conf` غير موجود | الإعداد الجديد يقرأ ملفا يُنسخ إلى صورة postgres عند بنائها، والصورة لم تُبنَ من جديد | `... build postgres` ثم `... up -d --wait postgres` (حتى `healthy`)، ثم `scripts/install/10-monitoring.sh` (الإصدار الحالي يبني قبل مزامنة Keycloak)، أو `... up -d --build`؛ البيانات في الحجم سليمة، ولا `down -v` |
| `[+] up 1/12` لا يتحرك دقائق بعد التحديث | تنزيل صور جديدة كبيرة (opensearch، seaweedfs، grafana)؛ العدّاد يتقدم حين تكتمل الصورة | جلسة ثانية: `docker system df` (حجم Images يكبر) و `df -h /data`؛ نافذة Windows عنوانها «Select»: Esc |

Loki يحفظ سجلات كل الحاويات 30 يوما على الشبكة الداخلية فقط (لا منفذ منشور)، وAlloy يقرؤها عبر مقبس Docker للقراءة
فقط. نافذة «سجلات المنظومة» في اللوحة لمدير النظام ومسؤول الأمن الوطنيين؛ دون `LOKI_URL` تقول النافذة إن الجمع غير
مشغّل. سجل التغييرات (`audit.change`) لا يحتاج إعدادا: ينشئه الترحيل 0097. التحديث بعد ذلك بإصدار موقّع:
`scripts/deploy.sh vX.Y.Z` (`docs/cicd.md`).

## 12. الهاتف والرسائل القصيرة والإشعارات

كل قناة اختيارية: دون إعداداتها تُسجَّل عمليات الإرسال «متجاوزة» وتواصل القنوات الأخرى عملها.

| القناة | ما يلزم | الإعدادات في `.env` | المرجع |
|---|---|---|---|
| الرسائل القصيرة الصادرة | عقد مع مزود تونسي | `SMS_HTTP_URL`، `SMS_HTTP_TOKEN`، `SMS_SENDER` | `docs/api/notify-sim.md` |
| الرسائل الواردة (البلاغ بالـ SMS) | المزود يرسل إلى `https://API_HOST/internal/sms/inbound` | `SMS_INBOUND_SECRET` (يُسلَّم للمزود) | `docs/deploy-production.md` §9 |
| إشعارات الدفع | مشروع Firebase وحساب خدمة | `FCM_SERVICE_ACCOUNT` (base64)، وفي بناء التطبيق `FIREBASE_*` | `docs/api/notify-sim.md` |
| البريد | خادم SMTP | `SMTP_HOST`، `SMTP_USERNAME`، `SMTP_PASSWORD` | — |
| الخط الهاتفي 8000 | خط SIP من المشغّل (Tunisie Telecom أو Ooredoo أو Orange) | `TELEPHONY_TRUNK_*`، ثم `TELEPHONY_TRUNK_ENABLED=true` | `docs/telephony.md` |

قيود تنظيمية قائمة:

- تسجيل المكالمات معطّل افتراضيا (`TELEPHONY_RECORDING_ENABLED=false`) إلى أن يُصرَّح بالمعالجة لدى الهيئة الوطنية لحماية
  المعطيات الشخصية.
- التحويل إلى 198 معطّل (`TELEPHONY_TRANSFER_198_ENABLED=false`) إلى حين توقيع الاتفاقية مع المشغّل والحماية المدنية.
- أرقام النجدة في التطبيق تبقى دائما مكالمة عادية عبر شريحة الهاتف.
- تفريغ المكالمات (مكالمات 198) معطّل (`TELEPHONY_LIVE_TRANSCRIPTION=false`) إلى أن توافق الحماية المدنية على تسجيل
  المكالمات وتفريغها مع إعلام المتصل. عند التفعيل: `TELEPHONY_LIVE_TRANSCRIPTION=true` في `.env` ثم إعادة تشغيل `worker`
  (المنفذ الداخلي `worker:40100`، لا يُفتح في الجدار الناري)، وتُبنى صورة `telephony` من جديد مرة واحدة (الوحدة `chan_rtp`).
  الهاتف القار: محوّل السماعة أو علبة الخط التناظري بـ USB على حاسوب العون، ولوحة القيادة عبر HTTPS (إذن الميكروفون).
  التفصيل في `docs/telephony.md` §3.1.

### 12.1 الخرائط دون إنترنت (المرحلة M)

الخرائط تعمل افتراضيا بمصادر عامة على الإنترنت (OpenStreetMap و EOX و CARTO). ليعمل كل شيء داخل شبكة الديوان دون أي طلب
خارجي، يُجهَّز الخادم المحلي للخرائط مرة واحدة كما في [`docs/offline-maps.md`](offline-maps.md):

1. على جهاز متصل بالإنترنت: `docker compose -f infra/compose.yml --profile maps-prepare run --rm maps-tiles`، ثم
   `maps-fonts`، ثم `maps-satellite` (أو `maps-satellite-import` لصور المكتب).
2. نقل `infra/maps/data/` إلى الخادم، ثم `docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile maps up -d`.
3. في `.env`: `MAP_STYLE_URL` للوحة والبوابة، و`BASEMAP_OPEN_TILES` و`BASEMAP_LABEL_TILES` للقمر الصناعي،
   و`ROUTING_OSM_URL=file:///sources/tunisia.osm.pbf` للملاحة، و`MAP_TILE_URL` عند بناء التطبيق.

## 13. النسخ الاحتياطي والاستعادة والترقية

### 13.1 النسخ الاحتياطي

يعمل آليا في الإنتاج (`docs/runbooks/backup-restore.md`): أرشفة WAL كل دقيقة على الأكثر، ونسخة قاعدية كل ليلة في
`BACKUP_HOUR`، مع الاحتفاظ بـ `BACKUP_KEEP` نسخ. الهدف: خسارة 5 دقائق على الأكثر (RPO)، والعودة في ساعة (RTO).

```dotenv
BACKUP_HOUR=01               # بتوقيت UTC
BACKUP_KEEP=7
BACKUP_REMOTE=               # موقع ثان عبر rclone (remote:path)، مشفر
```

إضافة إلى ذلك احفظ خارج الخادم: ملف `.env`، والأسرار الثلاثة في القسم 6.1، ونسخة من قاعدة Keycloak.

### 13.2 التحقق اليومي وتمرين الاستعادة

- يوميا (دقيقتان): لا تنبيه `WalArchiveLag` أو `BaseBackupMissing`، وسجل `backup` يذكر نسخة الليلة.
- كل ثلاثة أشهر (30 دقيقة): `sh infra/backup/drill.sh` على جهاز به PostgreSQL 16 و PostGIS و pgvector، ويجب أن ينتهي
  بـ `DRILL PASSED`، ثم استعادة نسخة حقيقية على خادم تجريبي حسب الدليل.

#### دعم تقني (القسم 13.1)

- **`11-backup-check.sh check` يُظهر `cannot create /metrics/.ehimaya_backup.prom.N: Permission denied` بعد كل سطر `daemon:`**
  (كل دقيقة): الحاوية `backup` تتوقف وتعيد التشغيل قبل أي نسخة. المجلدان `/metrics` و `/archive` في المجلدين
  (volumes) `backupmetrics` و `pgarchive` ملك root، والحاوية تعمل بالمستعمل postgres (خادم ركّب قبل 2026-12-08؛ الصورة
  الحالية تنشئهما بالمالك الصحيح). الحل مرة واحدة، ثم نسخة يدوية تنتهي بـ `base backup ... done`:

  ```bash
  $DC run --rm --no-deps --user root --entrypoint sh backup -c 'chown -R postgres:postgres /metrics /archive && ls -ld /metrics /archive'
  $DC restart backup
  $DC exec -T backup sh /backup/backup.sh once
  ```

- **القرص `/data` يمتلئ (`No space left on device` في سجل postgres) و `/archive/wal` يكبر حوالي 23G في اليوم**: كل ملف WAL
  16 ميغا، و `archive_timeout=60` يغلق ملفا كل دقيقة. منذ 2026-12-08 تُضغط الملفات في الأرشيف (`<segment>.gz`، عشرات
  الكيلوبايت بدل 16 ميغا). على خادم أقدم: `git pull --ff-only` ثم `$DC build postgres && $DC up -d postgres backup`.
  إن امتلأ القرص قبل أي نسخة قاعدية كاملة فأرشيف WAL بلا فائدة: احذفه وحده (لا تلمس `pg_wal` داخل القاعدة) ثم نسخة جديدة:

  ```bash
  docker builder prune -f
  $DC run --rm --no-deps --entrypoint sh backup -c 'find /archive/wal -mindepth 1 -delete; rm -rf /archive/base/.20*'
  $DC exec -T backup sh /backup/backup.sh once
  ```

### 13.3 الترقية

```bash
cd /opt/ehimaya && git pull
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml build
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml run --rm migrate
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml up -d --wait
```

الرجوع إلى إصدار سابق: `git checkout <وسم>` ثم البناء والتشغيل؛ والترحيلات قابلة للتراجع
(`run --rm migrate alembic downgrade <revision>`)، لكن جرّب ذلك على نسخة قبل الإنتاج. عند حادث: `docs/runbooks/incident-response.md`.

#### دعم تقني: التحيين قبل النشر في الإنتاج

`12-upgrade.sh` والأوامر أعلاه لخادم منشور (القسم 11): تستعمل `compose.prod.yml` وتفحص العنوان العام. قبل النشر:

```bash
cd /opt/ehimaya
git pull --ff-only                                  # يرفض إن وُجدت تعديلات محلية على الخادم
docker compose --env-file .env -f infra/compose.yml up -d --build     # migrate يطبّق الترحيلات الجديدة قبل api
python3 infra/smoke/smoke_test.py
```

لا يُعدَّل أي ملف على الخادم مباشرة (إلا `.env`): كل تعديل عبر GitHub ثم `git pull`. والتحيين يجلب ما دُمج في `main`
فقط؛ وبعد التجربة يأخذ الخادم وسما معتمدا (`REF=v1.x.y`) بدل آخر `main`.

### 13.4 نقل المنظومة وأدوات الذكاء الاصطناعي إلى بيئة أخرى

طلب يامن (2026-11-15). تنقل المنظومة كاملة، بنماذجها وبما تعلّمته، إلى خادم آخر، ولو كان خادما معزولا عن الإنترنت.

**ما يُنقل وما لا يُنقل:**

| العنصر | أين هو | يُنقل؟ |
|---|---|---|
| الشيفرة وملفات Docker ونموذج الحريق والدخان المدرَّب للمشروع | المستودع (`services/vision/models/weights/`) | نعم |
| `.env` والأسرار الثلاثة (القسم 6.1) | خارج GitHub، عندك | نعم، ويُحفظ يدويا |
| قاعدة البيانات، ومعها Keycloak وعيّنات التعلّم الذاتي والنسخ المدرَّبة (`ai.learning_sample` و`ai.learning_model`) | مجلد Docker `ehimaya_pgdata` | نعم |
| الصور والفيديو والتسجيلات، ومنها صور تدريب الحرائق | `ehimaya_s3data` | نعم |
| نماذج الصوت والترجمة والبحث الدلالي | `ehimaya_aimodels` | نعم، أو تُنزَّل من جديد إن وُجد إنترنت |
| النموذج اللغوي (Qwen3) | `ehimaya_ollamadata` | نعم، أو يُنزَّل من جديد |
| نماذج الرؤية (الحريق والأشخاص) | `ehimaya_visionmodels` | نعم، أو تُثبَّت من جديد |
| الخرائط دون إنترنت | `infra/maps/data/` | نعم إن كانت مجهَّزة (القسم 12.1) |
| شبكة الطرقات والتضاريس وفهارس البحث | `ehimaya_routingdata` و`ehimaya_terrain` و`ehimaya_opensearch-data` | لا، تُبنى من جديد بأوامرها |
| الطوابير والذاكرة المؤقتة | `ehimaya_natsdata` و`ehimaya_valkeydata` | لا |
| مجلدات العمل للتدريب على جهاز التطوير (`E-HIMAYA-data` و`E-HIMAYA-sar` وما شابه) | جهاز التطوير | لا للتشغيل؛ تُحفظ أرشيفا لمن يريد إعادة التدريب دون تنزيل المجموعات من جديد |

**على الجهاز القديم:**

```bash
cd /opt/ehimaya
C="docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile ai --profile vision"
# أضف إلى C كل ملف --profile آخر تشغّله (monitoring، maps، search ...) حتى تُحفظ صوره أيضا
mkdir -p ~/ehimaya-move && OUT=~/ehimaya-move

# 1. الشيفرة في ملف واحد (يعمل دون GitHub)، و .env
git bundle create $OUT/ehimaya.bundle --all
cp .env $OUT/ && chmod 600 $OUT/.env

# 2. الصور (للخادم المعزول فقط): كل صور المنظومة في ملف واحد
$C build
docker pull alpine:3.20
docker save $($C config --images | sed 's/@sha256:.*//' | sort -u) alpine:3.20 -o $OUT/ehimaya-images.tar

# 3. البيانات: أوقف المنظومة أولا حتى تُنسخ القاعدة سليمة
$C stop
for v in pgdata s3data aimodels ollamadata visionmodels; do
  docker run --rm -v ehimaya_$v:/v:ro -v $OUT:/out alpine:3.20 tar czf /out/$v.tgz -C /v .
done
$C start
```

انسخ المجلد `~/ehimaya-move` كاملا (وكذلك `infra/maps/data/` إن وُجد) إلى قرص خارجي. فيه نسخة كاملة من القاعدة
والأسرار، فيبقى القرص مشفَّرا ومحفوظا كما تُحفظ النسخ الاحتياطية.

**على الجهاز الجديد:**

1. ثبّت Ubuntu وDocker كما في الأقسام 2 إلى 5، والقسم 10 إن كان فيه بطاقة NVIDIA.
2. استرجع الشيفرة والإعدادات:

   ```bash
   sudo mkdir -p /opt/ehimaya && sudo chown $USER: /opt/ehimaya
   git clone ~/ehimaya-move/ehimaya.bundle /opt/ehimaya && cd /opt/ehimaya
   cp ~/ehimaya-move/.env . && chmod 600 .env
   ```

   غيّر في `.env` أسماء النطاق والعناوين إن تغيّرت (القسم 11.2)، واترك كلمات المرور والأسرار كما هي، فالقاعدة المنقولة
   مشفَّرة بها.
3. للخادم المعزول: `docker load -i ~/ehimaya-move/ehimaya-images.tar`.
4. أعد البيانات إلى مجلداتها قبل أول تشغيل:

   ```bash
   for v in pgdata s3data aimodels ollamadata visionmodels; do
     docker volume create ehimaya_$v
     docker run --rm -v ehimaya_$v:/v -v ~/ehimaya-move:/in:ro alpine:3.20 tar xzf /in/$v.tgz -C /v
   done
   ```

5. شغّل بالملفات نفسها التي كانت على الجهاز القديم:

   ```bash
   docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile ai --profile vision up -d --wait
   ```

   خدمتا `ai-models` و`vision-models` تجدان النماذج مثبَّتة فتتجاوزان التنزيل بعد التحقق من بصمتها. اترك
   `AI_MODEL_PROFILE` كما كان، وإلا طُلبت نماذج أخرى غير موجودة.
6. أعد بناء ما لم يُنقل: الطرقات والتضاريس (القسم 9)، وفهارس البحث بالأمر نفسه الذي في القسم 11.5
   (`run --rm worker python -m app.modules.knowledge.cli backfill --rebuild`). شهادات HTTPS يطلبها Caddy من جديد بنفسه.

**التحقق بعد النقل:**

- `docker compose ... ps`: كل الخدمات `healthy`، ومنها `ollama` و`ai` و`vision`.
- `SELECT audit.verify_chain();` يُرجع NULL، أي أن سجل التدقيق سليم.
- صفحة بطاقات النماذج تذكر نموذج الحريق 3.0.0 ونموذج الأشخاص، ومركز التدريب (`/settings/ai/learning`) يعرض النسخ
  `current` وأرقامها كما كانت.
- أرسل صورة حريق من بلاغ تجريبي [SIM]: يجب أن يظهر الكشف.

ملاحظة: نسخ مجلد القاعدة بهذه الطريقة يتطلب نفس إصدار PostgreSQL على الجهازين، وهذا مضمون لأن الصورة نفسها
(`ehimaya/postgres:17-postgis-pgvector`) تُبنى من المستودع نفسه أو تُنقل في ملف الصور.
النسخ الاحتياطي الدوري (القسم 13.1) يبقى الطريق للاستعادة بعد عطل، وهذا القسم للنقل المخطَّط فقط.

### 13.5 مرآة الصور المحلية: إعادة التثبيت والتحديث دون إنترنت

طلب يامن (2026-12-08). كل صورة جاهزة في `infra/compose*.yml` مثبّتة بإصدارها وبصمتها (`name:tag@sha256:...`)، فلا
تتغيّر من تلقاء نفسها. المرآة تحفظ نسخة منها على الخادم نفسه، فيعيد Docker تنزيلها منها والإنترنت مقطوع (إعادة إنشاء
حاوية، صورة حُذفت، إعادة تثبيت الملف `monitoring`).

**كيف تعمل:** حاوية `ehimaya-mirror` (صورة `registry:3` مثبّتة بالبصمة) على `127.0.0.1:5000` وحده، في وضع «سحب عبر
ذاكرة» لـ Docker Hub دون انتهاء (`REGISTRY_PROXY_TTL=0`)، ومعطياتها في الحجم `ehimaya-mirror` (على قرص البيانات مع
`/var/lib/docker`). Docker يسألها أولا (`registry-mirrors` في `/etc/docker/daemon.json`)، ويرجع إلى Docker Hub إن لم
تجب. أسماء الصور في ملفات compose لا تتغيّر.

```bash
scripts/install/19-image-mirror.sh setup    # المرآة، و registry-mirrors (يسأل قبل إعادة تشغيل Docker)
scripts/install/19-image-mirror.sh warm     # يملؤها بكل الصور المثبّتة (أول مرة: عدة GB، منها Ollama إن وُجد)
scripts/install/19-image-mirror.sh check    # والإنترنت مقطوع: «N images, 0 missing»
```

**«والإنترنت مقطوع» دون نزع الكابل:** قاعدتان مؤقتتان تمنعان الخادم والحاويات من الخروج على 80 و 443، وجلسة SSH
والمرآة المحلية تبقيان (تزولان أيضا عند إعادة تشغيل الخادم):

```bash
sudo iptables -I OUTPUT -p tcp -m multiport --dports 80,443 -j REJECT
sudo iptables -I DOCKER-USER -p tcp -m multiport --dports 80,443 -j REJECT
curl -sS -m 5 https://registry-1.docker.io/v2/ ; echo          # خطأ (Connection refused): مقطوع فعلا
scripts/install/19-image-mirror.sh check                         # «N images, 0 missing»
IMG=$(python3 scripts/install/image-mirror.py list | grep '^python:')
docker image rm "$IMG" ; docker pull "$IMG"                      # اختياري: «Downloaded newer image» من المرآة
sudo iptables -D OUTPUT -p tcp -m multiport --dports 80,443 -j REJECT        # إعادة الإنترنت
sudo iptables -D DOCKER-USER -p tcp -m multiport --dports 80,443 -j REJECT
```

`warm` يقرأ عبر المرآة كل طبقات منصة الخادم، لأن `docker pull` وحده يتخطى الطبقات الموجودة فلا تحفظها المرآة.
القائمة نفسها: `python3 scripts/install/image-mirror.py list`. **بعد كل ترقية** تغيّر صورة (13.3، أو دمج تحديث
Dependabot): `warm` من جديد والإنترنت متاح (أو أسماء Docker Hub مفتوحة مؤقتا في الجدار، §20.8).

**ما لا تحمله المرآة:** الصور خارج Docker Hub (cAdvisor على `gcr.io`، وأدوات الخرائط والطرقات على `ghcr.io`) تبقى على
الخادم كما نُزّلت (لا `docker image prune -a`)، وصور المشروع (`ehimaya/*`) تُبنى من المستودع وبناؤها يحتاج حزم Python و npm
من الإنترنت. لخادم آخر معزول: ملف الصور (13.4).

#### دعم تقني (القسم 13.5)

| العَرَض | السبب | الحل |
|---|---|---|
| `check`: `✖ ... HTTP Error 404` أو `Connection refused` على صورة | المرآة لم تُملأ بعد ترقية، أو مملوءة قبل تغيير الصورة | `warm` والإنترنت متاح، ثم `check` (الحالة 19.3.7) |
| `setup`: `dockerd يرفض الإعداد المدمج` | `daemon.json` يحمل مفتاحا يرفضه هذا الإصدار من Docker | صحّحه يدويا (`sudo dockerd --validate --config-file /etc/docker/daemon.json`) ثم أعد `setup`؛ الملف الأصلي لم يُمسّ |

## 14. بناء تطبيق الهاتف للتوزيع

يحتاج جهاز البناء أدوات القسم 15.3. الإصدار الحالي 0.9.0 (البناء 8).

### 14.1 مفتاح التوقيع (مرة واحدة، يُحفظ إلى الأبد)

```bash
keytool -genkeypair -v -keystore ~/ehimaya-release.jks -keyalg RSA -keysize 4096 -validity 10000 -alias ehimaya
cat > apps/mobile/android/key.properties <<'EOF'
storeFile=/home/<user>/ehimaya-release.jks
storePassword=<كلمة المرور>
keyAlias=ehimaya
keyPassword=<كلمة المرور>
EOF
```

`key.properties` والمفتاح لا يُحفظان في المستودع. ضياع المفتاح يمنع تحديث التطبيق المثبت عند المواطنين.

### 14.2 البناء بعناوين الخادم

```bash
cd apps/mobile && flutter pub get
flutter build apk --release --flavor citizen \
  --dart-define=API_BASE_URL=https://api.ehimaya.tn \
  --dart-define=TUS_URL=https://api.ehimaya.tn/api/v1/uploads/ \
  --dart-define=OIDC_ISSUER=https://auth.ehimaya.tn/realms/ehimaya-public \
  --dart-define=SMS_REPORT_NUMBER=<رقم البلاغ بالرسائل> \
  --dart-define=FIREBASE_API_KEY=... --dart-define=FIREBASE_APP_ID=... \
  --dart-define=FIREBASE_MESSAGING_SENDER_ID=... --dart-define=FIREBASE_PROJECT_ID=...
# الملف: build/app/outputs/flutter-apk/app-citizen-release.apk
flutter build appbundle --release --flavor citizen ...   # للنشر في Google Play (نفس المعاملات)
```

لا تمرّر `PUSH_SIMULATOR_URL` في بناء التوزيع (هو محاكي **[SIM]**). للتجربة الميدانية يوزَّع ملف APK على هواتف المشاركين،
أو عبر مسار الاختبار الداخلي في Google Play.

**تطبيق التدخل الميداني (P4a)** يُبنى من نفس المشروع بنقطة دخوله، ويوزَّع على قادة الفرق ومفقّدي الوقاية (منذ P4c). منذ P4d هو
تطبيق مستقل على أندرويد (النكهة `staff`، المعرّف `tn.ehimaya.staff`، الاسم «ء-حماية التدخل الميداني») يُثبَّت بجانب تطبيق المواطن:

```bash
flutter build apk --release --flavor staff -t lib/main_staff.dart \
  --dart-define=API_BASE_URL=https://api.ehimaya.tn \
  --dart-define=STAFF_OIDC_ISSUER=https://auth.ehimaya.tn/realms/ehimaya-staff \
  --dart-define=STAFF_ROOM_PHONE=198 \
  --dart-define=STAFF_SMS_NUMBER=<رقم بوابة الرسائل> \
  --dart-define=FIREBASE_API_KEY=... --dart-define=FIREBASE_APP_ID=<معرّف تطبيق التدخل الميداني في Firebase> \
  --dart-define=FIREBASE_MESSAGING_SENDER_ID=... --dart-define=FIREBASE_PROJECT_ID=...
# الملف: build/app/outputs/flutter-apk/app-staff-release.apk
```

منذ P4d: `STAFF_SMS_NUMBER` رقم بوابة الرسائل نفسها (إن تُرك فارغًا يُستعمل `SMS_REPORT_NUMBER`، وإن غاب الاثنان يختفي زر
«أرسل برسالة قصيرة»). يُسجَّل تطبيق التدخل الميداني في مشروع Firebase نفسه كتطبيق أندرويد ثانٍ بالمعرّف `tn.ehimaya.staff`، ويُمرَّر
`FIREBASE_APP_ID` الخاص به. يطلب التطبيق إذن «الإشعارات بملء الشاشة» لتظهر المهمة على شاشة القفل، ويتابع موقع المركبة أثناء
المهمة فقط بخدمة أمامية ظاهرة. تحتفظ قاعدة البيانات بمواقع المركبات `RETENTION_CREW_POSITION_DAYS` يومًا (30 افتراضيًا).

**تطبيق «ء-حماية شريك» (PTN-V)** نسخة ثالثة من نفس المشروع (النكهة `partners`، المعرّف `tn.ehimaya.partners`) لأعضاء الجهات
الشريكة، بنفس الحساب والدخول ومسارات `/body`:

```bash
flutter build apk --release --flavor partners -t lib/main_partners.dart \
  --dart-define=API_BASE_URL=https://api.ehimaya.tn \
  --dart-define=STAFF_OIDC_ISSUER=https://auth.ehimaya.tn/realms/ehimaya-staff \
  --dart-define=STAFF_SMS_NUMBER=<رقم بوابة الرسائل> \
  --dart-define=FIREBASE_API_KEY=... --dart-define=FIREBASE_APP_ID=<معرّف تطبيق الشريك في Firebase> \
  --dart-define=FIREBASE_MESSAGING_SENDER_ID=<رقم مشروع Firebase> --dart-define=FIREBASE_PROJECT_ID=...
# الملف: build/app/outputs/flutter-apk/app-partners-release.apk
```

يُسجَّل تطبيق الشريك في مشروع Firebase نفسه كتطبيق أندرويد ثالث بالمعرّف `tn.ehimaya.partners` (وحدة تحكم Firebase ← إعدادات
المشروع ← «إضافة تطبيق» ← Android)، فيظهر له `FIREBASE_APP_ID` خاص به بصيغة `1:<رقم المشروع>:android:<رمز>`؛ أما رقم
المشروع (`FIREBASE_MESSAGING_SENDER_ID`) و`FIREBASE_API_KEY` و`FIREBASE_PROJECT_ID` فهي نفسها للتطبيقات الثلاثة. لا حاجة إلى
ملف `google-services.json`: القيم تُمرَّر عند البناء، ولا تُكتب في المستودع. `STAFF_SMS_NUMBER` يُظهر الرد برموز SMS القصيرة
(EH4) عند انقطاع الإنترنت. يُوقَّع بنفس مفتاح الإصدار (`android/key.properties`، خارج المستودع).

**للعرض قبل فتح 198 للرسائل:** هاتف أندرويد بشريحة يقوم مقام بوابة الرسائل، بالخطوات في
[sms-phone-gateway.md](sms-phone-gateway.md)، ويُبنى التطبيقان برقم شريحته.

`STAFF_ROOM_PHONE` (منذ P4b) هو رقم القاعة الذي يطلبه زر «اتصال بالقاعة» في شاشة المهمة، والقيمة الافتراضية 198.
يحتاج التطبيق إذنَي الكاميرا والميكروفون للصور والملاحظات الصوتية من الميدان (مصرَّح بهما من قبل في تطبيق المواطن).

يدخل القائد بالرمز الظاهر على الهاتف من صفحة Keycloak (كلمة السر والرمز الثاني)، ثم يختار رمز PIN. يمنح مسؤول الحسابات
الجهوي الدور `team_leader`، ويسحب الهاتف عند ضياعه من صفحة «فرق المناوبة» في اللوحة (مسح عن بعد).

منذ P4c يدخل المفقّد (الدور `org_auditor` بولاية محدّدة) التطبيق نفسه بالطريقة نفسها، فيرى «زيارات الوقاية» مباشرة؛ من له
الدوران يرى المناوبة وزرا إلى الزيارات. الزيارات المنزّلة ومسوداتها وصورها تُحفظ في مجلد التطبيق الخاص مشفّرة
(AES-256-GCM بمفتاح في مخزن الهاتف الآمن)، وتُمحى مع المسح عن بعد أو الخروج. المفقّد على المستوى الوطني (دون ولاية)
لا يسجّل هاتفا في هذه المرحلة.

### 14.4 البناء على GitHub دون أدوات، والتنزيل والتثبيت على الهاتف

الطريقة الموصى بها (منذ 2026-12-07): التطبيقات الثلاثة تُبنى على خوادم GitHub بسير العمل `.github/workflows/apk.yml`،
فلا حاجة إلى Flutter ولا Android SDK ولا Java على أي حاسوب.

| التطبيق | المعرّف (اسم الحزمة) | الاسم تحت الأيقونة (عربي · فرنسي) |
|---|---|---|
| المواطن | `tn.ehimaya.citoyen` | ء-حماية مواطن · e-Himaya Citoyen |
| التدخل الميداني (مع التفقّد) | `tn.ehimaya.staff` | ء-حماية التدخل الميداني · e-Himaya Intervention |
| الشريك | `tn.ehimaya.partners` | ء-حماية شريك · e-Himaya Partenaire |

**1. Firebase (مرة واحدة):** في المشروع، إعدادات المشروع ← «Général» ← «Ajouter une application» ← Android، يُسجَّل كل معرّف
من الجدول بحرفه (اسم «Pseudo» حر، ولا حاجة إلى `google-services.json` ولا إلى بصمة SHA للإشعارات). لكل تطبيق App ID بصيغة
`1:<رقم المشروع>:android:<رمز>`. مفتاح API (يبدأ بـ `AIza`) في سطر «Clé API Web» من الصفحة نفسها، أو في Google Cloud ←
«Identifiants» ← «Android key (auto created by Firebase)».

**2. أسرار المستودع (مرة واحدة):** GitHub ← Settings ← Secrets and variables ← Actions ← «New repository secret»:

| Name | القيمة |
|---|---|
| `FIREBASE_APP_ID` | App ID تطبيق المواطن |
| `FIREBASE_STAFF_APP_ID` | App ID تطبيق التدخل الميداني |
| `FIREBASE_PARTNERS_APP_ID` | App ID تطبيق الشريك |
| `FIREBASE_MESSAGING_SENDER_ID` | رقم مشروع Firebase |
| `FIREBASE_PROJECT_ID` | معرّف مشروع Firebase |
| `FIREBASE_API_KEY` | مفتاح API (`AIza...`)، يُلصق في GitHub مباشرة ولا يُرسل في أي محادثة |
| `ANDROID_KEYSTORE_BASE64`، `ANDROID_KEYSTORE_PASSWORD`، `ANDROID_KEY_ALIAS`، `ANDROID_KEY_PASSWORD` | مفتاح التوقيع (14.1)؛ بدونها تُوقَّع بمفتاح التجربة ويُضاف `-test` إلى الأسماء |

معرّفات App ID ورقم المشروع ليست أسرارا (تُقرأ من أي APK)؛ الأسرار الحقيقية هي مفتاح التوقيع وكلمات سره، وملف حساب الخدمة
(`FCM_SERVICE_ACCOUNT` في `.env` الخادم).

**3. البناء:** GitHub ← Actions ← APK ← «Run workflow» (الفرع `main`):
`api_base_url` = `https://<API_HOST>`، `auth_base_url` = `https://<AUTH_HOST>`، `sms_number` اختياري، ويُؤشَّر
`trust_user_ca` إن كان الخادم بشهادة داخلية (`CADDY_TLS=internal`). للعرض دون إنترنت فقط (`docs/demo.md`):
`push_simulator_url` (الإشعارات من محاكي الحاسوب، ويُترك Firebase) و `map_tile_url` (خادم الخرائط المحلي). يستغرق 20 إلى 40 دقيقة. لا يُطلق تشغيل ثانٍ أثناءه (يلغي الأول).

**4. التنزيل:** من متصفح حاسوب **مسجَّل الدخول في GitHub**: صفحة التشغيل (علامة ✓ خضراء) ← أسفلها «Artifacts» ←
`e-himaya-apk`، فيُنزَّل ملف مضغوط (حوالي 170 ميغا) فيه ملفات APK الثلاثة. يبقى الملف 30 يوما ثم يحذفه GitHub؛ تُحفظ نسخة
على الحاسوب أو في Drive، والتطبيقات المثبتة لا تنتهي صلاحيتها.

**5. التثبيت على أندرويد:**
1. شهادة الخادم إن كان بشهادة داخلية (مرة واحدة لكل هاتف): §19.6، «تثبيت شهادة» ← «شهادة CA».
2. الهاتف على شبكة تحلّ أسماء الخادم (Wi-Fi المكتب مع DNS الداخلي، §19.4).
3. نقل ملفات APK إلى الهاتف (كابل USB أو Drive)، ثم فتح كل ملف ← السماح بـ «تثبيت التطبيقات غير المعروفة» للتطبيق الذي فُتح
   منه ← «Installer». إن نبّه Play Protect: «Installer quand même».

**دعم تقني (القسم 14.4):** أعطال التنزيل والتثبيت في §19.10.

### 14.3 لوحة التحكم والبوابة

لا تُبنيان يدويا في الإنتاج: `compose.prod.yml` يبني صورتين ثابتتين بـ Caddy مع سياسة CSP محسوبة من الإعداد. للتطوير:
القسم 15.2.

## 15. أدوات التطوير (جهاز المطوّر فقط)

### 15.1 Python 3.12 و uv (الخلفية والخدمات)

| الأداة | الإصدار | المصدر |
|---|---|---|
| uv | 0.13.4 | <https://docs.astral.sh/uv/> |
| Python | 3.12 (عبر uv) | <https://www.python.org/downloads/> |

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.12
cd services/api && uv sync
export DATABASE_URL=postgresql+asyncpg://ehimaya:<كلمة المرور>@localhost:5432/ehimaya
export ANON_PSEUDONYM_SECRET=$(openssl rand -hex 32) FIELD_ENCRYPTION_KEY=$(openssl rand -base64 32)
uv run alembic upgrade head
uv run pytest -q
uv run ruff check . && uv run ruff format --check . && uv run mypy app
uv run uvicorn app.main:app --reload
```

### 15.2 Node.js 22 LTS (لوحة التحكم والبوابة)

| الأداة | الإصدار | المصدر |
|---|---|---|
| nvm | 0.40.3 | <https://github.com/nvm-sh/nvm> |
| Node.js | 22 LTS مع npm 10+ | <https://nodejs.org> |

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash && . ~/.nvm/nvm.sh
nvm install 22
cd apps/dashboard && npm ci && npm run dev          # http://localhost:5173
cd apps/portal    && npm ci && npm run dev          # http://localhost:5174
npm run lint && npm run typecheck && npm test && npm run build
npx playwright install chromium && npm run test:e2e
```

### 15.3 Flutter و Java و Android SDK (تطبيق الهاتف)

| الأداة | الإصدار | المصدر |
|---|---|---|
| Flutter (القناة المستقرة) | 3.47.7 مع Dart 3.13.5 | <https://docs.flutter.dev/get-started/install/linux/android> |
| Java (OpenJDK) | 17 | `sudo apt install -y openjdk-17-jdk` |
| Android Studio و Android SDK | الإصدار الحالي | <https://developer.android.com/studio> |

```bash
sudo apt install -y openjdk-17-jdk clang cmake ninja-build pkg-config libgtk-3-dev
# نزّل Flutter 3.47.7 من الرابط أعلاه وفك ضغطه في ~/flutter، ثم:
echo 'export PATH="$HOME/flutter/bin:$PATH"' >> ~/.bashrc && . ~/.bashrc
flutter --version                                   # Flutter 3.47.7 • Dart 3.13.5
flutter doctor --android-licenses && flutter doctor
cd apps/mobile && flutter pub get && flutter analyze && flutter test
adb reverse tcp:8000 tcp:8000 && adb reverse tcp:8080 tcp:8080 && adb reverse tcp:1080 tcp:1080
flutter run --dart-define=API_BASE_URL=http://localhost:8000 \
  --dart-define=TUS_URL=http://localhost:1080/api/v1/uploads/ \
  --dart-define=OIDC_ISSUER=http://localhost:8080/realms/ehimaya-public
```

### 15.4 مزود Keycloak دون Docker (اختياري)

JDK 21 و Maven 3.9، ثم `mvn -f infra/keycloak/providers/phone-otp/pom.xml verify` (44 اختبارا).

## 16. فحوص الجودة والأمن قبل كل إصدار

| الفحص | الأمر | النتيجة المنتظرة |
|---|---|---|
| كل مهام CI محليا | `scripts/ci-local.sh --keep-going` | تقرير `ci-local-report.md`، لا مهمة FAILED |
| قائمة المهام | `scripts/ci-local.sh --list` | — |
| فحص الأمن الديناميكي (OWASP ZAP 2.16.1) | `infra/security/zap/run.sh` | لا تنبيه عالي الخطورة خارج الاستثناءات الموثقة في `rules.tsv` |
| اختبار الحمل (k6 2.3.0) | انظر `infra/loadtest/` | p95 تحت الحد في `RESULTS.md` |
| تمرين الاستعادة | `sh infra/backup/drill.sh` | `DRILL PASSED` |
| تحصين الخادم (Lynis 3.0.9 و nmap و testssl.sh 3.2) | `sudo infra/security/harden-host.sh --check --profile prod` ثم `--apply` | `--check` بعد `--apply` يعطي 0 تغيير |
| قياس قبل وبعد | `sudo infra/security/audit.sh before <IP> api.<domain>` ثم `after`، ثم `python3 infra/security/compare.py audit-before audit-after` | مؤشر Lynis 80 فأكثر، منفذا TCP 80 و443 فقط، TLS 1.2 و1.3 دون ثغرة |

أدوات القياس من مستودعات Ubuntu: `sudo apt install lynis nmap testssl.sh`. ‏`harden-host.sh` يقرأ `ADMIN_NET` (شبكة الإدارة المسموح لها بـ SSH) و `EHIMAYA_DIR`، والملف الحامل يبقى `demo` على حاسوب العرض و `prod` على الخادم. لا يُشغَّل `audit.sh` على الإنتاج بمعطيات حقيقية دون موافقة كتابية من الديوان. التفاصيل والنتائج في `docs/security/hardening-report.html`.

التكامل المستمر على GitHub يشغّل 27 فحصا لكل طلب دمج؛ إذا تعذّر (حد الفوترة) فـ `ci-local.sh` هو البديل، أو مُشغّل ذاتي
الاستضافة (`docs/self-hosted-runner.md`).

## 17. المتطلبات الوظيفية

### 17.1 الأدوار

**فضاء الموظفين `ehimaya-staff`** (لوحة التحكم، التحقق الثنائي إجباري):

| الدور | المهمة |
|---|---|
| `operator` | مشغّل غرفة العمليات: استقبال البلاغات والمكالمات وفرزها |
| `ops_manager` | مسؤول العمليات: التوجيه والمتابعة والقرار |
| `field_commander` | قائد ميداني |
| `local_committee` / `central_committee` | اللجنة الجهوية / الوطنية؛ الوطنية (ومسؤول العمليات الوطني) تحرر قوالب التقارير المفصّلة وتعتمدها (P4b) |
| `org_auditor` | مراجعة المؤسسات وملفاتها، وزيارات الوقاية من اللوحة ومن تطبيق التدخل الميداني (منذ P4c: الشبكة في الموقع والصور والتوقيعان والقرار) |
| `content_editor` | دليل الطوارئ والمحتوى التوعوي |
| `medical_coordinator` | المنسّق الطبي الجهوي (محور الأطباء) |
| `personnel_officer` | قسم التصرف في الأفراد، جهوي (بولاية) أو مركزي (دون ولاية): الأعوان وملفهم الإداري (الرتب، التعيينات، النقل، العقوبات، المكافآت) والغيابات والموجود العام. لا يرى البلاغات ولا الحوادث. منذ H1 |
| `team_leader` | قائد فريق التدخل: تطبيق التدخل الميداني فقط (المناوبة، المهام، تقارير الوضع، النجدة والخطر، الصور والصوت، الإصابات والنقل، التقرير المفصّل)، لا يفتح اللوحة |
| `regional_account_admin` | مسؤول الحسابات الجهوية |
| `sysadmin` / `security_admin` / `ai_admin` | إدارة النظام / الأمن / نماذج الذكاء الاصطناعي |

**الفضاء العمومي `ehimaya-public`** (التطبيق والبوابة):

| الدور | المهمة |
|---|---|
| `citizen` | المواطن: البلاغ، السلامة الشخصية، الإشعارات |
| `volunteer` | المتطوع والطبيب المتطوع |
| `org_admin` / `org_member` | مسؤول المؤسسة وأعضاؤها في البوابة |

### 17.2 المكونات الوظيفية

| المكون | ما يقدّمه |
|---|---|
| تطبيق الهاتف (Flutter، ar/fr/en) | البلاغ مع الصور والصوت والموقع ولو دون اتصال، البلاغ المجهول، SOS، البث المباشر، دليل الطوارئ، الأقرب إليّ، جهات الطوارئ وفحص السلامة، الملف الطبي المقفل، فضاء الأطباء |
| لوحة التحكم (React، ar/fr/en) | الخريطة الحية، فرز البلاغات، الهاتف الشبكي للمشغّل، البث، الطقس وخطر الحرائق، التحليلات، الذاكرة الوطنية، إدارة الطبقات والحسابات الجهوية |
| بوابة المؤسسات (React) | ملف المؤسسة، الشهادات والتحقق منها بالبصمة |
| الخلفية | 300 مسار و 362 عملية، أمان مستوى الصفوف، سجل تدقيق متسلسل، تشفير الحقول الحساسة |

المتطلبات التفصيلية في [`docs/01-requirements.html`](01-requirements.html) والهيكلة في
[`docs/02-architecture.html`](02-architecture.html).

### 17.3 ما يجب أن يوفّره الديوان قبل التجربة

| المُدخل | لماذا |
|---|---|
| خادم (القسم 1) وعنوان IP ثابت | تشغيل المنظومة |
| خمسة أسماء DNS وبريد ACME | TLS والدخول الآمن |
| قائمة المستخدمين وأدوارهم وولاياتهم | إنشاء الحسابات (القسم 8) |
| قوائم المستشفيات والمراكز والصيدليات الرسمية | استبدال بيانات **[SIM]** في الطبقات |
| عقد مزود الرسائل القصيرة، ومشروع Firebase | القنوات (القسم 12) |
| خط SIP من المشغّل (اختياري في البداية) | الخط 8000 |
| تصريح الهيئة الوطنية لحماية المعطيات الشخصية | تسجيل المكالمات والمعالجة |

## 18. قائمة التحقق النهائية

- [ ] Ubuntu 24.04 محدّث، الوقت متزامن، SSH بالمفاتيح فقط، الجدار الناري مفعّل ويسمح بـ SSH من شبكة الإدارة وشبكة VPN.
- [ ] `findmnt /var/lib/docker` يُظهر قرص البيانات بعد إعادة التشغيل (إن وُجد قرص بيانات، القسم 3.6).
- [ ] `docker compose version` ≥ 2.24، و `hello-world` يعمل.
- [ ] `.env` بصلاحية 600، ولا قيمة `change-me` (ولا قيمة لمحاكي في الإنتاج)، والأسرار الثلاثة محفوظة خارج الخادم.
- [ ] `smoke_test.py` ناجح.
- [ ] أول مدير نظام دخل وفعّل TOTP.
- [ ] في الإنتاج: `/health/ready` = 200، `/docs` = 404، رؤوس HSTS و CSP حاضرة.
- [ ] المراقبة تعمل، ونسخة الليلة الأولى موجودة.
- [ ] تمرين الاستعادة `DRILL PASSED`.
- [ ] ملف APK موقّع بعناوين الخادم ومثبت على هاتف تجربة، وبلاغ تجريبي وصل إلى اللوحة.
- [ ] `scripts/ci-local.sh` و `infra/security/zap/run.sh` دون فشل.
- [ ] قبل الفتح على الإنترنت: خادم DMZ، `18-dmz-edge.sh check` كله ✔ و `WAF_MODE=On`، و `nmap` من الخارج لا يرى إلا 80 و 443، وملف التدقيق (القسم 20.12).

## 19. دليل استكشاف الأعطال: من السؤال إلى القرار

كل حالة هنا **سؤال** كما يطرحه من أمام الشاشة، ثم **الأوامر** التي تُنفَّذ أو تُفحص، ثم **جدول قرار**: إذا كانت النتيجة
كذا فالمعنى كذا وتفعل كذا. الحالات مأخوذة من أول تنصيب فعلي (ديسمبر 2026) ومن طريقة عمل المنظومة (`infra/caddy/Caddyfile`،
`infra/compose.yml`، `/health/ready`). هذا القسم لا يكرر فقرات «دعم تقني»: حين يكون الحل مفصّلا هناك يُحال إليه.

**اختصار يُستعمل في كل هذا القسم** (يُكتب مرة واحدة في كل جلسة SSH، من `/opt/ehimaya`):

```bash
cd /opt/ehimaya
DC="docker compose --env-file .env -f infra/compose.yml"                                   # التطوير والتجربة
DC="docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml"         # الإنتاج (Caddy و HTTPS)
```

إن كان الخادم يشغّل ملفات اختيارية (`--profile search`، `routing`، `ai`...) فأضفها إلى `DC`، وإلا لا تظهر خدماتها (الحالة 19.3.2).

### 19.0 من أين أبدأ؟ الفحص بالطبقات

الطلب يمرّ بسبع طبقات بالترتيب. افحصها من الأولى، وتوقّف عند أول طبقة تفشل: هي مكان العطل، وما بعدها نتيجة له.

| # | الطبقة | السؤال | الأمر | السليم | القسم |
|---|---|---|---|---|---|
| 1 | الطرفية | هل أنا على الخادم؟ | انظر بداية السطر | `ehimaya@srv-...:~$` | 19.2 |
| 2 | الشبكة | هل يصل جهازي إلى الخادم؟ | `ping <عنوان الخادم>` ثم `Test-NetConnection <عنوان الخادم> -Port 22` | `TcpTestSucceeded : True` | 19.1 |
| 3 | الأسماء | هل يتحول الاسم إلى العنوان الصحيح؟ | `nslookup api.site.himaya` | عنوان الخادم | 19.4 |
| 4 | المنفذ | هل يستمع شيء على المنفذ؟ | `sudo ss -ltnp` | `127.0.0.1:8000` (تطوير) أو `*:443` (إنتاج) | 19.4.3 |
| 5 | الحاويات | هل الخدمات تعمل؟ | `$DC ps -a` | `Up (healthy)`، والمهام `Exited (0)` | 19.3 |
| 6 | التطبيق | ماذا تجيب الواجهة البرمجية؟ | `curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8000/health/ready` | `HTTP 200` و `"status":"ok"` | 19.5 |
| 7 | المتصفح | ما الرمز الذي يظهر؟ | F12 ثم Network، أو `curl -sI https://<الاسم>/` | `200` | 19.5، 19.6 |

**فحص الدقيقة الواحدة** على الخادم، ونتيجته تكفي غالبا لمعرفة الطبقة:

```bash
cd /opt/ehimaya
hostname; whoami; pwd                                    # srv-ehimaya، ehimaya، /opt/ehimaya
df -h / /data                                            # لا قرص فوق 85%
free -h                                                  # الذاكرة المتاحة (available) فوق 2G
sudo ss -ltnp | grep -E ':(22|80|443|8000|8080)\b'       # ما يستمع وعلى أي عنوان
docker compose --env-file .env -f infra/compose.yml ps -a --format 'table {{.Service}}\t{{.Status}}'
curl -sS -m 5 -w '\nHTTP %{http_code}\n' http://127.0.0.1:8000/health/ready
```

**ما يُرسَل لطلب الدعم:** ناتج هذه الأوامر، والأسطر الأخيرة من سجل الخدمة المعنية، ورمز HTTP. لا يُرسَل `.env` ولا كلمة مرور
ولا مفتاح ولا رمز دخول (token)، ويُحذف من السجل كل سطر فيه قيمة طويلة تشبه سرا (القسم 0.1).

### 19.1 الوصول إلى الخادم

#### 19.1.1 لا أستطيع الدخول بـ `ssh`: ما الرسالة؟

```powershell
ping <عنوان الخادم>
Test-NetConnection <عنوان الخادم> -Port 22
ssh -v ehimaya@<عنوان الخادم>          # -v يطبع مراحل الاتصال؛ آخر سطر قبل الخطأ هو المهم
ipconfig                                # عنوان جهازك (تحت محوّل VPN إن كنت عبر VPN)
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `ping` لا يجيب، و `Test-NetConnection` يقول `False` | الخادم مطفأ، أو عنوان خاطئ، أو VPN غير متصل | تحقق من VPN، ثم من شاشة الآلة الافتراضية (console) أن الخادم يعمل: `ip -br a` يُظهر العنوان |
| `ping` يجيب، و `ssh` ينتهي بـ `Connection timed out` | الجدار الناري لا يسمح بالمنفذ 22 من شبكتك (غالبا شبكة VPN) | القسم 3.4.1: من console الخادم `sudo ufw status numbered`، ثم قاعدة لشبكة VPN تُكتب باليد |
| `Connection refused` | الخادم يصل، وخدمة SSH متوقفة | من console: `sudo systemctl status ssh --no-pager`، ثم `sudo systemctl enable --now ssh` |
| `Permission denied (publickey)` | المفتاح غير مقبول: الدخول بكلمة المرور ممنوع (القسم 3.3) | `ssh -i <مسار المفتاح> ...`؛ أو من console أضف المفتاح العام إلى `~/.ssh/authorized_keys` (صلاحية 600) |
| `WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED` | الخادم أعيد تثبيته فتغيّرت بصمته، أو العنوان صار لجهاز آخر | إن كنت متأكدا أنه خادمك أعيد تثبيته: `ssh-keygen -R <عنوان الخادم>`؛ وإلا فلا تدخل واسأل مسؤول الشبكة |
| `Could not resolve hostname` | استعملت اسما لا يعرفه DNS جهازك | استعمل العنوان، أو القسم 19.4 |
| `Connection reset` أو `Broken pipe` بعد مدة | الاتصال انقطع (VPN أو خمول) | أعد الدخول ثم `tmux attach -t install`؛ ما كان داخل `tmux` لم يتوقف (القسم 0.1) |

#### 19.1.2 الدخول ناجح لكن الصفحات (`localhost:8000`، `localhost:8080`) لا تفتح من حاسوبي

الخدمات تستمع على `127.0.0.1` في الخادم فقط (مقصود). الطريق إليها نفق SSH يُفتح **من الحاسوب**:

```powershell
ssh -L 8000:localhost:8000 -L 8080:localhost:8080 -L 8090:localhost:8090 ehimaya@<عنوان الخادم>
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| السطر قبل الأمر `ehimaya@srv-...$` | النفق فُتح من الخادم إلى نفسه | اخرج (`exit`) واكتبه في `PS C:\...>` (القسم 7، «دعم تقني») |
| `bind [127.0.0.1]:8000: Address already in use` | منفذ 8000 مستعمل على الحاسوب (نفق قديم أو برنامج آخر) | أغلق نافذة النفق القديمة، أو استعمل منفذا آخر: `-L 18000:localhost:8000` ثم `localhost:18000` |
| النفق مفتوح والمتصفح `ERR_CONNECTION_REFUSED` | الخدمة لا تستمع على الخادم | على الخادم: `sudo ss -ltnp` و `$DC ps -a` (القسم 19.3) |
| الصفحة تفتح ثم تتوقف حين أغلق النافذة | النفق يعيش ما دامت النافذة مفتوحة | اترك نافذة النفق مفتوحة طول العمل |

### 19.2 أين أنا؟ الأمر يُرفض قبل أن يبدأ

| الرسالة | المعنى | ما تفعله |
|---|---|---|
| `Sudo est désactivé...` أو `n'est pas reconnu comme nom d'applet` | أمر Linux كُتب في PowerShell (Windows) | `ssh ehimaya@<عنوان الخادم>` أولا، ثم الأمر (القسم 0.1) |
| `couldn't find env file: /home/ehimaya/.env` أو `no configuration file provided: not found` | أمر compose نُفّذ من المجلد الخطأ | `cd /opt/ehimaya` ثم أعد الأمر؛ `pwd` يجب أن يطبع `/opt/ehimaya` |
| `Invalid token` (ufw) أو `unrecognized option` لأمر صحيح | رموز اتجاه خفية نُسخت من نص عربي | اكتب الأمر بيدك، أو انسخه من ملف الدليل نفسه |
| `permission denied while trying to connect to the Docker daemon socket` | المستخدم ليس في مجموعة `docker` بعد، أو لم يُعِد الدخول (المجموعة تُقرأ عند الدخول فقط) | `sudo usermod -aG docker $USER` ثم `exit` وادخل من جديد؛ `groups` يُظهر `docker`. على WSL: `wsl --shutdown` من PowerShell ثم افتح Ubuntu من جديد، أو `newgrp docker` للنافذة الحالية وحدها |
| `Permission denied` على سكربت في `scripts/install/` | صلاحية التنفيذ غائبة | `bash scripts/install/<السكربت>.sh`، أو `chmod +x scripts/install/*.sh` |
| `findmnt /data /var/lib/docker` لا يطبع شيئا رغم أن كليهما مركّب | `findmnt` بمعاملين يبحث عن **مصدر وهدف** معا، لا عن مجلدين | مجلد واحد في كل أمر: `findmnt /data` ثم `findmnt /var/lib/docker` (القسم 0.2، السطر 6) |
| `command not found` لأمر Windows (`Import-Certificate`، `ipconfig`، `Resolve-DnsName`) | أمر Windows كُتب داخل جلسة SSH على الخادم (العكس) | نافذة PowerShell محلية جديدة، والسطر يبدأ بـ `PS C:\>` |
| `09-production-deploy.sh` يتوقف عند `3/7` بـ `sed: unknown option to s` | نسخة قديمة من `00-common.sh` تكتب `.env` بـ `sed` والفاصل `\|`، وقيمة `TUSD_CORS_ORIGIN_REGEX` تحوي هذا الرمز | حدّث (`git pull --ff-only`)، أو احذف سطر `TUSD_CORS_ORIGIN_REGEX` من `.env` ثم أعد السكربت (القسم 11، «دعم تقني») |
| بعد لصق عدة أسطر لم يُنفَّذ إلا الأول | السطر الأول فتح شاشة جديدة (`tmux`، `ssh`) | سطر واحد ثم Enter (القسم 0.1) |

### 19.3 Docker و compose

#### 19.3.1 `up -d` واقف (مثلا عند `11/16` أو `Starting`) منذ دقائق: هل تعطّل شيء؟

العرض قد يقف والحاويات تعمل. لا تُعِد الأمر قبل الفحص. من نافذة ثانية (`Ctrl+b` ثم `c` داخل `tmux`، أو `ssh` جديد):

```bash
cd /opt/ehimaya
docker compose --env-file .env -f infra/compose.yml ps -a --format 'table {{.Service}}\t{{.Status}}'
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| الخدمات `Up (healthy)` والمهام (`migrate`، `db-roles`، `keycloak-sync`، `*-init`) `Exited (0)` | كل شيء انتهى، العرض وحده واقف | `Ctrl+C` في النافذة الأولى (آمن، الحاويات تبقى)، ثم اختبار الدخان |
| خدمة `Up (health: starting)` منذ أقل من 20 دقيقة | أول إقلاع (الترحيلات، Keycloak) | انتظر؛ تابع بـ `$DC logs -f --tail 20 <الخدمة>` |
| خدمة `unhealthy` أو `Restarting` | الخدمة تفشل في الإقلاع | `$DC logs --tail 80 <الخدمة>` ثم الحالة 19.3.3 |
| مهمة `Exited (1)` أو رقم غير 0 | المهمة فشلت، والخدمات التي تنتظرها لن تبدأ | `$DC logs <المهمة>`؛ غالبا `migrate` (القاعدة) أو `keycloak-sync` (Keycloak لم يجهز بعد: أعد `up -d`) |
| بعد `git pull` ثم `up -d` (دون `--build`): `postgres` و `backup` بحالة `Restarting`، و `api` و `keycloak` و `caddy` لا تبدأ | صورة `postgres` قديمة: `compose.prod.yml` يمرّر `hba_file=/etc/postgresql/ehimaya_hba.conf`، والملف يُنسخ في الصورة عند البناء. الفحص: `$DC logs --tail 30 postgres` | `$DC up -d --build` (أو `scripts/install/10-monitoring.sh` الذي يبني `postgres` و `dashboard`)؛ المعطيات سليمة في حجمها. **لا** `down -v` |
| `[+] up 1/12` واقف دقائق بعد تحديث | تنزيل صور كبيرة | من نافذة ثانية: `docker system df` يكبر و `df -h /data` ينقص: انتظر. في Windows، عنوان النافذة يبدأ بـ `Select`: العرض موقوف بنقرة، اضغط `Esc` |
| `Ctrl+C` لا يستجيب | في Windows Terminal يصير `Ctrl+C` نسخا إن كان نص محدَّد | انقر في النافذة دون تحديد ثم `Ctrl+C`، أو أغلقها: الحاويات تبقى تعمل |

#### 19.3.2 `ps` فارغ، أو الخدمة التي شغّلتها لا تظهر

```bash
docker ps --filter label=com.docker.compose.project=ehimaya --format 'table {{.Names}}\t{{.Status}}'
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `docker ps` يُظهرها و `$DC ps` لا يُظهرها | خدمة من ملف اختياري (`--profile search`، `routing`، `ai`...): compose لا يعرضها دون ملفها | أضف الملف: `$DC --profile search ps -a` |
| لا شيء في الأمرين | المنظومة لم تبدأ، أو أُوقفت (`down`) | `$DC up -d` (والملفات الاختيارية بـ `--profile`) |
| تظهر في `ps -a` فقط | الحاوية متوقفة | الحالة 19.3.3 |
| `$DC ps` يعرض خدمات غير التي أعرفها | أمر compose بغير `-f infra/compose.prod.yml` أو العكس | استعمل نفس ملفات `-f` التي شُغّلت بها المنظومة |

#### 19.3.3 خدمة `unhealthy` أو `Exited (1)` أو `Restarting`: ماذا يقول السجل؟

```bash
$DC logs --tail 80 <الخدمة> 2>&1 | grep -iE 'error|fatal|exception|refused|denied|no such|missing|timeout' | tail -20
```

| ما يظهر في السجل | المعنى | ما تفعله |
|---|---|---|
| `connection refused` إلى `postgres` أو `keycloak` | الخدمة التي تعتمد عليها لم تجهز | `$DC ps postgres keycloak`؛ إن كانت `healthy` الآن: `$DC up -d <الخدمة>` |
| `password authentication failed` | كلمة مرور في `.env` لا تطابق القاعدة الموجودة (غُيّرت بعد أول إقلاع) | لا تغيّر كلمات مرور القاعدة في `.env` بعد أول إقلاع؛ أرجع القيمة القديمة من نسختك الاحتياطية |
| `must be set` أو `change-me` أو `placeholder` (اسم الإعداد ظاهر) | سر ناقص أو قيمة مثال (الإنتاج يرفضها) | املأ الإعداد المسمّى في `.env`، ثم `$DC up -d <الخدمة>` (لا `restart`: الحالة 19.3.4) |
| `simulator enabled in production` | محاكٍ مفعّل مع `APP_ENV=production` | `scripts/install/17-sim-badge.sh env` ثم عطّل المحاكي المسمّى |
| `max virtual memory areas vm.max_map_count` (OpenSearch) | إعداد النواة | `sudo sysctl -w vm.max_map_count=262144` (القسم 3.5) |
| `no space left on device` | قرص ممتلئ | الحالة 19.3.6 |
| `OOMKilled` في `docker inspect <الحاوية> --format '{{.State.OOMKilled}}'` = `true` | نفدت الذاكرة | `free -h`؛ أوقف الملفات الاختيارية الثقيلة (`ai`، `vision`) أو زد ذاكرة الآلة |
| `Traceback` في `api` | خطأ في الشيفرة أو في المعطيات | انسخ آخر 30 سطرا (دون أسرار) واطلب الدعم؛ الحالة 19.5.12 |

#### 19.3.4 غيّرت قيمة في `.env` ولم يتغير شيء

القيم تُقرأ عند **إنشاء** الحاوية، لا عند إعادة تشغيلها. `restart` يعيد تشغيل نفس الحاوية بقيمها القديمة.

```bash
$DC up -d api worker                                     # يعيد إنشاء ما تغيّر إعداده
$DC exec api printenv OPENSEARCH_URL                     # افحص إعدادا غير سري فقط، لا تطبع الأسرار
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `printenv` يطبع القيمة الجديدة | الحاوية أخذت القيمة | تابع |
| يطبع القيمة القديمة أو فراغا | الحاوية لم يُعَد إنشاؤها، أو الإعداد غير ممرَّر لهذه الخدمة في `infra/compose.yml` | `$DC up -d --force-recreate api`؛ إن بقي فارغا: `grep -n OPENSEARCH_URL infra/compose.yml` لمعرفة الخدمة التي تستقبله |
| القيمة صحيحة والسلوك لم يتغير | الإعداد يُقرأ عند بناء الصورة (لوحة القيادة والبوابة: عناوين `*_HOST`) | `$DC up -d --build dashboard portal` |

#### 19.3.5 `up -d --build` يعيد بناء كل الصور ويطول

`--build` دون اسم خدمة يبني كل صورة مبنية محليا. الذاكرة المؤقتة تجعل ما لم يتغير سريعا، لكن الأول بعد `git pull` قد يطول.

| الحاجة | الأمر |
|---|---|
| تحديث الشيفرة كلها (بعد `git pull`) | `$DC up -d --build`، داخل `tmux` (القسم 13.3). يعيد بناء كل صورة محلية، ومنها `postgres` و `telephony` (Asterisk) وهي الأطول |
| تغيّرت خدمة واحدة | `$DC up -d --build api worker` |
| تغيّر `.env` فقط | `$DC up -d` دون `--build` (الحالة 19.3.4) |
| البناء يفشل في تنزيل الصور (`TLS handshake timeout`، `i/o timeout`) | DNS الحاويات: الحالة 19.4.2، أو حزمة الصور دون إنترنت (القسم 13.4) |
| البناء يفشل بـ `429 Too Many Requests` أو `toomanyrequests` من `docker.io` (مثلا صورة `infra/postgres`) | حد التنزيل المجاني لـ Docker Hub لكل عنوان: انتظر ساعة، أو `docker login` بحساب مجاني (الحد يرتفع)، أو مرآة سجل داخلية، أو حزمة الصور (القسم 13.4) |

#### 19.3.6 القرص ممتلئ (`no space left on device`)

```bash
df -h / /data
docker system df
sudo du -xhd1 /var 2>/dev/null | sort -h | tail -5
findmnt /var/lib/docker
findmnt /var/lib/containerd
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `/` ممتلئ و `findmnt /var/lib/containerd` لا يطبع شيئا | صور Docker 29 على قرص النظام | انقل `/var/lib/containerd` إلى `/data` (القسم 3.6 الحالة ج) |
| `/data` ممتلئ و `docker system df` يُظهر `Build Cache` كبيرا | بقايا البناء | `docker builder prune -f` (آمن: لا يمس المعطيات) |
| `Images` كبير مع `RECLAIMABLE` | صور قديمة غير مستعملة | `docker image prune -f` (آمن). **لا** `docker volume prune` ولا `system prune --volumes`: يحذفان قاعدة البيانات |
| `/var/log` كبير | سجلات النظام | `sudo journalctl --vacuum-size=500M` |
| `/data` ممتلئ بالمعطيات نفسها | حان التكبير | تكبير قرص البيانات (القسم 3.6 الحالة ب) |

#### 19.3.7 الخادم بلا إنترنت و `up -d` يتوقف عند تنزيل صورة (`pull access denied`، `dial tcp ... i/o timeout`)

```bash
docker info --format '{{json .RegistryConfig.Mirrors}}'
scripts/install/19-image-mirror.sh check
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `null` أو `[]` | Docker لا يعرف المرآة | `scripts/install/19-image-mirror.sh setup` (§13.5) |
| `المرآة متوقفة` | الحاوية `ehimaya-mirror` موقوفة | `docker start ehimaya-mirror` ثم أعد `check` |
| `N images, K missing` (K > 0) | صور تغيّرت بعد آخر `warm` (ترقية) | `warm` والإنترنت متاح (أو أسماء Docker Hub مفتوحة مؤقتا، §20.8)، أو ملف الصور (13.4) |
| `0 missing` والصورة الواقفة `gcr.io/...` أو `ghcr.io/...` | صورة خارج Docker Hub لا تمر بالمرآة | حمّلها من ملف الصور (13.4): `docker load -i ...` |
| `0 missing` والصورة `ehimaya/...` | صورة المشروع تُبنى ولا تُنزَّل | `--no-build` إن كانت مبنية، وإلا البناء يحتاج الإنترنت (13.3) |

### 19.4 الشبكة والأسماء (DNS)

#### 19.4.1 الاسم لا يُحلّ، أو يُحلّ إلى عنوان خاطئ

على الخادم:

```bash
resolvectl status | grep -i 'dns servers'
nslookup api.site.himaya
nslookup api.site.himaya <AD_IP>                         # نفس السؤال لخادم AD مباشرة
nslookup github.com
dig +short api.site.himaya                               # بديل أقصر إن كان dig مثبتا (dnsutils)
```

وعلى حاسوب Windows:

```powershell
nslookup api.site.himaya
Resolve-DnsName api.site.himaya
ipconfig /flushdns                                       # بعد كل تصحيح في DNS أو في ملف hosts
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `NXDOMAIN` أو `Non-existent domain` | الخادم المسؤول يقول إن الاسم غير موجود | السجل A غائب في منطقة `site.himaya`، أو السؤال ذهب إلى خادم عام (`8.8.8.8`) لا يعرف المنطقة: احذف الخوادم العامة من netplan (القسم 11.1، الخطوة 4) |
| ينجح مع `<AD_IP>` ويفشل دونه (سطر `Server:` يُظهر الموجّه لا خادم AD) | الجهاز لا يسأل خادم AD: DHCP يوزّع عنوان الموجّه | الخادم: netplan (القسم 11.1). الحاسوب: أن يوزّع DHCP عنوان خادم AD، أو أن يمرّر الموجّه المنطقة إليه؛ مؤقتا سطر في ملف `hosts` (PowerShell كمسؤول، القسم 11.1، الخطوة 5) ثم `ping -n 1 dashboard.site.himaya` |
| عبر VPN فقط: ينجح مع `<AD_IP>` ويفشل دونه، وواجهة الـ VPN تُظهر الموجّه قبل خادم AD | `NXDOMAIN` من الخادم الأول جواب نهائي، فلا يُسأل خادم AD الثاني | خادم AD أولا في مجمّع عناوين الـ VPN (الجدار الناري)، والتأكد أن AD يحيل أسماء الإنترنت؛ ثم إعادة الاتصال (القسم 11.1) |
| `SERVFAIL` أو `timed out` لأسماء خارجية (`github.com`) | خادم AD بلا مخرج إلى الإنترنت ولا موجّه | `Set-DnsServerForwarder` على خادم AD (القسم 11.1، الخطوة 2) |
| يجيب بعنوان قديم | ذاكرة مؤقتة | `ipconfig /flushdns` على الحاسوب، `Clear-DnsServerCache -Force` على AD، `sudo resolvectl flush-caches` على الخادم |
| يجيب بالعنوان الصحيح والمتصفح لا يفتح | الأسماء سليمة، المشكلة بعدها | الحالة 19.4.3 ثم 19.5 |

#### 19.4.2 الخادم يحلّ الأسماء، والحاويات لا

```bash
docker run --rm busybox:1.37 nslookup github.com
$DC exec api python -c "import socket; print(socket.gethostbyname('postgres'))"
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `busybox` يجيب بعنوان | DNS الحاويات سليم | لا `dns` في `daemon.json` (القسم 5) |
| `busybox` ينتهي بـ `timed out` | Docker لا يصل إلى DNS المضيف (غالبا `127.0.0.53`) | أضف `"dns": ["<DNS الداخلي>"]` إلى `daemon.json` (القسم 5، `DOCKER_DNS`)، ثم `sudo systemctl restart docker` |
| `python` يطبع عنوانا (`172.x`) | الحاويات تجد بعضها | سليم |
| `Name or service not known` لـ `postgres` | الحاويتان ليستا في نفس المشروع (`-f` مختلفة) | شغّل كل شيء بنفس `$DC` |

#### 19.4.3 الاسم صحيح، لكن الاتصال لا يتم

على الخادم:

```bash
sudo ss -ltnp | grep -E ':(80|443|8000)\b'
sudo ufw status numbered
```

ومن الحاسوب:

```powershell
Test-NetConnection api.site.himaya -Port 443
curl.exe -sv https://api.site.himaya/health/ready        # curl.exe في PowerShell، لا curl (اسم مستعار لأمر آخر)
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `ss` لا يُظهر `:443` | Caddy لا يعمل: المنظومة شُغّلت دون `compose.prod.yml` | `$DC ps caddy` بملفات الإنتاج (القسم 11.4) |
| `ss` يُظهر `127.0.0.1:8000` فقط | وضع التطوير: الواجهة البرمجية للخادم نفسه فقط | نفق SSH (19.1.2)، أو النشر بـ Caddy (القسم 11) |
| `ss` يُظهر `:443` و `TcpTestSucceeded : False` | الجدار الناري يحجب 80/443 | `sudo ufw allow 80/tcp && sudo ufw allow 443/tcp` (القسم 11.3) |
| `TcpTestSucceeded : True` | الطريق مفتوح | انتقل إلى رمز HTTP (19.5) أو الشهادة (19.6) |
| الصفحة تفتح نصفها (مثلا Grafana `/login` بالشعار وحده)، و Console يقول `ERR_HTTP2_PING_FAILED` على ملف `.css`، والحاسوب عبر VPN (`Test-NetConnection` يُظهر واجهة VPN) | الحزم الكبيرة تضيع في نفق VPN (MTU)، والخادم سليم: على الخادم `curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' --resolve <الاسم>:443:127.0.0.1 https://<الاسم>/` يجيب `200` بسرعة | مؤقتا (PowerShell كمسؤول): `netsh interface ipv4 set subinterface "<واجهة VPN>" mtu=1350 store=active`، أو من شبكة المكتب؛ والحل الدائم ضبط MSS/MTU في VPN |

### 19.5 رموز HTTP: ماذا يعني الرقم في المتصفح أو في `curl`؟

الرمز يقول **من** أجاب، وهذا يحدد أين تبحث. اقرأه من المتصفح (F12 ثم Network ثم عمود Status)، أو بـ:

```bash
curl -s -o /dev/null -w '%{http_code}\n' <العنوان>          # الرمز وحده
curl -sS -i <العنوان> | head -20                            # الرمز والرؤوس وأول الجواب
curl -sSIL <العنوان>                                       # يتبع التحويلات ويُظهر كل قفزة
```

| الرمز | من أجاب | المعنى المختصر | الحالة |
|---|---|---|---|
| `000` (في curl) | لا أحد | لا اتصال: اسم، شبكة، منفذ، أو شهادة | 19.5.1 |
| `200` | الخدمة | نجاح | 19.5.2 |
| `301` `302` `307` `308` | Caddy أو Keycloak | تحويل إلى عنوان آخر | 19.5.3 |
| `400` | Keycloak غالبا | طلب مرفوض لشكله | 19.5.4 |
| `401` | الواجهة البرمجية | لا هوية، أو رمز الدخول منتهٍ | 19.5.5 |
| `403` | الواجهة البرمجية أو Caddy | الهوية معروفة والطلب ممنوع | 19.5.6 |
| `404` | Caddy أو الواجهة البرمجية | مسار غير موجود، أو مخفي عمدا | 19.5.7 |
| `405` | Caddy | طريقة (POST، PUT) غير مسموحة على هذا المسار | 19.5.8 |
| `409` | الواجهة البرمجية | تعارض: سجل مغلق، أو اسم محجوز | 19.5.9 |
| `413` | الواجهة البرمجية أو tusd أو Caddy | الملف أكبر من الحد | 19.5.10 |
| `429` | الواجهة البرمجية أو مزوّد خارجي | طلبات كثيرة في وقت قصير | 19.5.11 |
| `500` | الواجهة البرمجية | خطأ داخلي | 19.5.12 |
| `502` | Caddy | الخدمة خلفه لا تجيب | 19.5.13 |
| `503` | الواجهة البرمجية أو Keycloak | غير جاهز (القاعدة، أو إقلاع) | 19.5.14 |
| `504` | Caddy | الخدمة خلفه بطيئة جدا | 19.5.15 |

#### 19.5.1 `000` أو `ERR_CONNECTION_REFUSED` أو `ERR_CONNECTION_TIMED_OUT`

`curl` يطبع `000` حين لا يصل جواب أصلا. اقرأ رسالته الكاملة بـ `curl -sS -v <العنوان>`:

| رسالة curl أو المتصفح | المعنى | ما تفعله |
|---|---|---|
| `Could not resolve host` أو `ERR_NAME_NOT_RESOLVED` | الاسم | 19.4.1 |
| `Connection refused` أو `ERR_CONNECTION_REFUSED` | الجهاز يصل، ولا شيء يستمع على المنفذ | 19.4.3 (`ss`)، ثم `$DC ps -a` |
| `Connection timed out` أو `ERR_CONNECTION_TIMED_OUT` | جدار ناري يُسقط الطلب، أو عنوان خاطئ | `sudo ufw status numbered` (3.4، 11.3)، `Test-NetConnection` |
| `SSL certificate problem` (curl: 60) | الشهادة غير موثوقة | 19.6 |
| `Empty reply from server` | الخدمة قبلت الاتصال ثم أغلقته (تعيد الإقلاع) | `$DC ps -a` و `logs` للخدمة |

#### 19.5.2 `200`: نجاح، لكن هل كل شيء سليم؟

`/health/ready` يجيب `200` ما دامت القاعدة تعمل، حتى لو تعطّل غيرها. اقرأ الجواب:

```bash
curl -sS http://127.0.0.1:8000/health/ready ; echo
```

| الجواب | المعنى | ما تفعله |
|---|---|---|
| `"status":"ok"` | كل الفحوص سليمة | لا شيء |
| `"status":"degraded"` و `"valkey":"error: ..."` | Valkey متوقف: حدود الطلبات تعمل محليا، والبلاغات تمر | `$DC ps valkey` و `$DC up -d valkey` |
| `"nats":"error: ..."` | ناقل الأحداث متوقف: الأحداث تنتظر في الصندوق الصادر ولا تضيع | `$DC up -d nats` |
| `"rate_limiter":"degraded: in-process fallback"` | نتيجة لتوقف Valkey | أصلح Valkey |
| الصفحة `200` وبيضاء في المتصفح (اللوحة) | ملفات الواجهة لم تُحمَّل أو خطأ JavaScript | F12 ثم Console؛ غالبا عنوان الخادم المبني في الصورة لا يطابق `*_HOST` (19.3.4، السطر الأخير) |

#### 19.5.3 `301` `302` `307` `308`: تحويل، أو حلقة تحويل (`ERR_TOO_MANY_REDIRECTS`)

```bash
curl -sSIL http://api.site.himaya/health/ready | grep -iE '^(HTTP|location)'
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `308` من `http://` إلى `https://` ثم `200` | Caddy يحوّل إلى HTTPS: سليم | استعمل `https://` مباشرة |
| `302` من اللوحة إلى `auth.../realms/ehimaya-staff/...` | تحويل إلى صفحة الدخول: سليم | ادخل |
| التحويل إلى `http://localhost:8080/...` | Keycloak لا يعرف اسمه العام (`KC_HOSTNAME`) | شغّل بملفات الإنتاج، و `AUTH_HOST` في `.env` (القسم 11.2)، ثم `$DC up -d keycloak` |
| نفس العنوانين يتكرران (حلقة) | الاسم في المتصفح يختلف عن `*_HOST` (عنوان IP بدل الاسم، أو اسم آخر) | افتح اللوحة باسمها في `DASHBOARD_HOST` حرفيا؛ امسح ملفات الارتباط (cookies) للموقع |

#### 19.5.4 `400`، و `Invalid parameter: redirect_uri` على صفحة Keycloak

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `Invalid parameter: redirect_uri` بعد `09-production-deploy.sh` | السكربت توقف قبل الخطوة `6/7` التي تسجّل العناوين في Keycloak | أعد `scripts/install/09-production-deploy.sh` حتى يظهر `✔ ehimaya-dashboard → https://...` |
| `Invalid parameter: redirect_uri` (يدويا) | عنوان اللوحة أو البوابة غير مسجّل في عميل Keycloak | Keycloak، الفضاء `ehimaya-staff` (والبوابة `ehimaya-public`)، Clients، عميل اللوحة: Valid redirect URIs = `https://<DASHBOARD_HOST>/*` و Web origins = `https://<DASHBOARD_HOST>` (`docs/deploy-production.md`) |
| `Invalid parameter: redirect_uri` عند الدخول من تطبيق المواطن على الهاتف | عميل `ehimaya-mobile` ما زال يحمل رابط العودة القديم `tn.ehimaya.app:/oauth2redirect` (تثبيت سابق لـ 2026-12-07، حين صار معرّف التطبيق `tn.ehimaya.citoyen`) | أعد `scripts/install/09-production-deploy.sh` (الخطوة 6/7 تضبطه)، أو يدويًا: Keycloak، الفضاء `ehimaya-public`، Clients، `ehimaya-mobile`: Valid redirect URIs = `tn.ehimaya.citoyen:/oauth2redirect` |
| `400` من الواجهة البرمجية مع `detail` | معطيات ناقصة أو بصيغة خاطئة | اقرأ `detail`: يسمّي الحقل |

#### 19.5.5 `401 Unauthorized`

```bash
timedatectl | grep -E 'synchronized|Time zone'            # على الخادم
$DC logs --tail 50 api 2>&1 | grep -iE 'token|jwt|issuer|audience|expired'
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `System clock synchronized: no` | الوقت منحرف: الرموز تبدو منتهية أو «من المستقبل» | القسم 3.2 (`chrony`)؛ وتحقق من وقت الهاتف والحاسوب أيضا |
| `expired` | الجلسة انتهت | اخرج وادخل من جديد |
| `issuer` أو `iss` | الرمز صادر عن عنوان Keycloak غير الذي تنتظره الواجهة البرمجية (`localhost:8080` مقابل `auth...`) | نفس الأسماء في `.env` لكل الخدمات، بملفات الإنتاج؛ ثم `$DC up -d api worker` |
| `audience` | الرمز لا يحمل الجمهور `ehimaya-api` | في Keycloak، عميل اللوحة أو التطبيق، Client scopes: الـ mapper `audience-ehimaya-api` موجود (كما في `infra/keycloak/realms/`) |
| `401` على `/docs` أو `/health` | لا يحدث: هذان لا يطلبان هوية | تحقق من العنوان (قد يكون Keycloak لا الواجهة البرمجية) |

#### 19.5.6 `403 Forbidden`

اقرأ الجواب، فالواجهة البرمجية تسمّي السبب: في المتصفح F12 ثم Network، انقر الطلب الأحمر، ثم تبويب Response (لا تنسخ
رأس `Authorization`: فيه رمز الدخول). وعلى الخادم:

```bash
$DC logs --since 10m api 2>&1 | grep -E 'feature_hidden|forbidden|403' | tail -5
```

| الجواب | المعنى | ما تفعله |
|---|---|---|
| `{"detail":"feature_hidden"}` | مدير النظام حجب هذه الفكرة أو الصفحة أو الزر عن هذا الحساب أو دوره | صفحة الصلاحيات في اللوحة (مدير النظام): اكشفها للدور أو المجموعة أو الحساب. ليس عطلا |
| `{"detail":"national_scope_required"}` | العملية للنطاق الوطني، والحساب جهوي | السمة `scope_level = national` في Keycloak (القسم 8)، إن كان ذلك مقصودا |
| صفحة فارغة `403` على `auth.../admin` | Caddy يمنع لوحة إدارة Keycloak من خارج `KEYCLOAK_ADMIN_ALLOW` (الشبكات الخاصة افتراضا) | ادخل من شبكة الإدارة أو VPN، أو نفق SSH إلى `localhost:8080` |
| الرفع من اللوحة يفشل و Console يقول `CORS` | أصل اللوحة غير مسموح في tusd: `TUSD_CORS_ORIGIN_REGEX` | القسم 11.2؛ ثم `$DC up -d tusd` |
| `403` على عملية يملكها دور آخر | الدور لا يملك الصلاحية | أسند الدور المناسب في Keycloak (القسم 17.1) |

#### 19.5.7 `404 Not Found`

| العنوان | المعنى | ما تفعله |
|---|---|---|
| `https://api.../docs` في الإنتاج | الوثائق مخفية عمدا في الإنتاج | سليم (القسم 11.5)؛ للاطلاع: نفق إلى `localhost:8000/docs` على خادم تطوير |
| `/metrics` و `/internal/*` من الخارج | يحجبها Caddy عمدا | سليم |
| `/internal/sms/inbound` يجيب `404` | لا سر لبوابة الرسائل (`SMS_INBOUND_SECRET` فارغ) | سليم حتى توقيع الاتفاقية (القسم 12) |
| `/live/<...>` | البث غير موجود أو انتهى | ابدأ البث من التطبيق ثم أعد |
| مسار `/api/v1/...` صحيح الكتابة | الواجهة البرمجية أقدم من التطبيق (الخادم لم يُحدَّث) | `git log -1 --oneline` على الخادم مقابل GitHub؛ التحديث في القسم 13.3 |
| صفحة من اللوحة بعد التحديث | ذاكرة المتصفح | `Ctrl+F5` |

#### 19.5.8 `405 Method Not Allowed`

يجيب به Caddy عمدا على كل كتابة (POST، PUT، DELETE) في عنوان الوسائط `MEDIA_HOST` وفي `/maps/*`: الرفع يمر عبر tusd
(`/api/v1/uploads/`) فقط. إن ظهر من تطبيق: التطبيق مبني بعنوان رفع خاطئ (أعد بناءه بالقسم 14.2).

#### 19.5.9 `409 Conflict`

| الجواب | المعنى | ما تفعله |
|---|---|---|
| `closed_record` | السجل مغلق (برنامج منتهٍ، تأمين مغلق...) فلا يُعدَّل من أي واجهة | سليم (قاعدة الغلق). إن كان الإغلاق خطأ: يُعاد فتحه من صاحب الصلاحية، لا بتعديل القاعدة |
| `feature_profile_taken` أو `..._taken` | الاسم مستعمل | اختر اسما آخر |

#### 19.5.10 `413 Content Too Large`

| أين | الحد | ما تفعله |
|---|---|---|
| رفع وسائط عبر tusd (`/api/v1/uploads/`) | 300 MB للملف (`-max-size=314572800` في `infra/compose.yml`) | قسّم الفيديو أو اخفض جودته؛ رفع الحد قرار أمني يُناقش أولا |
| `media_too_large` أو `file_too_large` من الواجهة البرمجية | حد الوحدة (إملاء صوتي، وسائط الطاقم، ملفات SNACR) | ملف أصغر |
| `/internal/sms/inbound` | 16 KB في Caddy | سليم: رسالة قصيرة لا تتجاوزه |

#### 19.5.11 `429 Too Many Requests`

| أين | المعنى | ما تفعله |
|---|---|---|
| من الواجهة البرمجية للمستعمل | حد الطلبات (يحمي البلاغ المجهول من الإغراق) | انتظر دقيقة ثم أعد؛ إن أصاب كل أجهزة شبكة واحدة معا فأبلغ عنه مع الوقت والشبكة (الحد يُحسب لكل جهاز عبر Caddy، `EDGE_PROXY_IP`) |
| في السجل: `glofas.fetch_failed ... http_429` | مزوّد خارجي يطلب التمهّل | تحذير عادي، يُعاد في الدورة التالية (القسم 7) |
| `toomanyrequests` عند `docker pull` | حد Docker Hub | انتظر، أو حزمة الصور (القسم 13.4) |

#### 19.5.12 `500 Internal Server Error`

```bash
$DC logs --tail 200 api 2>&1 | grep -B2 -A25 'Traceback' | tail -40
$DC logs --tail 20 migrate
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `UndefinedTable` أو `UndefinedColumn` | الترحيلات لم تُطبَّق (القاعدة أقدم من الشيفرة) | `$DC up -d migrate` ثم `$DC logs migrate` (ينتهي بـ `Exited (0)`) ثم `$DC up -d api worker` |
| `ConnectionRefused` إلى خدمة | خدمة تابعة متوقفة | `$DC ps -a` و `up -d` لها |
| غير ذلك | خلل في الشيفرة | آخر 40 سطرا (دون أسرار)، مع الوقت والصفحة، إلى الدعم |

#### 19.5.13 `502 Bad Gateway`

Caddy حيّ، والخدمة التي يمرّر إليها لا تجيب.

```bash
$DC logs --tail 100 caddy 2>&1 | grep -iE 'dial|upstream|no such host|refused' | tail -10
$DC ps -a
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `dial tcp: lookup maps ... no such host` على `/maps/*` | الملف `maps` غير مشغّل: سليم، والتطبيقات تعود إلى الخريطة المضبوطة | شغّله إن احتجته (القسم 12.1) |
| `lookup <الخدمة>: no such host` لغير `maps` | الخدمة غير موجودة أو متوقفة | `$DC up -d <الخدمة>` (`api`، `dashboard`، `portal`، `keycloak`، `tusd`) |
| `connection refused` | الخدمة تعيد الإقلاع | `$DC logs <الخدمة>` (19.3.3) |
| الأمر بعد `up -d` مباشرة، ويزول خلال دقائق | الخدمات لم تجهز بعد | انتظر حتى `healthy` |

#### 19.5.14 `503 Service Unavailable`

| أين | المعنى | ما تفعله |
|---|---|---|
| `/health/ready` و `"database":"error: ..."` | القاعدة لا تجيب: الواجهة البرمجية تُخرج نفسها من الخدمة | `$DC ps postgres` و `$DC logs --tail 50 postgres`؛ وقرص ممتلئ؟ (19.3.6) |
| Keycloak بعد إعادة التشغيل | لا يزال يقلع | انتظر دقيقتين حتى `healthy` |

#### 19.5.15 `504 Gateway Timeout`

الخدمة خلف Caddy لم تجب في الوقت. غالبا تقرير ثقيل أو تصدير كبير أو قاعدة مثقلة.

```bash
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}'
$DC logs --tail 50 api 2>&1 | grep -iE 'timeout|slow|cancel'
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `postgres` أو `api` قرب 100% CPU | ضغط مؤقت (فهرسة، `backfill`، تصدير) | انتظر انتهاء العملية؛ شغّل الأعمال الثقيلة خارج أوقات الذروة |
| `MemUsage` قرب الحد | ذاكرة | 19.3.3 (`OOMKilled`) |
| يتكرر على صفحة واحدة دائما | استعلام بطيء | أبلغ عنه مع اسم الصفحة والمرشحات |

### 19.6 الشهادات (TLS)

```bash
curl -sSv https://api.site.himaya/health/ready -o /dev/null 2>&1 | grep -iE 'subject|issuer|expire|SSL|certificate'
$DC logs --tail 100 caddy 2>&1 | grep -iE 'tls|acme|certificate|challenge' | tail -10
```

| النتيجة أو رسالة المتصفح | المعنى | ما تفعله |
|---|---|---|
| `NET::ERR_CERT_AUTHORITY_INVALID` و `issuer: Caddy Local Authority` | `CADDY_TLS=internal`: الشهادة من سلطة Caddy المحلية، والجهاز لا يثق بها | ثبّت جذرها على أجهزة العرض (أسفله) |
| `ERR_CERT_COMMON_NAME_INVALID` | فتحت بعنوان IP أو اسم غير الأسماء الخمسة | افتح بالاسم المضبوط في `*_HOST` |
| `ERR_CERT_DATE_INVALID` | وقت الجهاز أو الخادم خاطئ | صحح الوقت (القسم 3.2، والجهاز) |
| في سجل Caddy: `challenge failed` أو `no such host` مع ACME | Let's Encrypt لا يصل إلى الاسم: اسم داخلي، أو 80/443 مغلقان من الإنترنت | أسماء داخلية: `CADDY_TLS=internal` أو شهادة المؤسسة (القسم 11.1، الخطوة 6)؛ أسماء عامة: DNS العام والجدار الناري (11.3) |
| `curl: (60) SSL certificate problem` في اختبار على الخادم | curl لا يعرف الجذر المحلي | `curl --cacert root.crt ...` |
| التطبيق على الهاتف لا يتصل والمتصفح يتصل | الهاتف لا يثق بالجذر المحلي، أو التطبيق بُني دون قبول سلطات الهاتف | ثبّت الجذر على الهاتف (أسفله) وابنِ التطبيقات بخيار `trust_user_ca` (مهمة APK على GitHub، أو `EHIMAYA_TRUST_USER_CA=true` قبل `flutter build`)، وبعناوين الخادم نفسها (`API_BASE_URL` و`AUTH_BASE_URL`، القسم 14.2) |
| التطبيق لا يجد الخادم (`Failed host lookup`) | الهاتف لا يستعمل DNS المؤسسة: الأسماء الداخلية لا تُحلّ عبر شبكة الهاتف | صِل الهاتف بشبكة Wi-Fi المؤسسة التي يوزّع موجّهها DNS الداخلي |

تثبيت جذر Caddy المحلي على حاسوب Windows للعرض:

```bash
$DC cp caddy:/data/caddy/pki/authorities/local/root.crt ./caddy-root.crt     # على الخادم
```

```powershell
scp ehimaya@<عنوان الخادم>:/opt/ehimaya/caddy-root.crt .
Import-Certificate -FilePath .\caddy-root.crt -CertStoreLocation Cert:\LocalMachine\Root     # PowerShell كمسؤول
```

ثم أغلق المتصفح كليا (كل نوافذه) وأعد فتحه. الملف شهادة عامة لا سر فيها، لكنه يمنح الثقة لكل ما توقّعه هذه السلطة: لا يُثبَّت إلا على أجهزة
التجربة، ويُحذف بعدها.

على هاتف أندرويد: انقل `caddy-root.crt` إلى الهاتف، ثم الإعدادات ← الأمان ← التشفير وبيانات الاعتماد ← تثبيت شهادة ←
شهادة CA. تطبيقات المنظومة لا تقبل هذه الشهادة إلا إذا بُنيت بخيار `trust_user_ca` (مهمة APK على GitHub)، وإلا تبقى على
سلطات أندرويد وحدها كما في الإنتاج بأسماء عامة.

### 19.7 الخدمات الاختيارية: الأعراض الشائعة

| السؤال | الفحص | إذا كانت النتيجة | فافعل |
|---|---|---|---|
| البحث لا يستعمل OpenSearch | `$DC run --rm worker python -m app.modules.knowledge.cli status` | `"backend": "postgres"` | `OPENSEARCH_URL` في `.env` ثم `$DC up -d api worker` (19.3.4، والقسم 9) |
| `backfill` يتوقف بـ `KeyError: <Kind.REGISTER ...>` | `git log -1 --oneline` | شيفرة أقدم من PR 386 | حدّث (13.3)، أو `--kinds` كما في «دعم تقني» القسم 9 |
| `routing-prepare` يرفض البصمة | `sha256sum /tmp/tunisia-*.osm.pbf` | لا تطابق `ROUTING_OSM_SHA256` | انسخ الحروف الـ64 كاملة (القسم 9) |
| التضاريس مثبّتة والانحدار 0 | `$DC logs api 2>&1` وابحث عن `terrain.absent` | السطر موجود بتاريخ أقدم من التثبيت | `$DC restart api` (والقسم 9): `api` تفحص النموذج عند إقلاعها فقط |
| `knowledge.cli status` يُظهر `report: unembedded 2` بعد تشغيل `ai` والفهرسة | `$DC exec api python -m app.modules.knowledge.cli status` | `procedure` بـ `unembedded: 0` و `report` لا | طبيعي: معنى البلاغ يُحسب عند وصوله بخدمة `ai`، وبلاغات اختبار الدخان وصلت قبلها؛ كل بلاغ جديد يُحسب آليا |
| `ai` و `vision` و `ollama` بحالة `healthy` و `api` لا تستعملها | `$DC exec api printenv AI_SERVICE_URL VISION_SERVICE_URL OLLAMA_URL` | أسطر فارغة | `api` أُنشئت قبل إضافة العناوين إلى `.env`: `$DC up -d api worker` ثم أعد `printenv` (19.3.4) |
| أهداف Prometheus `api` و `worker` بحالة `down` (`unable to read authorization credentials`)، و `mediamtx` (`unable to read basic auth password`) | `$DC --profile monitoring exec prometheus wget -qO- localhost:9090/api/v1/targets` | الخطأ نفسه في `lastError` | ملفات `infra/monitoring/secrets/*` بصلاحية 0400 لمستخدم الخادم، و Prometheus يعمل بالمستخدم `nobody` (65534): `sudo chown 65534:65534 infra/monitoring/secrets/*` (تبقى 0400)، والأهداف `up` خلال 30 ثانية تقريبا؛ `10-monitoring.sh` يفعل ذلك في نسخه الحالية (القسم 11.6). وخدمة المقاييس في هذا الملف اسمها `backup-metrics` لا `node-exporter` |
| Grafana: `Login failed: IdP did not return a role attribute` | `$DC logs --since 10m api 2>&1` وابحث عن `/api/v1/monitoring/grafana-user` | `404` | صورة `api` أقدم من المراقبة: `$DC build api worker` ثم `$DC up -d api worker` (القسم 11.6.1) |
| Grafana لا تُنشئ مجلداتها، وسجلها يقول `too many consecutive incorrect login attempts` على `/api/folders/ehimaya-tech` | `$DC --profile monitoring logs --tail 30 grafana-init` | فشل الدخول بحساب المدير | Grafana أقلعت أول مرة قبل `GRAFANA_ADMIN_PASSWORD` في `.env` فاحتفظت بكلمة المرور الافتراضية: `grafana cli admin reset-admin-password` بالقيمة التي في `.env`، ثم انتظر 5 دقائق (القفل)، ثم `$DC --profile monitoring up -d --force-recreate grafana-init` (القسم 11.6.1) |
| خدمة `ai` لا تبدأ | `$DC --profile ai logs --tail 50 ai` | تنزيل النماذج جارٍ | انتظر (عدة GB أول مرة، القسم 9) |
| بطاقة «مهلة الخمول» تقول إن Keycloak لم يقبل التغيير | `$DC logs api 2>&1` وابحث عن `keycloak.session_idle_refused` | `reason: http_403` | حساب الخدمة دون `manage-realm`: امنحه كما في القسم 8، ثم احفظ المدة من جديد |
| | | `token_401` أو `ConnectError` | سر `KEYCLOAK_ADMIN_CLIENT_SECRET` أو `KEYCLOAK_ADMIN_URL` (القسم 6.1)، ثم `$DC up -d api` |
| لوحة «النسخ الاحتياطي» في Grafana: «آخر نسخة أساسية منذ» يتجاوز 26 ساعة (التنبيه `BaseBackupMissing`) | `$DC logs --tail 30 backup` | `no pg_hba.conf entry for replication connection` | خادم أقدم من 2026-12-07: صورة PostgreSQL دون سطر `replication`. حدّث (13.3) ثم `$DC build postgres && $DC up -d postgres backup`، وجرّب `$DC exec -u postgres backup sh /backup/backup.sh once` |
| الحاوية `backup` تعيد التشغيل كل دقيقة، ولا نسخة قاعدية أبدا | `$DC logs --tail 10 backup` | `cannot create /metrics/.ehimaya_backup.prom.N: Permission denied` بعد سطر `daemon:` | المجلدان `/metrics` و `/archive` (المجلدان `backupmetrics` و `pgarchive`) ملك root والحاوية تعمل بالمستعمل postgres: خادم ركّب قبل 2026-12-08. `$DC run --rm --no-deps --user root --entrypoint sh backup -c 'chown -R postgres:postgres /metrics /archive'` ثم `$DC restart backup` ونسخة يدوية `$DC exec -T backup sh /backup/backup.sh once` (القسم 13.1). الصورة الحالية تنشئ المجلدين بالمالك الصحيح |
| `/data` ممتلئ، سجل postgres: `archive command failed` و `No space left on device`، والنسخة اليدوية تنتظر `still waiting for all required WAL segments` | `df -h /data` و `$DC run --rm --no-deps --entrypoint sh backup -c 'du -sh /archive/wal /archive/base'` | `/archive/wal` بعشرات الجيغا | ملفات WAL غير مضغوطة (خادم أقدم من 2026-12-08): حدّث وأعد بناء postgres (13.3). دون نسخة قاعدية كاملة احذف أرشيف WAL وحده ثم نسخة جديدة (القسم 13.1 «دعم تقني»)؛ لا تحذف أبدا من `pg_wal` |
| | | `could not connect` أو `password authentication failed` | `POSTGRES_PASSWORD` في `.env` يختلف عن كلمة سر `postgres` في القاعدة (القسم 13) |
| إطار «لوحات المراقبة» في اللوحة فارغ أو «refused to connect» | `curl -sI https://<GRAFANA_HOST>/login` | `200` أو `302` | صفحة دخول Keycloak لا تُعرض في إطار: «الدخول إلى Grafana» فوق الإطار مرة واحدة (11.6.1) |
| | | `502` | Grafana متوقف: `$DC --profile monitoring up -d grafana` ثم `$DC --profile monitoring logs --tail 30 grafana` |
| | | لا جواب أو اسم غير معروف | سجل DNS لـ `GRAFANA_HOST` (11.6.1، و19.4) |
| | | `403` من حاسوب داخلي | Grafana داخلي فقط: عنوان الحاسوب خارج `GRAFANA_ALLOW` (مبدئيا الشبكات الخاصة)، أو هو `DMZ_PROXY_IP`. أضف شبكته في `.env` (`GRAFANA_ALLOW=10.10.70.0/24 10.10.80.0/24`) ثم `$DC up -d caddy` (11.6.1) |
| لوحات Grafana للقاعة أو اللجنة فارغة («محجوب أو لا معطى») | `$DC exec prometheus wget -qO- 'http://localhost:9090/api/v1/query?query=count(ehimaya_grafana_allow)'` | `0` أو لا نتيجة | لا حساب دخل Grafana خلال يومين، أو الحلقة `statistics` موقوفة: ادخل مرة ثم انتظر 30 ثانية؛ تحقق من الفكرة في صفحة الصلاحيات |
| | | عدد موجب | الإحصائية أو اللوحة محجوبة عن هذا الحساب أو دوره («محتويات لوحات Grafana» في صفحة الصلاحيات) |
| Grafana يرفض الدخول «Login failed» | `$DC logs --tail 20 api 2>&1` وابحث عن `grafana-user` | `403` | الحساب بلا مكان من الأماكن الثلاثة أو حُجبت عنه الفكرة «لوحات المراقبة Grafana» في صفحة الصلاحيات |
| | | `401 mfa_required` | الحساب دون مصادقة ثنائية: فعّلها (القسم 8) |

### 19.7.1 هاتف أندرويد بوابةً للرسائل القصيرة (عرض فقط)

الإعداد كاملا في [`docs/sms-phone-gateway.md`](sms-phone-gateway.md). الحالات هنا بترتيب مرور الرسالة: الحاسوب، ثم الكابل،
ثم الهاتف، ثم المنظومة، ثم الرد. الأوامر من جذر المشروع على الحاسوب الذي يشغّل المنظومة.

**الفحص الأول:**

```bash
adb devices
adb reverse --list
$DC exec api printenv SMS_PHONE_URL SMS_PHONE_USERNAME           # لا تطبع كلمة السر ولا مفتاح التوقيع
$DC logs --since 10m api 2>&1 | grep -iE 'sms|phone|otp' | tail -20
```

#### 19.7.1.1 الواجهة البرمجية ترفض الإقلاع: `SMS_PHONE_SIGNING_KEY and SMS_PHONE_URL must be empty`

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| الرسالة في `$DC logs api` و `APP_ENV=production` (ملفات `compose.prod.yml`) | بوابة الهاتف للعرض فقط، والإنتاج يرفضها عمدا | لا تضعها على خادم الإنتاج: العرض على حزمة العرض أو حاسوب محمول. على خادم الإنتاج فرّغ قيم `SMS_PHONE_*` في `.env` ثم `$DC up -d api worker` |

#### 19.7.1.2 الحاسوب لا يرى الهاتف

| نتيجة `adb devices` | المعنى | ما تفعله |
|---|---|---|
| القائمة فارغة | الهاتف غير متصل أو تصحيح USB معطّل، أو الكابل للشحن فقط | فعّل «تصحيح USB» (خيارات المطوّر)، وجرّب كابلا آخر ومنفذا آخر، ثم أعد `adb devices` |
| `unauthorized` | طلب الثقة لم يُقبل على الهاتف | افتح قفل الهاتف واقبل «السماح بتصحيح USB» (مع «السماح دائما»)؛ إن لم يظهر: `adb kill-server` ثم `adb devices` |
| `offline` | الاتصال عالق | افصل الكابل وأعد وصله، ثم `adb kill-server && adb devices` |
| `adb: command not found` (أو `n'est pas reconnu`) | أدوات Platform-Tools غير مثبّتة أو خارج `PATH` | ثبّتها (الدليل، «ما يلزم»)، أو شغّل `adb` من مجلدها |
| `device` | سليم | الحالة 19.7.1.3 |

#### 19.7.1.3 الرسالة تصل إلى الهاتف ولا يظهر البلاغ في القاعة

في الهاتف: تطبيق SMS Gateway ← **Settings ← Webhooks ← Delivery queue**، وعلى الحاسوب `adb reverse --list`:

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `adb reverse --list` لا يُظهر `tcp:8000`، أو الطابور يقول `connection refused` | النفق ضاع بعد فصل الكابل أو إعادة تشغيل الهاتف | `adb reverse tcp:8000 tcp:8000`؛ التطبيق يعيد الإرسال وحده (يحتفظ بالرسائل نحو يومين) |
| النفق حاضر و `connection refused` | المنظومة لا تستمع على `127.0.0.1:8000` في الحاسوب | `$DC ps api` و `curl -sS http://127.0.0.1:8000/health/ready` (19.3) |
| `401` | مفتاح التوقيع في التطبيق لا يطابق `SMS_PHONE_SIGNING_KEY` | انسخ المفتاح من **Settings ← Webhooks ← Signing Key** إلى `.env` (8 أحرف أو أكثر)، ثم `$DC up -d api` (لا `restart`، 19.3.4) |
| `404` | `SMS_PHONE_SIGNING_KEY` فارغ في الحاوية | اضبطه في `.env` ثم `$DC up -d api`؛ تحقق بأن `$DC exec api printenv SMS_PHONE_URL` غير فارغ |
| لا محاولة في الطابور | الـ webhook غير مسجّل في التطبيق | أعد أمر التسجيل (الدليل، الخطوة 4)، ويجيب الهاتف بسطر فيه `"id":"ehimaya"` |
| `200` والبلاغ غائب | النص لا يبدأ بـ `EH1` أو `EH2`، فأُهمل (سليم)؛ أو تجاوز الحد (10 بلاغات في الساعة لكل رقم) | أرسل النص حرفيا كما في الدليل (الخطوة 5)؛ أو انتظر ساعة |

#### 19.7.1.4 البلاغ ظهر ولم يصل رد برمز المتابعة

```bash
$DC logs --since 10m api 2>&1 | grep -iE 'sms.*(fail|error|refused)|phone' | tail -10
curl -sS -m 5 -o /dev/null -w '%{http_code}\n' -u "<اسم المستخدم>:<كلمة السر>" "$(grep ^SMS_PHONE_URL= .env | cut -d= -f2)/webhooks"
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `000` | المنظومة لا تصل إلى الهاتف: عنوان تغيّر، أو ليسا على نفس الشبكة، أو Local Server متوقف | العنوان كما يعرضه التطبيق في `SMS_PHONE_URL` (يتغيّر مع شبكة Wi-Fi)، و **Start** في التطبيق؛ دون Wi-Fi مشترك: `adb forward tcp:8080 tcp:8080` و `host.docker.internal:8080` (الدليل، الخطوة 3) |
| `401` | اسم المستخدم أو كلمة السر في `.env` غير مطابقين | انسخهما من الشاشة الرئيسية للتطبيق، ثم `$DC up -d api` |
| `200` والرسالة لم تخرج | الهاتف قبل الطلب ولم يرسل: لا رصيد، أو التطبيق أُوقف في الخلفية | رصيد الشريحة؛ أوقف «تحسين البطارية» للتطبيق (الدليل، 1.3)؛ وسجل الرسائل في التطبيق يُظهر حالة كل رسالة وسبب فشلها |

#### 19.7.1.5 رمز الدخول بالهاتف (OTP) لا يصل

Keycloak يطلب من الواجهة البرمجية إرسال الرمز (`/internal/auth/otp-sms`)، وهي ترسله عبر بوابة الرسائل نفسها (الهاتف في العرض).

```bash
$DC logs --since 10m keycloak 2>&1 | grep -i 'ehimaya-phone-otp' | tail -5
$DC logs --since 10m api 2>&1 | grep -iE 'otp_sms' | tail -5
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `OTP_SMS_SECRET is not set (24 characters or more), phone sign-in is off` | السر غائب أو أقصر من 24 حرفا: الدخول بالهاتف معطّل، والواجهة البرمجية تجيب `404` | سر واحد من 24 حرفا أو أكثر في `OTP_SMS_SECRET` (`openssl rand -hex 16`)، يقرؤه Keycloak و `api` معا، ثم `$DC up -d keycloak api` |
| `401 invalid_signature` | السر مختلف بين الخدمتين، أو الساعة منحرفة أكثر من 5 دقائق | نفس `.env` للخدمتين و `up -d` لكلتيهما؛ `timedatectl` (القسم 3.2) |
| `otp_sms.rate_limited` (`429`) | أكثر من 6 رموز في الساعة للرقم نفسه | انتظر ساعة (حماية من الإغراق) |
| `503 sms_unavailable` | لا بوابة رسائل مضبوطة | قيم `SMS_PHONE_*` (العرض) أو `SMS_HTTP_*` (المشغّل، القسم 12) |
| `otp_sms.failed` (`502`) | البوابة رفضت الرسالة | الحالة 19.7.1.4 |

### 19.8 جهاز المطوّر والمنظومة المستقلة

| السؤال | الفحص | إذا كانت النتيجة | فافعل |
|---|---|---|---|
| اختبارات الواجهة البرمجية محليا (دون Docker) تفشل في الحجب: `test_buildings` يجيب `200` بدل `403` أو `404` | `psql "$DATABASE_URL" -c "select current_user"` | `ehimaya` (مالك القاعدة، يتجاوز أمان مستوى الصفوف) | `DATABASE_URL` على الدور `ehimaya_app`، و `MIGRATION_DATABASE_URL` على المالك `ehimaya`، كما في `.github/workflows/ci.yml`. القاعدة المحلية: `postgresql-16` و `postgresql-16-postgis-3` و `postgresql-16-pgvector`، ثم `initdb` و `infra/postgres/initdb/20-ehimaya.sh` |
| عطل في المنظومة المستقلة (`./eh`، المتجر، الحزم، سجل التدقيق) | — | — | `standalone/docs/الدليل.md` §16 (نفس الصيغة) |
| `scripts/demo.sh up` على حاسوب Windows (WSL) يفشل بـ `cannot assign requested address` | `ip -4 addr \| grep <DEMO_LAN_IP>` داخل Ubuntu | لا شيء | الشبكة المعكوسة غير مفعّلة (`networkingMode=mirrored` في `.wslconfig`، Windows 11 22H2 أو أحدث) أو الحاسوب ليس على شبكة العرض بعنوانه الثابت: دليل التشغيل الخامس (`docs/operator-guides/05-laptop-demo.md`)، القسمان 3.2 و 9.2 |
| العرض على حاسوب WSL: المتصفح على الحاسوب يفتح اللوحة والهاتف لا يصل (مهلة) | `Get-NetFirewallHyperVRule` في PowerShell | لا قاعدة `EHimaya-Demo-*` | جدار Hyper-V يمنع الوارد إلى WSL: القواعد في الدليل الخامس، القسم 9.4، و `Get-NetConnectionProfile` على `Private` |
| العرض على حاسوب 8 غ.ب: حاوية تتوقف `exit code: 137` أو البناء `Killed` | `free -h` و `docker stats --no-stream` | `available` أقل من 300 م.ب | `OPENSEARCH_HEAP=512m` و `OPENSEARCH_MEM_LIMIT=1g` في `.env.demo`، لا ملفات `ai` ولا `vision` ولا `monitoring`، وإغلاق برامج Windows؛ ثم `scripts/demo.sh start` (الدليل الخامس، القسمان 1 و 8) |

### 19.10 تطبيقات الهاتف: التنزيل والتثبيت

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| رابط التنزيل أو صفحة التشغيل «لا يعمل» (404 أو طلب الدخول) | GitHub لا يعطي «Artifacts» إلا لمن سجّل الدخول، حتى في مستودع عام | سجّل الدخول في متصفح الحاسوب، ثم المستودع ← Actions ← APK ← آخر تشغيل بعلامة ✓ ← «Artifacts» |
| لا يظهر قسم «Artifacts» | الصفحة مفتوحة في تطبيق GitHub على الهاتف، أو التشغيل لم ينته أو فشل | افتحها في متصفح الحاسوب؛ دائرة صفراء: انتظر؛ ✗ حمراء: افتح الخطوة الفاشلة وانقل آخر أسطرها |
| `e-himaya-apk` منتهي (expired) | مرّت 30 يوما على التشغيل | أعد «Run workflow» بنفس العناوين (14.4) |
| أسماء الملفات تنتهي بـ `-test` | أسرار مفتاح التوقيع غير موجودة: موقّعة بمفتاح التجربة | تصلح للتجربة؛ قبل تثبيت نسخة موقّعة لاحقا احذف نسخة `-test` من الهاتف |
| «التطبيق غير مثبَّت» أو «تعارض الحزمة» | نسخة بنفس المعرّف موقّعة بمفتاح آخر مثبتة على الهاتف | احذف القديمة ثم ثبّت؛ بعدها ابق على مفتاح واحد (14.1) |
| التطبيق يفتح ولا يدخل، «Failed host lookup» أو خطأ شهادة | الهاتف لا يحلّ اسم الخادم أو لا يثق بجذره | §19.4 (Wi-Fi المكتب) و§19.6 (شهادة CA)، وبناء بـ `trust_user_ca` |
| `Invalid parameter: redirect_uri` عند الدخول من تطبيق المواطن | عميل Keycloak بالرابط القديم | §19.5.4 |

### 19.11 الدخول: رمز التحقق بالبريد أو SMS لا يصل، أو يُطلب الرمز من جديد

```bash
grep -c '^OTP_SMS_SECRET=.\{24,\}' .env                    # 1 منتظر
$DC logs --tail 80 keycloak 2>&1 | grep -E 'ehimaya-(staff|email|sms)-code'
$DC logs --tail 80 api 2>&1 | grep -E 'staff_code\.'
$DC run --rm keycloak-sync 2>&1 | tail -5
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `0` في السطر الأول، أو في سجل Keycloak `OTP_SMS_SECRET is not set` | السر غائب: الصفحة تقول «تعذّر إرسال الرمز الآن» | أضفه كما في القسم 8 («طرق التحقق الثنائي»)، ثم `$DC up -d keycloak api` |
| `staff_code.failed channel=email error=SMTPAuthenticationError` (أو `SMTPServerDisconnected`، `OSError`) | خادم SMTP رفض الحساب أو لا يُبلغ | راجع `SMTP_HOST` و `SMTP_PORT` و `SMTP_STARTTLS` و `SMTP_USERNAME`، وكلمة المرور في `.env`؛ من الخادم: `nc -vz <خادم SMTP> 587`؛ ثم `$DC up -d api` |
| `the API refused the email code (HTTP 503)` | `SMTP_HOST` فارغ (أو مزود SMS غير مضبوط لـ `sms`) | اضبطه (القسم 11.2)، ثم `$DC up -d api` |
| الصفحة: «هذه الطريقة غير متاحة لحسابك» | مدير النظام حجبها لهذا الحساب أو لدوره (403 `feature_hidden`) | صفحة الصلاحيات ← «الدخول والتحقق الثنائي»؛ أو يدخل الموظف بتطبيق المصادقة |
| الصفحة: «لا يوجد رقم هاتف جوال في حسابك» | الحساب بلا `phone_number` | صفحة «الحسابات» ← «تعديل الأدوار والهاتف» ← الرقم (+216 و8 أرقام) |
| الرمز وصل لكن «رمز خاطئ» ثم «انتهت صلاحية الرمز» | ثلاث محاولات خاطئة، أو أكثر من 5 دقائق | «إرسال رمز جديد» (بعد دقيقة) |
| `keycloak-sync`: `could not add ehimaya-email-code (the image must carry the e-Himaya providers of 2026-12-07)` | صورة Keycloak قديمة | `$DC up -d --build keycloak` (أو `pull` لصور الإصدار) ثم `keycloak-sync` من جديد |
| لا خيار «طريقة أخرى» تحت حقل الرمز | المسار لم يُحدَّث في فضاء مثبّت من قبل | `$DC run --rm keycloak-sync` حتى سطر `flow «ehimaya second factor»` |
| اللوحة تطلب الدخول برمز التطبيق كل 5 دقائق تقريبا (401 `mfa_required` بعد كل تجديد للرمز) | قبل 2026-12-07 كانت صلاحية إثبات العامل الثاني صفر ثانية، فيضيع من الرمز المجدَّد | `keycloak-sync` الحالي يجعلها مدة الجلسة: سطر `amr reference of ... valid for the session` |

### 19.12 بوابة DMZ: الطلب يصل من الإنترنت ولا يصل إلى المنظومة، أو يُحجب

**السؤال:** المنظومة تعمل داخل الديوان، ومن الإنترنت تظهر صفحة خطأ (502، 403، 429) أو لا شيء. هل العطل في البوابة، أم في
الطريق إلى الداخل، أم في جدار التطبيقات؟

**الأوامر** (على خادم DMZ، من `/opt/ehimaya`):

```bash
scripts/install/18-dmz-edge.sh check                                   # يسمّي أول فحص يفشل
docker logs --tail 40 ehimaya-dmz-edge-1 2>&1 | grep -iE 'error|dial|x509|certificate'
sudo tail -3 /var/log/ehimaya-dmz/coraza/audit.log | jq -r '.transaction.request.uri, (.messages[]?.data.id)'
nc -vz -w 3 <INNER_IP> 443
```

| النتيجة | المعنى | ما تفعله |
|---|---|---|
| `nc` ← `timed out`، وفي السجل `dial tcp ... i/o timeout` | الجدار الداخلي لا يمرّر 443 من DMZ | السطر 1 في §20.3.2، دون NAT |
| في السجل `x509: certificate signed by unknown authority` | جذر Caddy الداخلي تغيّر | §20.4.1 (الخطوة 4/4) ثم §20.4.3، ثم `docker restart ehimaya-dmz-edge-1` |
| 403 وفي سجل التدقيق رقم قاعدة (مثل `942100`) | جدار التطبيقات حجب الطلب | إن كان طلبا سليما من المنظومة: استثناء ضيّق (§20.5.3)؛ وإن كان مسحا أو هجوما: لا شيء |
| 403 على `/admin` أو `/realms/master` من الخارج | الرفض المقصود | إدارة Keycloak من شبكة الإدارة على الاسم الداخلي (§20.10) |
| 429 لكل المستعملين معا | الخادم الداخلي يرى كل الطلبات من عنوان DMZ | `DMZ_PROXY_IP` (§20.4.1)، ولا NAT بين DMZ والداخل |
| `could not get certificate` في السجل، والمتصفح: تحذير الشهادة | ACME لا يصل إلى المنفذ 80 | السطر 2 في §20.3.1 وسجلات A العامة (§20.4.5) |
| `check` كله ✔ والخارج لا يصل | الطريق من الإنترنت | من 4G: `nmap -Pn -p 80,443 <PUBLIC_IP>`؛ `filtered`: الجدار الخارجي أو حماية DDoS لدى المشغّل |

### 19.9 دعم تقني (القسم 19): كيف يُغذّى هذا القسم

هذا القسم سجل حيّ (Yamen، 2026-12-07، قاعدة ثابتة): كل عطل يُعترض في أي عمل على المنظومة (تنصيب، تحديث، نشر، تجربة)
ويستحق تدخلا فنيا يُضاف إليه، فلا يُحلّ العطل نفسه مرتين.

1. من يعترض العطل يدوّن: العَرَض (الرسالة أو الرمز كما ظهر)، الأوامر التي كشفته، النتائج الممكنة، والحل الذي نجح.
2. يُضاف سطرا في جدول الحالة المطابقة أعلاه، أو حالة جديدة بصيغتها: السؤال، الأوامر، ثم جدول القرار.
3. إن مسّ خطوة من خطوات التنصيب يُضاف سطره أيضا في «دعم تقني» القسم المعني، وإن غيّر طريقة تنفيذ الخطوة ففي §0.2،
   ويُصلَح السكربت المعني في طلب الدمج نفسه (القاعدة في `CLAUDE.md`).
4. لا يُدوَّن عنوان داخلي حقيقي ولا اسم شبكة ولا سر: أمثلة فقط (`site.himaya`، `<عنوان الخادم>`، `<AD_IP>`).

## 20. التركيز في منطقة DMZ: فتح المنظومة على الإنترنت

هذا القسم يجيب عن سؤالين (يامن، 2026-12-07): هل يبقى الخادم محليا أم يُوصل بالإنترنت؟ وكيف يُركَّز إن وُصل؟ الجواب
المختصر: **المنظومة الوطنية لا تُوصل بالإنترنت إلا عبر منطقة DMZ**، والخادم الذي يحمل المعطيات لا يصله الإنترنت أبدا.
ومن لا يحتاج الإنترنت (عرض، تكوين، تجربة داخل الديوان) يبقى على **المتغيّر المحلي المعزول** (§20.11).

كل الأوامر مجرّبة. الملفات في [`infra/dmz/`](../infra/dmz/)، والسكربت [`scripts/install/18-dmz-edge.sh`](../scripts/install/18-dmz-edge.sh)
ينفّذ الخطوات ويفحصها. العناوين في الأمثلة **أمثلة فقط** (نطاقات توثيق): تُعوَّض بعناوين الديوان عند التنفيذ.

### 20.1 القرار: محلي أم متصل بالإنترنت؟

| | محلي معزول (§20.11) | متصل عبر DMZ (§20.2 إلى §20.10) |
|---|---|---|
| من يصل إلى المنظومة | أجهزة شبكة الديوان وحدها (قاعات العمليات، الإدارة، الهواتف على Wi-Fi الديوان) | كل ما سبق، والمواطنون وتطبيقات الهاتف والمؤسسات من أي مكان |
| تطبيق المواطن والتبليغ من الشارع | لا يعمل خارج الشبكة | يعمل |
| إشعارات الهاتف (Firebase) والطقس (Open-Meteo) | لا (أو عبر مخرج مضبوط، §20.8) | نعم، عبر قائمة الخروج المسموح (§20.8) |
| سطح الهجوم | الشبكة الداخلية وحدها | الإنترنت: يتطلب DMZ و WAF و IDS ومراقبة يومية |
| التدقيق قبل الفتح (ANCS) | تدقيق داخلي | إلزامي قبل الفتح للعموم (§20.12) |
| متى | التجربة الحالية، العرض، التكوين | الإطلاق الوطني |

**التوصية:** تبقى التجربة الحالية محلية (الخادم الحالي على شبكة الديوان، منطقة `site.himaya` الداخلية، شهادة Caddy
الداخلية). يُفتح على الإنترنت حين يبدأ التبليغ من المواطنين، وبالترتيب: DMZ أولا (هذا القسم)، ثم أسبوع رصد، ثم التدقيق، ثم الفتح.
والخادم الحالي لا يتغيّر: يصبح «الخادم الداخلي» في المخطط أسفله، ويُضاف إليه خادم صغير واحد في DMZ.

### 20.2 المعمارية ومخطط العناوين

ثلاث مناطق يفصلها جداران. الإنترنت لا يرى إلا خادم DMZ، وخادم DMZ لا يرى من الداخل إلا المنفذ 443 للخادم الداخلي.

```text
               INTERNET  (citizens, mobile apps, institutions)
                               |  TCP 80, 443 / UDP 443  (operator anti-DDoS upstream)
                +------------------------------+
                | OUTER FIREWALL  (20.3.1)     |
                +------------------------------+
                               |
+--------------------------------------------------------------------- DMZ --+
|                                                                            |
|               +------------------------------+                             |
|               | DMZ HOST  <DMZ_HOST>         |                             |
|               | Caddy + Coraza WAF           |                             |
|               | Suricata IDS                 |                             |
|               | no data, no secrets          |                             |
|               +------------------------------+                             |
|                                                                            |
+----------------------------------------------------------------------------+
                               |  TCP 443 only (TLS, no NAT)
                +------------------------------+
                | INNER FIREWALL  (20.3.2)     |---- management / VPN (2 factors)
                +------------------------------+
                               |
+---------------------------------------------------------------- INTERNAL --+
|                                                                            |
| +--------------------------------+  +--------------------------------+     |
| | INNER SERVER  <INNER_IP>       |  | operations rooms, users        |     |
| | inner Caddy, api, worker       |  | straight to the inner server   |     |
| | PostgreSQL, Keycloak           |  | AD (DNS), mail relay           |     |
| | monitoring, backups            |  +--------------------------------+     |
| +--------------------------------+                                         |
|                                                                            |
+----------------------------------------------------------------------------+
```

قراءة المخطط: INTERNET الإنترنت، OUTER FIREWALL الجدار الخارجي، DMZ HOST خادم DMZ، INNER FIREWALL الجدار الداخلي،
INNER SERVER الخادم الداخلي (الحالي)، INTERNAL المنطقة الداخلية. كُتب بأحرف لاتينية حتى لا تنقلب أسطره في PDF و Word.

**مخطط العناوين (مثال، يُعوَّض):**

| المنطقة | الشبكة (مثال) | الأجهزة | الاسم في هذا القسم |
|---|---|---|---|
| الإنترنت | `203.0.113.10` (عنوان عام واحد) | الجدار الخارجي يحوّله إلى خادم DMZ | `<PUBLIC_IP>` |
| DMZ | `10.10.50.0/28` | خادم DMZ `10.10.50.10`، ومنفذا الجدارين `.1` و `.2` | `<DMZ_HOST>` |
| الخوادم الداخلية | `10.10.60.0/24` | الخادم الداخلي `10.10.60.10`، خادم AD `10.10.60.5`، مرحّل البريد | `<INNER_IP>`، `<AD_IP>` |
| المستعملون | `10.10.70.0/24` | قاعات العمليات، الحواسيب، Wi-Fi الديوان | `<USERS_CIDR>` |
| الإدارة و VPN | `10.10.80.0/24` | حواسيب مهندسي النظم، عنوان VPN | `<ADMIN_CIDR>` |

**مصفوفة الحركة المسموحة** (كل ما لم يُذكر ممنوع ومسجَّل):

| من | إلى | المنفذ | لماذا |
|---|---|---|---|
| الإنترنت | خادم DMZ | 443/TCP، 443/UDP | الأسماء الخمسة (HTTPS و HTTP/3) |
| الإنترنت | خادم DMZ | 80/TCP | شهادة ACME (HTTP-01) والتحويل إلى HTTPS. يُغلق إن كانت الشهادة من سلطة وطنية (TunTrust) |
| الإنترنت | خادم DMZ | 8189/UDP | اختياري: الفيديو المباشر من الهواتف (§20.7) |
| خادم DMZ | الخادم الداخلي | 443/TCP | الطريق الوحيد نحو الداخل |
| خادم DMZ | الإنترنت | 443، 80، 53، 123 | ACME، تحديثات Ubuntu و Docker، الأسماء، الوقت |
| الإدارة/VPN | خادم DMZ والخادم الداخلي | 22/TCP | SSH بالمفتاح والعامل الثاني (§20.10) |
| المستعملون | الخادم الداخلي | 443/TCP و UDP، 80، 8189/UDP | اللوحة والبوابة والبث، **مباشرة** دون المرور بـ DMZ |
| الخادم الداخلي | الإنترنت | 443 إلى أسماء محددة فقط | قائمة الخروج المسموح (§20.8) |
| الخادم الداخلي | مرحّل البريد | 587 | رموز التحقق بالبريد |
| مشغّل الهاتف (SBC) | الخادم الداخلي | 5060، 5061، RTP | خط مخصص من المشغّل، لا عبر الإنترنت ولا عبر DMZ (§12) |
| الكاميرات والطائرات | الخادم الداخلي | 8554، 1935 | من شبكتها الداخلية فقط، لا من الإنترنت |

**الأسماء (DNS مزدوج):** الأسماء الخمسة نفسها (§11.1) في مكانين: في DNS العام تشير إلى `<PUBLIC_IP>`، وفي منطقة خادم AD تبقى
تشير إلى `<INNER_IP>`. فالمستعمل داخل الديوان يصل مباشرة ولا يتوقف عمله إن انقطع الإنترنت، والمواطن يمرّ بـ DMZ. والاسم
نفسه في الحالتين فلا تتغيّر روابط Keycloak ولا التطبيقات.

**الشهادات:** على خادم DMZ شهادة عامة (ACME، `CADDY_TLS=<بريد>`)، وعلى الخادم الداخلي شهادة Caddy الداخلية
(`CADDY_TLS=internal`، الأجهزة الداخلية تثق بجذرها كما في §11). وبين الاثنين TLS أيضا: خادم DMZ يتحقق من الخادم الداخلي
بجذره (`inner-root.crt`)، فلا يمرّ أي طلب صريحا على الشبكة.

### 20.3 الجداران الناريان

القواعد هنا بصيغة جدول تُنقل سطرا سطرا إلى أي جدار (FortiGate، Palo Alto، pfSense، Stormshield...)، وبصيغة nftables
جاهزة لجدار Linux في [`infra/dmz/nftables/`](../infra/dmz/nftables/). السياسة الافتراضية في الاتجاهين: **منع وتسجيل**.

#### 20.3.1 الجدار الخارجي (الإنترنت ↔ DMZ)

| # | المصدر | الوجهة | الخدمة | الفعل | ملاحظة |
|---|---|---|---|---|---|
| 1 | أي | `<PUBLIC_IP>`، يُحوَّل (DNAT) إلى `<DMZ_HOST>` | TCP 443، UDP 443 | سماح | مع حدّ للاتصالات الجديدة لكل مصدر (60/ث) |
| 2 | أي | `<PUBLIC_IP>`، يُحوَّل (DNAT) إلى `<DMZ_HOST>` | TCP 80 | سماح | ACME والتحويل؛ يُحذف مع شهادة وطنية |
| 3 | أي | `<PUBLIC_IP>`، يُحوَّل (DNAT) إلى `<DMZ_HOST>` | UDP 8189 | سماح | §20.7 فقط |
| 4 | `<DMZ_HOST>` | أي | TCP 443، 80 | سماح | ACME، apt، Docker Hub، GitHub |
| 5 | `<DMZ_HOST>` | محلّل DNS المختار | UDP/TCP 53 | سماح | محلّل عام أو محلّل المشغّل، **لا** خادم AD |
| 6 | `<DMZ_HOST>` | أي | UDP 123 | سماح | الوقت |
| 7 | أي | الجدار نفسه | TCP 22، 443 (الإدارة) | **منع** | إدارة الجدار من شبكة الإدارة وحدها |
| 8 | أي | أي | أي | منع وتسجيل | |

وحماية DDoS (الحجم) يوفّرها المشغّل قبل الجدار (خدمة «Anti-DDoS» لدى مزوّد الربط): الجدار وحده لا يصمد أمام هجوم حجمي.

#### 20.3.2 الجدار الداخلي (DMZ ↔ الداخل)

| # | المصدر | الوجهة | الخدمة | الفعل | ملاحظة |
|---|---|---|---|---|---|
| 1 | `<DMZ_HOST>` | `<INNER_IP>` | TCP 443 | سماح | **دون NAT**: الخادم الداخلي يرى عنوان خادم DMZ نفسه |
| 2 | `<DMZ_HOST>` | `<INNER_IP>` | UDP 8189 | سماح | §20.7 فقط |
| 3 | `<DMZ_HOST>` | أي شبكة داخلية | أي | **منع وتسجيل بتنبيه** | محاولة حركة جانبية: علامة اختراق |
| 4 | `<ADMIN_CIDR>` | `<DMZ_HOST>`، `<INNER_IP>` | TCP 22 | سماح | عبر VPN بعاملين |
| 5 | `<ADMIN_CIDR>` | `<INNER_IP>` | TCP 443 | سماح | لوحة الإدارة وإدارة Keycloak |
| 6 | `<USERS_CIDR>` | `<INNER_IP>` | TCP 80، 443؛ UDP 443، 8189 | سماح | |
| 7 | `<USERS_CIDR>` | `<AD_IP>` | UDP/TCP 53 | سماح | |
| 8 | `<INNER_IP>` | أسماء §20.8 (كائنات FQDN) | TCP 443 | سماح | قائمة الخروج |
| 9 | `<INNER_IP>` | مرحّل البريد | TCP 587 | سماح | |
| 10 | `<AD_IP>` | أي | UDP/TCP 53 | سماح | موجّه DNS (§11.1) |
| 11 | `<INNER_IP>` | أي | UDP 123 | سماح | الوقت |
| 12 | `<INNER_IP>` | أي | أي | منع وتسجيل | كل خروج غير مذكور |
| 13 | أي | أي | أي | منع وتسجيل | |

#### 20.3.3 جدار Linux: ملفا nftables

على جدار يعمل بـ Linux (Ubuntu أو Debian بواجهات منفصلة):

```bash
sudo cp infra/dmz/nftables/outer-fw.nft /etc/nftables.d-outer.nft      # أو inner-fw.nft على الجدار الداخلي
sudo nano /etc/nftables.d-outer.nft            # عدّل أسطر define: الواجهات والعناوين
sudo nft -c -f /etc/nftables.d-outer.nft       # فحص دون تطبيق: لا ناتج = سليم
sudo nft -f /etc/nftables.d-outer.nft          # تطبيق (من وحدة الجدار أو جلسة لا تمرّ عبره)
sudo nft list ruleset | head -40
echo 'include "/etc/nftables.d-outer.nft"' | sudo tee -a /etc/nftables.conf
sudo systemctl enable --now nftables           # تبقى القواعد بعد إعادة التشغيل
```

| النتيجة | ما تفعله |
|---|---|
| `nft -c` ينتهي دون أي سطر | سليم، طبّق |
| `Error: syntax error` مع رقم سطر | الخطأ في سطر `define` غالبا (عنوان أو اسم واجهة)؛ صحّحه وأعد `-c` |
| `Error: Could not process rule: No such file or directory` | اسم الواجهة غير موجود: `ip -br link` |
| انقطع SSH بعد التطبيق | كنت تدخل من شبكة غير `<ADMIN_CIDR>`: ادخل من وحدة الجدار (console) و `sudo nft flush ruleset` ثم صحّح |

**فحص الجدارين بعد التطبيق** (سجلات المنع): `sudo journalctl -k -g 'ehimaya-' --since -10min`. أي سطر
`ehimaya-DMZ-LATERAL` يعني أن خادم DMZ حاول الوصول إلى الداخل بغير 443: يُعامل كحادث (§20.6.3).

### 20.4 خادم DMZ خطوة بخطوة

**العتاد:** آلة افتراضية صغيرة: 2 vCPU، 4 GB ذاكرة، قرص 40 GB واحد (لا قرص بيانات: لا معطيات فيه)، بطاقة شبكة واحدة في
DMZ. ليست على المضيف نفسه الذي يحمل الخادم الداخلي إن أمكن، وإلا فعلى شبكة افتراضية (vSwitch/VLAN) منفصلة.

#### 20.4.1 الخادم الداخلي أولا

على الخادم الداخلي (الحالي)، من `/opt/ehimaya`، بعد `git pull --ff-only`:

```bash
cd /opt/ehimaya && git pull --ff-only
DMZ_PROXY_IP=<DMZ_HOST> ADMIN_CIDR=<ADMIN_CIDR> scripts/install/18-dmz-edge.sh inner
```

ما يفعله، والناتج المنتظر:

| الخطوة | الناتج المنتظر | إن لم يكن كذلك |
|---|---|---|
| `1/4 الإعداد في .env` | `✔ DMZ_PROXY_IP و KEYCLOAK_ADMIN_ALLOW`؛ وإن كان `CADDY_TLS` بريدا يسأل عن تحويله إلى `internal` (نعم) | `✖ خادم DMZ داخل ADMIN_CIDR`: شبكة الإدارة يجب ألا تضمّ عنوان DMZ، وإلا فُتحت إدارة Keycloak للإنترنت |
| `2/4 إعادة إنشاء الخدمات` | `Container ehimaya-caddy-1 Started` وثلاث خدمات أخرى | §19.3 |
| `3/4` | `✔ api يثق بخادم DMZ في X-Forwarded-For` | `✖ FORWARDED_ALLOW_IPS ...`: `compose.prod.yml` قديم، `git pull --ff-only` ثم أعد |
| `4/4` | سطر `subject=CN = Caddy Local Authority ...` و `notAfter=` بعد عشر سنوات تقريبا | §19.6 |

**لماذا `DMZ_PROXY_IP`:** الواجهة البرمجية تحسب حدود الطلبات (429) لكل عنوان. خلف DMZ يرى الخادم الداخلي كل طلبات الإنترنت
آتية من `<DMZ_HOST>`؛ دون هذا السطر يتقاسم كل المواطنين حدّا واحدا فيُحجبون معا عند أول ذروة. بهذا السطر يُؤخذ عنوان المستعمل
الحقيقي من `X-Forwarded-For` الذي يضعه خادم DMZ (ولا يُقبل ما يضعه المستعمل نفسه).

**لماذا `KEYCLOAK_ADMIN_ALLOW=<ADMIN_CIDR>`:** القيمة الافتراضية `private_ranges` تضمّ عنوان خادم DMZ (عنوان خاص)، فتُفتح
إدارة Keycloak لكل من يمرّ عبره. خادم DMZ يرفضها أيضا (403)، لكن الحماية تكون في الطبقتين.

#### 20.4.2 Ubuntu على خادم DMZ

1. التثبيت كما في §2 (Ubuntu Server 24.04، «Ubuntu Server (minimized)»، قرص واحد، OpenSSH مع مفتاحك، دون أي snap إضافي).
   العنوان ثابت في netplan، والبوابة الافتراضية هي الجدار الخارجي، و DNS **محلّل عام أو محلّل المشغّل** لا خادم AD
   (خادم DMZ لا يحتاج الأسماء الداخلية: الأسماء الخمسة مثبّتة في حاويته).
2. التهيئة بالسكربت 01 دون قرص بيانات، وSSH من شبكة الإدارة وحدها:

   ```bash
   sudo apt-get update && sudo apt-get install -y git
   sudo git clone https://github.com/mouhabouk/e-himaya.git /opt/ehimaya && sudo chown -R "$USER": /opt/ehimaya
   cd /opt/ehimaya
   ADMIN_CIDR=<ADMIN_CIDR> scripts/install/01-system-prepare.sh && sudo reboot
   ```

   ثم Docker بالسكربت 02، والخروج والدخول من جديد: `scripts/install/02-docker-install.sh`.
3. الإعداد (لا سر فيه):

   ```bash
   cd /opt/ehimaya
   cp infra/dmz/.env.example infra/dmz/.env
   nano infra/dmz/.env       # الأسماء الخمسة (نفس قيم .env الداخلي)، INNER_IP، CADDY_TLS=<بريد ACME>، WAF_MODE=DetectionOnly
   ```

| الفحص | الأمر | المنتظر | إن لم يكن |
|---|---|---|---|
| الوقت | `timedatectl` | `System clock synchronized: yes` | المنفذ 123/UDP في الجدار الخارجي (السطر 6) |
| الخروج | `curl -sI https://github.com \| head -1` | `HTTP/2 200` | السطر 4 أو 5 في الجدار الخارجي |
| الداخل | `nc -vz <INNER_IP> 443` | `succeeded` | السطر 1 في الجدار الداخلي |
| ما يجب أن يُغلق | `nc -vz -w 3 <INNER_IP> 22` و `nc -vz -w 3 <AD_IP> 53` | `timed out` | الجدار الداخلي يسمح بأكثر مما يجب: صحّحه قبل المتابعة |

#### 20.4.3 جذر Caddy الداخلي إلى خادم DMZ

من جهاز الإدارة (PowerShell أو طرفية)، ملف حقيقي لا نص منسوخ:

```bash
scp <مستخدم>@<INNER_IP>:/tmp/caddy-root.crt .
scp caddy-root.crt <مستخدم>@<DMZ_HOST>:/opt/ehimaya/infra/dmz/inner-root.crt
```

على خادم DMZ: `openssl x509 -in infra/dmz/inner-root.crt -noout -subject` ← `CN = Caddy Local Authority ...`. الملف عام
(شهادة جذر، لا مفتاح)، ولا يُرفع إلى GitHub (`.gitignore`). يتغيّر فقط إن حُذف حجم `caddydata` على الخادم الداخلي: حينها
يُعاد 20.4.1 (الخطوة 4) وهذه الخطوة.

#### 20.4.4 تشغيل البوابة

```bash
cd /opt/ehimaya
DMZ_IF=<واجهة DMZ، مثلا ens18> scripts/install/18-dmz-edge.sh edge
```

| الخطوة | الناتج المنتظر | إن لم يكن كذلك |
|---|---|---|
| `1/6 الإعداد` | `✔ infra/dmz/.env و inner-root.crt (WAF_MODE=DetectionOnly)` | السطر يسمّي القيمة الناقصة |
| `2/6 الطريق إلى الخادم الداخلي` | `✔ الخادم الداخلي يجيب 200 بشهادته الداخلية` | `لا يصل`: الجدار الداخلي؛ `أجاب «000»`: الجذر أو الاسم (§20.13) |
| `3/6 السجلات` | `✔ /var/log/ehimaya-dmz/coraza` | |
| `4/6 مرحّل الفيديو` | `✔ دون مرحّل` (أو المرحّل مع `WEBRTC_RELAY=1`) | §20.7 |
| `5/6 بناء البوابة` | أول مرة 3 إلى 8 دقائق (بناء Caddy مع Coraza)، ثم `Container ehimaya-dmz-edge-1 Healthy` | `go: ... timeout`: الخروج 443 من DMZ (الجدار الخارجي، السطر 4) |
| `6/6 الفحوص` | كل الأسطر `✔`، وآخرها `كل الفحوص ناجحة` | الجدول في §20.9.1 |

#### 20.4.5 الأسماء العامة والشهادة

1. في DNS العام (لدى مسجّل النطاق `.tn` أو مزوّد DNS الديوان): خمسة سجلات A للأسماء الخمسة إلى `<PUBLIC_IP>`، وسجل
   `CAA` يحصر إصدار الشهادات في سلطة واحدة: `ehimaya.tn. CAA 0 issue "letsencrypt.org"`.
2. لا تغيير في منطقة خادم AD: الأسماء تبقى تشير إلى `<INNER_IP>` داخل الديوان.
3. Caddy على خادم DMZ يطلب الشهادات وحده عند أول طلب. الفحص من خارج الشبكة (هاتف على 4G):
   `curl -sI https://<API_HOST>/health/ready` ← `HTTP/2 200`. وفي سجل البوابة:
   `docker logs ehimaya-dmz-edge-1 2>&1 | grep -E 'certificate obtained|could not get certificate'`.

| النتيجة | ما تفعله |
|---|---|
| `certificate obtained successfully` للأسماء الخمسة | سليم |
| `could not get certificate ... connection refused` أو `timeout during connect` | المنفذ 80 مغلق في الجدار الخارجي (السطر 2)، أو سجل A لا يشير إلى `<PUBLIC_IP>`: `nslookup <API_HOST> 9.9.9.9` |
| `too many certificates already issued` | حدّ Let's Encrypt بعد محاولات كثيرة: انتظر ساعة، ولا تحذف الحجم `edgedata` |
| شهادة من سلطة وطنية بدل ACME | ضع الشهادة والمفتاح في `infra/dmz/certs/` (خارج Git) وعوّض `tls {$CADDY_TLS}` في `edge` بـ `tls /certs/fullchain.pem /certs/privkey.pem` مع ربط المجلد للقراءة؛ ثم أغلق المنفذ 80 |

### 20.5 جدار تطبيقات الويب (WAF)

#### 20.5.1 ما يفعله

Caddy على خادم DMZ مبنيّ مع [Coraza](https://coraza.io) (جدار تطبيقات مفتوح المصدر من مشروع OWASP، يقرأ قواعد ModSecurity)
وقواعد [OWASP CRS 4](https://coreruleset.org) مضمّنة فيه (`infra/dmz/Dockerfile`). كل طلب يُفحص قبل أن يُمرَّر: حقن SQL،
XSS، تضمين ملفات، أوامر النظام، الماسحات المعروفة. والطلب المرفوض يأخذ `403` ولا يصل إلى الخادم الداخلي.

وقبل الجدار تُرفض في البوابة نفسها، أيا كان الطلب: `/docs` و `/metrics` و `/internal/*` (عدا مدخل الرسائل القصيرة الموقّع)
← 404، وإدارة Keycloak `/admin` و `/realms/master` ← 403، والكتابة على اسم الوسائط ← 405.

#### 20.5.2 الملفات

| الملف | ما فيه |
|---|---|
| `infra/dmz/Caddyfile` | الأسماء الخمسة، الرفض، الجدار، التمرير إلى الخادم الداخلي بـ TLS |
| `infra/dmz/waf/ehimaya.conf` | مستوى الحساسية (Paranoia 1)، الطرق وأنواع المحتوى المقبولة (SDP لـ WebRTC، أجزاء الرفع tus)، حدود الأجسام (12 MB)، عدم فحص أجزاء الرفع، سجل التدقيق |
| `infra/dmz/waf/ehimaya-after.conf` | الاستثناءات (إيجابيات كاذبة): كلمة المرور في دخول Keycloak، رموز OpenID Connect؛ وكل استثناء جديد بتاريخه وسببه |

جُرّب الجدار على هذه الطلبات (WAF_MODE=On): حقن SQL في `?q=` ← 403، XSS ← 403، بلاغ JSON بالعربية ← يمرّ، كلمة مرور
فيها `' OR '1'='1` في صفحة الدخول ← تمرّ (الاستثناء 9900200)، جزء رفع tus ثنائي ← يمرّ دون فحص، عرض WebRTC (SDP) ← يمرّ.

#### 20.5.3 أسبوع الرصد ثم الحجب

الأسبوع الأول `WAF_MODE=DetectionOnly`: الجدار يسجّل ولا يحجب، فتظهر الإيجابيات الكاذبة دون أن يتوقف أحد. كل يوم:

```bash
# أكثر القواعد تسجيلا، مع المسار (إن لم يكن jq مثبتا: sudo apt-get install -y jq)
sudo jq -r '.messages[]? | "\(.data.id // "?")  \(.data.msg // "")"' /var/log/ehimaya-dmz/coraza/audit.log | sort | uniq -c | sort -rn | head -20
sudo jq -r '[.transaction.request.method, .transaction.request.uri] | @tsv' /var/log/ehimaya-dmz/coraza/audit.log | sort | uniq -c | sort -rn | head -20
```

| ما تراه | المعنى | ما تفعله |
|---|---|---|
| مسارات غريبة (`/wp-admin`، `/.env`، `/phpmyadmin`) | ماسحات الإنترنت: هجمات حقيقية | لا شيء: سيحجبها الجدار |
| مسار من المنظومة (`/api/v1/...`، `/realms/ehimaya/...`) بقاعدة تتكرر عند مستعملين عاديين | إيجابي كاذب | استثناء ضيّق في `ehimaya-after.conf` (أسفله) |
| `949110 Inbound Anomaly Score Exceeded` وحدها | النتيجة الإجمالية؛ القواعد التي رفعتها في الأسطر نفسها | اقرأ الأسطر الأخرى للطلب نفسه (`.transaction.id`) |

**استثناء ضيّق** (مسار واحد، حقل واحد، قاعدة واحدة)، رقمه من 9900300 فما فوق:

```text
# 2026-12-15: وصف البلاغ يحمل نصا يشبه SQL عند بعض المستعملين (942100)
SecRule REQUEST_FILENAME "@beginsWith /api/v1/reports" \
    "id:9900300,phase:1,pass,nolog,t:none,ctl:ruleRemoveTargetById=942100;ARGS:json.description"
```

ثم: `docker compose --env-file infra/dmz/.env -f infra/dmz/compose.dmz.yml up -d --force-recreate` و
`scripts/install/18-dmz-edge.sh check`. **لا يُعطَّل الجدار كله أبدا** لإيجابي كاذب، ولا تُحذف قاعدة لكل المسارات.

**بعد أسبوع نظيف:** `WAF_MODE=On` في `infra/dmz/.env`، ثم إعادة الإنشاء والفحص: السطر `✔ طلب XSS تجريبي محجوب: 403`.

#### 20.5.4 تحديث القواعد

القواعد داخل الصورة: تُحدَّث بتحديث السطر `coraza-caddy/v2@vX.Y.Z` في `infra/dmz/Dockerfile` (عبر طلب دمج)، ثم على خادم
DMZ: `git pull --ff-only` و `docker compose ... up -d --build --wait` و `18-dmz-edge.sh check`. مرة في الشهر، أو حين يُعلَن
عن ثغرة تخص CRS.

### 20.6 كشف التسلل (Suricata)

#### 20.6.1 التثبيت

```bash
cd /opt/ehimaya
DMZ_IF=<واجهة DMZ> ADMIN_CIDR=<ADMIN_CIDR> scripts/install/18-dmz-edge.sh ids
```

| الخطوة | المنتظر | إن لم يكن |
|---|---|---|
| `1/4` | `This is Suricata version 7.0.x RELEASE` | `apt` لا يصل: الجدار الخارجي (السطر 4) |
| `2/4` | `✔ HOME_NET=<DMZ_HOST>، INNER_SERVER=<INNER_IP>` | `لا عنوان IPv4 على`: اسم الواجهة (`ip -br a`) |
| `3/4` | `Configuration provided was successfully loaded` | السطر الذي يذكره `suricata -T` |
| `4/4` | `✔ Suricata يعمل` | `sudo journalctl -u suricata -n 50`: غالبا الواجهة |

#### 20.6.2 ما يراه وما لا يراه

HTTPS مشفّر حتى Caddy، فمحتوى الطلبات يفحصه الجدار (§20.5) لا Suricata. Suricata يراقب الشبكة: المسح، استغلال
الثغرات المعروفة (قواعد ET Open، تُحدَّث كل يوم 04:17)، وثلاث قواعد للمنظومة (`infra/dmz/suricata/ehimaya.rules`):

| sid | التنبيه | المعنى |
|---|---|---|
| 9900001 | خادم DMZ يفتح منفذا غير 443 على الخادم الداخلي | حركة جانبية: **حادث** |
| 9900002 | SSH إلى خادم DMZ من خارج شبكة الإدارة | محاولة دخول؛ إن تكررت فالجدار الخارجي يسمح بـ 22 |
| 9900003 | خادم DMZ يفتح منفذا غير مألوف نحو الإنترنت | برنامج غريب على الخادم: **حادث** |

#### 20.6.3 القراءة اليومية والحادث

```bash
sudo jq -r 'select(.event_type=="alert") | "\(.timestamp[0:19])  \(.alert.signature_id)  \(.alert.signature)"' /var/log/suricata/eve.json | tail -30
sudo jq -r 'select(.event_type=="alert") | .alert.signature' /var/log/suricata/eve.json | sort | uniq -c | sort -rn | head
```

| ما تراه | ما تفعله |
|---|---|
| تنبيهات ET SCAN و ET POLICY من عناوين الإنترنت | الضجيج المعتاد لكل خادم عام؛ يُتابَع العدد لا كل سطر |
| 9900001 أو 9900003، أو `ehimaya-DMZ-LATERAL` في سجل الجدار الداخلي | **حادث**: افصل خادم DMZ عن الشبكة (أو أوقف قاعدة 443 في الجدار الداخلي: المنظومة تعمل داخليا)، احفظ لقطة الآلة، أبلغ مسؤول الأمن و tunCERT، وأعد بناء خادم DMZ من الصفر (لا معطيات فيه) |
| لا تنبيه أبدا طوال أيام | `sudo systemctl status suricata`، و`sudo jq -r 'select(.event_type=="stats") \| .stats.capture.kernel_packets' /var/log/suricata/eve.json \| tail -1` يزيد |

**الخصوصية:** لا يُسجّل Suricata ولا Caddy مرور كل طلب (قاعدة التدقيق R1، S07: لا أثر للمبلّغ المجهول عند البوابة).
يُحفظ عنوان المصدر في التنبيهات وفي الطلبات المحجوبة وحدها، 14 يوما ثم يُحذف (`/etc/logrotate.d/ehimaya-dmz` و `suricata`).
وتبقى سجلات خادم DMZ عليه: لا يفتح خادم DMZ اتصالا نحو مخزن داخلي (Loki)، فالطريق الوحيد نحو الداخل يبقى 443. وإن وُجد
مركز عمليات أمنية (SOC) وطني يُرسل إليه `eve.json` عبر syslog من الجدار الخارجي إلى وجهته وحدها.

### 20.7 الفيديو المباشر من الهواتف على الإنترنت (اختياري)

إشارات WebRTC تمرّ عبر 443، أما الوسائط فـ UDP 8189. دون هذه الخطوة يعمل البث المباشر من الهواتف داخل الديوان وحده،
وكل ما سواه (البلاغ، الصور، الفيديو المرفوع) يعمل من الإنترنت.

1. الجداران: السطر 3 في الخارجي والسطر 2 في الداخلي (احذف `#` من سطري 8189 في ملفي nftables).
2. على خادم DMZ: `WEBRTC_RELAY=1 DMZ_IF=<واجهة DMZ> scripts/install/18-dmz-edge.sh edge` ← `✔ UDP 8189 ← ... → <INNER_IP>:8189`.
3. على الخادم الداخلي: `WEBRTC_PUBLIC_IP=<PUBLIC_IP> DMZ_PROXY_IP=<DMZ_HOST> ADMIN_CIDR=<ADMIN_CIDR> scripts/install/18-dmz-edge.sh inner`
   ← `✔ MEDIAMTX_WEBRTC_HOSTS=<PUBLIC_IP>,<INNER_IP>`.
4. الفحص: بث من هاتف على 4G، ويظهر في اللوحة خلال ثوان. وعلى خادم DMZ: `sudo conntrack -L -p udp --dport 8189 | head`.

| النتيجة | ما تفعله |
|---|---|
| الهاتف «يتصل» ولا صورة | `sudo nft list table ip ehimaya_relay` موجود؟ `sudo iptables -S DOCKER-USER` فيه سطرا 8189؟ وإلا `sudo systemctl restart ehimaya-dmz-relay` |
| يعمل داخل الديوان ولا يعمل من 4G | السطر 3 في الجدار الخارجي، أو `MEDIAMTX_WEBRTC_HOSTS` دون `<PUBLIC_IP>` |

### 20.8 الخروج المسموح من الخادم الداخلي

الخادم الداخلي لا يتصفح الإنترنت: يخرج إلى أسماء محددة فقط، على 443، عبر كائنات FQDN في الجدار الداخلي (السطر 8).

#### 20.8.1 القائمة

| الاسم | من يستعمله | دونه |
|---|---|---|
| `fcm.googleapis.com`، `oauth2.googleapis.com` | إشعارات الهاتف (Firebase، §12) | لا تصل الإشعارات (البلاغ نفسه يعمل) |
| مضيف `SMS_HTTP_URL` لمزوّد الرسائل | الرسائل القصيرة ورموز التحقق (§12) | لا رسائل؛ الدخول بتطبيق المصادقة يبقى |
| `api.open-meteo.com`، `marine-api.open-meteo.com`، `flood-api.open-meteo.com`، `archive-api.open-meteo.com` | الطقس والتنبيهات (§6) | محاكي الطقس [SIM] |
| `github.com`، `codeload.github.com`، `objects.githubusercontent.com` | `git pull` والإصدارات (§13.3) | التحديث بملف (§13.4) |
| `registry-1.docker.io`، `auth.docker.io`، `production.cloudflare.docker.com`، `ghcr.io`، `pkg-containers.githubusercontent.com` | صور Docker عند البناء والترقية | الصور بملف (§13.4) |
| `archive.ubuntu.com`، `security.ubuntu.com` (أو مرآة الديوان) | تحديثات النظام (80 و 443) | تحديثات أمنية متأخرة: مرآة داخلية |
| `copernicus-dem-90m.s3.amazonaws.com` وموارد الخرائط | تحضير التضاريس والخرائط مرة واحدة (§9) | يُفتح أثناء التحضير ثم يُغلق |

لا يُضاف إليها أي اسم إلا بطلب دمج يحدّث هذا الجدول. Grafana و Prometheus لا يحتاجان أي اسم (لا `grafana.com` ولا
`stats.grafana.org`): اتصالاتهما الخارجية مغلقة في إعدادهما (§11.6.1). وأسماء Docker Hub تُفتح وقت `19-image-mirror.sh warm`
فقط إن أُغلقت بعد التنصيب (§13.5).

#### 20.8.2 الفحص

على الخادم الداخلي:

```bash
curl -sS -o /dev/null -w '%{http_code}\n' -m 10 https://fcm.googleapis.com/        # 404 (وصل)
curl -sS -o /dev/null -w '%{http_code}\n' -m 10 https://api.open-meteo.com/v1/forecast   # 400 (وصل)
curl -sS -o /dev/null -w '%{http_code}\n' -m 10 https://example.com/               # 000 بعد 10 ثوان (ممنوع: المنتظر)
```

| النتيجة | ما تفعله |
|---|---|
| اسم من القائمة: `000` | كائن FQDN ناقص في الجدار الداخلي، أو خادم AD لا يحلّ الاسم (§11.1، الخطوة 2) |
| `example.com`: `200` | الجدار الداخلي يسمح بكل الخروج: السطر 12 ناقص |
| جدار Linux دون كائنات FQDN | املأ المجموعة من الأسماء (تُعاد كل ساعة بـ cron): `for h in fcm.googleapis.com oauth2.googleapis.com api.open-meteo.com; do getent ahostsv4 $h \| awk '{print $1}'; done \| sort -u \| paste -sd, \| xargs -I{} sudo nft add element inet ehimaya_inner egress_https_v4 '{ {} }'` |

### 20.9 الفحوص قبل الفتح

#### 20.9.1 من خادم DMZ

`scripts/install/18-dmz-edge.sh check`: قراءة فقط، يُعاد بعد كل تغيير.

| السطر | المنتظر | إن كان غير ذلك |
|---|---|---|
| `ehimaya-dmz-edge-1 healthy` | ✔ | `docker logs --tail 50 ehimaya-dmz-edge-1`، ثم §20.13 |
| `/health/ready`، اللوحة، OpenID | 200 | 502: الطريق إلى الداخل (§20.13)؛ 403: الجدار يحجب طلبا سليما (§20.5.3) |
| `/docs` `/metrics` `/internal/...` | 404 | `infra/dmz/Caddyfile` معدّل على الخادم: `git status` و `git checkout infra/dmz/Caddyfile` |
| إدارة Keycloak و `/realms/master` | 403 | كما سبق |
| الكتابة على الوسائط | 405 | كما سبق |
| طلب XSS تجريبي | `محجوب: 403` (On) أو `مسجّل` (DetectionOnly) | `WAF_MODE` في `infra/dmz/.env`، ثم إعادة الإنشاء |
| بلاغ بالعربية | 200 | إيجابي كاذب: §20.5.3 |
| `<INNER_IP>:443` مفتوح، و13 منفذا آخر مغلقة | ✔ | السطر يسمّي المنفذ المفتوح: الجدار الداخلي |
| `suricata يعمل` | ✔ | §20.6.1 |

#### 20.9.2 من خارج الشبكة

من حاسوب على 4G (لا على شبكة الديوان):

```bash
nmap -Pn -p 1-10000 <PUBLIC_IP>                       # المنتظر: 80/tcp open، 443/tcp open، والباقي filtered
nmap -Pn -sU -p 443,8189 <PUBLIC_IP>                   # 443/udp open|filtered؛ 8189 فقط مع §20.7
curl -sS -o /dev/null -w '%{http_code}\n' https://<API_HOST>/health/ready                  # 200
curl -sS -o /dev/null -w '%{http_code}\n' https://<API_HOST>/docs                          # 404
curl -sS -o /dev/null -w '%{http_code}\n' https://<AUTH_HOST>/admin/master/console/        # 403
curl -sS -o /dev/null -w '%{http_code}\n' "https://<API_HOST>/health/ready?x=<script>"     # 403 (بعد WAF_MODE=On)
curl -sI https://<DASHBOARD_HOST>/ | grep -iE 'strict-transport|content-security'          # السطران حاضران
echo | openssl s_client -connect <API_HOST>:443 -servername <API_HOST> 2>/dev/null | openssl x509 -noout -issuer -enddate
```

| النتيجة | ما تفعله |
|---|---|
| `22/tcp open` أو أي منفذ آخر غير 80 و 443 | الجدار الخارجي يحوّل أكثر مما يجب: **لا فتح** قبل تصحيحه |
| `issuer` = `Caddy Local Authority` من الخارج | `CADDY_TLS=internal` على خادم DMZ: ضع بريد ACME (§20.4.5) |
| `/docs` = 200 | الطلب لا يمرّ بالبوابة: سجل A يشير إلى الخادم الداخلي مباشرة، أو الجدار الخارجي يحوّل إليه |
| حدود الطلبات: كل المستعملين يأخذون 429 معا | `DMZ_PROXY_IP` غائب على الخادم الداخلي (§20.4.1) |

#### 20.9.3 من داخل الديوان

حاسوب في `<USERS_CIDR>`: `nslookup <DASHBOARD_HOST>` ← `<INNER_IP>` (لا `<PUBLIC_IP>`)، واللوحة تفتح كالعادة. ثم افصل
الجدار الخارجي (أو قاعدة 443 فيه) دقيقة: اللوحة تبقى تعمل داخل الديوان. هذا هو المقصود من DNS المزدوج.

### 20.10 الإدارة عن بعد: VPN وعامل ثان

لا SSH ولا إدارة Keycloak ولا إدارة الجدار من الإنترنت أبدا. الإدارة من `<ADMIN_CIDR>` وحدها، ومن خارج الديوان عبر VPN:

1. **VPN بعاملين:** VPN الجدار القائم في الديوان (IPsec أو SSL-VPN) بحساب AD ورمز مؤقت (TOTP)، يضع المتصل في
   `<ADMIN_CIDR>`. إن لم يوجد: WireGuard على الجدار الخارجي (منفذ UDP واحد، مفتاح لكل مهندس، `AllowedIPs` لعنوان واحد
   من `<ADMIN_CIDR>`)، والعامل الثاني يكون في SSH (الخطوة 2).
2. **SSH بالمفتاح والرمز المؤقت** على خادم DMZ والخادم الداخلي. أبق جلسة SSH مفتوحة طوال الخطوة، وجرّب في نافذة ثانية:

   ```bash
   sudo apt-get install -y libpam-google-authenticator
   google-authenticator -t -d -f -r 3 -R 30 -W            # امسح الرمز بتطبيق المصادقة؛ احفظ رموز الطوارئ خارج الخادم
   echo 'auth required pam_google_authenticator.so' | sudo tee -a /etc/pam.d/sshd
   sudo sed -i 's/^@include common-auth/#@include common-auth/' /etc/pam.d/sshd
   printf 'KbdInteractiveAuthentication yes\nAuthenticationMethods publickey,keyboard-interactive\n' | sudo tee /etc/ssh/sshd_config.d/60-ehimaya-mfa.conf
   sudo sshd -t && sudo systemctl reload ssh
   ```

   في النافذة الثانية: `ssh <مستخدم>@<الخادم>` ← يطلب `Verification code:` بعد المفتاح. إن لم يدخل: من النافذة الأولى
   `sudo rm /etc/ssh/sshd_config.d/60-ehimaya-mfa.conf && sudo systemctl reload ssh`.
3. **إدارة Keycloak** من `<ADMIN_CIDR>` على الاسم الداخلي (`KEYCLOAK_ADMIN_ALLOW`، §20.4.1)، وحسابات المنظومة بـ TOTP (§8).

### 20.11 المتغيّر المحلي المعزول (العرض والتجربة الداخلية)

حين لا تُفتح المنظومة على الإنترنت: لا DMZ ولا خادم ثان. الخادم الحالي كما هو، مع هذه الضوابط:

| # | الضابط | الأمر أو الإعداد | الفحص |
|---|---|---|---|
| 1 | لا طريق من الإنترنت إلى الخادم | لا تحويل منافذ (NAT) نحو الخادم في الموجّه أو الجدار | من 4G: `nmap -Pn -p 80,443 <العنوان العام للديوان>` ← `filtered` |
| 2 | المستعملون وحدهم | الجدار بين الشبكات: 80 و 443 و 8189/UDP من `<USERS_CIDR>`، و 22 من `<ADMIN_CIDR>` | من شبكة أخرى: `nc -vz -w 3 <الخادم> 443` ← `timed out` |
| 3 | الشهادة الداخلية | `CADDY_TLS=internal` وجذر Caddy على الأجهزة (§11) | المتصفح دون تحذير |
| 4 | الخروج مضبوط أو معدوم | إما لا بوابة افتراضية نحو الإنترنت، وإما قائمة §20.8 وحدها | `curl -m 10 https://example.com` ← `000` |
| 5 | دون إنترنت | `LAN=1 scripts/install/09-production-deploy.sh` (§11.4)، الطقس بالمحاكي [SIM]، التحديث بملف (§13.4) | شريط [SIM] الكهرماني ظاهر في اللوحة |
| 6 | إدارة Keycloak | `KEYCLOAK_ADMIN_ALLOW=<ADMIN_CIDR>` (لا `private_ranges` إن كانت شبكة المستعملين واسعة) | `/admin` من حاسوب مستعمل ← 403 |

ما لا يعمل في هذا المتغيّر: تطبيق المواطن خارج الديوان، إشعارات Firebase (إلا بمخرج §20.8)، شهادات ACME. والانتقال
بعده إلى الإنترنت لا يغيّر الخادم: يُضاف خادم DMZ (§20.4).

### 20.12 التدقيق قبل الفتح للعموم

الوكالة الوطنية للسلامة السيبرنية (ANCS، خلفت الوكالة الوطنية للسلامة المعلوماتية ANSI بالمرسوم عدد 17 لسنة 2023)
تفرض تدقيقا لسلامة المنظومات العمومية. قبل نشر الأسماء العامة، تُجمع هذه الأدلة في ملف التدقيق:

| # | البند | الدليل (ما يُسلَّم للمدقق) | المرجع |
|---|---|---|---|
| 1 | المعمارية بثلاث مناطق | المخطط ومصفوفة الحركة | §20.2 |
| 2 | قواعد الجدارين | تصدير القواعد من الجدارين (`nft list ruleset` أو تصدير المصنّع) | §20.3 |
| 3 | لا منفذ عام غير 80 و 443 | ناتج `nmap` من الخارج مؤرّخ | §20.9.2 |
| 4 | WAF في وضع الحجب | `18-dmz-edge.sh check` بسطر `محجوب: 403`، وسجل استثناءات `ehimaya-after.conf` | §20.5 |
| 5 | كشف التسلل وتحديث قواعده | `systemctl status suricata`، و `/etc/cron.d/ehimaya-suricata-update` | §20.6 |
| 6 | خروج مضبوط | ناتج فحوص §20.8.2 | §20.8 |
| 7 | الإدارة بعاملين ومن شبكة الإدارة | إعداد VPN، و `60-ehimaya-mfa.conf`، وحسابات Keycloak بـ TOTP | §20.10، §8 |
| 8 | لا أسرار في DMZ ولا في GitHub | `infra/dmz/.env` دون أسرار، و `git status` نظيف، وفحص Trivy للأسرار في CI | قاعدة الأسرار |
| 9 | اختبار الاختراق | تقرير OWASP ZAP (§16) على الأسماء العامة، ثم اختبار من مدقق معتمد لدى ANCS | §16 |
| 10 | النسخ والاستعادة | آخر `DRILL PASSED` | §13.2 |
| 11 | السجلات ومدة حفظها | 14 يوما في DMZ، 30 يوما في Loki، وسجل التغييرات `audit.change` | §20.6.3، §11.7 |
| 12 | المعطيات الشخصية | التصريح لدى الهيئة الوطنية لحماية المعطيات الشخصية (INPDP)، وإخفاء عناوين المبلّغين في السجلات | التدقيق R1 |
| 13 | الاستجابة للحوادث | اسم المسؤول ورقمه، وإجراء §20.6.3، وجهة الإبلاغ (tunCERT) | §20.6.3 |
| 14 | التحديثات | `unattended-upgrades` مفعّل على الخادمين، وتاريخ آخر بناء لصورة DMZ | §3، §20.5.4 |

### 20.13 دعم تقني (القسم 20)

| العَرَض | السبب | الحل |
|---|---|---|
| `18-dmz-edge.sh edge` عند «2/6»: `أجاب «000»` | الجذر لا يطابق (حُذف `caddydata` على الخادم الداخلي)، أو `INNER_IP` خاطئ | `curl -v --cacert infra/dmz/inner-root.crt --resolve <API_HOST>:443:<INNER_IP> https://<API_HOST>/health/ready 2>&1 \| grep -iE 'verify\|connect'`؛ `unable to get local issuer`: أعد §20.4.1 (4/4) و §20.4.3 |
| المتصفح يعرض 502 من الخارج، والداخل سليم | البوابة لا تصل إلى الخادم الداخلي | على خادم DMZ: `docker logs --tail 30 ehimaya-dmz-edge-1 2>&1 \| grep -i dial`؛ `i/o timeout`: الجدار الداخلي (السطر 1)؛ `x509`: الجذر (السطر السابق) |
| كل المواطنين يأخذون 429 في الوقت نفسه | `DMZ_PROXY_IP` غائب أو خاطئ، أو الجدار الداخلي يُجري NAT فيرى الخادم الداخلي عنوانا آخر | `grep DMZ_PROXY_IP .env`؛ وفي سجل Caddy الداخلي عنوان المصدر: إن لم يكن `<DMZ_HOST>` فألغ NAT بين DMZ والداخل |
| 403 لطلب سليم من التطبيق أو اللوحة بعد `WAF_MODE=On` | إيجابي كاذب للجدار | `sudo tail -1 /var/log/ehimaya-dmz/coraza/audit.log \| jq '.messages[].data.id'` ثم استثناء ضيّق (§20.5.3) |
| 413 عند رفع صورة أو فيديو | جسم الطلب فوق 12 MB خارج مسار الرفع tus | الرفع يمرّ بـ `/api/v1/uploads/` (لا يُفحص جسمه)؛ إن كان المسار غيره فاستثناء بالمسار، لا رفع الحدّ للجميع |
| Caddy لا يقلع: `failed to compile the directive ... invalid or unsupported Perl syntax` | تعبير نمطي بصيغة PCRE (مثل `(?!`) في ملف قواعد؛ Coraza يستعمل RE2 | أعد كتابة التعبير دون نظر للأمام أو للخلف، ثم `up -d --force-recreate` |
| Caddy لا يقلع: `open @coraza.conf-recommended: no such file` | الصورة بنيت دون الجدار، أو حُذف `load_owasp_crs` | `docker compose ... up -d --build`، و `docker exec ehimaya-dmz-edge-1 caddy list-modules \| grep waf` ← `http.handlers.waf` |
| إدارة Keycloak تعطي 403 لمهندس على VPN | يفتحها بالاسم العام عبر DMZ (تُرفض دائما)، أو VPN لا يضعه في `<ADMIN_CIDR>` | DNS الـ VPN يدفع خادم AD (الاسم يحلّ إلى `<INNER_IP>`)، وعنوانه في `<ADMIN_CIDR>` |
| الشهادة العامة لا تتجدد بعد شهرين | المنفذ 80 أُغلق بعد الإصدار الأول | السطر 2 في الجدار الخارجي يبقى ما دامت الشهادة ACME |
