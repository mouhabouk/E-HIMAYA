# دليل العرض على الحاسوب الشخصي

طلب يامن (2026-12-07): العرض أمام اللجنة على حاسوب شخصي بنظام Windows بدل خادم المنظومة، مع الأوامر بالتفصيل لكل مرحلة
وكل خطوة، وكيف تُفعَّل المفاتيح على هذا الحاسوب.

**الدليل الخامس.** يُبنى بصيغتي PDF و Word مع بقية أدلة التشغيل بـ `scripts/operator_guides/build.py` (في `scripts/refresh-all.sh`).
السيناريو نفسه، بمشاهده وحساباته، في `docs/demo.md`؛ هذا الدليل يضيف ما يخص الحاسوب الشخصي. الإشارات بالعلامة §
إلى أقسام `docs/install-guide.md`.

> الكتل التي أول سطر فيها `# PowerShell (Administrator) on Windows` تُنفَّذ في PowerShell على Windows **بصلاحية المسؤول**
> (زر ابدأ ← PowerShell ← «تشغيل كمسؤول»)، وكل الكتل الأخرى في طرفية Ubuntu داخل WSL. كل كتلة تُنسخ وتُلصق كما هي.
> العنوان `192.168.50.10` مثال لعنوان الحاسوب على شبكة العرض (`DEMO_LAN_IP`)؛ إن اخترت غيره فعوّضه في كل مكان.

## 0. القرار في صفحة واحدة

**لا يُنقل الخادم إلى الحاسوب.** يُنصَّب على الحاسوب «مكدّس العرض» (`scripts/demo.sh`): المنظومة نفسها بالشيفرة نفسها،
بمعطيات مصطنعة [SIM] وأسرار جديدة خاصة بالحاسوب، تعمل على شبكة Wi-Fi مغلقة دون إنترنت. الخادم يبقى في مكانه ويعمل كما هو.

| لماذا لا يُنقل الخادم | التفصيل |
|---|---|
| المعطيات | قاعدة الخادم فيها معطيات حقيقية (أسماء، هواتف، بلاغات). حاسوب شخصي يُحمل ويُفقد ويُعرض على شاشة أمام الحضور |
| المفاتيح | `FIELD_ENCRYPTION_KEY` يفك كل الحقول المشفرة، و `CERTIFICATE_SIGNING_KEY` يوقّع الشهادات. نسخة منهما على حاسوب شخصي هي نسخة من كل البيانات |
| الأمان | العرض مكشوف: شاشة كبيرة، وحسابات بكلمة سر واحدة دون عامل ثانٍ (`demo.sh users`)، وهذا مقبول لمعطيات [SIM] وحدها |
| الاستمرارية | الخادم يبقى في الخدمة يوم العرض؛ لا توقف ولا خطر على نسخه الاحتياطية |

| المرحلة | ما يُنجز | أين | المدة التقريبية | القسم |
|---|---|---|---|---|
| 1 | فحص الحاسوب وتحضير Windows | Windows | 30 دقيقة | 1 و 2 |
| 2 | WSL2 و Ubuntu 24.04 و Docker | Windows ثم WSL | ساعة | 3 و 4 |
| 3 | جلب المشروع وملف `.env.demo` والمفاتيح | WSL | 20 دقيقة | 5 و 6 |
| 4 | الخرائط دون إنترنت (اختياري، موصى به) | WSL، مع الإنترنت | ساعة | 7 |
| 5 | أول تشغيل والبناء، والحسابات والمعطيات [SIM] | WSL، مع الإنترنت | 45 إلى 90 دقيقة | 8 |
| 6 | الشبكة المغلقة والأسماء والجدار الناري والشهادة | الموجّه و Windows و WSL | ساعة | 9 و 10 |
| 7 | تطبيقا الهاتف | GitHub ثم الهاتفان | 45 دقيقة | 11 |
| 8 | التمرين الكامل دون إنترنت (يوم قبل العرض) | كل شيء | ساعتان | 12 |
| 9 | يوم العرض: ساعة قبله | كل شيء | ساعة | 13 |
| 10 | بعد العرض | WSL و Windows | 15 دقيقة | 14 |

المراحل 1 إلى 7 قبل العرض بثلاثة أيام على الأقل، والإنترنت متاح. يوم العرض لا يلزم إنترنت.

## 1. الحاسوب: ما يكفي وما لا يكفي

| المكوّن | الحاسوب المعني | ما يوصي به `docs/demo.md` | الحكم |
|---|---|---|---|
| المعالج | Intel Core i5-1035G1، 4 أنوية (8 خيوط) | 8 أنوية | يكفي للعرض؛ البناء الأول أبطأ |
| الذاكرة | 8 غ.ب | 32 غ.ب | **الحد الأدنى الحرج**: تشغيل الملفات الثقيلة ممنوع (الجدول أسفله)، وإغلاق كل البرامج الأخرى |
| القرص | نحو 256 غ.ب فارغة | 500 غ.ب NVMe | يكفي: الصور والأحجام نحو 25 غ.ب، والخرائط نحو 2 إلى 4 غ.ب |
| النظام | Windows | Windows 11 مع WSL2 | **Windows 11 22H2 أو أحدث لازم** للشبكة المعكوسة (القسم 3)؛ على Windows 10 لا تصل الهواتف إلى المنظومة داخل WSL دون حلول معقدة |

**ما يعمل وما لا يعمل على 8 غ.ب:**

