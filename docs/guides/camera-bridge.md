# دليل جسر الكاميرات الحرارية: الطاقة، الربط، المنافذ، التنصيب

آخر تحديث: 2026-11-01 (طلب يامن). البرنامج في `services/camera-bridge`، والاستقبال في المنظومة في
`services/api/app/modules/streams/camera_events.py`. يكمّل هذا الدليلُ دليلَ [fire-prealert.md](fire-prealert.md).

## 1. هل تتحمل المنظومة 1400 كاميرا؟

**الجواب: نعم، بشرط واحد.** الشرط أن تكشف الكاميرا النار بنفسها، وأن يصل منها **إنذار صغير**. البث المتواصل لكل الكاميرات
لا يُعتمد.

### 1.1 الطريقة الخاطئة: بث متواصل وتحليل في الخادم

| البند | 1400 كاميرا ببث متواصل |
|---|---|
| عرض النطاق الداخل | 0.7 إلى 4 غيغابت في الثانية (0.5 إلى 3 ميغابت لكل كاميرا) |
| تحليل الصور في الخادم | 1400 صورة في الثانية (صورة في الثانية لكل كاميرا)، أي عدة بطاقات رسومية |
| التخزين إن سُجّل البث | نحو 15 تيرابايت في اليوم |
| الحكم | **غير ممكن على خادم واحد**، ولا حاجة إليه |

### 1.2 الطريقة المعتمدة: الكاميرا تكشف، والجسر يرسل الإنذار

| البند | القيمة | المقارنة |
|---|---|---|
| حجم الإنذار الواحد | نحو 150 كيلوبايت (نص موقّع وصورة) | |
| إنذارات في اليوم، في أسوأ الفرضيات (10 لكل كاميرا) | 14 ألفا، أي 0.16 في الثانية | المنظومة قيست بـ 16 بلاغا في الثانية (`infra/loadtest/RESULTS.md`)، فهذا نحو 1٪ من طاقتها |
| ذروة استثنائية: كل الكاميرات معا | 1400 إنذار في دقيقة | الجسر يحتفظ بما لم يُقبل ويعيده، فلا يضيع شيء |
| نبض الجسور | كل 5 دقائق لكل كاميرا، أي 4.7 طلبات في الثانية | طلب خفيف جدا (توقيع وتحديث سطر) |
| الصور المحفوظة | من 30 ميغابايت إلى 2 غيغابايت في اليوم | قرص عادي |
| الفيديو بعد الإنذار | 10 دقائق لكل إنذار، 75 إلى 150 ميغابايت | 20 إنذارا في الوقت نفسه تساوي نحو 40 ميغابت في الثانية |
| إشعارات الهواتف | 1 إلى 3 لكل إنذار | Firebase، بلا حد عملي |

### 1.3 الحِمل الحقيقي: الأعوان لا الخادم

- **ألف كاميرا في المعامل:** مسؤول السلامة ثم صاحب المؤسسة يصفّيان الإنذارات قبل القاعة. لا يصل القاعة إلا المؤكَّد أو
  ما لم يُجب عنه.
- **أربعمئة كاميرا تتابعها الحماية المدنية:** تصل القاعة مباشرة، فإنذارها الكاذب يشغل العون. لذلك:
  - تُضبط عتبة الحرارة في كل كاميرا بعناية؛
  - لا يتكرر إنذار الكاميرا نفسها قبل 5 دقائق (`VISION_ALERT_COOLDOWN_S`)؛
  - البلاغات المتكررة في المكان نفسه تُجمع في تدخل واحد.
- **ضبط الخادم:** هو ضبط الإنتاج المقيس: `worker` منفصل، وثلاث عمليات للـ `api`. لا يلزم شيء جديد.

## 2. كيف يعمل الجسر

