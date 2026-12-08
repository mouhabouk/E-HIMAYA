# الإصدارات المثبتة (المراحل 1 إلى 10 والمراحل A و B1 و B2 و C1-a و C1-b و C1-c و UI-2 و P2a و P2b و P3a و P3b و P3c و P5a و P5b و P4a و P4b و P4c و P4d و L1a و L1b و L2 و L3 و L3b و UI-3 و UI-3b و R و PL و L4 و R3 و R4 و L5 و AI5 و M و N و S و S2 و F و D و OS2 و I1 و OS8 و OS20 و OS7 و OS2b ومتابعات OS8 و OS14 و OS3b و ML و OS1 و OS13 و OS6 و AX و OS4 و OS15 و FS1 و OS12 و OS5 و VA و IL1 و OS16 و OS11 و OS20-1 و OS25 و OS26 ونهاية مرحلة تشغيل القاعات، ومرحلة إدارة الأزمة وتوصيات التمارين ونهايتها، وتصوّر «ء-حماية شريك» PTN-V دون أداة أو إصدار جديد)

تُحدَّث هذه القائمة مع كل مرحلة. تُعتمد الإصدارات الدقيقة أدناه في الكود والحاويات.

## الحاويات

| المكون | الصورة | الرخصة |
|---|---|---|
| PostgreSQL + PostGIS | `postgres:17-bookworm` + `postgresql-17-postgis-3` + `postgresql-17-pgvector` (PGDG) | PostgreSQL / GPL-2.0 |
| gosu (داخل صورة قاعدة البيانات) | 1.19، يعاد بناؤه بـ `golang:1.27-bookworm` لسد CVE-2025-68121 | Apache-2.0 |
| Valkey | `valkey/valkey:9.1-alpine` | BSD-3 |
| NATS | `nats:2.15-alpine` | Apache-2.0 |
| SeaweedFS (S3) | `chrislusf/seaweedfs:4.48` | Apache-2.0 |
| Keycloak | `keycloak/keycloak:26.8` (اختُبر 26.8؛ المرحلة 10: انتقل التحقق في CI وci-local من 26.3 إلى 26.8 بعد دمج Dependabot #56) | Apache-2.0 |
| رفع الوسائط بالاستئناف (tus) | `tusproject/tusd:v2.10.1` | MIT |
| الخلفية وخدمة الذكاء الاصطناعي | `python:3.12-slim` | PSF |
| خادم النموذج اللغوي المحلي | `ollama/ollama:0.40.6` | MIT |
| التقاط البريد في التطوير (المرحلة 5) | `axllent/mailpit:v1.31.6` | MIT |
| محاكي Firebase وبوابة SMS في التطوير (`services/notify-sim`، **محاكاة**) | `python:3.12-slim` | — |
| الوكيل العكسي و TLS (الإنتاج) وخادم ملفات لوحة التحكم والبوابة (المرحلة 5.5) | `caddy:2.11-alpine` (2.11.7) | Apache-2.0 |
| بوابة DMZ: جدار تطبيقات الويب (`infra/dmz/Dockerfile`، الدليل §20.5) | Caddy 2.11 مع `coraza-caddy` v2.6.2 وقواعد OWASP CRS 4.25 مضمّنة | Apache-2.0 |
| كشف التسلل على خادم DMZ (الدليل §20.6) | Suricata 7.0 (مستودع Ubuntu 24.04) بقواعد ET Open | GPL-2.0 (البرنامج)، القواعد بشروط ET Open |
| خادم البث المباشر (المرحلة 6: WHIP/WHEP و RTSP و RTMP و HLS والتسجيل fMP4)، ويستعمله أيضا `stream-sim` | `bluenviron/mediamtx:1.21.2-ffmpeg` | MIT |
| خدمة الرؤية الحاسوبية (`services/vision`، المرحلة 6) | `python:3.12-slim` | PSF |
| المقسم الهاتفي (`services/telephony`، المرحلة 7) | Asterisk 22.11.0 LTS مبني من المصدر (SHA-256 `3bd5ee04…4d94`) مع pjproject 2.17، على `ubuntu:26.04` | GPL-2.0 (عملية مستقلة، تتصل بها الخلفية عبر HTTP و WebSocket فقط) |
| محرك البحث في مكتبة الأحداث (المرحلة 8، ملف `search`؛ دائم في الإنتاج): عقدة واحدة، إضافة الأمان مفعلة، محللا العربية والفرنسية | `opensearchproject/opensearch:2.19.6` (`sha256:be67c71b…80b5`) | Apache-2.0 |
| محرك التوجيه (المرحلة 7، ملف `routing`) | `ghcr.io/valhalla/valhalla:3.9.1` على خريطة OpenStreetMap لتونس (Geofabrik) | MIT / البيانات ODbL 1.0 |
| بناء لوحة التحكم والبوابة (مرحلة البناء فقط) | `node:22-alpine` | MIT |
| تثبيت حزم Python من `uv.lock` (مرحلة البناء فقط) | `ghcr.io/astral-sh/uv:0.13.4` | MIT / Apache-2.0 |
| اختبار الحمل (خارج المنظومة) | `grafana/k6:2.3.0` | AGPL-3.0 |
| فحص الثغرات في CI | `aquasecurity/trivy-action` 0.36.0 | Apache-2.0 |
| المراقبة (المرحلة 10، ملف `monitoring` في الإنتاج) | `prom/prometheus:v3.5.0` و `prom/alertmanager:v0.28.1` و `prom/node-exporter:v1.9.1` (مقاييس النسخ الاحتياطي)، مثبتة بالبصمة | Apache-2.0 |
| لوحات المراقبة (ملف `monitoring` في الإنتاج، `docs/monitoring/grafana.md`): Grafana يقرأ Prometheus و Loki، الخادم والحاويات؛ عشر لوحات في مجلدين (تقني، العمليات واللجان) تضبط صلاحياتهما الخدمة `grafana-init` بالصورة نفسها | `grafana/grafana:13.2.7` و `prom/node-exporter:v1.13.1` و `gcr.io/cadvisor/cadvisor:v0.55.1`، مثبتة بالبصمة | AGPL-3.0 (Grafana، دون تعديل، عملية مستقلة) / Apache-2.0 |
| تجميع السجلات (ملف `logs` في الإنتاج والعرض، `docs/phase-h/design-h5.md`) | `grafana/loki:3.5.7` و `grafana/alloy:v1.11.3` | AGPL-3.0 (Loki، دون تعديل) / Apache-2.0 |
| مرآة الصور المحلية (الخادم، `scripts/install/19-image-mirror.sh`، الدليل §13.5): سحب عبر ذاكرة لـ Docker Hub على `127.0.0.1:5000`، للتثبيت والتحديث دون إنترنت | `registry:3.1.3`، مثبتة بالبصمة | Apache-2.0 |
| الإصدار والنشر (`.github/workflows/release.yml`، `docs/cicd.md`) | `docker/build-push-action` v6، `sigstore/cosign-installer` v3، `actions/attest-build-provenance` v3 | Apache-2.0 / MIT |
| فحص الأمان الديناميكي (المرحلة 10، يدوي قبل الإصدار) | `ghcr.io/zaproxy/zaproxy:2.16.1` (يمكن تغييرها بـ `ZAP_IMAGE`، انظر `infra/security/zap/run.sh`) | Apache-2.0 |

منذ المرحلة 5.5 كل صورة مثبتة بالبصمة في الـ Dockerfile وملفات compose (`image:tag@sha256:…`، الوسم للقراءة فقط)،
و Dependabot يقترح التحديثات أسبوعيًا (`.github/dependabot.yml`).

## حزم Python (الخلفية)

مثبتة في `services/api/pyproject.toml`، وشجرة التبعيات كاملة في `services/api/uv.lock`.

| الحزمة | الإصدار |
|---|---|
| fastapi | 0.146.0 |
| uvicorn | 0.54.0 |
| sqlalchemy | 2.1.5 |
| asyncpg | 0.32.0 |
| alembic | 1.20.0 |
| pydantic-settings | 2.16.0 |
| geoalchemy2 | 0.20.0 |
| pgvector | 0.5.1 |
| pyjwt | 2.15.1 |
| redis | 8.1.0 |
| nats-py | 2.16.0 |
| structlog | 26.1.0 |
| prometheus-client (المرحلة 5.5، نقطة `/metrics`) | 0.26.0 |
| boto3 (S3) | 1.43.114 |
| cryptography (AES-256-GCM، توقيع الشهادات Ed25519) | 50.0.2 |
| weasyprint (شهادة السلامة PDF، المرحلة 4؛ تحتاج pango و harfbuzz و fonts-noto-core في الصورة) | 70.0 |
| segno (رمز QR للتحقق من الشهادة) | 1.6.6 |
| openpyxl (تصدير XLSX لمستودع التقارير، المرحلة 8؛ MIT) | 3.1.5 |
| email-validator (عناوين البريد في بطاقة المؤسسة والدعوات) | 2.3.0 |
| xmlschema (التطوير فقط: فحص رسائل CAP 1.2 بالمخطط الرسمي في الاختبارات، OS1؛ MIT) | 4.1.0 |
| pytest / pytest-asyncio | 9.1.1 / 1.4.0 |
| ruff / mypy | 0.17.1 / 2.4.0 |

### قنوات الإشعار (المرحلة 5)

لا حزمة جديدة: الدفع عبر واجهة FCM HTTP v1 باستعمال httpx و pyjwt (توقيع RS256 لحساب الخدمة)، والبريد عبر
`smtplib` من مكتبة Python القياسية، والرسائل القصيرة عبر بوابة HTTP لمزود تونسي (`SMS_HTTP_URL`). كل قناة اختيارية:
دون إعداداتها تُسجَّل عمليات الإرسال «متجاوزة» وتواصل القنوات الأخرى.

**محاكي القنوات (`services/notify-sim`، للتطوير والاختبار فقط):** يحاكي FCM HTTP v1 (مع مصادقة حساب الخدمة) وبوابة
SMS، ويعرض ما يستقبله في صندوق على المنفذ 8090. حزمه بالإصدارات نفسها المعتمدة في الخلفية: fastapi 0.146.0،
uvicorn 0.54.0، pydantic-settings 2.16.0، pyjwt 2.15.1، cryptography 50.0.2، وللاختبار httpx 0.28.1، pytest 9.1.1،
ruff 0.17.1، mypy 2.4.0. التحويل إلى الإرسال الحقيقي موثق في `docs/api/notify-sim.md`.

## طبقة الذكاء الاصطناعي 1 (`services/ai`، المرحلة 3)

كل النماذج تعمل على خوادمنا ولا تُرسل أي معطيات إلى خدمة خارجية (NFR-10، NFR-11). سكربت
`services/ai/models/fetch_models.py` ينزّل النماذج ويحوّلها ويتحقق من صحتها، ويرفض أي نموذج رخصته غير متساهلة.

| القدرة | النموذج (prod، خادم GPU) | النموذج (cpu) | النموذج (ci) | الرخصة | المصدر |
|---|---|---|---|---|---|
| تحويل الصوت إلى نص | Whisper large-v3 (`Systran/faster-whisper-large-v3`) | Whisper medium | Whisper small | MIT | <https://huggingface.co/Systran> |
| الترجمة fr→ar و en→ar | Opus-MT (`Helsinki-NLP/opus-mt-fr-ar`، `opus-mt-en-ar`) | نفسه | نفسه | Apache-2.0 / CC-BY-4.0 | <https://huggingface.co/Helsinki-NLP> |
| ترجمة اللغات الأخرى إلى العربية (التقرير 21، ص1) | M2M-100 418M (`facebook/m2m100_418M`) | نفسه | — (`--only multilingual`) | MIT | <https://huggingface.co/facebook/m2m100_418M> |
| التضمين الدلالي (768 بعدا) | `intfloat/multilingual-e5-base` | نفسه | نفسه | MIT | <https://huggingface.co/intfloat/multilingual-e5-base> |
| القراءة المهيكلة للبلاغ | Qwen3 8B (`qwen3:8b`) | Qwen3 4B | Qwen3 1.7B | Apache-2.0 | <https://ollama.com/library/qwen3> |

حزم Python للخدمة، مثبتة في `services/ai/pyproject.toml` و `uv.lock`:

| الحزمة | الإصدار | الدور |
|---|---|---|
| faster-whisper | 1.2.1 | تحويل الصوت (مع كشف الصمت VAD) |
| PyAV (av) | 17.0.0 | فك ترميز الصوت لـ faster-whisper (الإصدار 19 أزال معاملا يستعمله faster-whisper 1.2.1) |
| ctranslate2 | 4.8.3 | تشغيل Whisper و Opus-MT و M2M-100 و e5 بسرعة على المعالج أو GPU |
| sentencepiece / tokenizers | 0.2.2 / 0.23.3 | تقطيع النصوص |
| numpy | 2.5.4 | تجميع المتجهات |
| تحويل النماذج فقط: transformers / torch (CPU) / huggingface-hub | 5.20.1 / 2.14.1 / 2.2.0 | لا تُثبت في صورة التشغيل |
| خادم GPU فقط: nvidia-cublas-cu12 / nvidia-cudnn-cu12 | 12.9.2.10 / 9.27.0.42 | مكتبات CUDA لـ CTranslate2 |

## الرؤية الحاسوبية (`services/vision`، المرحلة 6)

كشف الحرائق والدخان والأشخاص في الصور وفي إطارات البث، على المعالج ودون أي خدمة خارجية. لا شيفرة AGPL: المعالجة
(letterbox وفك YOLOX و NMS) مكتوبة في الخدمة، والتشغيل عبر ONNX Runtime. التفاصيل والدقة المقاسة في
`services/vision/README.md` و `services/vision/EVALUATION.md`.

| النموذج | الإصدار | الرخصة | المصدر |
|---|---|---|---|
| `ehimaya-fire-smoke-yolox-tiny` (حريق ودخان، مدرّب للمشروع) | 3.0.0، SHA-256 `39de2276…84f7` (L5d، 2026-10-29) | Apache-2.0 | YOLOX-Tiny (Megvii، Apache-2.0) مدرَّب على صور Open Images V7 (CC BY 2.0، التسميات CC BY 4.0) وFireNET (MIT) وFURG fire dataset (CC0-1.0) وD-Fire (CC0-1.0)، والصناديق الناقصة رسمها Grounding DINO (Apache-2.0) أثناء التدريب فقط |
| `yolox-tiny-coco-person` (أشخاص) | 0.1.1rc0، SHA-256 `427cc366…b0f7` | Apache-2.0 | <https://github.com/Megvii-BaseDetection/YOLOX> |

| الحزمة | الإصدار |
|---|---|
| onnxruntime | 1.30.0 |
| PyAV (av)، قراءة RTSP | 19.0.1 |
| numpy / pillow | 2.5.4 / 12.3.0 |
| fastapi / uvicorn / pydantic-settings / python-multipart | 0.146.0 / 0.54.0 / 2.16.0 / 0.0.32 |
| httpx / structlog / prometheus-client | 0.28.1 / 26.1.0 / 0.26.0 |
| التدريب فقط: torch (CPU) / torchvision / transformers | 2.14.1 / 0.29.1 / 4.57.1 |

مقطع المحاكاة لـ `stream-sim`: `intel-iot-devkit/sample-videos/people-detection.mp4` (CC-BY-4.0، SHA-256
`18ffe867…f693`)، يُنزّل عند التشغيل ولا يُحفظ في المستودع.

## الطقس والتنبؤ والاتصالات (المرحلة 7)

لا حزمة Python جديدة للطقس والتنبؤ: مؤشر خطر الحرائق الكندي FWI ونموذج Rothermel لانتشار الحريق وقارئ نموذج
التضاريس مكتوبة داخل المشروع. الاتصال بـ Asterisk عبر websockets 17.2 (BSD-3-Clause، صارت تبعية مباشرة).

| المصدر | الاستعمال | الرخصة |
|---|---|---|
| Open-Meteo (`api.open-meteo.com`) | الطقس الحالي وتوقعات 48 ساعة على شبكة 285 نقطة | البيانات CC BY 4.0؛ الواجهة المجانية للاستعمال غير التجاري (10 آلاف طلب يوميا، نستعمل نحو 6840)؛ الخادم نفسه AGPL-3.0 ويُستضاف محليا عند الحاجة ويُستدعى عبر HTTP فقط |
| Copernicus DEM GLO-90 | الانحدار واتجاه الجريان (40 مربعا مثبتة بالبصمة، نحو 115 ميغابايت في حجم مستقل) | ترخيص Copernicus DEM المجاني والمفتوح، مع إشعار DLR/Airbus |
| OpenStreetMap (Geofabrik، تونس) | التوجيه عبر Valhalla | ODbL 1.0، مع ذكر المساهمين |

## تطبيق الهاتف (`apps/mobile`)

Flutter 3.47.7 (القناة المستقرة) مع Dart 3.13.5، و Java 17 لبناء أندرويد. التثبيت: <https://docs.flutter.dev/get-started/install>.
الحزم مثبتة بإصدارات دقيقة في `apps/mobile/pubspec.yaml` و `pubspec.lock`.

| الحزمة | الإصدار | الدور |
|---|---|---|
| flutter_riverpod / go_router | 3.4.3 / 18.1.0 | الحالة والتنقل |
| dio | 5.11.1 | الاتصال بالخلفية وعميل tus |
| drift / sqlite3 (SQLCipher) | 2.35.2 / 3.7.1 | قاعدة محلية مشفرة للعمل دون اتصال |
| flutter_appauth / flutter_secure_storage | 12.1.0 / 11.2.0 | الدخول (PKCE) وحفظ الرموز والمفاتيح |
| geolocator / flutter_map | 14.0.1 / 8.3.2 | الموقع والخريطة |
| image_picker / record / just_audio | 1.2.4 / 7.1.2 / 0.10.6 | الصور والفيديو والتسجيل الصوتي |
| url_launcher | 6.3.3 | الاتصال بأرقام النجدة عبر الشريحة (السيناريو 0) |
| connectivity_plus / crypto / uuid | 7.3.2 / 3.0.7 / 4.6.0 | المزامنة، البصمة، معرف البلاغ |
| firebase_core / firebase_messaging (المرحلة 5) | 5.0.0 / 17.0.0 | إشعارات الدفع عبر FCM؛ اختيارية عبر `--dart-define` (FIREBASE_API_KEY، FIREBASE_APP_ID، FIREBASE_MESSAGING_SENDER_ID، FIREBASE_PROJECT_ID) |
| flutter_local_notifications (المرحلة 5) | 22.3.1 | قناتا أندرويد `ehimaya_alerts` و `ehimaya_default` وعرض الإشعار والتطبيق مفتوح |
| desugar_jdk_libs (Gradle، المرحلة 5) | 2.1.4 | تتطلبه مكتبة الإشعارات المحلية |
| flutter_webrtc (المرحلة 6) | 1.6.2+hotfix.3 | البث المباشر عبر WHIP (MIT؛ مكتبة WebRTC الأصلية 150.7871.01) |
| open_filex (المرحلة 8) | 5.0.0 | فتح شهادة المكافآت (PDF) في عارض الهاتف عبر FileProvider (BSD-3-Clause)؛ أذونات قراءة الوسائط التي يعلنها محذوفة من بيان التطبيق |
| cryptography (المرحلة C1-b) | 2.9.0 | قفل الملف الطبي على الهاتف: X25519 و HKDF-SHA256 و AES-256-GCM، وحماية مفتاح الطبيب بـ Argon2id (Apache-2.0، تنفيذ Dart خالص) |

## لوحة التحكم (`apps/dashboard`)

Node.js 22 LTS و npm 10 أو أحدث. الحزم مثبتة بإصدارات دقيقة في `package.json` و `package-lock.json` (`npm ci`).

| الحزمة | الإصدار |
|---|---|
| react / react-dom | 19.3.1 |
| react-router | 8.4.0 |
| @tanstack/react-query | 5.104.4 |
| oidc-client-ts | 3.5.0 |
| i18next / react-i18next | 27.1.3 / 18.0.1 |
| maplibre-gl | 6.14.0 |
| vite / @vitejs/plugin-react | 8.3.4 / 6.1.2 |
| typescript / typescript-eslint | 5.9.3 / 8.71.2 |
| vitest / eslint | 5.0.5 / 10.13.0 |
| @playwright/test (اختبار المتصفح) | 1.64.1 |
| @axe-core/playwright (المرحلة 10، فحص إمكانية الوصول WCAG 2.2 A/AA) | 4.13.0 (MPL-2.0) |
| jssip (المرحلة 7، الهاتف الشبكي للمشغل، يُحمّل عند تفعيله فقط) | 3.13.8 (MIT) |
| hls.js (المرحلة 6، بديل HLS عند تعذر WHEP، يُحمّل عند الحاجة فقط) | 1.7.3 (Apache-2.0) |
| uplot (المرحلة 8، رسوم التحليلات على canvas، تُحمّل عند الحاجة فقط) | 1.6.32 (MIT) |
| markdown-it (المرحلة 8، عرض Markdown للذاكرة الوطنية، `html: false`) | 15.0.3 (MIT، يعالج GHSA-gfr2-rv44-r23c وGHSA-vfgh-jcmw-g37q) |
| dompurify (المرحلة 8، تعقيم HTML الناتج قبل عرضه) | 3.4.17 (MPL-2.0 OR Apache-2.0، مستعملة بترخيص Apache-2.0) |

> المرحلة 9: بقيت typescript على 5.9.3 لأن typescript-eslint 8 لا يدعم TypeScript 7 بعد؛ و Vite 8 (Rolldown) يقبل
> `manualChunks` في صيغة الدالة فقط. اللوحة بثلاث لغات: العربية (من اليمين إلى اليسار) والفرنسية والإنجليزية.

## بوابة المؤسسات (`apps/portal`)

نفس أدوات لوحة التحكم (Node.js 22 و npm 10 أو أحدث، `npm ci`)، بثلاث لغات (ar/fr/en) وعلى المنفذ 5174.
الحزم مثبتة بإصدارات دقيقة في `apps/portal/package.json` و `package-lock.json`؛ الإصدارات نفسها المعتمدة في لوحة التحكم
(react 19.3.1، react-router 8.4.0، react-query 5.104.4، oidc-client-ts 3.5.0، i18next 26.5.2، maplibre-gl 6.14.0،
vite 8.3.4، typescript 5.9.3، vitest 5.0.5، eslint 10.13.0). البصمة SHA-256 تُحسب في المتصفح (WebCrypto) ولا يغادر
الملف جهاز الزائر عند التحقق من شهادة.

> رُقّيت `maplibre-gl` من 5.24.0 إلى 6.12.0 في اللوحة والبوابة لإزالة التنبيه الأمني GHSA-jrc7-96c5-q579
> (يشمل الإصدارات حتى 6.4.0)؛ `npm audit` نظيف في التطبيقين.

## المرحلة 9 (فصل الصلاحيات المركزية والجهوية)

لا حزمة جديدة. أمن مستوى الصفوف (Row-Level Security) من PostgreSQL 17 نفسه (الترحيل `0025_rls_policies`)، ودور
التشغيل `ehimaya_app` بلا `BYPASSRLS`؛ إدارة الحسابات الجهوية عبر واجهة Keycloak 26.3 الإدارية الموجودة.

## المرحلة 10 (التحصين)

إصلاح دمج Dependabot الذي لم يمر بأي فحص (`docs/phase-10/review.md` §1): أُعيدت الصور الأساسية إلى
`python:3.12-slim` (لا عجلات cp315 لـ brotli و pyyaml و onnxruntime و ctranslate2 و sentencepiece) و
`postgres:17-bookworm` (حزم PostGIS و pgvector مبنية لـ 17، والترقية الكبرى تحتاج `pg_upgrade`) و `node:22-alpine`
(النسخة طويلة الدعم المختبرة). ملف Dependabot يتجاهل الآن القفزات الكبرى لهذه الصور ولـ Keycloak. `firebase_messaging` 17
يُبقي واجهة رمز FCM (`getToken`) حتى ينتقل الخادم إلى معرّفات التثبيت.

إضافات المرحلة 10:

| الأداة | الإصدار | الاستعمال |
|---|---|---|
| certifi (الخلفية والذكاء الاصطناعي والرؤية) | 2026.10.19 | ترقية بعد تدقيق التبعيات |
| pip-audit (عبر `uvx`) | 2.9.0 | تدقيق ثغرات حزم Python في CI و ci-local |
| cyclonedx-bom (`cyclonedx-py`) | 7.5.0 | قائمة مكونات SBOM لكل خدمة Python (ملفات CI، لا تُحفظ في المستودع) |
| @cyclonedx/cyclonedx-npm | 6.0.1 | SBOM للوحة والبوابة |
| promtool | من صورة Prometheus 3.5.0 | التحقق من قواعد التنبيه واختبارها |
| PostgreSQL 16 + PostGIS + pgvector (حزم Ubuntu 24.04) | 16 | تمرين الاستعادة في CI فقط (عنقودان مؤقتان)؛ الإنتاج يبقى على 17 |
| @playwright/test و @axe-core/playwright في البوابة | 1.64.1 / 4.13.0 | اختبارات المتصفح لإمكانية الوصول (أُضيفت للبوابة في هذه المرحلة) |

## المرحلة A (الاستقبال والدخول بالهاتف والواجهة الرئيسية)

تفاصيل كل أداة (بطاقة وصفية، المصدر، أمر التثبيت، الأولوية) في [تقرير المرحلة A](phase-a-report.html#tools).

| الأداة | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.3.0 (البناء 2) | رقم الإصدار في `pubspec.yaml` و `AppConfig.appVersion` / `appBuild` | — |
| صورة Keycloak الخاصة `ehimaya/keycloak` | مبنية من `keycloak/keycloak:26.8@sha256:79c623a2…d244` | تضيف مزود الدخول بالهاتف (`ehimaya-phone-otp`) وواجهة الدخول `ehimaya` | Apache-2.0 |
| واجهة Keycloak البرمجية للمزودات (`keycloak-server-spi`، `keycloak-server-spi-private`، `keycloak-services`) | 26.8.1 (نطاق `provided`) | بناء المزود فقط، لا تُضمَّن في الملف | Apache-2.0 |
| Maven (مرحلة البناء فقط) | `maven:3.9.11-eclipse-temurin-21@sha256:6fdc855a…d237` | بناء المزود وتشغيل اختباراته داخل `docker build` | Apache-2.0 |
| Java (Eclipse Temurin) | 21 | لغة المزود (`maven.compiler.release` 21) | GPL-2.0 + CE |
| JUnit Jupiter | 5.13.4 | 44 اختبارا لمزود Keycloak | EPL-2.0 |
| maven-surefire-plugin | 3.5.4 | تشغيل اختبارات JUnit | Apache-2.0 |
| Pillow (أداة محلية، خارج المستودع) | — | توليد أيقونات التطبيق من شعار الديوان مرة واحدة | MIT-CMU |

لا حزمة جديدة في Python ولا في Flutter ولا في npm في هذه المرحلة. اختبار جديد يُفشل البناء إذا ظهرت حزمة إعلانات أو
تتبع في `pubspec.lock` أو `uv.lock` أو `package-lock.json` (القاعدة 4).

## المرحلة B1 (طبقات الخريطة، الأقرب إليّ، مركز الطوارئ، اتصل بنا)

تفاصيل كل أداة (بطاقة وصفية، المصدر، أمر التثبيت، الأولوية) في [تقرير المرحلة B1](phase-b1-report.html#tools).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.4.0 (البناء 3) | دليل الطوارئ، الأقرب إليّ، اتصل بنا | — |
| openpyxl (موجودة منذ المرحلة 8) | 3.1.5 | قراءة ملفات XLSX للطبقات (`read_only`، `data_only`: لا تُنفَّذ أي صيغة) | MIT |
| flutter_map / latlong2 (موجودتان) | 8.3.2 / 0.10.1 | لم تتغيرا؛ الأقرب إليّ يحسب المسافات على الهاتف (هافرساين) دون خريطة إضافية | BSD-3 / Apache-2.0 |
| path_provider (موجودة) | 2.1.6 | نسخ الطبقات دون اتصال في مجلد دعم التطبيق (`places/`) | BSD-3 |
| url_launcher (موجودة) | 6.3.3 | الاتصال (`tel:`) وفتح المسار في تطبيق الخرائط (`geo:`) | BSD-3 |
| بيانات OpenStreetMap عبر Overpass API | لقطة يوم التشغيل (`osm_timestamp` في كل ملف) | التحميل الأول للمستشفيات والمصحات والصيدليات والشرطة والحرس، معلَّمة «للتثبت» | ODbL 1.0، مع الإسناد |
| `scripts/osm_layers.py` | جديد (مكتبة Python القياسية فقط) | يحضّر ملف GeoJSON لكل طبقة بصيغة الاستيراد | — |
| `scripts/sim_layers.py` `[SIM]` | جديد (مكتبة Python القياسية فقط) | 144 مكانا تقريبيا وهميا للتجربة بثلاث لغات، دون أرقام هاتف، في `data/sim-layers` | — |
| `scripts/guide_seed.py` | جديد | يولّد النسخة المضمَّنة في التطبيق من دليل الطوارئ (`assets/emergency_guide.json`)، ويتحقق CI من تطابقها | — |

لا حزمة جديدة في Python ولا في Flutter ولا في npm في هذه المرحلة: كل الأدوات المستعملة كانت مثبتة من قبل.

## المرحلة B2 (السلامة الشخصية)

تفاصيل كل أداة (بطاقة وصفية، المصدر، أمر التثبيت، الأولوية) في [تقرير المرحلة B2](phase-b2-report.html#tools).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.5.0 (البناء 4) | جهات الطوارئ، رسالة الاستغاثة، الجهات المرتبطة، الموقع المباشر، فحص السلامة، الملف الطبي | — |
| timezone (جديدة كتبعية مباشرة؛ كانت تبعية غير مباشرة لمكتبة الإشعارات) | 0.11.2 | توقيت تذكيرَي فحص السلامة (10 دقائق ودقيقة قبل الموعد) بتوقيت UTC | BSD-2-Clause |
| flutter_local_notifications (موجودة) | 22.3.1 | `zonedSchedule` للتذكيرات (منبّه غير دقيق، دون إذن خاص)، وقناة التنبيه الحرج لتنبيه الجهة المرتبطة | BSD-3 |
| geolocator (موجودة) | 14.0.1 | الموقع المباشر بخدمة أمامية ظاهرة (إشعار دائم أثناء المشاركة) | MIT |
| url_launcher (موجودة) | 6.3.3 | رسالة SMS لكل الأرقام دفعة واحدة (`sms:`) وواتساب (`https://wa.me/`) والاتصال بـ 198 | BSD-3 |
| drift / SQLCipher (موجودتان) | 2.35.2 / 3.7.1 | قاعدة الهاتف v2: جهات الطوارئ والمجموعات وسجل الرسائل والملف الطبي، مشفرة على الهاتف | MIT |
| واجهات أندرويد الأصلية (دون مكتبة) | Android SDK | منتقي جهات الاتصال (`ACTION_PICK`، دون إذن قراءة جهات الاتصال)، قفل الهاتف (`KeyguardManager`)، اختصارات التطبيق الثابتة | Apache-2.0 |
| PostgreSQL (موجودة) | 17 | مخطط `safety` بأمان على مستوى الصفوف (الهجرات 0037 و 0038 و 0039) | PostgreSQL |

لا حزمة جديدة في Python ولا في npm في هذه المرحلة. لا خدمة خارجية جديدة: الرسالة تُرسل من شريحة الهاتف، والتنبيه داخل
التطبيق يمر بالإشعارات الموجودة.

## المرحلة C1-a (محور الأطباء: الصفات والتوثيق)

تفاصيل الجزء في [تقرير المرحلة C1-a](phase-c1a-report.html) والتصميم في
[design-medical-axis.md](phase-c/design-medical-axis.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.6.0 (البناء 5) | فضاء الأطباء: اختيار الصفة، التسجيل، التوفر، دليل الأطباء | — |
| PostgreSQL (موجودة) | 17 | جدولا `identity.doctor` و `identity.doctor_review` (الهجرة 0040)، الأرقام المهنية مشفرة | PostgreSQL |
| Keycloak (موجودة) | 26.8 | دور جديد في مجال الموظفين: `medical_coordinator` (منسّق طبي جهوي) | Apache-2.0 |
| PostgreSQL (موجودة) | 17 | اللجنة الطبية: مدة العضوية في `identity.doctor` (الهجرة 0041)، يعيّنها مدير النظام | PostgreSQL |

لا حزمة جديدة في Python ولا في npm ولا في Flutter، ولا خدمة خارجية جديدة.

## المرحلة C1-b (المفاتيح الشخصية وقفل الملف الطبي)

تفاصيل الجزء في [تقرير المرحلة C1-b](phase-c1b-report.html) والتصميم في
[design-medical-axis.md](phase-c/design-medical-axis.md) (§12).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.7.0 (البناء 6) | مفتاح الطبيب الشخصي، قفل الملف الطبي عند الإرسال، بطاقة الطوارئ، صندوق ملفات الطبيب واللجنة | — |
| cryptography (Dart) | 2.9.0 | التشفير على الهاتف (X25519، HKDF-SHA256، AES-256-GCM، Argon2id) | Apache-2.0 |
| cryptography (Python، موجودة) | 50 | الاختبارات فقط: تقفل الملف وتفتحه كما يفعل الهاتف للتحقق من التوافق | Apache-2.0 / BSD |
| PostgreSQL (موجودة) | 17 | مفتاح الطبيب العام ونسخته المقفلة في `identity.doctor`، ومخطط `medical` (الملف المقفل، نسخ المفتاح، سجل الفتح) بالهجرة 0042 | PostgreSQL |

حزمة Flutter جديدة واحدة (`cryptography` 2.9.0). لا حزمة جديدة في Python ولا في npm، ولا خدمة خارجية جديدة.

## المرحلة C1-c (الإحالة إلى المختصين والرأي الطبي وشفافية المواطن)

تفاصيل الجزء في [تقرير المرحلة C1-c](phase-c1c-report.html) والتصميم في
[design-medical-axis.md](phase-c/design-medical-axis.md) (§13).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.8.0 (البناء 7) | الإحالة إلى مختص، كتابة الرأي وقراءته مقفلاً، القفل لعضو اللجنة الجديد، «من اطّلع على ملفي الطبي» | — |
| cryptography (Dart، موجودة) | 2.9.0 | إعادة قفل مفتاح الملف لمختص أو لعضو جديد، وقفل الرأي بمفتاح جديد | Apache-2.0 |
| PostgreSQL (موجودة) | 17 | جداول `medical.referral` و `medical.opinion` و `medical.opinion_key` بالهجرة 0043، مع أمان الصفوف | PostgreSQL |

لا حزمة جديدة في Flutter ولا في Python ولا في npm، ولا خدمة خارجية جديدة.

## مرحلة نظام التصميم (ألوان زاهية وأيقونات ملونة في التطبيقات الثلاثة)

تفاصيل المرحلة في [تقرير المرحلة](phase-ui-report.html) والقاعدة في [design-system.md](design-system.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.9.0 (البناء 8) | الألوان والخط والمكونات المشتركة، الواجهة الرئيسية | — |
| IBM Plex Sans Arabic (ملفات TTF في `apps/mobile/assets/fonts`) | من مستودع google/fonts | خط التطبيق، العربية واللاتينية | SIL OFL 1.1 |
| `@fontsource/ibm-plex-sans-arabic` | 5.3.0 | نفس الخط مستضافا في لوحة التحكم والبوابة | SIL OFL 1.1 |
| Material Symbols Rounded (مسارات SVG مضمَّنة في `Icon.tsx`) | من مستودع google/material-design-icons | أيقونات قائمة اللوحة والبوابة | Apache-2.0 |

لا حزمة جديدة في Flutter ولا في Python، ولا خدمة خارجية. الخط على الويب يُحمَّل من نفس الخادم، فلا تغيير في سياسة CSP.

## مرحلة UI-2 (نظام التصميم في بقية الشاشات، شريط البيئة، حماية المسودات)

تفاصيل المرحلة في [تقرير المرحلة](phase-ui2-report.html). الشكل السابق محفوظ كما هو في الفرع `classic/v0.9.0`.

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.10.0 (البناء 9) | قوائم الإعدادات والسلامة والطوارئ والتسجيل بالبطاقات، شريط البيئة | — |
| الإعداد `ENVIRONMENT_BANNER` | جديد | شريط البيئة **[SIM]**: `auto` أو `development` أو `pilot` أو `training` أو `off` | — |
| `GET /api/v1/app/environment` | جديد | اسم البيئة للوحة والبوابة؛ الحقل `environment` في جواب الإصدار للتطبيق | — |

لا حزمة جديدة في Flutter ولا في Python ولا في npm، ولا خدمة خارجية، ولا ترحيل لقاعدة البيانات. المسودات تُحفظ في
`sessionStorage` داخل علامة التبويب فقط ولا تغادر المتصفح.

## مرحلة P2a (فضاء المؤسسات في التطبيق، الإضافة 12)

تفاصيل المرحلة في [تقرير المرحلة](phase-p2a-report.html) والتصميم في [phase-p2/design-institutions-app.md](phase-p2/design-institutions-app.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.11.0 (البناء 10) | تسجيل مؤسسة بأربع خطوات، «مؤسستي» بحلقة الجاهزية والأقسام، البطاقة بتبويبات وشارات الرؤية | — |
| ترحيل قاعدة البيانات | `0044_institution_kinds` | 12 صبغة بدل 6 مع ترحيل القديمة (قابل للتراجع)، العمودان `kind_fields` و `kind_review` | — |
| `GET /api/v1/public/org-kinds` | جديد | الصبغات وخانات كل صبغة ودرجة رؤيتها (قائمة عمل **[SIM]**) | — |

لا حزمة جديدة في Flutter ولا في Python ولا في npm، ولا خدمة خارجية.

## مرحلة P2b (التنبيهات الموجّهة والتوعية والتمارين والصيانة بالصورة)

تفاصيل المرحلة في [تقرير المرحلة](phase-p2b-report.html) والتصميم في القسم 5 من [phase-p2/design-institutions-app.md](phase-p2/design-institutions-app.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.12.0 (البناء 11) | رسائل الديوان مع «اطّلعتُ»، التوعية، التمارين والتظاهرات، تسجيل الصيانة بصورة من الكاميرا | — |
| ترحيل قاعدة البيانات | `0045_org_alerts_activities` | `org_kinds` و `ack_required` في الرسالة، `notify.org_ack`، `org_kinds` في النصيحة، `org.activity`، `org.maintenance`، صنف الوثيقة `maintenance_photo` (قابل للتراجع) | — |
| واجهات جديدة | 10 عمليات | `/orgs/{id}/messages` و `/ack`، `/awareness`، `/activities`، `/equipment/{eid}/maintenance`، `/staff/notifications/{id}/acks`، `/staff/org-events` | — |

لا حزمة جديدة: الصورة تُلتقط بـ `image_picker` وتُرفع بعميل tus الموجود، والبصمة بـ `crypto`، وكلاهما مثبّت من قبل.

## مرحلة P3a (تطوير الشهادة: الختم الإلكتروني والشبّاك والتذكير و«تحتاج تحديثاً»)

تفاصيل المرحلة في [تقرير المرحلة](phase-p3a-report.html) والتصميم في [phase-p3/design-certificates.md](phase-p3/design-certificates.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.13.0 (البناء 12) | «تحتاج تحديثاً» مع الأقسام المتغيّرة، الأختام، تنبيهات الشهادة الثلاثة | — |
| ترحيل قاعدة البيانات | `0046_certificate_counter` | `reminded_90_on` و `reminded_30_on` في الشهادة، جدول `org.certificate_stamp` (قابل للتراجع) | — |
| واجهات جديدة | 4 عمليات | `/staff/certificates/lookup`، `/staff/certificates/{id}/stamps`، و `PUT`/`GET` صورة الختم | — |
| قراءة رمز QR بالكاميرا في اللوحة | `BarcodeDetector` المدمج في المتصفح | زر «مسح بالكاميرا» حين يدعمه المتصفح، وإلا قارئ QR بـ USB أو كتابة الرمز | — |

لا حزمة جديدة: الختم الإلكتروني يُرسم في HTML الشهادة الموجود (WeasyPrint)، ونوع صورة الختم يُقرأ من أول بايتاتها.

## مرحلة P3b (شهادة الوقاية وقسم التقارير)

تفاصيل المرحلة في [تقرير المرحلة](phase-p3b-report.html) والتصميم في [phase-p3/design-prevention.md](phase-p3/design-prevention.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.14.0 (البناء 13) | قسم «التقارير والمحاضر»: التذكيرات، الزيارات ومحاضرها، التحفظات وآجالها، الشهادات بنوعيها، تقارير التمارين، التقرير السنوي | — |
| ترحيل قاعدة البيانات | `0047_prevention_visits` | جدولا `org.prevention_visit` (زيارة مفتوحة واحدة لكل مؤسسة) و `org.prevention_reservation`، وعمودا `kind` و `visit_id` في الشهادة (قابل للتراجع) | — |
| واجهات جديدة | 16 عملية | 6 في البوابة (`/orgs/{id}/prevention/...` و `/annual-report`) و 10 في اللوحة (`/staff/prevention/...`) | — |

لا حزمة جديدة: محضر الزيارة وشهادة الوقاية يُولَّدان بـ WeasyPrint الموجود، والتوقيع بمفتاح Ed25519 نفسه.

## مرحلة P3c (مراجعة النفاذ في التطبيق)

تفاصيل المرحلة في [تقرير المرحلة](phase-p3c-report.html) والتصميم في [phase-p3/design-accessibility.md](phase-p3/design-accessibility.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.15.0 (البناء 14) | إصلاح التخطيط عند تكبير الخط 200% في ستة مواضع، ومكوّن `PillBeside` | — |
| فحوص النفاذ في `flutter_test` | مع Flutter 3.47.7 | `androidTapTargetGuideline` و `labeledTapTargetGuideline` و `textContrastGuideline` في `test/widgets/accessibility_test.dart` (88 حالة) | BSD-3-Clause |

لا حزمة جديدة ولا ترحيل.

## مرحلة P5a (القراءة الصوتية والوميض)

تفاصيل المرحلة في [تقرير المرحلة](phase-p5a-report.html) والتصميم في [phase-p5/design-sensory.md](phase-p5/design-sensory.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.16.0 (البناء 15) | زر «استمع»، شاشة «النفاذ»، وميض الشاشة والمصباح والقراءة الآلية عند التنبيه العاجل | — |
| `flutter_tts` | 4.2.5 | صوت الهاتف نفسه (Android TextToSpeech و iOS AVSpeechSynthesizer)، دون إرسال أي نص | MIT |
| `torch_light` | 2.0.0 | وميض مصباح الكاميرا، دون إذن الكاميرا | Apache-2.0 |

في `AndroidManifest.xml` أُضيف `android.intent.action.TTS_SERVICE` إلى `<queries>` ليرى التطبيق محرك الكلام في أندرويد 11 وما بعده. لا ترحيل ولا تغيير في الخادم.

## مرحلة P5b (الوضع المبسّط، تقييم التطبيق، حساب المؤسسة من الهاتف)

تفاصيل المرحلة في [تقرير المرحلة](phase-p5b-report.html) والتصميم في [phase-p5/design-simple.md](phase-p5/design-simple.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.17.0 (البناء 16) | الوضع المبسّط، «قيّم التطبيق»، «جولة التعريف»، تسجيل المؤسسة من الهاتف بتأكيد البريد برمز | — |
| ترحيل قاعدة البيانات | 0048 | المخطط `feedback` وجدول `app_rating`، وجدول `identity.email_code` (الرمز ببصمة HMAC والبريد مشفّر)، بأمن مستوى الصفوف | — |

لا حزمة جديدة. البريد برمز يمر عبر صندوق الإرسال الموجود (`outbox`).

## مرحلة P4a (تطبيق الأعوان: الدخول، المناوبة، المهام، التقرير الأول، الإصابات)

تفاصيل المرحلة في [تقرير المرحلة](phase-p4a-report.html) والتصميم في [phase-p4/design-staff.md](phase-p4/design-staff.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.18.0 (البناء 17) | نقطة دخول ثانية `lib/main_staff.dart` لتطبيق الأعوان (نفس قاعدة الكود ونظام التصميم) | — |
| ترحيل قاعدة البيانات | 0049 | `ops.staff_device` و `ops.shift` و `ops.crew_event` و `ops.field_report` و `ops.casualty_count` و `ops.casualty_transport`، وعمودا `shift_id` و `acknowledged_at` في `ops.assignment`، وقناة `staff_push` في صندوق الإرسال، بأمن مستوى الصفوف | — |
| Keycloak (عالم الأعوان) | 26.x (دون تغيير) | الدور `team_leader`، والعميل العام `ehimaya-staff-app` بمنح الجهاز (RFC 8628) و `offline_access`، وجلسات دون اتصال 24 ساعة خمولا و7 أيام أقصى | Apache-2.0 |

لا حزمة جديدة: الدخول بالرمز يمر عبر `dio` الموجود، وبصمة PIN عبر `crypto`.

## مرحلة P4b (تطبيق الأعوان: الكتابة بأقل قدر، تقارير الوضع، النجدة والخطر، الصور والصوت، التقرير المفصّل)

تفاصيل المرحلة في [تقرير المرحلة](phase-p4b-report.html) والتصميم في [phase-p4/design-staff.md](phase-p4/design-staff.md) (§5).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.19.0 (البناء 18) | شاشات الأعوان بالأزرار والرقائق والعدّادات، الإعداد `STAFF_ROOM_PHONE` | — |
| ترحيل قاعدة البيانات | 0050 | `ops.crew_alert` و `ops.field_attachment` و `ops.report_template`، وأعمدة نوع التقرير والتعزيزات والأجوبة في `ops.field_report`، والمصاب الخطير، ومرجع المستشفى في النقل، ورقم الاتصال في التكليف، بأمن مستوى الصفوف | — |

لا حزمة جديدة: الصورة بـ `image_picker` والتسجيل الصوتي بـ `record`، وكلاهما مثبّت من قبل. المستشفيات القريبة تُقرأ من طبقة
الخريطة الموجودة (بيانات تقريبية [SIM] إلى أن تصل القائمة الرسمية).

## مرحلة P4c (وحدة الوقاية في الموقع على تطبيق الأعوان)

تفاصيل المرحلة في [تقرير المرحلة](phase-p4c-report.html) والتصميم في [phase-p4/design-staff.md](phase-p4/design-staff.md) (§8).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.20.0 (البناء 19) | زيارات الوقاية للمفقّد: الشبكة بالأزرار، الصور، التوقيعان، القرار بالتحفظات، الحفظ المشفّر والإرسال المؤجل | — |
| ترحيل قاعدة البيانات | 0051 | أعمدة المفقّد على الهاتف ومعرّف التفقد والتوقيعين واسم الممثل وصفته في `org.prevention_visit`، والجدول `org.prevention_photo` | — |

لا حزمة جديدة: التشفير على الهاتف بـ `cryptography` (AES-256-GCM) والمفتاح في `flutter_secure_storage`، والملفات في
مجلد التطبيق الخاص عبر `path_provider`، والصور بـ `image_picker`، وكلها مثبّتة من قبل. لا تغيير في Keycloak: المفقّد
يدخل بالدور `org_auditor` الموجود وبنفس عميل تطبيق الأعوان.

## مرحلة P4d (تطبيق الأعوان دون شبكة وإعلام المواطن)

تفاصيل المرحلة في [تقرير المرحلة](phase-p4d-report.html) والتصميم في [phase-p4/design-staff.md](phase-p4/design-staff.md) (§9).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| تطبيق الهاتف | 0.21.0 (البناء 20) | صندوق المهام المشفّر والإرسال المرتّب، الرسالة القصيرة EH2 الموقّعة، تتبّع المركبة، إشعار المهمة فوق شاشة القفل، «الفريق في الطريق» للمواطن | — |
| نكهات أندرويد | `citizen` (`tn.ehimaya.app`) و `staff` (`tn.ehimaya.staff`، «ء-حماية الأعوان») | تطبيقان من قاعدة كود واحدة؛ `default-flavor: citizen` في `pubspec.yaml` | — |
| ترحيل قاعدة البيانات | 0052 | مفتاح رسائل الهاتف، `via` للكتابات والتنبيهات، الجدول `ops.crew_position`، `team_en_route_at` و `team_on_scene_at` للبلاغ، `team_notices` للجهاز | — |
| مدة حفظ مواقع المركبات | `RETENTION_CREW_POSITION_DAYS=30` | تمحوها مهمة الاحتفاظ اليومية | — |

لا حزمة جديدة: التشفير بـ `cryptography` (AES-256-GCM)، والتوقيع HMAC-SHA256 بـ `crypto`، والموقع بخدمة `geolocator`
الأمامية، والإشعار بملء الشاشة بـ `flutter_local_notifications`، والرمز بـ `firebase_messaging`، وكلها مثبّتة من قبل.

## مرحلة L1a (إدارة الطبقات: الرؤية والحقول والحذف والمراجعة)

تفاصيل المرحلة في [تقرير المرحلة](phase-l1a-report.html) والتصميم في [phase-l/design-layers.md](phase-l/design-layers.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0053 | حالة الطبقة (مسودة، منشورة، موقوفة)، الجماهير الخمسة، النطاق، الحقول حسب الجمهور، الطبقة الحساسة، الحذف المرن والمراجعات، وحالة الاسم والثقة والتكرار للأماكن | — |
| مدة حفظ الطبقات والأماكن المحذوفة | `RETENTION_LAYER_DELETED_DAYS=30` | تمحوها مهمة الاحتفاظ اليومية نهائيا بعد هذه المدة | — |
| بيانات OpenStreetMap المثراة | 31 طبقة (`data/osm`) | تُحمَّل مسودات بـ `python -m app.modules.layers.cli load-osm`؛ الطبقتان الحساستان ليستا في المستودع ولا تُحمَّلان | ODbL 1.0 |

لا حزمة جديدة: قراءة KML و KMZ بـ `xml.etree` و `zipfile`، والملف الشكلي (shapefile) بقارئ داخلي، و GeoPackage بـ
`sqlite3`، وكلها من مكتبة Python القياسية.

## مرحلة L1b (الخريطة التفاعلية والسلامة الساحلية)

تفاصيل المرحلة في [تقرير المرحلة](phase-l1b-report.html) والتصميم في [phase-l/design-l1b-coastal.md](phase-l/design-l1b-coastal.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0054 | المخطط `coastal`: الشواطئ، الطقس البحري بالساعة، الخطر اليومي، التنبيهات، القواعد، الحضور المجهول | — |
| Open-Meteo Marine API | `MARINE_API_URL=https://marine-api.open-meteo.com` (دون مفتاح) | الأمواج، حرارة سطح البحر، التيار؛ والمحاكي [SIM] دون شبكة | البيانات CC BY 4.0 |
| إعدادات اللوحة الساحلية | `COASTAL_LAYER_KEY=osm_beaches`، `COASTAL_REFRESH_INTERVAL_S=3600`، `COASTAL_MAX_BEACHES_PER_CYCLE=300` | طبقة الشواطئ ودورة التحديث | — |
| مدة حفظ الحضور المجهول | `RETENTION_COASTAL_PRESENCE_HOURS=24` | تمحوه مهمة الاحتفاظ | — |
| تطبيق الهاتف | 0.22.0+21 | «الشواطئ اليوم»، والأقرب على الطريق | — |

لا حزمة جديدة: الخريطة الحرارية والأشكال بـ MapLibre الموجود، والنشرة بـ WeasyPrint الموجود، والخريطة في التطبيق بـ
`flutter_map` الموجود.

## المرحلة M (خريطة تونس الإدارية، الخادم المحلي للخرائط، التنسيق البلوري والأماكن الهامة)

تفاصيل المرحلة في [تقرير المرحلة](phase-m-report.html)، والتصميم في [phase-m/design-m.md](phase-m/design-m.md)،
ودليل التنصيب في [offline-maps.md](offline-maps.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| Map Tunisia (Alaa Taieb) | الإيداع `2b704248` (2026-10-24)، البصمات في `services/api/seed/geo/admin/SOURCE.md` | الحدود الإدارية بكل مستوياتها، رموز INS، تعداد 2014 و2024 | بيانات OpenStreetMap: ODbL 1.0 (ذكر «© OpenStreetMap contributors · Map Tunisia by Alaa Taieb») |
| ترحيل قاعدة البيانات | 0079 | المرجع الإداري: الأقاليم والمقاطعات والعمادات والبلديات والمدن والمسطحات المائية، وحدود الولايات والمعتمديات، وعنوان كل بلاغ | — |
| ترحيل قاعدة البيانات | 0080 | الإنذار بالمعتمديات: `delegation_ids`، والمنطقة MultiPolygon | — |
| ترحيل قاعدة البيانات | 0081 | الجدول `ops.saved_place`: الأماكن الهامة للقاعات، تحت أمان الأسطر | — |
| خادم الخرائط | `maptiler/tileserver-gl:v5.7.0` (مثبّت بالبصمة)، الملف الشخصي `maps` | البلاطات المتجهة والصور والخطوط والنمطان، داخل الشبكة | BSD-2-Clause |
| بناء البلاطات | `ghcr.io/onthegomap/planetiler:0.10.2` (مثبّت بالبصمة)، الملف الشخصي `maps-prepare` | بلاطات تونس بمخطط OpenMapTiles بالعربية والفرنسية والإنجليزية | Apache-2.0 / البيانات ODbL 1.0 |
| استيراد صور المكتب | `ghcr.io/osgeo/gdal:ubuntu-small-3.13.3` (مثبّت بالبصمة)، اختياري | GeoTIFF إلى MBTiles | MIT |
| الخطوط | OpenMapTiles fonts 2.0 (Noto Sans) | أسماء الخريطة، ومنها الحروف العربية | SIL OFL 1.1 |
| نسخ صور القمر الصناعي | `infra/maps/fetch_tiles.py` على `python:3.12-slim` | نسخة محلية من Sentinel‑2 cloudless حتى التقريب 14 (نحو 1.7 غيغابايت) | الصور CC BY-NC-SA 4.0 |

لا حزمة جديدة: MapLibre 6 الموجود يرسم العربية بنفسه. متغيرات جديدة (اختيارية): `MAPS_PUBLIC_URL` و`MAPS_FONTS_SHA256`
و`SAT_URL` و`SAT_MAX_ZOOM` و`SAT_ATTRIBUTION` و`SAT_COUNT_ONLY`، و`BASEMAP_OPEN_TILES` و`BASEMAP_OPEN_ATTRIBUTION`
و`BASEMAP_OPEN_MAX_ZOOM` و`BASEMAP_LABEL_TILES` و`BASEMAP_LABEL_ATTRIBUTION` و`BASEMAP_LABEL_MAX_ZOOM`. في Caddy مسار
جديد `https://API_HOST/maps/*` للقراءة فقط. لا دور جديد. تطبيق الهاتف لم يتغير (يكفي `MAP_TILE_URL` عند البناء).

## المرحلة AI5 (مساعد القائد): لوحة القائد والأوامر (AI5a)، الرسالة الصوتية (AI5b)، التعلم من القرارات (AI5c)، ومركز التدريب

تفاصيل المرحلة في [تقرير المرحلة](phase-ai5-report.html)، والتصميم في [phase-ai5/design-ai5.md](phase-ai5/design-ai5.md)
و [learning.md](learning.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات (مركز التدريب، #138) | 0076 | الجداول `ai.learning_sample` و`ai.learning_model` و`ai.training_job`: عيّنات البلاغات المجهَّلة المشفّرة، النسخ المدرَّبة وأرقامها، التدريبات | — |
| ترحيل قاعدة البيانات | 0077 | الجدول `decision.command_decision`: ذاكرة اقتراحات القائد وقراراته وأسباب الرفض، تحت أمان أسطر الحادث | — |
| النموذج اللغوي المحلي | خادم Ollama والنموذج الموجودان منذ المرحلة 7 (Qwen3) | قراءة نية أمر القائد وفعله، بجواب JSON مقيّد بمخطط؛ المعجم يقرأ وحده إن غاب | Apache-2.0 (Qwen3) |
| مجموعتا تقييم | `services/api/eval/orders.json` و`orders-heldout.json` (60 + 60 نصا [SIM]) | دقة قراءة الأوامر بالفصحى والدارجة والفرنسية، في CI، وأرقام المحجوزة وحدها في بطاقة النموذج | — |
| ترحيل قاعدة البيانات (AI5b) | 0078 | الجدول `decision.command_voice`: نص تفريغ رسائل القائد الصوتية والنص المصحَّح، مشفّرين، وعدد الكلمات الخاطئة؛ الصوت لا يُحفظ | — |
| تفريغ الصوت (AI5b) | خدمة faster-whisper الموجودة منذ المرحلة 3، مع حقل `prompt` جديد في `/v1/transcribe` | تفريغ رسائل القائد بموجّه فيه كلمات الأوامر | MIT |
| ترتيب اقتراحات القائد (AI5c) | التدريب `command_ranker` في مركز التدريب، scikit-learn الموجود | يتعلم من القرارات ونتائج الحوادث، في الظل؛ دون ترحيل جديد | BSD-3-Clause |

لا حزمة ولا خدمة ولا متغير ولا دور جديد. الترقية: `alembic upgrade head` (حتى 0078). إعداد جديد في إعدادات الذكاء
الاصطناعي: `assist.commander` (مفعّل افتراضيا). تطبيق الهاتف لم يتغير.

## المرحلة L5 (العملية البيضاء، الحساسات والأبراج والدرون [SIM]، بطاقات النماذج، AI2 إلى AI4، الكاشف 3.0.0) ومعها R3 و R4

تفاصيل المرحلة في [تقرير المرحلة](phase-l5-report.html)، والتصميم في [phase-l/design-l5.md](phase-l/design-l5.md)
و [phase-r/design-r4.md](phase-r/design-r4.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0066 | المخطط `drill`: العملية البيضاء (التمرين، الموافقات، الحقن، الأجوبة، الحجوزات، التقييم، تجارب الحمل) | — |
| ترحيل قاعدة البيانات | 0067 | نقل الأعوان بين الولايات وأصناف الكتالوج الجديدة (R3) | — |
| ترحيل قاعدة البيانات | 0068 | ملفات ربط الاستيراد لكل ولاية (R4b) | — |
| ترحيل قاعدة البيانات | 0069 و 0070 و 0071 | الحساسات وقراءاتها، الأبراج وأحداثها، الدرون (المواقع والمناطق والتنبيهات)، والمفاتيح مشفّرة | — |
| ترحيل قاعدة البيانات | 0072 | قوائم مهام المخطط (AI2) | — |
| ترحيل قاعدة البيانات | 0073 و 0074 و 0075 | قرارات بطاقات النماذج ونموذج الغرق في الظل، تنحية الأنشطة المقترحة، الشذوذ | — |
| pypdf | 6.21.4 | نص المخطط PDF الذي يقرؤه النموذج المحلي (AI2) | BSD-3-Clause |
| scikit-learn | 1.9.1 | نموذج خطر الغرق في الظل (انحدار لوجستي، معاملات صريحة بلا pickle) | BSD-3-Clause |
| بوابة الحساسات `ehimaya/sensor-gateway` | 0.1.0 | على خادم MediaMTX: قراءات الحساسات وأحداث الأبراج الموقّعة إلى الخادم؛ مكتبة Python القياسية وحدها | — |
| قارئ مواقع الدرون (`app.telemetry` في صورة الرؤية) | — | KLV (MISB ST 0601) عبر SRT الداخلي في MediaMTX؛ للقراءة فقط | — |
| `ehimaya-fire-smoke-yolox-tiny` | 3.0.0 | انظر جدول الرؤية أعلاه (L5d) | Apache-2.0 |
| D-Fire (de Venâncio وآخرون) | — | صور تدريب النار والدخان للإصدار 3.0.0، بعد إزالة التكرار مع مجموعة التقييم | CC0-1.0 |

متغيرات جديدة: `SENSOR_GATEWAY_TOKEN` و `SIM_SENSORS` (وعلى الشبكة المحلية `SENSORS_LAN_IP` و `DEVICES_LAN_IP`
و `STAFF_LAN_IP` و `GATEWAY_ALLOW`). خادم MediaMTX يفتح SRT داخليا (8890) لقارئ الدرون دون نشره على الجهاز. لا دور جديد.

## المرحلة L4 (نافذة أصحاب القرار، روزنامة المكتبة بستة مستويات، التفويض، صلاحيات مدير النظام)

تفاصيل المرحلة في [تقرير المرحلة](phase-l4-report.html)، والتصميم في [phase-l/design-l4.md](phase-l/design-l4.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0063 | وضعيات نشاط البرمجة (في طور الإنجاز، تم، لم يتم، مؤجل، مرفوض) يدويا أو بالتوقيت، و`status_manual` | — |
| ترحيل قاعدة البيانات | 0064 | قواعد مدير النظام: ما يمنحه وما يخفيه من الصفحات والتبويبات والأزرار، تحت السقف الأمني الثابت | — |
| ترحيل قاعدة البيانات | 0065 | المخطط `decision_window`: التفويضات وأحداثها، البحوث المحفوظة، قاموس المرادفات بالدارجة (مبذور) | — |
| النموذج اللغوي المحلي | خادم Ollama والنموذج الموجودان منذ المرحلة 7 | الملخص المكتوب الاستشاري للبحث والمقارنة؛ يُرفض كل ملخص فيه رقم ليس من الأعداد | حسب النموذج المضبوط |
| محرك الطرق | الموجود منذ المرحلة 7 | ترتيب الوحدات بزمن الطريق ومسار المستشفى | — |

لا حزمة ولا خدمة ولا متغير ولا دور جديد. تطبيق الهاتف لم يتغير (0.22.0).

## المرحلة PL (مخططات التدخل الملوّنة حسب الخطر، والبرمجة اليومية والأسبوعية والشهرية)

تفاصيل المرحلة في [تقرير المرحلة](phase-pl-report.html)، والتصميم في [phase-pl/design-plans.md](phase-pl/design-plans.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0061 | الجدول `register.hazard` (ستة مخاطر أولية بألوانها) والحقل `register.document.hazard_key` للمخططات | — |
| ترحيل قاعدة البيانات | 0062 | المخطط `sched` (الإعداد، الفترة، البند، النموذج) بأمن مستوى الصفوف بالولاية | — |
| PDF.js | `pdfjs-dist` 6.4.299، النسخة legacy | عرض المخطط على الشاشة صفحة صفحة، الفهرس والبحث في النص؛ العامل ملف من الموقع نفسه | Apache-2.0 |

حزمة جديدة واحدة في اللوحة: `npm ci` في `apps/dashboard` يثبّتها. سياسة أمن المحتوى لم تتغير (`worker-src 'self'`).
لا خدمة ولا متغير ولا دور جديد. تطبيق الهاتف لم يتغير (0.22.0).

## المرحلة R (سجل الموارد، والبحث الموحّد المرحَّل إلى الخريطة، وخلفية القمر الصناعي)

تفاصيل المرحلة في [تقرير المرحلة](phase-r-report.html)، والتصميم في [phase-r/design-resources.md](phase-r/design-resources.md)
و [phase-r/design-basemap.md](phase-r/design-basemap.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0059 | المخطط `inv` (دليل الأصناف، المعدات بالكمية، الأعوان واختصاصاتهم، سجل التغييرات، تأكيد الوحدات) وخصائص الآليات في `ops.resource` | — |
| ترحيل قاعدة البيانات | 0060 | الجدول `geo.basemap`: المزوّد المدفوع لصور القمر الصناعي، ومفتاحه مشفّرا | — |
| صور القمر الصناعي المفتوحة | Sentinel‑2 cloudless 2020 (EOX IT Services) على `tiles.maps.eox.at` | الخلفية الافتراضية لوضعي «قمر صناعي» و«هجين» | CC BY-NC-SA 4.0 (ذكر المصدر، استعمال غير تجاري) |
| أسماء الأماكن فوق الصور | CARTO `voyager_only_labels` على `basemaps.cartocdn.com` | الوضع الهجين | بيانات OpenStreetMap (ODbL)، وشروط CARTO للاستعمال غير التجاري |
| المزوّد المدفوع | يختاره الديوان (Esri أو Maxar أو Mapbox أو Google أو غيره) | يدخل مدير النظام المسار والمفتاح من «خلفية الخريطة» | حسب العقد |
| تخزين المتصفح | `localStorage` | وضع الخلفية (`ehimaya.basemap`)، لا معطى شخصي | — |

لا حزمة جديدة: قراءة xlsx بـ openpyxl الموجود، والصور بـ MapLibre الموجود، وجلب صور المزوّد بـ httpx الموجود.
على الخادم في الإنتاج: يجب أن يُسمح بالخروج إلى `tiles.maps.eox.at` و `*.basemaps.cartocdn.com` من المتصفحات، وإلى
مسار المزوّد المدفوع من الخلفية إن فُعّل. تطبيق الهاتف لم يتغير (0.22.0).

## المرحلتان UI-3 و UI-3b (القائمة الرئيسية ومجلدات طبقات الخريطة)

تفاصيل المرحلتين في [تقرير المرحلة](phase-ui3-report.html)، والتصميم في [phase-ui3/design-menu.md](phase-ui3/design-menu.md)
و [phase-ui3/design-layer-groups.md](phase-ui3/design-layer-groups.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0058 | الجدول `geo.layer_group` (12 مجلدا أوليا) والحقل `geo.layer.group_key` مع تصنيف الطبقات الموجودة | — |
| أيقونات Material Symbols Rounded | الإصدار الجاري على fonts.gstatic.com | أيقونات المجموعات وحسابي والخروج والتوسيع، منسوخة مساراتها في `Icon.tsx` | Apache 2.0 |
| تخزين المتصفح | `localStorage` | شكل القائمة وموضعها (`ehimaya.menu`) والمجلدات المفتوحة (`ehimaya.layerFolders`)، لا معطى شخصي | — |

لا حزمة جديدة ولا خدمة ولا إعداد جديد. تطبيق الهاتف لم يتغير (0.22.0).

## مرحلة L3b (سجل المخططات والتوصيات، والتوجيهات والردود)

تفاصيل المرحلة في [تقرير المرحلة](phase-l3b-report.html) والتصميم في [phase-l/design-l3b.md](phase-l/design-l3b.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0057 | المخطط `register`: الوثائق وتوصياتها وصلاتها ونسخها والعدّاد السنوي (REG و DIR و NOT)، والمراسلات ووجهاتها والردود والمرفقات، مع RLS لخيط كل ولاية | — |
| التخزين | مستودع الكائنات الموجود (MinIO أو S3) | ملفات الوثائق (حتى 20 م.ب) ومرفقات المراسلات (10 لكل رسالة)، ببصمة SHA-256 وروابط تحميل مؤقتة مسجَّلة | — |
| البحث | PostgreSQL `tsvector` (simple) بالبادئة | البحث في العنوان والمرجع والملخص والنص، والموضوع والنص في المراسلات | — |

لا حزمة جديدة ولا خدمة ولا إعداد جديد: يُتحقق من نوع الملف بمحتواه (PDF و PNG و JPEG و Office و OpenDocument والنص)
بكود المنظومة دون مكتبة. تطبيق الهاتف لم يتغير (0.22.0).

## مرحلة L3 (محور الكارثة والأزمة وواجهات القيادة)

تفاصيل المرحلة في [تقرير المرحلة](phase-l3-report.html) والتصميم في [phase-l/design-l3.md](phase-l/design-l3.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0056 | المخطط `crisis`: المحاور وطلبات الإعلان والتدخلات الملحقة والإيواء والإخلاء والنقص والقرارات الموقّعة وتقارير الوضع والخط الزمني، مع RLS بولايات المحور | — |
| العامل `crisis` | كل 60 ثانية | مسودة تقرير الوضع بتواتر المستوى، تذكير قبل الأجل بساعة وتنبيه عند فواته | — |
| الإعداد الوطني | `crisis.sitrep_hours` (افتراضيا 24 و12 و6 و2 ساعة للمستويات 1 إلى 4) | تواتر تقرير الوضع، يضبطه مدير النظام | — |
| دوران جديدان في فضاء الأعوان | `governor` و `minister` (`infra/keycloak/realms/ehimaya-staff-realm.json`) | اللجنة الجهوية واللجنة الوطنية، بالتحقق بخطوتين كبقية الموظفين | — |
| التوقيع | Ed25519 بمفتاح الخادم الموجود (`evidence`) | توقيع التوصيات والقرارات | — |

لا حزمة جديدة: الخريطة MapLibre GL 6 الموجودة (العرض الثلاثي الأبعاد بالارتفاع `fill-extrusion` دون مكتبة)، والوضعان
الليلي والنهاري برموز نظام التصميم. تطبيق الهاتف لم يتغير (0.22.0).

## مرحلة L2 (البرامج الموسمية وحماية كلمات المرور)

تفاصيل المرحلة في [تقرير المرحلة](phase-l2-report.html) والتصميم في [phase-l/design-l2.md](phase-l/design-l2.md).

| الأداة أو المصدر | الإصدار | الاستعمال | الرخصة |
|---|---|---|---|
| ترحيل قاعدة البيانات | 0055 | المخطط `programme`: البرامج ونقاطها ونسخها، مع RLS حسب الولاية | — |
| أمر تحميل البرامج | `python -m app.modules.programmes.cli load <ملف> [--dry-run]` | تحميل برامج 2026 مسودات من النموذج (JSON أو xlsx أو CSV) | — |
| نموذج البرامج | `data/programmes/2026/` (xlsx و JSON و CSV والمخطط) | دون أسماء المشرفين ولا هواتفهم | — |
| مزود Keycloak | `ehimaya-guarded-password-form` (في الحزمة `phone-otp`) | مسألة حسابية في المتصفح (SHA-256، 18 بتا) بعد 3 محاولات فاشلة لاسم المستخدم | — |
| إعدادات الفضاءين | `failureFactor=10`، `length(8)` | القفل المؤقت بعد 10 محاولات، و8 أحرف على الأقل | — |

لا حزمة جديدة: قراءة xlsx بـ `openpyxl` الموجود، و SHA-256 في المتصفح بسكربت صغير في قالب الدخول دون مكتبة، وفي
Keycloak بـ `java.security` القياسية. تطبيق الهاتف لم يتغير (0.22.0).

## أولوية التنصيب

1. Docker Engine 27+ مع Compose v2 (البنية كاملة بأمر واحد).
2. Python 3.12 و uv (تطوير الخلفية).
3. Node.js 22 (لوحة التحكم).
4. Flutter 3.47.7 و Android Studio أو Xcode (تطبيق الهاتف).
5. طبقة الذكاء الاصطناعي: `docker compose ... --profile ai up -d` (ينزّل النماذج مرة واحدة، حوالي 6 غيغابايت في ملف cpu).
   على خادم GPU: مشغّل NVIDIA و NVIDIA Container Toolkit، ثم إضافة `-f infra/compose.gpu.yml`.
6. المرحلة A: لا شيء يُثبَّت يدويا. `docker compose -f infra/compose.yml build keycloak` يبني صورة Keycloak مع المزود
   (يحتاج اتصالا بمستودع Maven المركزي عند أول بناء). لاختبار المزود دون Docker: JDK 21 و Maven 3.9 ثم
   `mvn -f infra/keycloak/providers/phone-otp/pom.xml verify`.
7. المرحلة B1: لا شيء يُثبَّت. `alembic upgrade head` ينشئ الطبقات (0032) ودليل الطوارئ (0033) وطلبات «اتصل بنا»
   (0034). للتحميل الأول من OpenStreetMap: `python3 scripts/osm_layers.py --out build/osm` (يحتاج اتصالا بـ
   `overpass-api.de`) ثم استيراد كل ملف في طبقته من لوحة التحكم.
   للتجربة قبل وصول القوائم: استيراد ملفات `data/sim-layers` في طبقات معلَّمة «بيانات تقريبية [SIM]».
8. المرحلة B2: لا شيء يُثبَّت. `alembic upgrade head` ينشئ مخطط السلامة (0037) والملف الطبي المرفق (0038) وسجل
   المواقع (0039، معطّل افتراضيا عبر الإعداد `safety.location_history`). يُبنى التطبيق 0.5.0 بالأمر المعتاد
   `flutter build apk`.
9. المرحلة C1-a: لا شيء يُثبَّت. `alembic upgrade head` ينشئ جدولَي الأطباء (0040) ومدة عضوية اللجنة الطبية (0041)، ويُستورد مجال الموظفين من جديد
   ليظهر الدور `medical_coordinator` (يمنحه مسؤول الحسابات الجهوي). يُبنى التطبيق 0.6.0 بالأمر المعتاد.
10. المرحلة C1-b: لا شيء يُثبَّت على الخادم. `alembic upgrade head` ينشئ مخطط `medical` (0042)، و `flutter pub get` يجلب
    `cryptography` 2.9.0 ثم يُبنى التطبيق 0.7.0 بالأمر المعتاد. على كل طبيب موثّق أن ينشئ مفتاحه من التطبيق قبل أن تصله الملفات.
11. المرحلة C1-c: لا شيء يُثبَّت. `alembic upgrade head` ينشئ جداول الإحالة والرأي (0043)، ثم يُبنى التطبيق 0.8.0 بالأمر المعتاد.
12. مرحلة نظام التصميم: لا شيء يُثبَّت على الخادم. `npm ci` في `apps/dashboard` و `apps/portal` يجلب الخط، ثم يُبنى التطبيق 0.9.0 بالأمر المعتاد.
13. مرحلة UI-2: لا شيء يُثبَّت. يُضبط `ENVIRONMENT_BANNER` في `.env` حسب الخادم (`pilot` لخادم التجربة)، ثم يُبنى التطبيق 0.10.0 بالأمر المعتاد.
14. مرحلة P2a: لا شيء يُثبَّت. `alembic upgrade head` يرحّل الصبغات (0044): المؤسسات «الخاصة» تصبح «أخرى» وتظهر في
    اللوحة بشارة «تحتاج مراجعة الصبغة» ليختار مراقب المؤسسات صبغتها عند المصادقة. ثم يُبنى التطبيق 0.11.0 بالأمر المعتاد.
15. مرحلة P2b: لا شيء يُثبَّت. `alembic upgrade head` ينشئ جداول الإقرارات والتمارين والصيانة (0045)، ثم يُبنى التطبيق 0.12.0 بالأمر المعتاد.
    يحتاج التطبيق إذن الكاميرا لصورة الصيانة (مصرَّح به منذ المرحلة 2 لصور البلاغ).
16. مرحلة P3a: لا شيء يُثبَّت. `alembic upgrade head` ينشئ جدول الأختام وعمودَي التذكير (0046)، ثم يُبنى التطبيق 0.13.0 بالأمر المعتاد.
    التذكير بالتجديد يعمل في المهام اليومية الموجودة ويرسل عبر خادم البريد المضبوط.
17. مرحلة P3b: لا شيء يُثبَّت. `alembic upgrade head` ينشئ جدولَي الزيارات والتحفظات ونوع الشهادة (0047)، ثم يُبنى التطبيق 0.14.0 بالأمر المعتاد.
    يُمنح المفقّدون الدور `org_auditor` الموجود ليبرمجوا الزيارات ويملؤوا الشبكة ويقرّروا.
18. مرحلة P3c: لا شيء يُثبَّت ولا ترحيل. يُبنى التطبيق 0.15.0 بالأمر المعتاد.
19. مرحلة P5a: لا شيء يُثبَّت على الخادم. `flutter pub get` يجلب `flutter_tts` و `torch_light`، ثم يُبنى التطبيق 0.16.0 بالأمر المعتاد.
    للقراءة بالعربية يحتاج الهاتف صوتا عربيا في «تحويل النص إلى كلام» (محرك Google يوفره ويُنزَّل مرة واحدة).
20. مرحلة P5b: لا شيء يُثبَّت. `alembic upgrade head` ينشئ جدولَي التقييم ورموز البريد (0048)، ثم يُبنى التطبيق 0.17.0 بالأمر المعتاد.
    رموز البريد تُرسل عبر خادم البريد المضبوط أصلا للصندوق؛ في بيئة التجربة تظهر في Mailpit.
21. مرحلة P4a: لا شيء يُثبَّت. يُستورد عالم الأعوان من جديد (`infra/keycloak/realms/ehimaya-staff-realm.json`) ليظهر الدور
    `team_leader` والعميل `ehimaya-staff-app`، ثم `alembic upgrade head` (0049). يمنح مسؤول الحسابات الجهوي الدور لقادة الفرق.
    تطبيق الأعوان يُبنى بـ `flutter build apk -t lib/main_staff.dart` مع `--dart-define=STAFF_OIDC_ISSUER=...` و `API_BASE_URL`.
22. مرحلة P4b: لا شيء يُثبَّت. `alembic upgrade head` (0050)، ثم يُبنى تطبيق الأعوان 0.19.0 بالأمر نفسه مع
    `--dart-define=STAFF_ROOM_PHONE=198` (رقم القاعة). يعتمد المكتب قوالب التقارير المفصّلة من صفحة «قوالب التقارير» في اللوحة.
23. مرحلة P4c: لا شيء يُثبَّت. `alembic upgrade head` (0051)، ثم يُبنى تطبيق الأعوان 0.20.0 بالأمر نفسه. المفقّدون
    (`org_auditor`، بولاية محدّدة) يدخلون التطبيق نفسه ويسجّلون هواتفهم كقادة الفرق؛ من له الدوران يرى زرّ «زيارات الوقاية»
    في شاشة المناوبة.
24. مرحلة P4d: لا شيء يُثبَّت. `alembic upgrade head` (0052)، ثم يُبنى تطبيق المواطن بـ `--flavor citizen` وتطبيق الأعوان
    0.21.0 بـ `flutter build apk --flavor staff -t lib/main_staff.dart` مع `--dart-define=STAFF_SMS_NUMBER=...` ومعرّف Firebase
    الخاص به (التطبيق الثاني `tn.ehimaya.staff` في المشروع نفسه). انظر دليل التنصيب §14.2.
25. مرحلة L1a: لا شيء يُثبَّت. `alembic upgrade head` (0053) يحوّل الطبقات الموجودة: المفعّلة تصبح «منشورة» بجماهيرها
    السابقة، والمعطّلة «موقوفة». ثم يمكن تحميل طبقات OpenStreetMap مسودات بـ
    `python -m app.modules.layers.cli load-osm data/osm` (يضيف `--dry-run` العدّ دون كتابة)، وتُنشر كل طبقة من اللوحة بعد مراجعة أسمائها.
26. مرحلة L1b: لا شيء يُثبَّت. `alembic upgrade head` (0054) ينشئ المخطط `coastal`، ثم تُضاف متغيرات الطقس البحري
    واللوحة الساحلية من `.env.example` (القيم الافتراضية تكفي). تُنشر طبقة الشواطئ `osm_beaches` من اللوحة فيبدأ العامل
    حساب الخطر كل ساعة؛ دون اتصال بالإنترنت يعمل المحاكي ويظهر شريط [SIM]. يُبنى التطبيق 0.22.0 بالأمر المعتاد.
27. مرحلة L2: لا شيء يُثبَّت. `alembic upgrade head` (0055) ينشئ المخطط `programme`، ويُعاد بناء صورة Keycloak
    (`docker compose build keycloak`) ثم استيراد الفضاءين لتفعيل نموذج الدخول المحمي. تُحمَّل برامج 2026 مسودات بـ
    `python -m app.modules.programmes.cli load data/programmes/2026/programmes_2026.json` ثم يعتمدها مدير العمليات من اللوحة.
28. مرحلة L3: لا شيء يُثبَّت. `alembic upgrade head` (0056) ينشئ المخطط `crisis`، ويُستورد فضاء الأعوان من جديد
    (أو يُضاف الدوران `governor` و `minister` من إدارة Keycloak) ثم يمنحهما مسؤول الحسابات للجنة الجهوية واللجنة الوطنية.
29. مرحلة L3b: لا شيء يُثبَّت. `alembic upgrade head` (0057) ينشئ المخطط `register`؛ الملفات في مستودع الكائنات الموجود.
30. المرحلتان UI-3 و UI-3b: لا شيء يُثبَّت. `alembic upgrade head` (0058) ينشئ مجلدات الطبقات ويصنّف الطبقات الموجودة.
31. المرحلة R: لا شيء يُثبَّت. `alembic upgrade head` (0059 و 0060) ينشئ سجل الموارد وجدول خلفية الخريطة. تُملأ كل ولاية
    من نموذج الاستيراد (صفحة «سجل الموارد»، تبويب الاستيراد). القمر الصناعي يعمل بالمصدر المفتوح دون إعداد؛ المزوّد المدفوع
    من صفحة الطبقات، تبويب «خلفية الخريطة».
32. المرحلة PL: `npm ci` في `apps/dashboard` (الحزمة `pdfjs-dist`)، ثم `alembic upgrade head` (0061 و 0062) ينشئ قائمة
    المخاطر بألوانها والبرمجة. تُرفع المخططات من «مخططات التدخل» (PDF)، وتختار كل ولاية طريقة اعتماد برمجتها من صفحة
    «البرمجة»، تبويب «طريقة الاعتماد».
33. المرحلة L4: لا شيء يُثبَّت. `alembic upgrade head` (0063 و 0064 و 0065) يضيف وضعيات البرمجة وقواعد مدير النظام
    ونافذة أصحاب القرار بقاموس مرادفات أولي. يدير القاموسَ القاعةُ المركزية من تبويب «القاموس» في النافذة. الملخص المكتوب
    يعمل إن كان النموذج اللغوي المحلي مضبوطا، وإلا ظهر أنه غير متاح.
34. المرحلة L5 (ومعها R3 و R4): `uv sync` في `services/api` (pypdf و scikit-learn)، ثم `alembic upgrade head` (من 0066
    إلى 0075). أضف `SENSOR_GATEWAY_TOKEN` إلى `.env` وشغّل الملفين الشخصيين `sensors` و `drones` إن لزم، و
    `infra/compose.lan.yml` على الشبكة المحلية (`docs/field-guide-sensors.md`). يمنح مدير المنظومة عناصر العملية البيضاء
    من «الصلاحيات»، واختبار الضغط على النسخة المعزولة وحدها.
35. المرحلة M: لا حزمة. `alembic upgrade head` (0079 و 0080 و 0081) يحمّل المرجع الإداري لـ Map Tunisia ويعيد عنوان
    البلاغات القديمة. الخادم المحلي للخرائط اختياري: يُحضَّر مرة واحدة بالملف الشخصي `maps-prepare` ثم يُشغَّل `maps`،
    كما في `docs/offline-maps.md`.
36. المرحلة N: لا حزمة. `alembic upgrade head` (من 0082 إلى 0083) يضيف رزنامة التوفر ودالة `identity.planned_state`.
    العتبات التشغيلية الستّ عشرة بقيمها الافتراضية حتى يعدّلها مدير النظام أو اللجنة الوطنية من «الإعدادات».
37. المرحلة S: لا حزمة. `alembic upgrade head` (0084 و 0085) يضيف مخطط تحليل المخاطر وتغطيتها (`snacr`) وعناصر محور
    الاستراتيجيات (`strategy`)، مع 25 اسما بديلا للمعتمديات و35 خطرا خاصا [SIM]. السنوات التجريبية تُولَّد مرة واحدة
    بالأمر `python -m app.modules.snacr.simulate --years 2023 2024 2025` (نحو دقيقة)، وتعوّضها ملفات الديوان متى وصلت.
38. المرحلة S2: لا حزمة. `alembic upgrade head` (0086) يضيف سجل المهمة: تواقيت المغادرة والمستشفى والإتاحة والرجوع،
    عدد الأعوان والموارد ومصدر كل توقيت، والقيد `ck_assignment_times_order` (NOT VALID على القديم). أحداث SMS
    `EH2` الجديدة (`left_scene` و `at_hospital` و `available` و `back_at_unit`) لا تحتاج أي ضبط.
39. المرحلة F: لا حزمة جديدة. `alembic upgrade head` (0087) يضيف `ops.field_agent` (الهاتف والشريحة وIMEI مشفّرة بمفتاح
    `FIELD_ENCRYPTION_KEY` الموجود) وأنواع التقرير الميداني `toll` و `report` ونقطة المهمة. رموز دخول الأعوان تصدرها المنظومة
    نفسها (المُصدِر `urn:ehimaya:field`) بمفتاح مشتق من أسرار الخادم، فلا ضبط جديد في Keycloak. الإعدادات الأربعة
    (`field.code_hours` 72 و `field.code_attempts` 5 و `field.hold_ms` 1500 و `field.undo_seconds` 10) بقيمها الافتراضية حتى
    يعدّلها مدير النظام. تفريغ الصوت يستعمل خدمة التفريغ المحلية نفسها (faster-whisper، المرحلة AI5).
40. المرحلة D: لا حزمة جديدة. `alembic upgrade head` (0088) يضيف كاميرا المؤسسة والتنبيه المسبق (`org.prealert`)، والإملاء
    (`ai.dictation`، النص مشفّر والصوت لا يُحفظ)، وبث الفرق (المصدر `crew`)، ومفتاح رسائل المتطوع `EH3`، وتفريغ الرسائل
    الصوتية للفرق. الإعدادان `orgs.prealert_seconds` (90) و `menu.order` بقيمتيهما الافتراضيتين. العرض دون إنترنت
    (`scripts/demo.sh`) يستعمل الصور المثبتة نفسها، و dnsmasq اختياري على الحاسوب، كما في `docs/demo.md`. تطبيق
    الهاتف: مخطط drift 3 (بريد جهة الاتصال) يُرحَّل تلقائيا عند التحديث.
41. المرحلة T: لا حزمة في المنظومة ولا ترحيل. أدوات القياس الجديدة على الخادم: Lynis 3.0.9 و nmap و testssl.sh 3.2rc3
    (`apt install lynis nmap testssl.sh`)، و OWASP ZAP 2.16.1 عبر Docker كما في السابق. سكربت التحصين
    `infra/security/harden-host.sh` (`--check` أو `--apply`، الملف الحامل `demo` أو `prod`) وسكربت القياس `audit.sh`
    و `compare.py` (مكتبة Python القياسية فقط). مولّدات الوثائق في `docs/deliverables` تحتاج `npm install` هناك
    (docx 9.5، pptxgenjs 4.0، bpmn-js 18، sharp 0.35) و LibreOffice للتحويل إلى PDF.
42. المرحلة G (المرحلة 5): لا حزمة جديدة. `alembic upgrade head` (0092) يضيف الهدف «الجميع» لقواعد الخصائص (إخفاء فقط،
    على كل الولايات). مسارات تطبيق الأعوان والتطبيق والبوابة دخلت فهرس الصلاحيات، والإعداد `app.announcement` (رسالة
    المدير) بقيمته الافتراضية غير المفعّلة. أداة Graphviz (`apt install graphviz`) لازمة فقط لإعادة توليد النموذج العلائقي
    (`docs/deliverables/data-model`).
43. كشف النار على مرحلتين (طلب يامن 2026-11-01): لا حزمة جديدة. `alembic upgrade head` (0093) يضيف من يتابع كاميرا
    المؤسسة (`reports.live_stream.monitored_by`: المؤسسة أو الحماية المدنية)، ومسؤول السلامة (`org.member.safety_officer`)
    ومرحلة التنبيه (`org.prealert.stage`). مهلة مسؤول السلامة `orgs.prealert_seconds` صارت 60 ثانية (القيمة 90 المحفوظة
    تتحول إلى 60)، ومهلة صاحب المؤسسة `orgs.prealert_owner_seconds` جديدة (60). تطبيق الهاتف: قناة إشعار جديدة
    `ehimaya_prealert_v1` (صوت المنبه، تتجاوز «عدم الإزعاج» إن سمح الهاتف) تُنشأ عند التحديث، والتنبيه المسبق يصل بيانات
    فقط ليفتحه التطبيق على كامل الشاشة. الدليلان `docs/guides/location-history.md` و `docs/guides/call-recording.md`.
44. جسر الكاميرات الحرارية (طلب يامن 2026-11-01): `alembic upgrade head` (0094) يضيف مفتاح الإنذار لكل كاميرا (مشفّرا)
    ووقت آخر نبض، والجدول `reports.camera_event`. مسار عام جديد `POST /api/v1/camera-events` (و `/heartbeat`) يمر عبر Caddy
    كباقي `/api/v1`، محمي بتوقيع كل كاميرا. برنامج جديد على حاسوب المؤسسة: `services/camera-bridge` (Python وحده، و ffmpeg
    للفيديو بعد الإنذار)، بالدليل `docs/guides/camera-bridge.md`. لا متغير ولا خدمة جديدة في الخادم.
45. رسالة صوتية في كل مرحلة من المهمة (طلب يامن 2026-11-01): `alembic upgrade head` (0095) يضيف لنصوص الميدان المرحلة
    (`ops.field_attachment.stage`) وهل كانت صوتية (`spoken`). خدمة الذكاء الاصطناعي: مسار جديد `POST /v1/tidy` يصلح النص
    المفرَّغ بالنموذج المحلي نفسه (`LLM_MODEL`، qwen3:8b) دون نموذج جديد؛ إن غاب النموذج تنظّفه قواعد بسيطة. مساران جديدان
    في تطبيق الأعوان: `/crew/missions/{id}/stage-voice` و `/stage-message` (زر «الصور والصوت والملاحظات»). الدليل
    `docs/guides/stage-voice.md`.
46. فصل مصلحة الوقاية عن قاعة العمليات (طلب يامن 2026-11-08): لا ترحيل ولا متغير. في اللوحة، محاضر الزيارات
    وتقاريرها وطابور الشهادات وملفها، والملف الأمني ووثائق الصيانة وأعضاء البوابة صارت لمدقق المؤسسات (`org_auditor`)
    وحده. تقرأ القاعة بطاقة المؤسسة وفريق السلامة والمواد الخطرة والمعدات والمخططات وصحائف البيانات (`restricted`).
    يمكن لمدير النظام منح صفحتي «الشهادات» و«زيارات الوقاية» لشخص آخر من كتالوج الوظائف. في البوابة، الزيارات والتقرير
    السنوي لمشرفي المؤسسة ومحرريها ومسؤولي السلامة، لا للعضو العادي. الدليل `docs/guides/media-server.md` جديد.
47. DNS الحاويات في الشبكة المحلية (ملاحظة يامن من التجربة، 2026-11-08): `scripts/install/02-docker-install.sh` لم يعد
    يتجاهل `/etc/docker/daemon.json` الموجود ولا يكتبه من جديد. يدمج فيه حدود السجلات (إن غابت) وقائمة `DOCKER_DNS`
    بالترتيب المعطى، دون حذف أي إعداد، مع نسخة احتياطية و`dockerd --validate` (السكربت الجديد
    `scripts/install/docker-daemon-merge.py`). القاعدة في `install-guide.md` §5: خادم الأسماء الداخلي أولا، لأن الخادم
    العام يجيب «غير موجود» عن `*.ehimaya.lan`. وفي البوابة: العضو العادي يرى ملاحظة واضحة بدل خطأ عند فتح المحاضر،
    وأقسام الوقاية لا تظهر فارغة للقاعة، والمنسّق الطبي الجهوي يفتح اللوحة.
48. مفتاح التشفير (ملاحظة يامن من التجربة، 2026-11-08): `FIELD_ENCRYPTION_KEY` و `CERTIFICATE_SIGNING_KEY` يُقبلان مع
    نهاية سطر Windows أو مسافة زائدة (تُحذف)، ورسالة الرفض تسمّي السبب دون القيمة (نص المثال، علامات التنصيص، طول خاطئ).
    `03-project-fetch.sh` يحذف CRLF من `.env` ويولّد مفتاحا جديدا إن كانت القيمة غير صالحة، لأن الخادم لا يقلع بها فلا
    شيء مشفَّر بها. لا ترحيل.
49. تهيئة المخزن (ملاحظة يامن من التجربة، 2026-11-08): `seaweedfs-init` في `infra/compose.yml` لم يعد يفشل عند كل إقلاع
    بعد الأول. SeaweedFS تجيب «bucket <الاسم> already exists» حين يكون الـBucket موجودا، فهذا نجاح أيضا، والمطابقة على
    اسم الـBucket بعينه. أي جواب آخر يُعاد ستين مرة ثم يُطبع ويفشل الإقلاع. لا يُمسّ الـBucket ولا بياناته.
50. سر عميل إدارة الحسابات (ثغرة اكتُشفت عند إعداد دليل التركيز، 2026-11-08): ملف الفضاء `ehimaya-staff` يجعل سر العميل
    `ehimaya-account-admin` (صلاحية `manage-users`) المرجعَ `${KEYCLOAK_ADMIN_CLIENT_SECRET}`، والمتغير لم يكن يصل إلى
    Keycloak، فبقي النص الحرفي المنشور في المستودع هو السر. صار المتغير إلزاميا في `.env` (يولّده `03-project-fetch.sh`)،
    والخدمة الأحادية الجديدة `keycloak-sync` (`infra/keycloak/sync-secrets.sh`) تكتبه في Keycloak عند كل تشغيل فتصحّح
    الخوادم القديمة وتنقل كل تدوير. الواجهة البرمجية تأخذ `KEYCLOAK_ADMIN_URL` والسر، فتعمل صفحة «الحسابات» في التنصيب
    بـ Docker لأول مرة، وترفض في الإنتاج سرا فيه `${`. فحص جديد في CI يثبت الحالتين (سر متزامن، وسر قديم مصحَّح).
51. المرحلة H1، فضاء التصرف في الأفراد (طلب يامن 2026-11-08، `docs/phase-h/design-h.md`): لا حزمة جديدة.
    `alembic upgrade head` (0096) يضيف مخطط `personnel`:
    - الملف الإداري (`personnel.event`): الرتبة، والتعيين، والنقل، والعقوبة، والمكافأة، مع مرجع القرار؛
    - الغيابات (`personnel.absence`): السنوية، والراحة، والتعويضية، والمرض دون تشخيص، والأبوة، والأمومة، والمهمة، والتكوين؛
    - لكل عون في `inv.agent`: الصنف (تدخل، قاعة، إداري) والوظيفة.

    دور جديد في مجال الموظفين: `personnel_officer`، يمنحه مسؤول الحسابات. الخدمة `keycloak-sync` تنشئه في Keycloak
    الموجود عند `docker compose up -d`، فلا حاجة إلى استيراد الفضاء من جديد.

    القاعة (المشغّل ومسؤول العمليات) ترى نوع الغياب وتاريخيه والموجود العام فقط. لا ترى العقوبات ولا المكافآت ولا
    المراجع ولا الملاحظات، ولا تسجّل شيئا.

    العرض أمام اللجنة (`docs/demo.md`): `scripts/demo.sh users` ينشئ الحساب `demo-personnel`، و`scripts/demo.sh seed`
    يضيف وحدة [SIM] بأربعة أعوان (ثلاثة للتدخل وواحد للقاعة)، والمشهد 10 يعرضها. ويضيف أيضا صورة عمليات كاملة
    (`app/demo_ops.py`): ثلاث وحدات و15 آلية من كل الأنواع، والفرق الأربع، وبلاغا لكل نوع في مرحلة مختلفة، عبر دوال
    القاعة نفسها (`docs/demo.md` §2.1).
52. السجلات وسجل التغييرات وCI/CD (طلب يامن 2026-11-08، `docs/phase-h/design-h5.md` و`docs/cicd.md`):
    - **السجلات:** كل طلب يترك سطرا واحدا (`http.request`: المسار القالب، الحالة، المدة، معرّف الطلب)، وكل خطأ غير
      معالج سطرا مع تتبعه. ملف التعريف الجديد `logs` يشغّل Loki وAlloy (30 يوما، الشبكة الداخلية فقط)، ويفتحه
      `scripts/demo.sh` في العرض. الإعداد `LOKI_URL=http://loki:3100` يفتح نافذة «سجلات المنظومة» لمدير النظام ومسؤول
      الأمن الوطنيين.
    - **سجل التغييرات (mouchard):** `alembic upgrade head` (0097) ينشئ `audit.change` ومشغّلا على 182 جدولا يسجّل كل
      إضافة وتحيين وحذف، ومن قام بها، ومعرّف الطلب، والأعمدة التي تغيّرت، وقيمها قبل وبعد. قيم المعطيات الشخصية
      والأسرار والنصوص الحرة لا تُحفظ أبدا. نافذة «سجل التغييرات» لمدير النظام ومسؤول الأمن، وقسم «سجل التغييرات»
      لمدير المؤسسة في البوابة.
    - **CI/CD:** عند كل وسم `vX.Y.Z` تُبنى صور الخادم وتُفحص وتُنشر في GHCR مع قائمة مكوّناتها ومصدر بنائها، وتُوقَّع
      بـ cosign، ثم يُنشر إصدار GitHub بحزمة النشر. النشر على الخادم (`scripts/deploy.sh`) يتحقق من التوقيعات، ويحفظ
      قاعدة البيانات، ويرحّل، ويعود إلى النسخة السابقة إن لم تصح الخدمات. النشر الآلي لا يشتغل إلا إذا ضُبطت متغيرات
      الخادم في المستودع، والإنتاج يمرّ بموافقة يامن في GitHub.
53. نافذة SQL لمدير النظام (طلب يامن 2026-11-09، `docs/sql/console.md`): لا حزمة جديدة. `alembic upgrade head`
    (0098) ينشئ `platform.sql_query` لسجل الاستعلامات. النافذة للقراءة فقط وتستعمل اتصال الواجهة إن لم يُضبط
    `SQL_CONSOLE_TARGETS`؛ يُنصح في الإنتاج بدور `ehimaya_console` لا يملك إلا SELECT (الأوامر في §3 من الملف).
    الإعدادات الاختيارية: `SQL_CONSOLE_ENABLED` و`SQL_CONSOLE_TIMEOUT_S` و`SQL_CONSOLE_MAX_ROWS`
    و`SQL_CONSOLE_EXPORT_MAX_ROWS`.
54. قائمة «تطوير النظام» (طلب يامن 2026-11-09، `docs/dev/repo-map.md`): لا حزمة جديدة ولا ترحيل. تضم نافذة SQL
    وخريطة المنظومة (`/dev/map`)، مولَّدة بـ `python3 -I scripts/repo_map.py . services/api/app/modules/devtools/repo_map.json`.
55. بث خبر من الميدان (طلب يامن 2026-11-09): لا حزمة جديدة. `alembic upgrade head` (0099) يضيف العمود
    `reports.live_stream.news`. كل عون في مناوبة، رئيس الفريق أو أحد أفراد الطاقم، يبث من الشاشة الرئيسية لتطبيق الأعوان
    دون مهمة (`POST /api/v1/crew/streams`)، فتراه القاعة في جدار البث بوسم «خبر من الميدان» مع اسم الآلية وموقعه.
    بث واحد نشط لكل عون، ولا يقرؤه أو يوقفه إلا من فتحه. يخفيه مدير النظام بالزر `field_missions.news`.
56. المرحلة OS2: لا حزمة جديدة. `alembic upgrade head` (0100) يضيف `reports.call_card` و `reports.call_card_answer`
    والعمود `reports.report.call_card_floor`، ويزرع تسع بطاقات استقبال تجريبية [SIM] معتمدة. لا إعداد جديد.
57. بطاقة الاستقبال في الميدان (طلب يامن 2026-11-10): لا حزمة جديدة. `alembic upgrade head` (0101) يضيف إجابات
    الفريق إلى `reports.call_card_answer` ونوع الحدث `call_card` لأحداث الطاقم. يكمل رئيس الفريق البطاقة من تطبيق
    الأعوان، فيرتفع المستوى ولا ينزل، وتعرض صفحة البلاغ في اللوحة المكالمة والميدان ومقارنة مع ما وجده الفريق. يخفيه
    مدير النظام بالزر `field_missions.reports`. لا إعداد جديد.
58. أمر المهمة المطبوع (طلب يامن 2026-11-10): لا حزمة ولا ترحيل جديد. زر «طباعة أمر المهمة» أمام كل فريق مكلَّف في
    ملف الحادث (`GET /api/v1/staff/assignments/{id}/sheet`). صارت الورقة تحمل بطاقة الاستقبال (المستوى والعلامات
    والوسائل المقترحة وجواب المتصل وجواب الفريق)، ورمز QR يفتح مكان الحادث على الخريطة، وصفحة «محضر التدخل» يملؤها
    رئيس الفريق باليد: أوقات المهمة والحصيلة والطبيعة كما وُجدت والوسائل المستعملة ووصف التدخل والتوقيعات. تدوّن
    القاعة ما عاد به الفريق في المهمة نفسها (سجل المهمة)، فلا تُنشأ عملية ثانية.
59. الطباعة في كامل المنظومة (طلب يامن 2026-11-10): لا حزمة ولا ترحيل جديد. زر «طباعة» في رأس 25 صفحة تُقرأ على
    الورق (ملف الحادث، البلاغ، قائمة الحوادث والمتأخرة، الموارد وطلبات الدعم، اللجان، الدلائل وبطاقات الاستقبال،
    الخطط والسيناريوهات، الأعوان والمتطوعون والأطباء، بطاقة المؤسسة، الذاكرة، التمارين، المؤشرات، الكوارث، البرامج).
    تُطبع الصفحة وحدها تحت ترويسة الديوان مع اسم من طبعها وتاريخها، دون القوائم والأزرار. وفي تطبيق الفرق بطاقة
    «أمر المهمة (PDF)» على المهمة: يُنزَّل ويُحفظ في الهاتف ويُفتح دون شبكة، ويُطبع أو يُرسل من عارض الهاتف.
60. بلاغ من المكالمة (طلب يامن 2026-11-10): لا حزمة ولا ترحيل جديد. زر «إدخال بلاغ من هذه المكالمة» في نافذة الهاتف
    المدمج أثناء المكالمة: يفتح شاشة إدخال البلاغ بقناة «الهاتف» ووقت الاستلام هو وقت الرد، ويعدّ المؤقت من الرد. عند
    الحفظ تُربط المكالمة بالبلاغ آليا في المعاملة نفسها (`call_id` في `POST /api/v1/staff/reports`، مُدقَّق
    `call.link`)، فيظهر تسجيلها في البلاغ دون إدخال رمز التتبع باليد. يبقى نموذج الربط اليدوي لمكالمة عن بلاغ مُدخل.
    وفي العرض أمام اللجنة مشهد 11: `scripts/demo.sh call` يطلق مكالمة [SIM] إلى رقم المنظومة فيرنّ الهاتف المدمج في
    اللوحة (`docs/demo.md` §5)؛ يحتاج `TELEPHONY_SIM_PASSWORD` في `.env.demo`، ويُفتح مجال RTP على عنوان الحاسوب وحده.
61. المرحلة I1، التفقّدات الدورية: الخلفية (طلب يامن 2026-11-10 و2026-11-11، `docs/phase-i/design-i.md`): لا حزمة جديدة.
    `alembic upgrade head` (0102) يضيف المخطّط `insp`: حسابات المتفقّدين، نموذج الاحتساب بإصداراته، توصيات أمر المهمة،
    سياسة الكشف، المهامّ ومقرّاتها (وحدة بالولاية والنوع والاسم، أو قاعة عمليات)، التقارير والتوصيات، بأمان على مستوى
    الأسطر وقيد يمنع تعديل تقرير مختوم. ويضيف القناة `sms` إلى `notify.outbox` (رمز التفعيل، يُمحى نصّه بعد الإرسال).
    أدوار جديدة: `inspector_general` في Keycloak (يُنشئه `keycloak-sync` في عالم مستورد قبله، والحساب التجريبي
    `demo-inspection`)، و`inspector` و`inspector_external` لرموز تطبيق المتفقّد التي تصدرها المنظومة. رموز المنظومة
    لم تعد تحمل إلا أدوار التطبيقات الميدانية. عنصر الكتالوج `inspection_results.live` خامل حتى يسنده مدير النظام.
62. المرحلة OS8، تحذيرات العنوان (طلب يامن 2026-11-12، `docs/phase-os8/design-os8.md`): لا حزمة جديدة ولا إعداد.
    `alembic upgrade head` (0103) يضيف المخطّط `aw`: الفئات الإحدى عشرة وإعداداتها، العلامات بأمان على مستوى الأسطر حسب
    الولاية، قراءة القاعة والفريق، وسجل كشف اسم صاحب العلامة الشخصية. صفحة «تحذيرات العنوان» في اللوحة، ولوحة في ملف
    الحادث، وبطاقة في مهمة تطبيق الفرق، وموافقة المواطن من ملفه الطبي. النسخة السابقة في الفرع
    `backup/pre-address-warnings-2026-11-12`.
63. الأسطول والتغطية الحية وإعادة التمركز وملفات الصلاحيات (OS3، موافقة يامن 2026-11-11): لا حزمة جديدة.
    `alembic upgrade head` (0104) يضيف إلى سجل الوسائل الرقم المنجمي والعداد وتاريخ الاقتناء والعطب والصيانة والطرح
    ومكان التعزيز، وسجل حالات الوسائل `ops.vehicle_event`، وجدول ملفات الصلاحيات مع ثلاثة ملفات مدمجة للقراءة فقط
    (الوسائل، الأفراد، التفقديات). دور جديد في Keycloak: `maintenance_officer` (إدارة الصيانة والتصرف في الوسائل)
    يُنشأ بـ `infra/keycloak/sync-secrets.sh`، وتنتقل إليه بطاقات الوسائل. إعدادان جديدان في العتبات:
    `coverage.turnout_minutes` (2) و `coverage.suggestions_max` (3). صفحات جديدة: «الأسطول والصيانة» و«التغطية
    الحية»، ولوحة «ملفات الصلاحيات» في صفحة الصلاحيات.
64. المرحلة I2، التفقّدات الدورية: لوحة التحكم (طلب يامن 2026-11-10 و2026-11-11، `docs/phase-i/design-i.md`): لا حزمة
    جديدة ولا ترحيل. صفحة «التفقّدات الدورية» للمتفقّدية العامة (لوحة المتابعة وحالة الأماكن، المهامّ وأوامرها PDF، التقارير
    وما تطّلع عليه كل قاعة، حسابات المتفقّدين، النموذج والسياسة)، وصفحة «نتائج تفقّد القاعات» لقاعات العمليات (النتائج
    المُفصح عنها، البرنامج القادم وطنيًا، والتفقّدات الجارية خاملة حتى يسندها مدير النظام)، وصفحة «حذف التفقّدات
    واسترجاعها» لمدير النظام (سبب من 10 أحرف وكلمة «حذف»، وسلّة المحذوفات). في كل صفحة زر طباعة وتصدير CSV.
65. المرحلة I3، التفقّدات الدورية: وحدة المتفقّد في تطبيق الأعوان (طلب يامن 2026-11-10 و2026-11-11،
    `docs/phase-i/design-i.md` §6): لا حزمة جديدة، والترحيل `0105_mission_alerts`. «فضاء المتفقّد» من شاشة الدخول: طلب حساب (داخلي أو خارجي)،
    ثم تفعيل الهاتف بالمعرّف والرمز الوارد. «مهامّي» بأماكنها، والتفقّد بندًا بندًا (مطابق، ملاحظة، غير مطابق) مع
    الحضور وتمرين الخروج بالمؤقّت، ثم الخلاصة والتوصيات وإمضاء المتفقّد والمسؤول. تُنزَّل المهامّ مع النموذج النشط
    (الحقل الجديد `profile` في `GET /api/v1/inspect/missions`)، فيُفتح تقرير المكان دون شبكة ويسجّله الخادم بتوقيت
    الوصول المأخوذ في الهاتف عند أوّل اتصال. تُحفظ المهامّ والتقارير مشفّرة في
    الهاتف؛ التقرير الموقّع دون شبكة يُرسل عند عودتها مرّة واحدة (`client_id`)، ويُمحى كل شيء إن أُغلق الحساب أو أُبلغ
    عن ضياع الهاتف. إضافات يامن 2026-11-12: لا تفقّد دون أمر مهمة في السلّة، و«تفقّداتي» تعرض ما أنجزه المتفقّد
    (`GET /api/v1/inspect/inspections`)؛ زرّا «وصلت» و«غادرت» لكلّ مكان من أمر المهمة، يُسجَّلان في الهاتف بتوقيته
    وموقعه بشبكة أو دونها ويُرسلان عند عودتها مع علامة «سُجّل دون شبكة» (`POST /api/v1/inspect/sites/{id}/presence`)،
    ويظهران في لوحة التحكّم؛ إعلام أوّلي بأمر المهمة (15 يومًا افتراضيًا) ثم تذكير (يومان) بالإرسالية القصيرة أو البريد،
    كلّ منهما مرّة واحدة، يضبطهما المتفقّد العام في الإعدادات.
66. المرحلة I4، نهاية مرحلة التفقّدات الدورية (`docs/phase-end.md`): لا حزمة ولا ترحيل ولا إعداد جديد. وصف المشروع
    والمواصفات V36 (المتطلبات F-DSH-131 إلى 139 وF-STF-16 إلى 18 وF-SRV-66، أدوار المتفقّد العام والمتفقّد ومسؤول الصيانة،
    730 مسارا و873 عملية، خارطة الطريق OS وI)؛ العرض للمسؤولين (59 مرحلة)؛ خمسة مخططات UML جديدة للتفقّدات
    (`docs/deliverables/uml/src/7u` إلى `7y`)؛ المرجع التصميمي؛ تقرير المرحلة `phase-i-report.html` في ملفات المشروع.
    صورة قاعدة البيانات (`infra/postgres`) تثبّت `postgresql-17` من PGDG مع PostGIS وpgvector لأنهما صارا يتطلبان 17.12.
67. المرحلة OS20، إبلاغ الجهات بالهاتف ونظام الاتصال (موافقة يامن 2026-11-12، `docs/phase-os20/design-os20.md`): لا حزمة
    جديدة ولا إعداد. `alembic upgrade head` (0106) يضيف المخطّط `liaison`: الجهات ومسؤولوها بأمان على مستوى الأسطر حسب
    الولاية (الجهات الوطنية دون ولاية)، مستوى البلاغ، الجهات المبلَّغة ومكالماتها وتذكيراتها. صفحة «نظام الاتصال» في اللوحة
    ولوحة «إبلاغ الجهات بالهاتف» في ملف البلاغ. النسخة السابقة في الفرع `backup/pre-partner-exchange-2026-11-12`.
68. المراجع الحيّة (طلب يامن 2026-11-13): لا تغيير على المنظومة ولا على القاعدة. `scripts/refresh-all.sh <مجلد>` يعيد في
    تشغيلة واحدة بناء سجل الطلبات، والخرائط الذهنية لكل مرحلة، وجدول Excel لعناصر الواجهات، والنموذج العلائقي، والشبكة
    العنكبوتية (الواجهات ← الشاشات ← وحدات الخادم ← الجداول)، وأطلس المخططات الانسيابية بلقطات الشاشات والتعليق الصوتي.
    يحتاج أدوات التوليد فقط: openpyxl وGraphviz وLibreOffice وChromium من Playwright. الخطوة 9 من `docs/phase-end.md`.
69. المرحلة OS7، تفقّد الأعوان في منطقة الخطر (PAR) (موافقة يامن 2026-11-12، `docs/phase-os7/design-os7.md`): لا حزمة
    جديدة ولا إعداد جديد. الترحيل `0107_par` في السلسلة الرئيسية ينشئ المخطّط `par` بأمان على مستوى الأسطر حسب ولاية
    التدخّل. الوحدة جزء من المنظومة مفعّلة دائما، دون سكربت تفعيل (طلب يامن). النسخة السابقة في
    `backups/repo/e-himaya-pre-par-2026-11-13.bundle` (ملفات المشروع).
70. قائمة اللوحة في 20 نظاما و4 كتل (موافقة يامن 2026-11-13، وثيقة إعادة التبويب): لا حزمة جديدة. `alembic upgrade head`
    (0108) يضيف إلى قواعد الخصائص أثر «تعليق» برسالة على نظام فرعي كامل (`system.<مفتاح>`). مصدر واحد للقائمة
    `apps/dashboard/src/menu/menu.json` تقرؤه اللوحة والخادم (نسخته `services/api/app/modules/features/menu.json` يكتبها
    `scripts/menu/sync.py`) والأطلس والشبكة والخرائط الذهنية وجدول Excel، ويفحص CI التطابق (`scripts/menu/check.py`).
    صفحة «الأنظمة الفرعية» لمدير النظام: كشف أو حجب أو تعليق برسالة لنظام كامل (للجميع أو لدور أو ولاية أو مستخدم)، منحه
    قراءة أو كتابة تحت السقف الأمني، تسميته ولونه وأيقونته، والعودة إلى الأصل. أربع شاشات جديدة: مركز تحليل الصور والفيديو،
    التنبؤ والاستشراف، المواطنون، اللوحة الأم لمدير النظام. «الموارد» و«سجل الموارد» صفحة واحدة بتبويبين، وحذف التفقّدات
    واسترجاعها يبقى لمدير النظام ويمكنه منحه لمسؤول التفقد. الطلبات المسجلة دون شاشة بعد (OS1، OS4، OS5، OS6، OS13 إلى
    OS17) تظهر «قيد الإنجاز» في أنظمتها.
71. المرحلة OS2b، إحصاء بطاقات الاستقبال الموجّهة ومراجعة البطاقات التجريبية (OS2-3 و OS2-4، موافقة يامن 2026-11-13،
    `docs/phase-os2b/design-os2b.md`): لا حزمة جديدة ولا إعداد جديد. الترحيل `0109_call_card_review` (بعد `0108_feature_systems`) يضيف
    القاعة التي أدخلت البلاغ ووقت فتح الاستمارة، وحقول المراجعة على البطاقة، والجدول `reports.call_card_reviewer`. النسخة
    السابقة في الفرع `archive/before-os2-followups-2026-11-13`.
72. متابعات OS8، تحذيرات العناوين (موافقة يامن 2026-11-13، `docs/phase-os8/design-os8.md` §8 إلى §10): لا حزمة جديدة
    ولا إعداد. `alembic upgrade head` (0110) يضيف إلى سجل الكشف وسيلة إشعار صاحب العلامة واعتراضه، وإلى العلامة طلب
    التحقق الميداني، والجدول `aw.reminder_day` لتذكير الصباح. حلقة عامل جديدة `address-warning-reminders` (08:00 بتوقيت
    تونس، مرة في اليوم لكل ولاية). طبقة «تحذيرات العناوين» في الخريطة التفاعلية، وتبويب «تذكير المراجعة» في الصفحة.
    النسخة السابقة في الفرع `backup/pre-os8-followups-2026-11-13` وفي
    `backups/repo/e-himaya-pre-os8-followups-2026-11-13.bundle` (ملفات المشروع).
73. المرحلة OS14، السكان والمنشآت المعرّضون للخطر (موافقة يامن 2026-11-13، `docs/phase-os14/design-os14.md`): لا حزمة
    ولا ترحيل ولا إعداد جديد. يُحسب التقدير على حيّز محور الأزمة القائم مع حزام تختاره القاعة (0 إلى 5 كم) ويُحفظ حدثا في
    الخط الزمني للمحور. تبويب «المعرّضون للخطر» في المحور وطبقته على خريطة المحور، وسطر تحت كل محور مفتوح في نافذة القرار،
    وطبقة اختيارية «المعرّضون للخطر» في الخريطة التفاعلية. حُذف مدخل `/exposure` المخطّط من القائمة (لا صفحة مستقلة).
    النسخة السابقة في الفرع `backup/pre-os14-2026-11-13`.
74. متابعات OS3 (OS3-1 إلى OS3-4، تفويض يامن 2026-11-13، `docs/phase-os3/design-os3b.md`): لا حزمة جديدة. الترحيل
    `0111_coverage_followups` (بعد `0110_aw_followups`) ينشئ `ops.reposition_order` (أوامر التمركز للطاقم، بأمان على مستوى الأسطر لولاية الوسيلة
    وللطرف الآخر من التنقل) ويضيف إلى `ops.vehicle_event` كلفة إقامة الورشة (قطع، يد عاملة، ورشة خارجية بالمليم، رقم
    الفاتورة). سبعة إعدادات جديدة في «العتبات» (`coverage.order_ack_minutes` و `coverage.turnout_*` و `coverage.neighbour_m`
    و `fleet.readiness_red/amber`). الإنتاج: `ROUTING_URL=http://routing:8002` افتراضيا، والمحرك يُشغَّل بالملف `routing`
    (`docs/deploy-production.md` §4)؛ دونه تعود الحسابات إلى المسافة المستقيمة. النسخة السابقة في
    `backups/os3-followups-2026-11-13/e-himaya-main-before-os3-followups.bundle` (ملفات المشروع).
75. المرحلة ML، كل معطى على خريطة طبقة في الخريطة التفاعلية (طلب يامن وتفويضه 2026-11-13، `docs/phase-ml/design-ml.md`): لا حزمة
    جديدة ولا ترحيل ولا إعداد. لوحة الطبقات في `/map` تجمع في مجلّدات (البلاغات والتدخّلات، الإنذار والتحذيرات، الأزمات
    والمحاور، موارد الحماية المدنية، الرصد والاستشعار، الوقاية والمؤسسات، المواسم والسواحل) كل ما ترسمه الشاشات الأخرى:
    طبقات جديدة للتدخّلات المفتوحة والبؤر الساخنة والمحاور المفتوحة بملاجئها ومناطق الإخلاء والبث المباشر والشواطئ،
    وانتقلت إليها المفاتيح التي كانت فوق الخريطة وطبقات متابعات OS3 (التغطية الحية، أوامر إعادة التمركز، جاهزية الأسطول). كل طبقة تقرأ طلب شاشتها المصدر بصلاحياتها وبرابط «المصدر»، وفي 12 شاشة
    مصدر زرّ «اعرضها على الخريطة التفاعلية» (`/map?layers=…`). النسخة السابقة في الفرع `backup/pre-map-layers-2026-11-13`.
    طبقات الميدان (§7): أماكن التفقّدات الدورية للمتفقّد العام، وآخر موقع للآليات وفرق PAR للمتفقّد العام ورئيس القاعة
    والقائد الميداني دون سواهم، بواجهة `GET /api/v1/staff/field-map/*` دون ترحيل؛ الكشف والحجب بيد مدير النظام من شاشة
    الصلاحيات (`map.inspections` و `map.vehicles` و `map.par`).
76. دليل المعطيات التجريبية [SIM] (طلب يامن 2026-11-13): لا حزمة ولا ترحيل ولا إعداد. `docs/sql/sim-guide.md` يقول لكل بند
    من بنود [SIM] الأربعة والثلاثين أين يظهر، وما المعطى الحقيقي ومن يقدّمه، وكيف يُستبدل: آليا بعد إعداد (11)، أو يدويا من
    لوحة القيادة (11)، أو بسكريبت (3)، أو بتعديل الشيفرة (5)، أو يبقى [SIM] عمدا (4)، مع الأمر أو الشاشة بالضبط. يُولَّد من
    `scripts/sim_guide/items.py` بـ `scripts/sim_guide/build.py`، ويُعاد توليده في `scripts/refresh-all.sh` مع صفحة
    `sim-guide.html` تعدّ ما بقي [SIM] في القاعدة. الفحص `--check` (الخطوة 0 من التحيين) يفشل إن أضاف ترحيل عمود
    `simulated` أو مصدر `sim` جديدا، أو أضيف طلب R أو بند S، دون بند في الدليل. أُضيف البند S34 (بطاقات الاستقبال
    التجريبية، الترحيل 0100) إلى الجرد وإلى Q53. النسخة السابقة في الفرع `backup/pre-sim-guide-2026-11-13`.
77. أطلس المخططات في فصول (طلب يامن وتفويضه 2026-11-13): لا حزمة جديدة ولا تغيير على المنظومة ولا على القاعدة. الأطلس صار
    يشمل بوابة المؤسسات وتطبيق المواطن وتطبيق الأعوان مع لوحة القيادة، بكل صفحة وتبويب ونافذة، في ستة فصول بترتيب يامن، وفي
    آخر كل فصل بطاقة «الترابط» بين التطبيق واللوحة (وظيفيا، وتقنيا بالجداول والنداءات المشتركة محسوبة من الالتقاط). أُزيل
    التعليق الصوتي. لقطات التطبيقين من اختبارات الواجهة `apps/mobile/test/atlas` (تُتخطّى دون `ATLAS_OUT`)، ولقطات البوابة
    من `scripts/atlas/capture_portal.mjs`. قاعدة دائمة: `scripts/refresh-all.sh` يعيد بناءه آليا مع بقية المراجع.
    النسخة السابقة في الفرع `backup/pre-apps-atlas-2026-11-13`.
78. الأطلس في ملف PDF (طلب يامن 2026-11-14): لا حزمة ولا تغيير على المنظومة. `scripts/atlas/pdf.py` يقرأ معطيات الأطلس
    المبني ويكتب كتابا بصفحات A4 أفقية: غلاف، دليل القراءة، فهرس بأرقام الصفحات، صفحة عنوان لكل فصل، ثم صفحة لكل بطاقة
    فيها اللقطة بمربعات مرقمة والمخطط الانسيابي بالأرقام نفسها (بديل الإبراز التفاعلي) والبطاقات. لقطة الهاتف الطويلة
    تُقسم أعمدة متجاورة، والبطاقة التي لا يتسع نصها تأخذ صفحة ثانية. يُعاد بناؤه مع الأطلس في `scripts/atlas/run.sh`.
79. كاميرات الإنذار المبكر للمؤسسات (طلب يامن 2026-11-14): لا حزمة جديدة. الترحيل 0112 يضيف `org.camera_trial` (تجربة
    كاميرا واحدة لكل معرّف جبائي، 30 يوما قابلة للتعديل) و `org.camera_request` (الطلب الكتابي بأسطر: أرقام تسلسلية ومدة)
    و `org.camera_license` (رمز لكل سطر، استعمال واحد، مرتبط بالمؤسسة، صالح 7 أيام، يُرسل بالبريد ولا تُحفظ إلا بصمته).
    مدير النظام يختار المكلّفين بالإصدار (`orgs.license_issuers`). العامل `camera-licenses` يذكّر قبل 7 أيام وقبل يوم ويوقف
    التنبيهات عند الانتهاء (الجهاز «غير مفعّل»). جرد في اللوحة وطبقة «كاميرات المؤسسات» في الخريطة التفاعلية، وشاشة
    «الإنذار المبكر» في تطبيق المواطن. الدليل `docs/guides/early-warning-cameras.md`.
    ثم (2026-11-15): الاستمارة الإلكترونية بجدول أسعار يضبطه مدير النظام (`orgs.camera_prices`) والدفع الإلكتروني
    (ClicToPay أو Konnect أو المحاكي [SIM]، `PAYMENT_PROVIDER`)، والجدول `org.camera_payment`؛ تصدر الرموز آليا بعد تأكيد
    الدفع حتى `orgs.camera_auto_issue_max` جهازا؛ تجربة واحدة لكل جهاز؛ لوحة المدقق (`orgs.payment_auditors`) مع التصدير إلى
    Excel و PDF وتسجيل الاسترداد. لا حزمة جديدة (openpyxl و weasyprint موجودتان).
    ثم (2026-11-15): الجسر بمقابل مع أول اقتناء (`bridge_tnd` في قائمة الأسعار، العمودان `bridge` و `terms_accepted_at`
    في `org.camera_request`)، والفترة المجانية لأول كاميرا لا تبدأ إلا بعد دفعه ومدتها 3 أشهر (`orgs.camera_trial_months`
    بدل `orgs.camera_trial_days`)؛ تُذكر في الاستمارة مع خانة موافقة إلزامية على شروط الاقتناء.
    والجسر على حاسوب Windows (يامن 2026-11-15): مكان الملفات الافتراضي `C:\ProgramData\ehimaya-bridge`، ومسار ffmpeg
    في الملف، وإيقاف Ctrl+Break، ورسالة واضحة إن كان المنفذ مشغولا، وملف خدمة WinSW 2.12.0 (`deploy/ehimaya-bridge.xml`).
    لا حزمة جديدة.
    ثم (2026-11-15): إنذار المؤسسة وحدها عند انقطاع جسرها (`orgs.bridge_offline_minutes`، العامل `camera-bridges`، الترحيل
    0113، و `POST /camera-events/stopping` من الجسر عند إطفائه)، مع النص الصريح: الجسر مسؤولية المؤسسة والحماية المدنية
    شريك لا مؤمِّن. لا حزمة جديدة.
80. المرحلة OS1، تصدير التنبيهات بصيغة OASIS CAP 1.2 (موافقة يامن 2026-11-15، `docs/phase-os1/design-os1.md`): تصدير
    فقط ولا إرسال من المنصة. يكشفه مدير النظام أو يحجبه بالإعداد `alerts.cap` (محجوب افتراضيا، وحالة الرسائل «Test» حتى
    موافقة الديوان، والنشر العام لا يُفتح إلا بمرجع الموافقة وتاريخها). التنبيهات المنشورة ورفعها، وتنبيهات الشواطئ
    (دائرة حول الشاطئ)، تُبنى نسختها XML وتُحفظ؛ تنبيهات الطقس والمناخ تذكر المعهد الوطني للرصد الجوي جهة التنبيه الأول.
    الموجز `GET /api/v1/cap/feed.atom` والرسالة `GET /api/v1/cap/alerts/{identifier}.xml`، بمفتاح شريك ما دام الموجز
    مغلقا. الترحيل 0115 (`notify.cap_alert`، `notify.cap_partner`، وأعمدة القيم والتعليمات في `notify.message`). حزمة
    تطوير واحدة: xmlschema 4.1.0. لا صفحة جديدة: حُذف مدخل `/notifications/cap` المخطّط من القائمة.
81. المرحلة OS13، مستوى التأهب اليومي للحرائق (موافقة يامن 2026-11-15، `docs/phase-os13/design-os13.md`): لا حزمة جديدة.
    الترحيل `0116_fire_readiness` (بعد `0115_cap_export`) ينشئ `weather.fire_zone` (38 منطقة غابية، معتمدية بـ 5 كم²
    من الغابات أو أكثر) و `weather.fwi_climate` (مئينات FWI لكل نقطة شبكة وشهر) و `weather.fire_readiness` (مقترح كل ولاية
    لليوم وقراره، بأمان على مستوى الأسطر). إعداد وطني جديد `fire.readiness` (الموسم والساعات وجدول الإجراءات [SIM]).
    ثلاثة متغيرات بيئة: `WEATHER_ARCHIVE_URL` و `WEATHER_CLIMATE_YEARS` (20) و `WEATHER_CLIMATE_POINTS_PER_CYCLE` (2)؛
    التاريخ يُملأ تدريجيا في دورات الطقس أو يدويا بـ `python -m app.modules.weather.climate load`. تبويب «مستوى التأهب
    للحرائق» في مقترحات الطقس، وطبقة اختيارية في الخريطة التفاعلية، وبطاقة في نافذة القرار، وأسطر في برنامج اليوم.
    مدير النظام يكشف الفكرة أو يحجبها من صفحة الصلاحيات (الصفحة `fire_readiness`). النسخة السابقة في الفرع
    `backup/pre-os13-20261115`.
82. المرحلة OS6، المستهلكات وصلاحيتها وعداد الوسيلة والجرد العام حسب الوحدة (موافقة يامن 2026-11-16،
    `docs/phase-os6/design-os6.md`): لا حزمة جديدة. الترحيل `0117_consumables` (بعد `0116_fire_readiness`) ينشئ
    `inv.kit_item` و `inv.kit_standard` ([SIM]) و `inv.kit_lot` و `inv.kit_event` و `inv.restock_request`، ويضيف
    `ops.assignment.kit_used` و `odo_start_km` و `odo_end_km` و `ops.shift.kit_check`. إعداد وطني جديد
    `fleet.kit_warn_days` (30 يوما). تبويب «المستهلكات» في الأسطول، وعمود «المحتوى» ولوحة لكل وسيلة، وعدد الوسائل الجاهزة
    بنقص في التغطية الحية، والعداد في تقرير المهمة (القاعة والهاتف)، والجرد العام حسب الوحدة مع تصدير Excel للمحاسبة
    التحليلية. الفكرة كلها بيد مدير النظام (الصفحة `consumables` وأزرارها، والصفحة `field_kit` في تطبيق الفرق). النسخة
    السابقة حزمة git لفرع main عند `286f4db3`.
83. المرحلة AX، كل محور بيد مدير النظام (موافقة يامن 2026-11-16، `docs/phase-ax/design-ax.md`): لا حزمة جديدة.
    الترحيل `0118_idea_axes` (بعد `0117_consumables`) ينقل مفتاح تشغيل تصدير CAP من الإعداد `alerts.cap` إلى قاعدة
    حجب للجميع على المحور `idea.cap`، ويحفظ حالته المخزنة. 44 محورا في `features/ideas.py`، وواجهة
    `GET /api/v1/staff/features/ideas`، وبطاقة «محاور المنظومة» في صفحة الصلاحيات. إيقاف المحور للجميع يوقف حلقاته في
    الخلفية (`features/loops.py`) وطبقاته في الخريطة وأسطره في نافذة القرار.
84. المرحلة OS4، تبادل المناوبات والمناوبات الشاغرة وتأكيد الحضور (موافقة يامن 2026-11-16، `docs/phase-os4/design-os4.md`):
    لا حزمة جديدة (رمز QR للمركز بـ `segno` الموجودة). الترحيل `0120_shift_exchange` (بعد `0119_learning_archive`) ينشئ
    `sched.duty_slot` و `sched.exchange` و `sched.exchange_signup` و `sched.attendance` و `sched.crew_lookup`، ويضيف إلى
    `sched.setting` قواعد كل ولاية ([SIM]: راحة 24 ساعة، تبادلان في الشهر، أجل 12 ساعة). حلقة خلفية جديدة
    `shift-exchange`. تبويب «التبادل والشواغر والحضور» في البرامج (`/schedule/exchange`)، والطاقم بالأسماء في تفاصيل
    النشاط، و«من كان على الوسيلة» في سجل الأسطول، وبطاقة «مناوباتي» وتأكيد الحضور وطاقم القائد في تطبيق الأعوان. الفكرة
    كلها بيد مدير النظام (المحور `idea.shift_exchange`: الصفحة `schedule_exchange` وأزرارها وتبويب `crew_log`، والصفحتان
    `field_roster` و `field_attendance`).
85. المرحلة OS15، التقييم السريع لأضرار المباني في محور الكارثة أو الأزمة (موافقة يامن 2026-11-16،
    `docs/phase-os15/design-os15.md`، التقرير `docs/phase-os15-report.html`): لا حزمة جديدة. الترحيل
    `0121_building_cards` (بعد `0120_shift_exchange`) ينشئ `crisis.building` و `crisis.building_card` و
    `crisis.building_sector` مع أمن الصفوف حسب رؤية المحور. تبويب «المباني المتضررة» في المحور وملف المبنى، وطبقة
    ملوّنة في خريطة المحور وخريطة الكوارث فقط (لا في الخريطة التفاعلية العامة)، وسطر في نافذة القرار، وبطاقة المبنى دون
    اتصال في تطبيق الأعوان. أدوات الذكاء 1 و3 و4 و5 و6 (المعجم ثم النموذج المحلي الموجود). الفكرة كلها بيد مدير النظام
    (المحور `idea.buildings`). شبكة المعايير [SIM].
86. المرحلة FS1، المسح الميداني لطبقات الخريطة (يامن 2026-11-16، `docs/phase-fs/design-fs.md`، النموذج المعزول
    `additions/29-field-survey`): لا حزمة جديدة. الترحيل `0122_field_survey` (بعد `0121_building_cards`) ينشئ المخطط `survey`
    (`preset` و `layer` و `team_group` و `team_member` و `assignee` و `point` و `capture` و `conflict`). أنواع الطبقات بمسافة
    دمجها (النزل 20 م، المدارس 30 م، المستشفيات 40 م، النقاط الزرقاء 50 م، وما يضيفه مدير النظام). شاشة «المسح الميداني»
    في لوحة القيادة (`/survey`، منظومة المعلومات الجغرافية) بست تبويبات، والنتيجة طبقة عادية في الخريطة التفاعلية بإصدار؛
    بطاقة «مسح ميداني» في تطبيق الأعوان للمكلفين فقط مع صندوق إرسال دون شبكة. كل حذف برسالة تأكيد. الفكرة كلها بيد مدير
    النظام (المحور `idea.field_survey`: الصفحة `field_survey` بتبويباتها وأزرارها، وصفحة التطبيق `field_survey_app`).
87. المرحلة OS12، سجل نشاط الوحدة على نمط ICS-214 (موافقة يامن 2026-11-17، `docs/phase-os12/design-os12.md`، التقرير
    `docs/phase-os12-report.html`، النموذج المعزول `additions/31-unit-log`): لا حزمة جديدة. الترحيل `0123_unit_log` (بعد
    `0122_field_survey`) ينشئ `ops.unit_log` و `ops.unit_log_line` مع أمن الصفوف حسب رؤية التدخل. الورقة تُقرأ من مصادرها
    ولا يُحفظ إلا سطور القائد وتصحيحاته والتذكير والتأكيد (التوقيع والنسخة المجمّدة وبصمتها SHA-256). زر في المهمة وتبويب
    «سجلات نشاط الوحدات» في محور الأزمة مع ملف موحّد للطباعة، وشاشة المراجعة والتوقيع في تطبيق الأعوان، وحلقة التذكير
    `unit-log-reminders`. الفكرة كلها بيد مدير النظام (المحور `idea.unit_log`).
88. المرحلة OS5، طاقة المستشفيات والإيواء والأزمة الصحية (يامن 2026-11-17، `docs/phase-os5/design-os5.md`، التقرير
    `docs/phase-os5-report.html`، النموذج المعزول `additions/32-hospital-capacity`): لا حزمة جديدة. الترحيل
    `0124_hospital_capacity` (بعد `0123_unit_log`) ينشئ المخطط `cap` (إعداد الأصناف مع `in_menu`، طلبات الحسابات، القوائم
    الاسمية، المستشفيات من طبقة المسح، الطاقة الحية، التفعيل في المحور، طلبات النقل) ويضيف صنف مركز العزل إلى المآوي.
    المستشفى مؤسسة من صنف «صحية» في بوابة المؤسسات (تبويب «المستشفيات»)، وحساب واحد للتطبيق والبوابة يفعّله مدير النظام
    لمن في القائمة الاسمية. في لوحة القيادة: الصنف يخرج إلى القائمة الرئيسية بقرار مدير النظام (`/orgs/kind/:kind`، صفحة
    «المؤسسات» نفسها مصفّاة)، وتبويب «الطاقة والإيواء» في محور الأزمة، وطبقة «طاقة المستشفيات» في الخريطة التفاعلية،
    و«الأنسب» في شاشة النقل لتطبيق الأعوان. المواطن لا يرى حالة الطوارئ. الفكرة كلها بيد مدير النظام (المحور
    `idea.hospital_capacity`).
89. المرحلة VA، من يرى ماذا: العناصر الدقيقة والجماهير والاستثناءات (موافقة يامن 2026-11-17، النموذج المعزول
    `additions/34-visibility-audiences`): لا حزمة جديدة. الترحيل `0125_feature_audiences` (بعد `0124_hospital_capacity`) ينشئ
    `access.audience` و `access.audience_member` مع أمن الصفوف، ويضيف إلى أهداف القواعد المركز والفريق والقائمة، ويسمح
    بالحجب عن «الجميع في ولاية». عناصر دقيقة في الفهرس: أعمدة (هاتف المبلّغ واسمه)، وبطاقات الرئيسية، وبنود القوائم
    (أنواع البلاغات دون النجدة، وأصناف المؤسسات). سلّم أسبقية: الحساب ثم القائمة ثم الفريق ثم المركز ثم الدور في الولاية
    ثم الدور ثم الجميع في الولاية ثم الجميع؛ الحجب يغلب في الدرجة نفسها، و«موقوف للجميع» مطلق. لوحتا «المجموعات» و«من يرى
    ماذا» في صفحة الصلاحيات (`/features/audiences` و `/features/explain` و `/features/sees`).
90. المرحلة IL1، المواقع الفعلية للحوادث والتعداد العام (موافقة يامن 2026-11-17، `docs/phase-il/design-il.md`، التقرير
    `docs/phase-il-report.html`، النموذج المعزول `additions/33-incident-locations`): لا حزمة جديدة. الترحيل
    `0126_incident_sites` (بعد `0125_feature_audiences`) ينشئ `ops.incident_site` (موقع أول آلية عند «وصلت لمكان الحادث» ودقته)
    بأمن الصفوف حسب رؤية التدخل، ويضيف إلى العناوين الخطرة الصنف `rep` «حوادث متكررة» والمصدر `sites`. الإعداد
    `incident.sites` (دائرة الدمج 50 م، الدقة 30 م، التكرار 3، والأنواع بألوانها) بيد مدير النظام. تبويبا «المواقع الفعلية»
    و«التعداد والمقارنة» في التحليلات مع PDF و Excel، وطبقة `sites` في الخريطة التفاعلية؛ تطبيق الأعوان يرسل `accuracy_m`.
    الفكرة كلها بيد مدير النظام (المحور `idea.incident_sites`).
91. المرحلة OS23، مصادر التنبؤ الإضافية: تصريف الأودية (GloFAS) ومؤشر الجفاف SPI (موافقة يامن 2026-11-17،
    `docs/phase-os23/design-os23.md`، التقرير `docs/phase-os23-report.html`، النموذج المعزول `additions/35-forecast-sources`):
    لا حزمة جديدة. الترحيل `0127_forecast_sources` (بعد `0126_incident_sites`) ينشئ `weather.river_point` (14 نقطة)
    و `weather.river_forecast` و `weather.rain_month` و `weather.spi` و `weather.source_key` (مفتاح كوبرنيكوس مشفّرا). إعداد
    وطني جديد `forecast.sources` بيد مدير النظام، وأربعة متغيرات بيئة: `FLOOD_API_URL` و `EWDS_API_URL` و
    `SPI_POINTS_PER_CYCLE` (4) و `GLOFAS_POINTS_PER_CYCLE` (14)، وحلقة `forecast-sources`. تبويب «تصريف الأودية والجفاف» في
    مقترحات الطقس، وطبقتا `glofas` و `spi` في الخريطة التفاعلية، وسطر الوادي والجفاف في تقدير الفيضان، واقتراح تنبيه
    فيضان، ورفع التأهب للحرائق بالجفاف الشديد. الفكرة كلها بيد مدير النظام (المحور `idea.forecast_sources`). النسخة
    السابقة حزمة git لفرع main عند `e64f326`.
92. القاعدة MC1، أدوات موحّدة في كل الخرائط (قاعدة يامن 2026-11-17، النموذج المعزول `additions/36-map-controls`): لا حزمة
    جديدة ولا ترحيل. كل خريطة في المنظومة (لوحة القيادة، البوابة، تطبيق المواطن، تطبيق الأعوان، الشاشة المركزية) بزرّي + و −
    والسحب باليد، وزر العودة إلى منطقة العرض، وبطاقة «ساتيليت» متى توفّر الإنترنت؛ إن انقطع تعود الخريطة وحدها إلى العرض
    العادي مع تنبيه. مكوّن واحد لكل منصة: `MapControls` (`apps/dashboard/src/components/MapControls.tsx`، بمقاس `tv` وعودة
    تلقائية `idleMs` للشاشة المركزية، ونسخته في البوابة) و `MapControls`/`MapBase` في `apps/mobile/lib/core/ui/map_controls.dart`.
    مساران عامّان `GET /api/v1/map-background/app` و `/portal` (الصور المفتوحة وأسماء الأماكن، دون مفتاح المزوّد المدفوع). الساتيليت
    محور بيد مدير النظام (`idea.map_satellite`: `map.satellite` و `app_map_satellite` و `portal_map_satellite`)؛ زرّا + و − والسحب
    أساس كل خريطة لا يُحجب. حُذف مبدّل الخلفية القديم في الخريطة التفاعلية لأن البطاقة تغني عنه، وأُصلح قوس ناقص في
    `global.css` منذ IL1 كان يعطّل كل الأنماط بعده.
93. المرحلة AU1، نافذة المدقق (موافقة يامن 2026-11-17، `docs/phase-au/design-au.md`، التقرير `docs/phase-au-report.html`،
    النموذج المعزول `additions/38-auditor`): لا حزمة جديدة. دور جديد «المدقق» (`auditor`) بلا صلاحية عملياتية، ونافذة
    `/auditor` للقراءة فقط محجوبة عن الجميع حتى يمنحها مدير النظام: الملخص وتنبيهاته، والحذف والتحيين من سجل التغييرات مع
    التصدير، والحسابات وسيرتها، والصلاحيات، والفرق الجاهزة والموارد، وسجل العمليات. الترحيل `0129_auditor` (بعد
    `0128_data_sync`) ينشئ `register.auditor_note` و `register.auditor_note_recipient`: ملاحظات وتوصيات المدقق إلى
    رئيس قاعة العمليات أو عدة أطراف، يقرؤها المستلم في «المراسلات»، وأول فتح هو الإيصال الذي يراه المدقق بالتاريخ والساعة.
    كل قراءة للمدقق تُسجّل باسمه. الفكرة كلها بيد مدير النظام (المحور `idea.auditor`).
94. المرحلة OS17، شاشة المركز الكبيرة (موافقة يامن 2026-11-17، `docs/phase-os17/design-os17.md`، التقرير
    `docs/phase-os17-report.html`، النموذج المعزول `additions/35-centre-screen`): لا حزمة جديدة. الترحيل
    `0131_display_screens` (بعد `0130_place_links`) ينشئ `ops.display_screen` و `ops.display_pairing` و `ops.display_item_kind` و `ops.display_item`
    مع أمن الصفوف حسب الولاية. التلفاز يفتح `/screen` ويُربط برمز من ستة حروف دون دخول عون (`/api/v1/screen`، مفتاح خاص
    بالجهاز تُحفظ بصمته فقط)، ويعرض اللوحة من معطيات المنظومة والخريطة بأزرار + و − والقمر الصناعي وشريط خروج الوسيلة.
    عون القاعة يكتب تحت محور (تنبيه، تسليم المناوبة، تعليمات رئيس الفرقة، تعليمات المدير الجهوي، خبر، معلومة، معطى مهم،
    ويضيف المدير محاور أخرى خاصة بولايته) ويحيّن ما نشره، ويختار ألوان شريط الأخبار من ثمانية أزواج مقروءة وحجمه متناسقا
    مع اللوحة. كل ولاية تتصرف في شريطها؛ القاعة المركزية تقرأ أخبار كل الولايات ولا تغيّرها، وترسل توجيهات قيادية إلى ولاية
    أو عدة ولايات أو كلها تظهر في شريط أحمر أعلى اللوحة، ولها شاشتها الكبيرة بملخص الولايات؛
    الشريط يتحرك حسب لغة الشاشة. تبويب «شاشات العرض» في الأسطول (`/fleet/screens`). الفكرة كلها بيد مدير النظام (المحور
    `idea.centre_screen`).
95. المرحلة OS21، التأمينات (موافقة يامن 2026-11-18، `docs/phase-os21/design-os21.md`، التقرير `docs/phase-os21-report.html`،
    النموذج المعزول `additions/39-event-coverage`): لا حزمة جديدة. الترحيل `0132_securings` (بعد `0131_display_screens`)
    ينشئ في المخطط `programme` أنواع التأمين والتأمينات والكشوف والموارد والوثائق والحالات وسجل القائد والتقرير والدروس،
    مع أمن الصفوف حسب الولاية والكشف. تبويب «التأمينات» في البرامج (`/programmes/securings`) بالجارية والمغلقة والقاعة
    المركزية، وطبقة «التأمينات» في الخريطة التفاعلية، وقسم في بطاقة المؤسسة، وشاشة القائد الميداني في تطبيق الأعوان
    (`/api/v1/crew/securings`) بسجل وحالات تُحفظ دون شبكة وتقرير موقّع. الحلقة `securings-watch` تبدأ التأمين في موعده
    وتنذر بتجاوز العتبة ونمط الإصابات الجماعية [SIM]. تقرير الغلق PDF برمز QR. الفكرة كلها بيد مدير النظام (المحور
    `securings`)، وكل نوع يُحجب وحده.
96. المرحلة OS16، التكوين المستمر للأعوان (موافقة يامن 2026-11-18، `docs/phase-os16/design-os16.md`، التقرير
    `docs/phase-os16-report.html`، النموذج المعزول `additions/40-staff-training`): لا حزمة جديدة في الخادم ولا في
    التطبيق. الترحيل `0134_training` (بعد `0132_securings`) ينشئ مخطط `training`: المحاور (شجرة بثلاثة
    مستويات)، الوسائط، الدروس والأسئلة مع التحيين المحجوب `pending`، الحملات، الإسنادات، المحاولات، الحصص،
    المقترحات، القواعد ونسخة المكتبة، ومزامنة الهواتف `device_sync`، مع أمن الصفوف حسب الولاية. كل سؤال قيد التحيين
    أو مسحوب يُحجب من التطبيقات فورا، والدرس الذي تقل أسئلته الصالحة عن ثلاثة يُقرأ واختباره موقوف. جداول التكوين
    في خيط المزامنة الموحّد، والهاتف يطلب المكتبة برقم نسختها (304 إن لم تتغير) مع إشعار صامت. تبويب «التكوين
    المستمر» في التصرف في الأفراد (`/personnel/training`)، قسم في ملف العون، وبطاقة «تكويني» في تطبيق الأعوان دون
    اتصال. رفع الفيديو وPDF من لوحة القيادة عبر tus (`VITE_TUS_ENDPOINT`). الفكرة كلها بيد مدير النظام (المحور
    `idea.training`).
97. OS21، غلق التأمين (ملاحظات يامن 2026-11-19): يُسجَّل في كل تأمين مغلق اسم العون الذي أغلقه ورقمه (رقمه الإداري
    `matricule` أو اسم المستخدم)، ويظهر في جدول التأمينات المغلقة وفي رأس التأمين وفي تقرير الغلق PDF. إن بقيت توصيات لم
    توسم «منجزة» أو «ملغاة» تظهر كلها لعون القاعة في نافذة الغلق، ولا يُغلق التأمين إلا بتعليل مكتوب منه (`pending_reason`،
    وإلا 409 `pending_recommendations`)، يُحفظ مع القائمة في النسخة المجمّدة ويُطبع في التقرير، وتبقى التوصيات مفتوحة
    للمتابعة. لا ترحيل جديد. إصلاح قوس CSS سقط عند دمج OS16.
98. المرحلة OS11، الربط بخادم Traccar للديوان، الحزمة أ (موافقة يامن 2026-11-19، `docs/phase-os11/design-os11.md`،
    النموذج المعزول `additions/31-traccar`): الترحيل `0136_tracking` (بعد `0135_report_csv`) ينشئ مخطط `tracking`
    (الربط، المجموعات، الأجهزة، آخر موقع) ويضيف لكل مركبة مصدر موقعها ونمط التموقع (gps، الهاتف، دون). تبويب
    «أجهزة التتبع» في الأسطول (`/fleet/tracking`) بصحة الربط وإعداداته (سحب افتراضي أو دفع بسر مشترك يُعرض مرة
    واحدة) والمجموعات والأجهزة مع الربط الآلي بالرقم الداخلي وتصدير Excel وCSV وPDF، وبطاقة المركبة
    (`/fleet/tracking/vehicles/:id`) تُفتح من طبقة «المركبات» في الخريطة التفاعلية. لا يُخزّن هاتف الجهاز ولا
    شريحته ولا عنوانه، والرمز مشفّر ولا يعود للمتصفح. الفكرة كلها بيد مدير النظام (المحور `idea.tracking`).
99. المرحلة OS11، الحزمة ب (موافقة يامن 2026-11-19، `docs/phase-os11-report.html`): الترحيل `0137_merge_heads` يجمع
    رأسي `0136_tracking` و`0136_split_buttons`، و`0138_fleet_costs` ينشئ `tracking.settings` و`kind_rule` و`odo_day`
    و`odo_fix` (لا يعدَّل) و`oil_change` و`voucher` (مغلقة بعد الاستعمال أو الإلغاء). خمسة تبويبات في الأسطول: المواقع
    والعدّاد وتصحيحه بيد مدير النظام، تغيير الزيوت وتذكيراتها وطبقة «oil» في الخريطة التفاعلية، جذاذات الوقود وطباعتها
    PDF والتزوّد بها، الوقود والاستهلاك مقابل المعيار، تكاليف الوسائل؛ وورقتان جديدتان في دفتر المحاسبة. كل جدول CSV
    وExcel وPDF، وكل تبويب وزر مفتاح في الكتالوج.
100. OS25، حياة البلاغ (موافقة يامن 2026-11-19، النموذج المعزول `prototypes/report-life/v1`): خط مراحل لكل تدخل
    يُقرأ من الأوقات المسجّلة أصلا، دون جدول جديد ولا ترحيل: ورد البلاغ (أول نداء)، أُرسلت الوسائل (أول أمر تكليف)،
    في الطريق، على المكان (أول وحدة)، تحت السيطرة (أول خبر PAR «تمت السيطرة»)، أُغلق. لكل وحدة مسخّرة خطها من أمر
    التكليف إلى العودة (المرحلة المتجاوزة بسببها، الوحدة الملغاة، مصدر الوقت)، ولكل جهة مُبلَّغة بالهاتف خطها (أُبلغت،
    اتصال، التزام). المرحلة الحالية بمدة الانتظار، وبالبرتقالي عند تجاوز المهلة (3 د للإرسال، 2 د للانطلاق، 15 د
    للوصول). يظهر في صفحة الحادثة (لوحة «حياة البلاغ» مع الأزمنة وسجل المراحل بالصيغ الثلاث)، وفي عمود بقائمة
    الحوادث، وتحت كل تدخل في الشاشة الكبرى (OS17)، وفي بطاقة المهمة بتطبيق الأعوان. المكوّن `StageTrack` مشترك مع
    OS20-1. للقراءة فقط، ومجمّد عند الغلق. الفكرة كلها بيد مدير النظام (المحور `idea.report_life`: التبويبات
    `incidents.life` و`incidents.life_screen` وزر `incidents.life_export` و`field_missions.report_life`، والبطاقتان
    `incidents.life_units` و`incidents.life_partners`).
101. المرحلة OS20-1، الربط الآلي مع الجهات التي تملك منظومة (موافقة يامن 2026-11-19، `docs/phase-os20-1/design-os20-1.md`،
    التقرير `docs/phase-os20-1-report.html`، النموذج المعزول `prototypes/partner-exchange/v2-channels`): الترحيل
    `0139_liaison_exchange` (بعد `0138_fleet_costs`) يضيف قناة لكل جهة (اتجاهان، إشعار، تجريبية
    [SIM]، هاتف افتراضيا) وجداول الاتفاقية والمشاركة والرسائل وسجل التبادل والوارد، ويقبل قناة إدخال `partner`.
    رسائل موقّعة HMAC-SHA256 مع مفتاح عدم التكرار و mTLS، بغلاف EDXL وتنبيه CAP 1.2 مقيّد (مُصيّر OS1)، وحلقة
    `liaison-exchange` لإعادة المحاولة كل 30 ث. مسار المراحل `StageTrack` عام في لوحة القيادة. لا حزمة جديدة.
    الفكرة كلها بيد مدير النظام (المحور `idea.liaison_exchange`): إن حُجبت عادت كل الجهات إلى الهاتف دون فقد شيء.
102. مزامنة المعطيات في كل المنظومة (قاعدة يامن 2026-11-18، SY1، طلبات الدمج #285 و#287): الترحيل `0128_data_sync` يضيف
    المخطّط `sync` وسجل التغييرات الذي يلحقه `migrations/env.py` آليا بكل جدول جديد، وموجزا واحدا تقرؤه اللوحة والبوابة
    وتطبيق الأعوان والمسح والمواطن وشاشة المركز (`JOURNAL_KINDS` في `services/api/app/modules/sync/domain.py`، و`STALE`
    في `apps/dashboard/src/lib/sync.ts`). الترحيل `0130_place_links` يربط الأماكن المحفوظة مرتين بعنصرها في الخريطة. لا حزمة
    جديدة. الجدول الذي لا يُزامَن يأخذ سطرا في `NOT_SYNCED` بسببه، و`tests/test_sync_registry.py` يفشل إن غاب.
103. السجل المغلق مغلق لكل الواجهات (قاعدة يامن 2026-11-18، طلب الدمج #290): الترحيل `0133_closed_records` يقفل في قاعدة
    البيانات 23 جدولا وأجزاءها حسب `services/api/app/modules/closed/rules.py`؛ الواجهة البرمجية تجيب 409 `closed_record`
    والشاشات تعرض السجل للقراءة فقط. لا حزمة جديدة. `tests/test_closed_records.py` يفشل إن غاب نوع مغلق.
104. قاعدة التصدير (يامن 2026-11-18، طلب الدمج #294): كل جدول أو قائمة أو تقرير يُصدَّر بالصيغ الثلاث CSV وExcel وPDF بالأزرار
    نفسها (`components/ExportButtons`) وبالطريقة نفسها في كل الواجهات؛ مسار التصدير يأخذ `format: table_export.Format`
    ويبني ملفه بـ `app/core/table_export.py`، والجدول المحسوب في المتصفح يمر بـ `POST /exports/table`. الترحيل
    `0135_report_csv`. لا حزمة جديدة (openpyxl وweasyprint موجودتان). `tests/test_table_export.py` يفشل إن غاب.
105. قاعدة الأزرار (يامن 2026-11-19، طلبات الدمج #299 و#301 و#305 و#307 إلى #312): لكل صفحة أزرار البحث والتحيين والإضافة
    والحذف (أو الأرشفة)، كل منها بمفتاح في الكتالوج، بالاسم والأيقونة والترتيب والمكان نفسه. الجدول في
    `services/api/app/modules/features/buttons.py` (فجوة واحدة باقية، `GAPS = 1`)، ويعيد `scripts/buttons_audit.py` بناءه
    HTML وCSV. الترحيلان `0136_split_buttons` (فصل المفاتيح المشتركة) و`0140_archive_sources` (أرشفة الحساسات والأبراج
    والدرونات ونقاط الأودية). كل شاشة تخفي الزر إن حُجب مفتاحه. لا حزمة جديدة.
106. «نداء الحضور» بدل PAR في كل الواجهات (يامن 2026-11-19، طلب الدمج #297): الاسم في اللوحة والتطبيقين والقائمة والمراجع
    (Appel nominal، Roll call). لا ترحيل ولا حزمة. CI التطبيق يقرأ مرآة Google لـ Maven Central.
107. المرحلة OS26، خريطة التدخل المشتركة (موافقة يامن 2026-11-19، النموذج المعزول `additions/41-field-map`، طلب الدمج #306):
    الترحيل `0141_field_drawing` (بعد `0140_archive_sources`) ينشئ `ops.field_symbol` (اثنا عشر رمزا للحماية المدنية
    يضبطها مدير النظام) و`ops.field_drawing` وسجله، مجمّدة مع التدخل (الرسم الوارد من هاتف بعد الغلق يُحفظ بعلامة «متأخر»).
    في ملف الحادثة: الرموز، أداة القياس، الإعادة، إنذار المنطقة الساخنة مقابل نداء الحضور (OS7)، العناوين الخطرة (OS8)،
    التغطية الحية (OS3)، والتصدير بالصيغ الثلاث؛ طبقة «خرائط التدخلات الجارية» في الخريطة التفاعلية؛ وعلى هاتف رئيس الفريق
    رمز يُرسم دون شبكة ويُرسل مرة واحدة. لا حزمة جديدة. الفكرة كلها بيد مدير النظام.
108. قاعدة الأسرار (يامن 2026-11-24، طلب الدمج #321): لا ملف `.env` بأي صيغة ولا مفتاح ولا كلمة مرور يصل GitHub؛ القوالب
    `*.env.example` بقيم فارغة فقط و`.gitignore` يحجزها. Dependabot يعلّق PyAV 19 (يحذف وسيطا يمرره faster-whisper) وTypeScript 7
    (خارج مدى typescript-eslint). تحديثات Dependabot الأسبوعية حتى #318 (flutter_appauth الكبرى) مدموجة.
109. نهاية مرحلة تشغيل القاعات (`docs/phase-end.md`، طلب يامن 2026-11-28): لا حزمة ولا ترحيل ولا إعداد جديد. وصف المشروع
    والمواصفات V37 (المتطلبات F-DSH-142 إلى 171 وF-STF-20 إلى 24 وF-APP-152 وF-POR-16 وF-SRV-67 إلى 69، دورا المدقق وحساب
    المستشفى، 1151 مسارا و1351 عملية، 1543 اختبار خلفية، خارطة الطريق OS (2) وAX-VA وML-FS وSY)؛ العرض للمسؤولين؛ مخططات UML
    جديدة للمرحلة (`docs/deliverables/uml/src/8a` وما بعده)؛ المرجع التصميمي وخريطة المنظومة؛ المراجع الحيّة بـ
    `scripts/refresh-all.sh`؛ وتقرير المرحلة `docs/phase-os-ops-report.html`.
110. الوقود والمحاسبة التحليلية للأسطول (طلبات يامن 2026-11-30، تطبيق «Gazoil» بصفاقس، طلبات الدمج #330 و#332 و#334 و#336
    و#338): استهلاك كل مهمة وكلفتها في الجرد العام (OS6)؛ التوقفات خارج الثكنات من Traccar للتحقق فقط، تُراجعها القاعة ولا
    تدخل الحساب (الحلقة `tracking-stops`)؛ شهر الوقود بميزانيته ومطابقة Agilis وساعات المحرك والمضخة؛ أنواع الوقود بأسعارها؛
    التقرير الشهري الرسمي PDF وExcel وبطاقات Agilis. الترحيلات `0142_tracking_stops` إلى `0146_fuel_cards`. لا حزمة جديدة
    (التجميع DBSCAN من PostGIS). كل تبويب بمفتاحه في الكتالوج، وشهر الوقود المغلق سجل مغلق.
111. تسمية «تطبيق التدخل الميداني» بدل «تطبيق الأعوان» في كل المنظومة (يامن 2026-11-29، طلب الدمج #328)؛ الدليل الشامل
    `docs/operations-guide.md` وأداة رفع وسم [SIM] جزئيا أو كليا (`app/modules/simdata`: report وunmark وpurge وundo، طلب
    الدمج #351)؛ الأطلس بالفرنسية والإنجليزية (`ATLAS_LANG`، طلبا الدمج #352 و#355). لا ترحيل ولا حزمة.
112. ء-حماية المستقلة (طلبا الدمج #353 و#354): `standalone/` منصة ومتجر موقّع لأنظمة مستقلة على طريقة Odoo، النواة 1.3.1،
    وأنظمة التقارير والقاعات والأسطول والموارد البشرية والخرائط ونداء الحضور والكوارث والتنبؤ والسلامة الساحلية والرؤية
    والقرار والاستراتيجيات والجهات والمعرفة والتفقّدات والمؤسسات والمواطنين والتنبيهات والإدارة (2.0.0). لا شيء خارج
    `standalone/` تغيّر.
113. إدارة الأزمة، المراحل 1 إلى 3ج (مقترح دور الجهات الشريكة، طلبات الدمج #356 إلى #361): تفعيل إدارة الأزمة على تدخّل
    بيد رئيس القاعة المركزية وبوابة اللجان (`crisis.committee_gate`، مغلقة افتراضيا) و«التعليمات الواردة»؛ وضع الجهة («جهة
    اتصال» أو «داخل المنظومة») بيد مدير النظام وحده؛ تعليمات اللجنة الوطنية للغرف أو لكل الجهات أو لجهات ووحدات فرعية مسمّاة
    يصفّيها الخادم، مع الاستلام والتنفيذ؛ الدروس والتوصيات وإيداعها في الذاكرة الوطنية؛ حسابات الجهات (الدور `partner_body`،
    كلمة عبور مؤقتة ورمز مولّد، قبول مدير النظام وحده، إيقاف آلي عند عودة الجهة إلى «جهة اتصال»)؛ إشعار فوري بلا محتوى على
    هاتف عضو الجهة؛ مسؤول حسابات لكل جهة بسقف. الترحيلات `0147_crisis_command` إلى `0152_body_accounts_manager`. لا حزمة جديدة.
114. التدقيق الذاتي في التكرار (طلبا الدمج #362 و#368، البنود 1 إلى 10): سجل واحد للأعوان (`ops.field_agent` ← `inv.agent`)،
    طلب نجدة واحد من الميدان، سجل واحد للتعليمات، تفعيل الأزمة مربوط بالمحور، سجل واحد للدروس والتوصيات بستة مصادر، نواة توقيع
    وتحقق واحدة للشهادتين (`app/core/signing.py`) وصفحة تحقق عامة واحدة، طابور واحد لطلبات الحسابات، الجهة تسمّي مؤسستها،
    والتأمين هو نشاطه في البرمجة. الترحيلات `0152_agent_card` و`0153` إلى `0155` و`0158` إلى `0161`. لا شيء يُحذف: كل ترحيل يربط
    القديم بالجديد. لا حزمة جديدة.
115. تمثيلية الجهات في لجنة الأزمة والإلحاق الآلي للبلاغات [SIM] (طلبا الدمج #364 و#365): لكل جهة تحتاجها الأزمة تمثيلية
    بوحدتها الفرعية ومجالها وأصناف ما تستلمه، تنشر تحيينات منظّمة من «ء-حماية شريك» أو تدوّنها القاعة بعد المكالمة، وتُجمَّد
    بسبب ولا تُحذف (الحلقة `crisis-seats` عند انتهاء الأزمة)؛ مفتاح الإلحاق الآلي في المحور مغلق افتراضيا، يوجّه كل تدخل ملحق إلى
    التمثيليات المعنية للعلم أو طلبا للتدخل دون مبلّغ ولا عنوان ولا مواقع فرقنا؛ الإدارة الجهوية للصحة تمثّل الصحة بمجال «كل بلاغ
    فيه مصابون» (قرار يامن 2026-12-04). الترحيل `0156_crisis_seats` (ويجمع رأسي الترحيلات). لا حزمة جديدة.
116. غلق محور الأزمة بيد القائد (يامن 2026-12-04، طلب الدمج #363): انتهاء الأزمة لا يغلق المحور؛ غلق جزئي يُعاد منه الفتح
    بأمر القائد وسبب، أو نهائي يجيب بعده الخادم 409 `axis_closed_final`؛ المحور المغلق ذاكرة وطنية للجهات (`crisis.axis_share`)
    يفتحها القائد لجهة أو للجميع ويسحبها بسبب، وتقرأ الجهة سجل الغلق وحده دون اسم ولا هاتف ولا ضحية؛ تبويب «ذاكرة» يعرض الأزمات
    المغلقة عند فتح أزمة جديدة. الترحيل `0157_axis_memory_share`. لا حزمة جديدة.
117. حوصلة الأزمة PDF وExcel وCSV (طلب الدمج #366) بمحرك التقارير الموجود (`analytics/documents.render`)، تُبنى في كل مرة من المحور
    نفسه؛ وإصلاحات المزامنة (طلب الدمج #367): أرقام المحور المغلق من سجل غلقه مع ما تغيّر بعده، الذاكرة بعد إعادة الفتح، استيراد
    السجل إلى الحسابات، والمحاور تتحيّن عند `incident.updated`. لا ترحيل ولا حزمة.
118. التمرين الوطني المتصل للفيضان [SIM] وثغراته الأربع (موافقة يامن 2026-12-05، طلب الدمج #369): قرار اللجنة الوطنية على
    المحور الوطني يُسجَّل مركزيا، القارب والغطاسون في النجدة، رجوع الولايات إلى المستوى «عادي» بعد الغلق النهائي
    (`reset_levels`)، ودرس التدخل مصدر سادس لسجل الدروس (الترحيل `0162_incident_lessons`)؛ وإخفاء الألفاظ المسيئة في أجوبة
    الأعوان والنصوص المترجمة. لا حزمة جديدة.
119. توصيات تقارير التمارين 15 إلى 21، المرحلتان 1 و2 (موافقة يامن 2026-12-05، طلبا الدمج #370 و#371): موافقة الولاية المطلوبة
    منها وسائل دون أن تقرأ التدخل، رفض كتابات تدخل مغلق من الهاتف، أمر الإخلاء للمؤسسات لا يُعلَّق في الكارثة، نص الطقس للولايات
    المعنية وحدها، «ماذا أفعل؟» للمواطن، وسائل التعزيز القادمة وإنهاء مهمتها، المصابون المنقولون في طاقة المستشفيات، التنبيه
    الجغرافي للمؤسسات وجيرانها، تقاطع رؤيتي برجين، صمت الحساس أو البرج (الحلقة `device-silence`)، تذكير المؤسسات المتأخرة
    بالإقرار، ونجاعة التنبؤ. الترحيلات `0163_tower_owner_silence` إلى `0165_forecast_skill`. لا حزمة جديدة.
120. توصيات التمارين، المرحلتان 3 و4 (طلبا الدمج #372 و#373): الطائرة القاذفة للماء والمروحية، صنف الزلزال، الجهة الدولية
    بدولتها، الدرجة الرابعة للتنبيه «قصوى» وتحيين التنبيه المنشور بنسخه (CAP Update)، المراقبة من 24 إلى 48 ساعة، حساسات الغابة؛
    تفريغ تسجيل المكالمة مع بلاغها، رسالة العون الصوتية بالإنجليزية، ترجمة اللغات الأخرى بالنموذج المحلي M2M-100 418M (MIT)،
    والصياغة بالعربية الفصحى بجانب الأصل (محجوبة حتى يكشفها مدير النظام). الترحيلات `0166_air_means` إلى `0171_formal_arabic`.
121. دليل التنصيب 1.1 (طلب الدمج #374): تقسيم الأقراص، SSH عبر VPN، حجم بيانات مركّب مسبقا. لا حزمة ولا إعداد جديد.
122. نهاية مرحلة إدارة الأزمة وتوصيات التمارين (`docs/phase-end.md`، طلب يامن 2026-12-05): لا حزمة ولا ترحيل. وصف المشروع
    والمواصفات V38 (المتطلبات F-DSH-172 إلى 186 وF-STF-25 إلى 27 وF-APP-153 وF-POR-17 وF-SRV-70 إلى 74، دور عضو الجهة الشريكة،
    1261 مسارا و1473 عملية، 1621 اختبار خلفية، 31 ترحيلا من 0142 إلى 0171)؛ ما بقي مفتوحا من مقترح دور الجهات منتظر غير منجز
    (PTN-01 وPTN-03 وPTN-04 وPTN-05، وحُسمت PTN-02 بتمثيلية الصحة)؛ العرض للمسؤولين؛ مخططات UML جديدة (`docs/deliverables/uml/src/9a` وما بعده)؛ المرجع التصميمي
    وخريطة المنظومة؛ المراجع الحيّة بـ `scripts/refresh-all.sh`؛ وتقرير المرحلة `docs/phase-crisis-report.html`.
123. تمرين أزمة تونس الكبرى [SIM] وثغراته السبع (طلب الدمج #376، دُمج قبل إغلاق المرحلة): فيضان على ست ولايات في 175 خطوة؛
    المحور الفرعي يُلحق تدخلات ولايته وحدها والمحور الوطني يُلحق كل تدخل بمحور ولايته؛ «كل الجهات» تعني الجهات الوطنية وجهات ولايات
    المحور؛ الوحدة الفرعية للهدف تُحترم في النافذة كما في الإشعار؛ الولاية المتعافية يغلق القائد جزءها جزئيا فيرجع مستواها إلى
    «عادي» ويعيدها إلى الأزمة متى شاء (موافقة يامن 2026-12-05)؛ الذاكرة الوطنية بالعربية وبتوقيت تونس مع الولايات المعنية والتعزيزات
    بين الولايات؛ «أهمية قصوى» في أمر المهمة؛ التعليمة الموجّهة لجهات مسمّاة تصير «منجزة» حين تنجزها كلها. لا ترحيل ولا حزمة.
124. تفريغ مكالمات 198 (طلب يامن 2026-12-06): النص حيّا أثناء المكالمة من منفذ صوت داخلي (Asterisk ExternalMedia، الوحدة
    `chan_rtp`) مهما كان مصدر المكالمة، ومن مدخل صوت حاسوب العون للهاتف القار (محوّل السماعة أو علبة الخط التناظري بـ USB)،
    ونص نهائي بعد المكالمة من التسجيل الكامل يراجعه العون ويعتمده فيُغلق. النموذج المحلي faster-whisper الموجود دون خدمة خارجية،
    معطّل حتى موافقة الحماية المدنية (`TELEPHONY_LIVE_TRANSCRIPTION`). الترحيل `0176_call_transcript`. لا حزمة جديدة.
125. معرّف تطبيق المواطن `tn.ehimaya.citoyen` بدل `tn.ehimaya.app` واسمه «ء-حماية مواطن» و«e-Himaya Citoyen» (طلب يامن 2026-12-07): Android ‏applicationId ونكهة citizen
    واختصاراتها، وiOS ‏bundle id، ورابط العودة `tn.ehimaya.citoyen:/oauth2redirect` في التطبيق وفي عميل Keycloak ‏`ehimaya-mobile`. الهاتف
    يعدّه تطبيقا جديدا (لا تحديث فوق النسخة القديمة). على الخادم يضبطه `09-production-deploy.sh` (الخطوة 6/7)، والدليل §19.5.4. لا ترحيل. (PR 401، وبقيته هنا: أسماء iOS المترجمة.)
126. مهلة الخمول قبل الخروج الآلي (طلب يامن 2026-12-07: «المصادقة الثنائية عند التسجيل الأول فقط وبعد ذلك time out يستطيع المدير
    تغييره من الإعدادات»): الإعداد `security.staff_idle_minutes` (20 دقيقة مبدئيًا، من 2 إلى 480) يغيّره مدير النظام أو مسؤول الأمن
    من «الإعدادات»؛ اللوحة تغلق الجلسة بعد المدة دون نشاط في كل تبويباتها (تنبيه في الدقيقة الأخيرة)، ويُكتب في Keycloak
    (`ssoSessionIdleTimeout`) إن مُنح حساب الخدمة `manage-realm` (الدليل §8). الفكرة `idea.staff_idle_timeout` تحجب البطاقة،
    والمهلة تبقى سارية (حدّ أمني). لا ترحيل ولا حزمة جديدة.