| الجزء | الملف الشخصي (profile) | على هذا الحاسوب | كيف |
|---|---|---|---|
| المنظومة الأساسية: القاعدة، Keycloak، الواجهة البرمجية، العامل، اللوحة، البوابة، Caddy، الوسائط، الهاتف، OpenSearch | دون ملف | يعمل | `scripts/demo.sh` يشغّلها دائما |
| المحاكيات [SIM]: كاميرا المستودع، الإشعارات والرسائل، البريد | `sim` | يعمل | يشغّله `demo.sh` |
| السجلات (Loki و Alloy) لنافذة مدير النظام | `logs` | يعمل (خفيف) | يشغّله `demo.sh` |
| خادم الخرائط المحلي | `maps` | يعمل (خفيف) | يُشغَّل آليا متى وُجد `MAP_STYLE_URL` في `.env.demo` (القسم 7) |
| كاميرا حقيقية | `camera` | يعمل | آليا متى وُجد `CAMERA_RTSP_URL` (`docs/demo.md` القسم 4) |
| الذكاء الاصطناعي (Ollama والنماذج) | `ai` | **لا** | يحتاج 8 غ.ب وحده؛ لا يُضاف |
| الرؤية الحاسوبية | `vision` | **لا** | ثقيل؛ لا يُضاف |
| المراقبة (Prometheus و Alertmanager) | `monitoring` | **لا** | لا فائدة منها في العرض |
| الملاحة (Valhalla) والتضاريس والحساسات والمسيّرات | `routing`، `terrain`، `sensors`، `drones` | **لا** | المسارات تُقدَّر بخط مستقيم، وهذا مذكور على الشاشة |

`scripts/demo.sh` لا يشغّل إلا `sim` و `logs` (ومعهما `camera` و `maps` حسب `.env.demo`)، فلا شيء يُعطَّل يدويا. الشرط
الوحيد: ألا يحمل `.env.demo` سطرا `COMPOSE_PROFILES=` يضيف ملفات أخرى (القسم 6.4 يتحقق من ذلك).

مشاهد السيناريو في `docs/demo.md` (القسمان 5 و 6) لا تحتاج الذكاء الاصطناعي ولا الرؤية. إن سألت اللجنة عنهما، تُعرض
تقارير المراحل ولقطاتها، أو تُعرض على الخادم في موعد لاحق.

## 2. فحص الحاسوب وتحضير Windows

### 2.1 الفحص

```powershell
# PowerShell (Administrator) on Windows
winver
Get-ComputerInfo -Property OsName,OsVersion,CsNumberOfLogicalProcessors,CsTotalPhysicalMemory
Get-PSDrive -PSProvider FileSystem
(Get-CimInstance Win32_Processor).VirtualizationFirmwareEnabled
manage-bde -status C:
```

| الأمر | النتيجة المنتظرة | إن لم تكن كذلك |
|---|---|---|
| `winver` | Windows 11، الإصدار 22H2 أو أحدث | حدّث Windows قبل أي شيء (Windows Update)؛ على Windows 10 لا يُنصح بهذا المسار |
| `VirtualizationFirmwareEnabled` | `True` | فعّل Intel VT-x في BIOS/UEFI (دليل WSL `install-guide-wsl.md`، القسم 1.2) |
| `manage-bde -status C:` | `Protection On` | فعّل BitLocker (الإعدادات ← الخصوصية والأمان ← تشفير الجهاز)، واحفظ مفتاح الاسترداد خارج الحاسوب. ملف Ubuntu (`ext4.vhdx`) يحوي القاعدة والأسرار |
| المساحة الفارغة | 100 غ.ب أو أكثر | حرّر المساحة، أو انقل Ubuntu إلى `D:` (دليل WSL، القسم 2.1) |

### 2.2 الطاقة والتحديثات (حتى لا يتوقف شيء أثناء العرض)

```powershell
# PowerShell (Administrator) on Windows
powercfg /change standby-timeout-ac 0
powercfg /change monitor-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
```

- الحاسوب موصول بالشاحن طوال العرض (القيم أعلاه للشاحن وحده).
- الإعدادات ← Windows Update ← «إيقاف التحديثات مؤقتا» أسبوعا يشمل يوم العرض، بعد تثبيت كل التحديثات المتاحة.
- أغلق أو أوقف ما يستهلك الذاكرة: OneDrive، Teams، برامج المزامنة، ومتصفح بتبويبات كثيرة.

## 3. WSL2 و Ubuntu 24.04 والشبكة المعكوسة

### 3.1 التثبيت

```powershell
# PowerShell (Administrator) on Windows
wsl --install -d Ubuntu-24.04
```

أعد تشغيل الحاسوب حين يُطلب، ثم افتح Ubuntu من قائمة ابدأ وأنشئ مستخدما بحروف لاتينية صغيرة (مثلا `yamen`). ثم:

```powershell
# PowerShell (Administrator) on Windows
wsl --update
wsl -l -v
```

النتيجة المنتظرة: `Ubuntu-24.04` بالإصدار `2`. التفصيل وحل المشكلات في دليل WSL (`install-guide-wsl.md`، القسمان 2 و 13).

### 3.2 الموارد والشبكة: الملف `.wslconfig`

أنشئ بالمفكرة الملف `C:\Users\<اسمك>\.wslconfig` (دون امتداد `.txt`):