```
كاميرا حرارية (Hikvision، Dahua، أو جهاز آخر)        شبكة المؤسسة
   │ 1. حين تتجاوز الحرارة العتبة: إنذار HTTP إلى الجسر (أو الجسر يستمع إلى الكاميرا عند Dahua)
   ▼
الجسر (حاسوب صغير: Raspberry Pi 4 أو حاسوب مكتب أو آلة افتراضية)
   │ 2. يأخذ صورة من الكاميرا، ويوقّع الإنذار بمفتاح الكاميرا، ويحفظه على القرص
   │ 3. يرسله إلى المنظومة عبر الإنترنت (HTTPS)، ويعيد المحاولة إن انقطع الخط
   │ 4. يرسل الفيديو 10 دقائق إلى خادم البث ليراه أعوان القاعة
   ▼
المنظومة  POST /api/v1/camera-events
   │ 5. تتحقق من التوقيع والوقت، وترفض المكرّر
   ▼
كاميرا تتابعها المؤسسة: مسؤول السلامة (60 ث) ← صاحب المؤسسة (60 ث) ← القاعة آليا
كاميرا تتابعها الحماية المدنية: القاعة مباشرة
```

**الأمان:**

- **مفتاح لكل كاميرا:** يُعرض مرة واحدة في اللوحة، ويُحفظ في المنظومة مشفّرا.
- **سرقة الجسر:** لا تتيح إلا إرسال إنذارات باسم كاميرات تلك المؤسسة، ويُوقف ذلك بتجديد المفتاح.
- **كلمات سر الكاميرات:** تبقى على الجسر، ولا تعرفها المنظومة.
- **مصدر الإنذار:** لا يقبل الجسر إنذارا إلا من عنوان كاميرا مسجّلة في ملفه. حاسوب آخر في الشبكة لا يستطيع إطلاق إنذار باسمها.
- **في المنظومة:**
  - يُرفض الإنذار المؤرَّخ في المستقبل بأكثر من 10 دقائق؛
  - يُرفض الإنذار المعاد إرساله (`replay`)؛
  - الإنذار الأقدم من 10 دقائق يُحفظ في السجل ولا ينبّه أحدا؛
  - لكل كاميرا حد أقصى: 120 طلبا في الدقيقة.

## 3. المنافذ

| من | إلى | المنفذ | الغرض |
|---|---|---|---|
| الكاميرا | الجسر | **8099/tcp** (شبكة المؤسسة فقط) | إنذار Hikvision والطريقة العامة |
| الجسر | الكاميرا | **80/tcp** (أو منفذ HTTP الكاميرا) | الصورة، وسيل أحداث Dahua |
| الجسر | الكاميرا | **554/tcp** | RTSP، للفيديو بعد الإنذار |
| الجسر | المنظومة `api.ehimaya.tn` | **443/tcp** خارج | الإنذار والنبض (HTTPS) |
| الجسر | خادم البث `media.ehimaya.tn` | **8554/tcp** خارج | الفيديو بعد الإنذار (RTSP برمز النشر) |
| الجسر | خادم الوقت | **123/udp** خارج | ضبط الساعة (NTP) |

لا يُفتح أي منفذ داخل إلى المؤسسة من الإنترنت: كل الاتصالات تخرج من الجسر.

**في خادم المنظومة:** المنفذ 8554 مقصور حاليا على شبكات الكاميرات (`docs/install-guide.md`). مع 1400 موقع تُختار
إحدى طريقتين، ويحسمها فريق الأمن:

1. فتح 8554 للجميع، والاعتماد على رمز النشر الخاص بكل كاميرا. MediaMTX يرفض أي نشر دون رمز صحيح.
2. شبكة VPN بين المؤسسات والخادم، ويبقى 8554 مقصورا عليها.

## 4. قبل التنصيب

1. **الكاميرا:** حرارية أو ثنائية الطيف، تدعم إنذار الحرارة أو كشف النار. أمثلة:
   - Hikvision DS-2TD12xx أو DS-2TD26xx (Turbo HD/IP)، كشف النار مع قياس الحرارة؛
   - Dahua TPC-BF1241 أو TPC-BF3221 (Thermal)، كشف النار و«HeatImagingTemper».
2. **الجسر:** أي حاسوب دائم التشغيل في شبكة المؤسسة، Linux أو **حاسوب Windows 10/11** (الاختيار المرجّح، يامن 2026-11-15):
   - المعالج والذاكرة: نواة واحدة و512 ميغابايت؛
   - القرص: 2 غيغابايت؛
   - البرامج: Python 3.11 أو أحدث (Ubuntu 24.04 أو Debian 12 أو Raspberry Pi OS 12؛ Ubuntu 22.04 يأتي بـ 3.10 فلا يكفي)، و ffmpeg للفيديو.
   - جسر واحد يكفي لعشرات الكاميرات في الموقع نفسه.
3. **عنوان ثابت:** للكاميرا وللجسر في شبكة المؤسسة (حجز DHCP في الموجّه).
4. **الساعة:** يجب أن تكون ساعة الجسر مضبوطة (NTP)، وإلا رفضت المنظومة الإنذار (`clock_skew`).

## 5. التسجيل في اللوحة (مسؤول العمليات في الولاية)

1. **كاميرات المؤسسات ← تسجيل كاميرا:**
   - المؤسسة؛
   - **من يتابع الجهاز**: المؤسسة، أو الحماية المدنية؛
   - اسم الكاميرا (مثل «Hikvision حرارية، المخزن 2»).
2. تعرض اللوحة **مرة واحدة**:
   - سطر الترحيل، وفيه عنوان النشر ورمزه، للفيديو؛
   - سطرَي الجسر: `"camera": "…"` و `"key": "…"`.

   انسخها فورا وسلّمها لمن ينصّب الجسر بطريقة آمنة.
3. **إن ضاع المفتاح:** صفحة البث للكاميرا ← **«تجديد مفتاح جسر الإنذار»**. يتوقف المفتاح القديم فورا، ويُسجَّل التجديد
   في سجل التدقيق.
4. **في البوابة:** يعيّن مشرف المؤسسة **مسؤول السلامة** (الأعضاء ← «مسؤول السلامة»). ويثبّت مسؤول السلامة وصاحب
   المؤسسة تطبيق ء-حماية ويسجّلان الدخول بحسابيهما.

## 6. تنصيب الجسر (الطريقة الموصى بها: systemd)

على Ubuntu 24.04، أو Debian 12، أو Raspberry Pi OS 12 (Bookworm). حاسوب Windows في القسم 6ب:

```bash
# 1. البرامج
sudo apt update && sudo apt install -y python3 ffmpeg chrony git

# 2. مستخدم خاص بلا دخول
sudo useradd --system --home /opt/ehimaya-bridge --shell /usr/sbin/nologin ehimaya-bridge

# 3. البرنامج (من المستودع، أو انسخ المجلد services/camera-bridge بمفتاح USB إن لم يكن هناك إنترنت)
sudo git clone --depth 1 https://github.com/mouhabouk/E-HIMAYA.git /tmp/ehimaya
sudo mkdir -p /opt/ehimaya-bridge /etc/ehimaya-bridge
sudo cp -r /tmp/ehimaya/services/camera-bridge/bridge /opt/ehimaya-bridge/
sudo cp /tmp/ehimaya/services/camera-bridge/deploy/ehimaya-bridge.service /etc/systemd/system/

# 4. ملف الإعداد (القسم 7)، يقرؤه الجسر وحده
sudo cp /tmp/ehimaya/services/camera-bridge/deploy/bridge.example.json /etc/ehimaya-bridge/bridge.json
sudo nano /etc/ehimaya-bridge/bridge.json
sudo chown root:ehimaya-bridge /etc/ehimaya-bridge/bridge.json && sudo chmod 640 /etc/ehimaya-bridge/bridge.json

# 5. الجدار الناري: 8099 لشبكة الكاميرات فقط (عدّل الشبكة)
sudo ufw allow from 192.168.1.0/24 to any port 8099 proto tcp
sudo ufw deny 8099/tcp
sudo ufw enable

# 6. الفحص ثم التشغيل
cd /opt/ehimaya-bridge && sudo -u ehimaya-bridge BRIDGE_CONFIG=/etc/ehimaya-bridge/bridge.json python3 -m bridge check
sudo systemctl daemon-reload && sudo systemctl enable --now ehimaya-bridge
sudo systemctl status ehimaya-bridge
journalctl -u ehimaya-bridge -f        # السجل الحي
```