```ini
[wsl2]
# 8 GB laptop: 6 GB for Linux, 2 GB left to Windows and the browser
memory=6GB
processors=4
swap=8GB
# The phones reach the stack on the laptop's own Wi-Fi address (Windows 11 22H2 or later)
networkingMode=mirrored
dnsTunneling=true
autoProxy=true

[experimental]
# The laptop's own browser opens https://room.ehimaya.demo, that is its own Wi-Fi address
hostAddressLoopback=true
autoMemoryReclaim=gradual
sparseVhd=true
```

| السطر | لماذا |
|---|---|
| `memory=6GB` | المكدّس كاملا (القسم 1) يحتاج نحو 5 إلى 6 غ.ب؛ يبقى لـ Windows والمتصفح غ.ب واحد إلى اثنين |
| `processors=4` | الأنوية الأربعة كلها: البناء الأول أسرع، و Windows يتقاسمها |
| `swap=8GB` | ذاكرة احتياطية على القرص تمنع توقف حاوية عند الذروة (البناء الأول خاصة) |
| `networkingMode=mirrored` | Ubuntu يرى عنوان Wi-Fi الحاسوب نفسه، فيفتح `scripts/demo.sh` المنفذ 443 عليه مباشرة (`DEMO_LAN_IP`) ويصل إليه الهاتفان. دونه يفشل التشغيل بـ `cannot assign requested address` |
| `hostAddressLoopback=true` | متصفح الحاسوب نفسه يصل إلى المنظومة عبر عنوان Wi-Fi الحاسوب |

ثم طبّق:

```powershell
# PowerShell (Administrator) on Windows
wsl --shutdown
```

وافتح Ubuntu من جديد، وتحقق:

```bash
free -h                 # Mem: total نحو 5.8Gi، Swap: 8.0Gi
nproc                   # 4
ip -4 addr | grep inet  # عناوين Windows نفسها (منها عنوان Wi-Fi متى كان متصلا)
```

### 3.3 تهيئة Ubuntu

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y ca-certificates curl gnupg git openssl jq python3 unzip
cat /etc/wsl.conf                       # يجب أن يحتوي [boot] ثم systemd=true
echo 'vm.max_map_count=262144' | sudo tee /etc/sysctl.d/99-ehimaya.conf && sudo sysctl --system
git config --global core.autocrlf input
```

إن لم يكن systemd مفعّلا: `printf '[boot]\nsystemd=true\n' | sudo tee /etc/wsl.conf` ثم `wsl --shutdown` من PowerShell.
السطر `vm.max_map_count` يلزم OpenSearch (§3.5).

## 4. Docker داخل Ubuntu

المعتمد هو Docker Engine داخل Ubuntu، كما على الخادم (§5، ودليل WSL القسم 5.1): لا رخصة، ولا طبقة إضافية تستهلك الذاكرة،
والمنافذ تُفتح على عنوان Wi-Fi مباشرة. إن كان Docker Desktop مثبتا فأوقفه وألغِ تشغيله التلقائي: لا يجتمع الاثنان.

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
sudo systemctl enable --now docker
```

أغلق الطرفية وافتحها، ثم:

```bash
docker --version && docker compose version
docker run --rm hello-world
```

| النتيجة | ما تفعله |
|---|---|
| Docker 27 أو أحدث، Compose 2.24 أو أحدث، ثم `Hello from Docker!` | انتقل إلى القسم 5 |
| `permission denied ... docker.sock` | أغلق الطرفية وافتحها، أو `newgrp docker` |
| `Cannot connect to the Docker daemon` | `sudo systemctl status docker`؛ إن لم يكن systemd مفعّلا فالقسم 3.3 |

## 5. جلب المشروع وإنشاء `.env.demo`

المشروع داخل Ubuntu (`~/projects`)، لا على `C:` أو `D:` ولا في OneDrive (دليل WSL، القسم 6.1).

```bash
mkdir -p ~/projects && cd ~/projects
git clone https://github.com/mouhabouk/e-himaya.git E-HIMAYA && cd E-HIMAYA
git checkout main
cat .env.example infra/demo/env.demo.example > .env.demo && chmod 600 .env.demo
git check-ignore -v .env.demo            # .gitignore:…:.env.demo   .env.demo  (لن يُرفع أبدا)
```

إن كان المستودع خاصا يوم التحضير: مفتاح SSH كما في دليل WSL (القسم 4.2)، ثم `git clone git@github.com:mouhabouk/e-himaya.git E-HIMAYA`.

الملف `.env.demo` هو `.env.example` كاملا ثم إعدادات العرض؛ حين يتكرر اسم، **آخر قيمة هي المعتمدة** (`demo.sh` يقرأ آخر سطر).

## 6. المفاتيح والأسرار: تفعيلها على الحاسوب

«تفعيل المفاتيح» على الحاسوب معناه **توليد مفاتيح جديدة خاصة به**، لا نسخ مفاتيح الخادم.

### 6.1 ما لا يُنسخ أبدا من الخادم

| ما على الخادم | يُنسخ إلى الحاسوب؟ | لماذا |
|---|---|---|
| `.env` الخادم (كل كلمات المرور والرموز) | لا | الحاسوب يولّد أسراره (6.3) |
| `FIELD_ENCRYPTION_KEY`، `CERTIFICATE_SIGNING_KEY`، `ANON_PSEUDONYM_SECRET` | **لا، قطعا** | الثلاثة يفتحون البيانات الحقيقية ويوقّعون الشهادات الرسمية (§6.1). مكانهم الخادم والخزنة فقط |
| القاعدة والوسائط (`ehimaya_pgdata`، `ehimaya_s3data`) | لا | معطيات حقيقية؛ العرض بمعطيات [SIM] من `demo.sh seed` |
| شهادات الخادم وجذر Caddy الخاص به | لا | للعرض جذر Caddy خاص بالحاسوب (القسم 10) |
| مفتاح توقيع تطبيقات الهاتف (§14.1) | لا يلزم | التطبيقات تُبنى على GitHub (القسم 11) |
| الشيفرة وملفات Docker | نعم، من GitHub | `git clone` (القسم 5) |