ملاحظة: `bridge check` يكتب صف الانتظار في `/var/lib/ehimaya-bridge`. أنشئه قبله إن لم يوجد:
`sudo install -d -o ehimaya-bridge /var/lib/ehimaya-bridge`.

**البديل بـ Docker** (دون فيديو بعد الإنذار، لأن الصورة لا تحمل ffmpeg):

```bash
docker build -t ehimaya/camera-bridge services/camera-bridge
docker run -d --name ehimaya-bridge --restart unless-stopped -p 8099:8099 \
  -v /etc/ehimaya-bridge:/config:ro -v ehimaya-bridge-data:/data \
  -e BRIDGE_CONFIG=/config/bridge.json ehimaya/camera-bridge
```

مع Docker يُوضع في الملف `"queue": "/data/queue.sqlite3"`. وقواعد `ufw` لا تحمي منفذا ينشره Docker، فاربطه بعنوان الشبكة
المحلية: `-p 192.168.1.10:8099:8099`.

## 6ب. الجسر على حاسوب Windows 10 أو 11

البرنامج نفسه (مكتبة Python القياسية وحدها)، ويُشغَّل خدمةً من خدمات Windows بأداة **WinSW v2.12.0**، فيبدأ قبل دخول
أي مستخدم ويعود وحده إن توقف. ما يعرفه الجسر عن Windows:

- **مكان الملفات:** `C:\ProgramData\ehimaya-bridge\bridge.json` وصف الانتظار `queue.sqlite3` بجانبه، دون ضبط (لا يلزم
  `"queue"` في الملف؛ الملف الذي يُظهره التطبيق لا يحمله، فيصلح للحاسوبين).
- **ffmpeg:** الخدمة لا ترى ما ينصّبه مستخدم لنفسه، فيوضع ffmpeg في مجلد الجسر ويُذكر في الخدمة (سطر `PATH`) أو في الملف
  `"ffmpeg": "C:/ehimaya-bridge/ffmpeg/bin/ffmpeg.exe"`. لا تنفتح نافذة سوداء عند تشغيله.
- **الإيقاف:** يقبل الجسر Ctrl+C و Ctrl+Break وإيقاف الخدمة، فيوقف الفيديو ويحفظ الصف.
- **نسخة ثانية:** إن شُغّل الجسر في نافذة والخدمة تعمل، يقول «cannot listen … Is the bridge already running?» ويخرج.
- `python -m bridge check` يذكر مكان الملف والصف، ويقول إن لم يجد ffmpeg.

في PowerShell بصلاحيات المسؤول:

```powershell
# 1. لا سبات ولا إطفاء للقرص على التيار (الجسر يجب أن يبقى مستيقظا)
powercfg /change standby-timeout-ac 0 ; powercfg /change hibernate-timeout-ac 0 ; powercfg /change disk-timeout-ac 0

# 2. الساعة: مزامنة دورية (المنظومة ترفض إنذارا تخطئ ساعته بأكثر من 10 دقائق)
w32tm /config /manualpeerlist:"time.windows.com,0x9 pool.ntp.org,0x9" /syncfromflags:manual /update
Restart-Service w32time ; w32tm /resync ; w32tm /query /status

# 3. Python 3.12 لكل المستخدمين (المسار C:\Program Files\Python312)
winget install --id Python.Python.3.12 --scope machine -e

# 4. البرنامج والملفات
New-Item -ItemType Directory -Force C:\ehimaya-bridge, C:\ProgramData\ehimaya-bridge | Out-Null
Copy-Item -Recurse <المستودع>\services\camera-bridge\bridge C:\ehimaya-bridge\
Copy-Item <المستودع>\services\camera-bridge\deploy\ehimaya-bridge.xml C:\ehimaya-bridge\
notepad C:\ProgramData\ehimaya-bridge\bridge.json      # الملف الذي أظهره التطبيق، مكمَّلا
icacls C:\ProgramData\ehimaya-bridge /inheritance:r /grant:r "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F"

# 5. ffmpeg في مجلد الجسر (حزمة essentials من gyan.dev، المجلد C:\ehimaya-bridge\ffmpeg\bin)

# 6. الجدار الناري: 8099 لشبكة الكاميرات فقط
New-NetFirewallRule -DisplayName "e-Himaya bridge 8099" -Direction Inbound -Protocol TCP -LocalPort 8099 `
  -RemoteAddress 192.168.1.0/24 -Action Allow -Profile Any

# 7. الفحص، ثم الخدمة (WinSW-x64.exe باسم C:\ehimaya-bridge\ehimaya-bridge.exe بجانب ehimaya-bridge.xml)
cd C:\ehimaya-bridge ; & "C:\Program Files\Python312\python.exe" -m bridge check
.\ehimaya-bridge.exe install ; .\ehimaya-bridge.exe start ; .\ehimaya-bridge.exe status
curl.exe -s http://127.0.0.1:8099/health
Get-Content .\ehimaya-bridge.err.log -Wait -Tail 20      # السجل الحي (الجسر يكتب على مخرج الأخطاء)
```

ملف الخدمة في المستودع: `services/camera-bridge/deploy/ehimaya-bridge.xml`. **كاميرا جديدة لاحقا:** يُظهر التطبيق ملفا
جديدا؛ يُضاف مدخل الكاميرا وحده إلى قائمة `cameras` في الملف القائم، ثم `.\ehimaya-bridge.exe restart`.
تنبيهات الحاسوب: تحديثات Windows تعيد التشغيل ليلا (الخدمة تعود وحدها، والإنذارات في الصف لا تضيع)؛ لا يُطفأ الحاسوب
آخر الدوام؛ ويُفضَّل مزوّد طاقة احتياطي صغير. إذا أُطفئ الحاسوب أو انقطع، تُعلَم المؤسسة وحدها (بعد 15 دقيقة بلا نبض، أو فورا عند الإطفاء النظامي):
`docs/guides/early-warning-cameras.md` القسم 5ب.

## 7. ملف الإعداد `bridge.json`

| الحقل | المعنى |
|---|---|
| `api_url` | عنوان المنظومة، مثل `https://api.ehimaya.tn` |
| `port` | منفذ الاستماع، 8099 |
| `heartbeat_s` | النبض، 300 ثانية |
| `stream_after_alarm_s` | مدة الفيديو بعد الإنذار، 600 ثانية (0 لإيقافه) |
| `cameras[].camera` و `key` | من اللوحة (القسم 5) |
| `cameras[].vendor` | `hikvision` أو `dahua` أو `generic` |
| `cameras[].host` | عنوان الكاميرا في الشبكة المحلية. منه وحده يُقبل الإنذار |
| `user` و `password` | حساب في الكاميرا للقراءة فقط، يُنشأ خصيصا للجسر |
| `snapshot_channel` | القناة التي تُؤخذ منها الصورة. في Hikvision ثنائية الطيف: 101 مرئية و201 حرارية؛ في Dahua: 1 أو 2 |
| `rtsp_url` | بث الكاميرا المحلي، للفيديو بعد الإنذار. يُستحسن البث الفرعي الخفيف |
| `publish_url` | عنوان النشر الذي أعطته اللوحة، وفي آخره `?token=` |

مثال كامل في `services/camera-bridge/deploy/bridge.example.json`.

## 8. ضبط الكاميرا

### 8.1 Hikvision

1. افتح واجهة الكاميرا في المتصفح (`http://192.168.1.64`) ← **Configuration**.
2. **System ← User Management:** أضف مستخدما `bridge` بصلاحية Operator أو User، مع الإذن بعرض البث.
3. **Event ← Smart Event ← Fire Detection** (أو **Temperature Measurement ← Alarm Rule** للحرارة):
   - فعّله، واضبط الحساسية أو عتبة الحرارة (مثلا 80 °C لمخزن، و60 °C لمكتب)؛
   - في **Linkage Method** فعّل **Notify Surveillance Center**.
4. **Network ← Advanced Settings ← Alarm Server** (أو **HTTP Listening**):
   - Destination IP: عنوان الجسر؛
   - URL: `/hikvision`؛
   - Port: `8099`؛
   - Protocol: HTTP.

   في بعض الإصدارات يوجد زر **Test** يرسل حدثا تجريبيا: يظهر في سجل الجسر ولا يطلق إنذارا.
5. الأحداث المعتمدة:
   - نار: `fireDetection` و `TMA` و `smokeAndFireDetection`؛
   - دخان: `smokeDetection`.

   ما عداها (الحركة مثلا) يُتجاهل.

### 8.2 Dahua

1. **Settings ← System ← Account:** أضف المستخدم `bridge`.
2. **Event ← Fire Warning** و/أو **Temperature Measure ← Alarm:** فعّلهما واضبط العتبة.
3. لا يلزم إعداد خادم إنذار: الجسر يفتح بنفسه سيل الأحداث `cgi-bin/eventManager.cgi?action=attach` على المنفذ 80،
   ويعيد الاتصال إن انقطع.
4. الأحداث المعتمدة:
   - نار: `FireWarning` و `HeatImagingTemper`؛
   - دخان: `SmokeDetection`.

### 8.3 جهاز آخر (الطريقة العامة)

أي جهاز يستطيع إرسال طلب HTTP يكفي، مثل لوحة إنذار حريق عبر مُرحِّل و ESP32، أو كاميرا من صنع آخر:

```bash
curl -X POST http://<الجسر>:8099/generic -H 'Content-Type: application/json' \
     -d '{"label": "fire", "temperature": "85"}'
```

يُرسَل الطلب من عنوان الجهاز المسجّل في `host`، والجسر يتكفل بالتوقيع.

## 9. التحقق

1. **`python3 -m bridge check`** يطبع لكل كاميرا:
   - `system OK`: المنظومة قبلت النبض، فالمعرّف والمفتاح والساعة صحيحة؛
   - `picture OK`: الجسر قرأ صورة الكاميرا.
2. **صفحة الصحة:** `curl http://127.0.0.1:8099/health` تعيد `{"ok": true, "queued": 0}`.
3. **تجربة حقيقية:** يُتفق عليها مسبقا مع القاعة والمؤسسة (تمرين).
   - مصدر حرارة آمن أمام الكاميرا الحرارية، مثل ولاعة أو سخان، على مسافة تتجاوز العتبة؛
   - يظهر في السجل `alarm fire from hikvision@192.168.1.64 (TMA, 87.5 °C)`؛
   - يرنّ هاتف مسؤول السلامة، ويظهر التنبيه في اللوحة (كاميرات المؤسسات ← التنبيهات المسبقة)؛
   - يُختم بـ «بلاغ كاذب أو تنبيه غير مؤكد»، السبب: «تمرين».

## 10. الأعطال الشائعة