### 6.2 القيم التي تكتبها بيدك أولا

افتح الملف (`nano .env.demo`) وعدّل في **آخره** (قسم العرض) هذه السطور:

| المتغير | القيمة | ملاحظة |
|---|---|---|
| `DEMO_LAN_IP` | عنوان الحاسوب على Wi-Fi العرض، مثلا `192.168.50.10` | ثابت (القسم 9.2) |
| `DEMO_PASSWORD` | كلمة سر للحسابات الثمانية، 12 حرفا أو أكثر | تُكتب على ورقة مع منظّم العرض، لا في أي ملف آخر |
| `DEMO_GOUVERNORAT` | `21` (نابل) افتراضيا؛ `11` تونس أو `61` صفاقس جاهزان أيضا | ولاية السيناريو |

وأضف في آخر الملف سطرين يخفّفان OpenSearch على 8 غ.ب (القيمتان مقترحتان في `.env.example` نفسه):

```bash
printf 'OPENSEARCH_HEAP=512m\nOPENSEARCH_MEM_LIMIT=1g\n' >> .env.demo
```

### 6.3 توليد كل الأسرار بأمر واحد

السكربت نفسه الذي يولّد أسرار الخادم (§6.1، `scripts/install/03-project-fetch.sh`)، موجَّها إلى `.env.demo`:

```bash
EHIMAYA_ENV_FILE=$PWD/.env.demo scripts/install/03-project-fetch.sh
```

ما يفعله: يولّد قيمة عشوائية جديدة لكل كلمة مرور وكل رمز ما زال بقيمة المثال (`change-me…`)، ومنها
`FIELD_ENCRYPTION_KEY` و `CERTIFICATE_SIGNING_KEY` بصيغة base64 لـ 32 بايت، ولا يلمس قيمة موجودة. الطقس يبقى المحاكي [SIM]
(لا إنترنت يوم العرض).

| النتيجة | المعنى وما تفعله |
|---|---|
| `NN سرًا جديدًا` ثم `لا قيمة مثال متبقية` | سليم. انتقل إلى 6.4 |
| `بقيت قيم مثال: DEMO_PASSWORD` | لم تغيّر `DEMO_PASSWORD` (6.2). غيّرها وأعد الأمر: لا يغيّر ما ولّده |
| `بقيت قيم مثال: …` باسم آخر | اكتب له قيمة: `openssl rand -hex 24`، ثم أعد الأمر |
| `الأداة … غير موجودة` | `sudo apt install -y openssl python3 git` |

السطران `STREAM_SIM_TOKEN` و `TELEPHONY_SIM_PASSWORD` يبقيان بقيمة مثال مقصودة: هما للكاميرا والمكالمة المحاكاتين [SIM]
داخل الحاسوب، ويقبلان أي قيمة. لتغييرهما (أفضل): `sed -i "s|^STREAM_SIM_TOKEN=.*|STREAM_SIM_TOKEN=$(openssl rand -hex 16)|" .env.demo`،
وكذلك لـ `TELEPHONY_SIM_PASSWORD`.

### 6.4 التحقق

```bash
grep -E '^(DEMO_LAN_IP|DEMO_GOUVERNORAT|CADDY_TLS|API_HOST|DASHBOARD_HOST|OPENSEARCH_HEAP)=' .env.demo | tail -6
grep -c '=change-me' .env.demo           # 0 أو 2 (قيمتا المحاكاة فقط)
grep -E '^COMPOSE_PROFILES=' .env.demo   # لا شيء (لا ملفات ثقيلة)
ls -l .env.demo                          # -rw------- (600)
git status --short                       # .env.demo لا يظهر
```

**الأسرار الثلاثة الحرجة على الحاسوب** (`grep -E '^(FIELD|CERT|ANON)' .env.demo`) لا تحمي إلا معطيات [SIM]: لا حاجة إلى خزنة،
لكنها لا تُرسل ولا تُنسخ إلى الخادم أبدا. ضياعها يعني فقط إعادة العرض من الصفر (القسم 14).

### 6.5 «مفاتيح» العرض الأخرى

| المفتاح | ما هو | كيف يُفعَّل | القسم |
|---|---|---|---|
| شهادة العرض `demo-ca.crt` | جذر Caddy المحلي الذي يوقّع `*.ehimaya.demo` | `scripts/demo.sh ca` ثم تثبيتها على الحاسوب والهاتفين | 10 |
| رمز تفعيل قائد الفريق | الرمز الذي يربط تطبيق التدخل الميداني بالعون `SIM001` | يطبعه `scripts/demo.sh seed` (السطر `leader_code`)، صالح 72 ساعة، ويُجدَّد بإعادة الأمر | 8 |
| كلمة سر الحسابات | `DEMO_PASSWORD` | `scripts/demo.sh users` يكتبها في Keycloak لكل الحسابات | 8 |
| مدير Keycloak | `KEYCLOAK_ADMIN_PASSWORD` المولَّد في 6.3 | لا يُستعمل في العرض؛ يبقى في `.env.demo` وحده | — |