| ما يظهر في السجل | السبب | الحل |
|---|---|---|
| `REFUSED (camera id or key)` أو `heartbeat refused` | المعرّف أو المفتاح خطأ، أو جُدّد المفتاح | انسخ المفتاح من جديد، أو جدّده من اللوحة |
| `REFUSED (clock)` أو `HTTP 422` | ساعة الجسر غير مضبوطة | `timedatectl` و `chronyc tracking`، ثم وجّه chrony إلى خادم وقت |
| `UNREACHABLE` و `API unreachable, n waiting` | لا إنترنت أو الخادم متوقف | الإنذارات تبقى في الصف حتى 5000، وتُرسل عند العودة. الإنذار الأقدم من 10 دقائق يُحفظ ولا يُنبّه |
| `picture FAILED` | عنوان الكاميرا أو المستخدم أو القناة | جرّب الرابط في المتصفح: `http://<الكاميرا>/ISAPI/Streaming/channels/201/picture` |
| `post from … refused: not a configured camera` | الكاميرا أرسلت من عنوان آخر | ثبّت عنوان الكاميرا، أو صحّح `host` |
| لا شيء في السجل عند الإنذار (Hikvision) | خادم الإنذار غير مضبوط، أو الجدار الناري | القسم 8.1 الخطوة 4، و `sudo ufw status` |
| `ffmpeg not installed` | لا فيديو بعد الإنذار | Linux: `sudo apt install ffmpeg`. Windows: سطر `PATH` في `ehimaya-bridge.xml` أو `"ffmpeg"` في الملف |
| `cannot listen on …:8099` | نسخة أخرى من الجسر تعمل (الخدمة ونافذة) أو برنامج آخر على المنفذ | أغلق النافذة، أو غيّر `port` في الملف وفي الكاميرا |
| `REFUSED (clock)` على Windows | خدمة الوقت متوقفة أو بلا مزامنة | `w32tm /resync` ثم `w32tm /query /status` |

## 11. ما يبقى بعد هذه المرحلة

- **تنبيه انقطاع الجسر:** المنظومة تحفظ وقت آخر نبض لكل كاميرا (`bridge_seen_at`)، لكنها لا تنبّه أحدا بعد. الخطوة
  التالية المقترحة: تنبيه المؤسسة ثم القاعة إن انقطع النبض أكثر من 15 دقيقة، وقائمة بالجسور المنقطعة في اللوحة.
- **التجربة الميدانية:** الصيغ المعتمدة هي صيغ Hikvision ISAPI و Dahua الموثقة. تُثبَّت على كاميرا حقيقية قبل التعميم،
  لأن بعض الإصدارات تغيّر أسماء الحقول.

## 12. الحاوية المطبوعة بالطابعة ثلاثية الأبعاد

الملفات في `services/camera-bridge/enclosure/`، ويولّدها `enclosure.py` من مقاسات Raspberry Pi 4 الرسمية (القياس الخارجي
105 × 75 × 41 مم، لـ Pi 4 مع بطاقة PoE+ ووحدة الساعة DS3231):

| الملف | الاستعمال |
|---|---|
| `base-indoor.stl` و `lid-indoor.stl` | مكتب أو خزانة شبكة: نوافذ للشبكة و USB و USB-C/HDMI، وتهوية فوق المروحة |
| `base-sealed.stl` و `lid-sealed.stl` | أرضية مصنع: ثقب واحد لمنفذ كابل M16، وحزّ في الغطاء لحبل مطاطي 2 مم |
| `din-clip.stl` | مشبك سكة DIN بعرض 35 مم، ببرغيين M3 تحت القاعدة |

- **المادة:** ASA أو PETG، والأفضل خيط مقاوم للهب (V-0). لا PLA، لأنه يلين فوق 55 درجة.
- **الطباعة:** فوهة 0.4، طبقة 0.2، أربعة جدران، حشو 25٪، دون دعامات (الغطاء على وجهه الخارجي).
- **البراغي:** 4 × M2.5 × 6 للوحة، و 4 × M3 × 10 للغطاء، كلها ذاتية الثقب.
- لتغيير المقاسات: `python -m venv .venv && .venv/bin/pip install manifold3d trimesh numpy && .venv/bin/python enclosure.py`.