## 7. الخرائط دون إنترنت (موصى به)

دون الإنترنت لا تظهر خلفية الخرائط العامة، فتبقى النقاط على خلفية فارغة. التحضير مرة واحدة والإنترنت متاح، كما في
`docs/offline-maps.md` (الأقسام 3 و 6):

```bash
docker compose -f infra/compose.yml --profile maps-prepare run --rm maps-tiles    # 5 إلى 15 دقيقة
docker compose -f infra/compose.yml --profile maps-prepare run --rm maps-fonts    # يطبع بصمة الخطوط
ls -lh infra/maps/data/tunisia.mbtiles "infra/maps/data/fonts/Noto Sans Regular/1536-1791.pbf"
```

ثم في آخر `.env.demo`:

```bash
cat >> .env.demo <<'EOF'
MAPS_FONTS_SHA256=<البصمة التي طبعها maps-fonts>
MAP_STYLE_URL=https://api.ehimaya.demo/maps/styles/ehimaya-streets/style.json
EOF
```

متى وُجد `MAP_STYLE_URL` يشغّل `scripts/demo.sh` خادم الخرائط (`--profile maps`) وتُبنى اللوحة والبوابة به. صور القمر الصناعي
اختيارية (نحو 1.7 غ.ب، `docs/offline-maps.md` القسم 3.3، ثم `BASEMAP_OPEN_TILES` في القسم 6.2 منه). عنوان بلاطات تطبيق
الهاتف في القسم 11.

## 8. أول تشغيل، والحسابات، والمعطيات [SIM]

**الإنترنت متاح، والحاسوب متصل بشبكة العرض نفسها أو بأي شبكة يملك فيها العنوان `DEMO_LAN_IP`** (القسم 9.2): المنافذ تُفتح
على هذا العنوان، فإن غاب فشل التشغيل.

```bash
cd ~/projects/E-HIMAYA
scripts/demo.sh up            # البناء الأول: 45 إلى 90 دقيقة على هذا الحاسوب
scripts/demo.sh users
scripts/demo.sh seed
scripts/demo.sh status
```

| الأمر | النتيجة المنتظرة | إن لم تكن كذلك |
|---|---|---|
| `up` | في آخره `demo: up. Next: scripts/demo.sh users, then scripts/demo.sh seed` | `cannot assign requested address`: العنوان `DEMO_LAN_IP` ليس على الحاسوب (القسمان 3.2 و 9.2). `exit code: 137` أو `Killed` أثناء البناء: ذاكرة؛ أغلق كل البرامج وأعد الأمر (يكمل من حيث توقف). `set DEMO_LAN_IP`: السطر فارغ في `.env.demo`. حاوية `unhealthy`: `docker compose ... logs --tail 80 <الخدمة>` و §19.3 |
| `users` | `demo: accounts demo-room, demo-central, … (staff) and demo-owner, demo-citizen (public)` | `set DEMO_PASSWORD (12 characters or more)`: القسم 6.2. خطأ دخول Keycloak: انتظر دقيقة بعد `up` وأعد |
| `seed` | سطور `org_id: …` و `leader_matricule: SIM001` و `leader_code: …` و `operations: …` | `run scripts/demo.sh users first`: نفّذ `users` أولا. `refused with APP_ENV=production`: الملف `compose.demo.yml` لم يُحمَّل؛ استعمل `demo.sh` لا `docker compose` مباشرة |
| `status` | `org: …` و `leader: …` و `sim_streams: 1` ثم جدول الحاويات كلها `running` و `healthy` | `sim_streams: 0`: كاميرا [SIM] لم تبدأ بعد؛ انتظر دقيقة. حاوية `exited`: سجلّها (§19.3) |

**رمز التفعيل:** سجّل قيمة `leader_code` على ورقة العرض؛ يُدخلها قائد الفريق في تطبيق التدخل الميداني. صالح 72 ساعة:
أعد `scripts/demo.sh seed` قبل العرض بيوم (لا يكرّر شيئا، ويجدّد الرمز).

**قياس الذاكرة بعد التشغيل:**

```bash
docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}' | sort -k2 -h | tail -12
free -h
```

إن بقي أقل من 300 م.ب متاحة (`available`) في `free -h` فخفّض `OPENSEARCH_HEAP` إلى `384m` وأعد `scripts/demo.sh start`،
وأغلق برامج Windows الأخرى.

## 9. الشبكة المغلقة

### 9.1 الموجّه

| الإعداد | القيمة |
|---|---|
| موجّه Wi-Fi مخصص للعرض | موجّه سفر صغير، **دون كابل إنترنت** |
| اسم الشبكة وكلمة سرها | خاصان بالعرض (WPA2 أو WPA3)، لا يُعطيان للحضور |
| الشبكة | مثلا `192.168.50.0/24`، والموجّه `192.168.50.1` |
| حجز عنوان للحاسوب | DHCP reservation بعنوان MAC الحاسوب ← `192.168.50.10` |

عنوان MAC الحاسوب، بعد إيقاف «العناوين العشوائية» لهذه الشبكة في Windows (الإعدادات ← الشبكة ← Wi-Fi ← خصائص الشبكة ←
«عناوين الأجهزة العشوائية: إيقاف»):

```powershell
# PowerShell (Administrator) on Windows
Get-NetAdapter -Name "Wi-Fi" | Select-Object Name, MacAddress, Status
```

### 9.2 عنوان ثابت للحاسوب (إن لم يسمح الموجّه بالحجز)

```powershell
# PowerShell (Administrator) on Windows
New-NetIPAddress -InterfaceAlias "Wi-Fi" -IPAddress 192.168.50.10 -PrefixLength 24 -DefaultGateway 192.168.50.1
Set-NetConnectionProfile -InterfaceAlias "Wi-Fi" -NetworkCategory Private
ipconfig | findstr 192.168.50
```

بعد العرض يُعاد الحاسوب إلى التلقائي: `Set-NetIPInterface -InterfaceAlias "Wi-Fi" -Dhcp Enabled` ثم
`Remove-NetIPAddress -InterfaceAlias "Wi-Fi" -IPAddress 192.168.50.10 -Confirm:$false`.

### 9.3 الأسماء `*.ehimaya.demo`

كل الأسماء (`room` و `portal` و `api` و `auth` و `media` و `push`) تشير إلى عنوان الحاسوب.

**أ. على الحاسوب نفسه (لمتصفحه):** الملف `hosts` في Windows:

```powershell
# PowerShell (Administrator) on Windows
Add-Content -Path "$env:windir\System32\drivers\etc\hosts" -Value "192.168.50.10 room.ehimaya.demo portal.ehimaya.demo api.ehimaya.demo auth.ehimaya.demo media.ehimaya.demo push.ehimaya.demo"
ipconfig /flushdns
Resolve-DnsName room.ehimaya.demo
```

**ب. للهاتفين، الطريقة الأولى (الأبسط إن وُجدت):** موجّه يقبل أسماء محلية (DNS محلي أو «Custom DNS / Hosts»): سطر
`*.ehimaya.demo ← 192.168.50.10`، أو الأسماء الستة واحدا واحدا.

**ب. للهاتفين، الطريقة الثانية:** dnsmasq داخل Ubuntu بالملف الجاهز `infra/demo/dnsmasq.conf`:

```bash
sudo apt install -y dnsmasq                       # والإنترنت متاح
sed 's/192.168.50.10/<DEMO_LAN_IP>/g' infra/demo/dnsmasq.conf | sudo tee /etc/dnsmasq.d/ehimaya-demo.conf
sudo systemctl restart dnsmasq && systemctl is-active dnsmasq      # active
```

ثم على كل هاتف: Wi-Fi العرض ← تعديل الشبكة ← خيارات متقدمة ← إعدادات IP «ثابت»: عنوان من الشبكة (مثلا `192.168.50.21`
و`192.168.50.22`)، البوابة `192.168.50.1`، **DNS 1 = عنوان الحاسوب**. وفي إعدادات الهاتف: «DNS الخاص» (Private DNS) على
«إيقاف»، وإلا تجاوز الهاتفُ الحاسوبَ.

dnsmasq يستمع على عنوان Wi-Fi؛ إن بدأ قبل اتصال الحاسوب بشبكة العرض فشل: `sudo systemctl restart dnsmasq` بعد الاتصال.

### 9.4 الجدار الناري: فتح المنافذ لـ Ubuntu وحده

في الشبكة المعكوسة، الحركة الواردة إلى Ubuntu يمرّ بجدار Hyper-V الناري. تُفتح المنافذ التي يحتاجها العرض فقط (`docs/demo.md`
القسم 3)، بقواعد تحمل اسما واحدا لتُحذف بعد العرض:

```powershell
# PowerShell (Administrator) on Windows
$wsl = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'
New-NetFirewallHyperVRule -Name EHimaya-Demo-443tcp  -DisplayName "e-Himaya demo HTTPS"      -Direction Inbound -VMCreatorId $wsl -Protocol TCP -LocalPorts 443
New-NetFirewallHyperVRule -Name EHimaya-Demo-443udp  -DisplayName "e-Himaya demo HTTP/3"     -Direction Inbound -VMCreatorId $wsl -Protocol UDP -LocalPorts 443
New-NetFirewallHyperVRule -Name EHimaya-Demo-8189udp -DisplayName "e-Himaya demo live video" -Direction Inbound -VMCreatorId $wsl -Protocol UDP -LocalPorts 8189
New-NetFirewallHyperVRule -Name EHimaya-Demo-rtp     -DisplayName "e-Himaya demo softphone"  -Direction Inbound -VMCreatorId $wsl -Protocol UDP -LocalPorts 10000-10099
New-NetFirewallHyperVRule -Name EHimaya-Demo-dns     -DisplayName "e-Himaya demo DNS"        -Direction Inbound -VMCreatorId $wsl -Protocol UDP -LocalPorts 53
Get-NetFirewallHyperVRule -VMCreatorId $wsl | Select-Object Name, Enabled, Direction
```

القاعدة الأخيرة (53) لطريقة dnsmasq وحدها. لا تُفتح منافذ أخرى، ولا يُستعمل الأمر الذي يسمح بكل الوارد
(`DefaultInboundAction Allow`). المرجع: [Microsoft، شبكة WSL](https://learn.microsoft.com/windows/wsl/networking).

### 9.5 فحص الشبكة

من Ubuntu:

```bash
ss -ltnup | grep -E ':(443|8189|53) '                 # 443 و 8189 على DEMO_LAN_IP (و53 مع dnsmasq)
curl -sS --cacert demo-ca.crt https://api.ehimaya.demo/health/ready --resolve api.ehimaya.demo:443:<DEMO_LAN_IP>
```

ومن الهاتف: متصفح الهاتف ← `https://room.ehimaya.demo`.

| ما تراه | المعنى | ما تفعله |
|---|---|---|
| صفحة الدخول (بعد تثبيت الشهادة) | كل شيء سليم | — |
| `DNS_PROBE_FINISHED_NXDOMAIN` | الهاتف لا يحلّ الاسم | DNS الهاتف (9.3)، «DNS الخاص» مطفأ، dnsmasq `active` |
| المهلة تنتهي (`ERR_CONNECTION_TIMED_OUT`) | الاسم يُحلّ والجدار يمنع | قواعد 9.4؛ `Get-NetConnectionProfile` = `Private`؛ الحاسوب والهاتف على شبكة العرض نفسها |
| `ERR_CONNECTION_REFUSED` | لا شيء يستمع على 443 | `scripts/demo.sh status`؛ `ss -ltn` (9.5)؛ عنوان الحاسوب تغيّر؟ |
| تحذير الشهادة | الهاتف لا يثق بجذر العرض | القسم 10 |

## 10. شهادة العرض على الحاسوب والهاتفين

```bash
scripts/demo.sh ca                                   # demo: demo-ca.crt written; install it on each phone …
cp demo-ca.crt /mnt/c/Users/<اسمك>/Desktop/
```

**على الحاسوب (Edge و Chrome):**

```powershell
# PowerShell (Administrator) on Windows
Import-Certificate -FilePath "$env:USERPROFILE\Desktop\demo-ca.crt" -CertStoreLocation Cert:\LocalMachine\Root
```

ثم أغلق المتصفح كليا وافتحه. Firefox له مخزن خاص: `about:config` ← `security.enterprise_roots.enabled` = `true`.

**على كل هاتف أندرويد:** انقل `demo-ca.crt` (كابل USB)، ثم الإعدادات ← الأمان ← التشفير وبيانات الاعتماد ← تثبيت شهادة ←
شهادة CA (§19.6).

الشهادة عامة لا سر فيها، لكنها تمنح الثقة لكل ما يوقّعه جذر الحاسوب: تُحذف من الحاسوب والهاتفين بعد العرض (القسم 14).
إن أُعيد العرض من الصفر (`down --volumes`) يتولّد جذر جديد: تُعاد هذه الخطوة كلها.

## 11. تطبيقا الهاتف

يُبنى التطبيقان على GitHub دون أي أداة على الحاسوب (§14.4): Actions ← APK ← «Run workflow»، الفرع `main`، بهذه القيم:

| الحقل | القيمة |
|---|---|
| `api_base_url` | `https://api.ehimaya.demo` |
| `auth_base_url` | `https://auth.ehimaya.demo` |
| `sms_number` | فارغ |
| `trust_user_ca` | مؤشَّر (التطبيقات تقبل شهادة العرض المثبتة على الهاتف) |
| `push_simulator_url` | `https://push.ehimaya.demo` (الإشعارات من محاكي الحاسوب؛ Firebase يُترك في هذا البناء) |
| `map_tile_url` | `https://api.ehimaya.demo/maps/styles/ehimaya-streets/{z}/{x}/{y}.png` إن حُضّرت الخرائط (القسم 7)، وإلا فارغ |

بعد 20 إلى 40 دقيقة: «Artifacts» ← `e-himaya-apk`، ثم تثبيت `e-himaya-citizen-…apk` على الهاتف 1 و `e-himaya-staff-…apk`
على الهاتف 2 (§14.4، الخطوة 5). هذا البناء **للعرض وحده**: لا يُوزَّع، ويُحذف من الهاتفين بعد العرض.

| العَرَض على الهاتف | ما تفعله |
|---|---|
| التطبيق لا يتصل والمتصفح يتصل | البناء دون `trust_user_ca`، أو الشهادة غير مثبتة (§19.6) |
| `Failed host lookup` | DNS الهاتف (القسم 9.3) |
| لا إشعار يصل (المشهد 5) | البناء دون `push_simulator_url`؛ أو الاسم `push.ehimaya.demo` لا يُحلّ على الهاتف |
| الخريطة فارغة في التطبيق | البناء دون `map_tile_url`، أو خادم الخرائط غير مشغَّل (`MAP_STYLE_URL`، القسم 7) |

## 12. التمرين الكامل دون إنترنت (يوما قبل العرض على الأقل)

1. افصل الحاسوب عن الإنترنت، وصِله بشبكة العرض وحدها، وصِل الهاتفين.
2. `scripts/demo.sh down` ثم `scripts/demo.sh start` (لا بناء ولا تنزيل). إن طلب صورة من الإنترنت فهي لم تُبنَ في القسم 8:
   أعد `scripts/demo.sh up` والإنترنت متاح.
3. `scripts/demo.sh seed` (يجدّد رمز التفعيل) ثم `scripts/demo.sh status`.
4. السيناريو كاملا من `docs/demo.md` القسم 5 (نحو 20 دقيقة)، ومعه القسم 6 إن كان في البرنامج، بالترتيب نفسه وبالحسابات نفسها.
5. ما يتعثّر يُسجَّل مع العَرَض والأمر والنتيجة، ويُرسل لإضافته إلى §19.
6. لتمرين نظيف من جديد: `scripts/demo.sh down --volumes`، ثم `start` و `users` و `seed` و `ca`، **وإعادة تثبيت الشهادة** على
   الحاسوب والهاتفين (القسم 10)، لأن الجذر يتجدد.

## 13. يوم العرض: ساعة قبله

| الدقيقة | ما تفعله | الأمر أو المكان | النتيجة المنتظرة |
|---|---|---|---|
| −60 | الشاحن، والموجّه، والحاسوب على شبكة العرض | `ipconfig \| findstr 192.168.50` | العنوان `DEMO_LAN_IP` |
| −55 | تشغيل المنظومة | `wsl` ثم `cd ~/projects/E-HIMAYA && scripts/demo.sh start` | `demo: started` |
| −50 | الأسماء (مع dnsmasq) | `sudo systemctl restart dnsmasq && systemctl is-active dnsmasq` | `active` |
| −45 | الحالة | `scripts/demo.sh status` | `sim_streams: 1`، كل الحاويات `healthy` |
| −40 | رمز التفعيل إن مضى عليه أكثر من 72 ساعة | `scripts/demo.sh seed` | `leader_code: …` |
| −35 | المتصفح: علامات التبويب الخمس من `docs/demo.md` القسم 3 | `room` (عادية وخاصة)، `room/window`، `room/personnel`، `portal` | كل حساب مسجَّل الدخول |
| −25 | الهاتفان: الدخول وتفعيل قائد الفريق | تطبيق المواطن (`demo-citizen` ثم `demo-owner`)، تطبيق التدخل (`leader_code`) | شاشة الاستقبال |
| −20 | اختبار سريع: بلاغ بصورة، ثم `scripts/demo.sh prealert` | الهاتف 1 والقاعة | البلاغ في القاعة، الهاتف يرنّ |
| −15 | الهاتف المدمج في اللوحة والميكروفون | `scripts/demo.sh call 30` | يرنّ في اللوحة |
| −10 | الشاشة الكبيرة: نسخ أو توسيع، وإخفاء الإشعارات | Windows: «التركيز» / Focus | — |
| −5 | إغلاق كل ما ليس للعرض | — | — |

إن تعثّر شيء أثناء العرض: `scripts/demo.sh status` أولا، ثم §19.0 (الفحص بالطبقات). إعادة مشهد: إعادة أمره (`prealert`،
`call`)؛ لا تُمسح المعطيات أثناء العرض.

## 14. بعد العرض

```bash
scripts/demo.sh down                     # يوقف ويحفظ المعطيات (لعرض ثانٍ)
scripts/demo.sh down --volumes           # أو يمحو كل معطيات [SIM] نهائيا
```

```powershell
# PowerShell (Administrator) on Windows
'EHimaya-Demo-443tcp','EHimaya-Demo-443udp','EHimaya-Demo-8189udp','EHimaya-Demo-rtp','EHimaya-Demo-dns' | ForEach-Object { Remove-NetFirewallHyperVRule -Name $_ }
Get-ChildItem Cert:\LocalMachine\Root | Where-Object Subject -like '*Caddy Local Authority*' | Remove-Item
wsl --shutdown
```

- أزل سطر `*.ehimaya.demo` من ملف `hosts`، وأعد عنوان Wi-Fi إلى التلقائي (9.2)، واستأنف تحديثات Windows.
- على الهاتفين: احذف التطبيقين، والشهادة (الإعدادات ← الأمان ← بيانات الاعتماد المثبتة ← المستخدم)، وأعد DNS إلى التلقائي.
- `.env.demo` يبقى في `~/projects/E-HIMAYA` لعرض قادم، أو يُحذف (`shred -u .env.demo`) مع `--volumes`.
- `.wslconfig` يمكن إبقاؤه؛ احذف السطرين `networkingMode` و `hostAddressLoopback` إن عادت أدوات أخرى لا تعمل.
- ما تعلّمته من العرض: سطر في §19 إن كان عطلا، وسطر في هذا الدليل إن كانت خطوة ناقصة.

## 15. ملحق: نقل الخادم الحقيقي إلى الحاسوب (غير موصى به)

إن فُرض عرض المعطيات الحقيقية نفسها، فالإجراء الوحيد المعتمد هو §13.4 (نقل المنظومة إلى بيئة أخرى) بنسخة احتياطية
وإجراء استعادة، بهذه الشروط كلها:

| الشرط | لماذا |
|---|---|
| موافقة كتابية من المسؤول عن المعطيات قبل النقل | معطيات شخصية خارج الخادم |
| BitLocker مفعّل ومفتاح استرداده خارج الحاسوب (2.1) | ضياع الحاسوب = ضياع المعطيات المشفرة بمفتاحها |
| `.env` الخادم يُنقل بقرص USB مشفّر، يدا بيد، لا بالبريد ولا GitHub ولا Drive | فيه `FIELD_ENCRYPTION_KEY` (§6.1) |
| 16 غ.ب ذاكرة على الأقل (المنظومة كاملة بملفاتها كما على الخادم) | 8 غ.ب لا تكفي معطيات وفهارس حقيقية |
| شبكة مغلقة (القسم 9)، ولا حساب بكلمة سر مشتركة، والعامل الثاني يبقى | الحسابات الحقيقية لا تُضعَّف للعرض |
| بعد العرض: `docker compose … down --volumes`، ثم `shred -u` لملف `.env` والنسخة الاحتياطية، ثم `wsl --unregister Ubuntu-24.04` | لا يبقى أثر على الحاسوب |
| سطر في سجل التدقيق: من نقل، ومتى، ومتى مُحي | المساءلة |

حتى بهذه الشروط، مكدّس العرض [SIM] (هذا الدليل) يعرض كل الوظائف دون أي من هذه المخاطر، وهو المعتمد.
