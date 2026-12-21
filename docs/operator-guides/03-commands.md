# مرجع الأوامر: كل أمر في كل مرحلة

**الدليل الثالث من أربعة.** كل الأوامر التي تُنفَّذ من اليوم الأول إلى التشغيل اليومي، مرتّبة بمراحل دليل الإجراءات
(الدليل 1)، ومع كل أمر: أين يُكتب، وما يفعله، والنتيجة المنتظرة. معنى المصطلحات في الدليل 2، وما يُفعل عند نتيجة أخرى
في الدليل 4.

**أين يُكتب الأمر:**

| العلامة | المكان | السطر يبدأ بـ |
|---|---|---|
| 🐧 | جلسة الخادم (Linux)، من `/opt/ehimaya` ما لم يُذكر غيره | `ehimaya@srv-ehimaya:/opt/ehimaya$` |
| 🪟 | PowerShell على حاسوب الإدارة أو المستعمل (بصفة المسؤول حين يُذكر) | `PS C:\...>` |
| 🖥️ | PowerShell على خادم Active Directory | `PS C:\...>` |

لا قيمة سرية في هذا الدليل: ما بين `< >` يُعوَّض بقيمتك، بحروف لاتينية حتى تُكتب الأوامر دون رموز اتجاه خفية: `<SERVER_IP>` عنوان الخادم، `<AD_IP>` عنوان خادم AD، `<ADMIN_NET>` و `<VPN_NET>` شبكتا الإدارة و VPN، `<NETWORK_DNS>` خادم DNS الشبكة، `<service>` اسم الخدمة، `<user>` اسم الحساب، `<role>` الدور.

## 0. الاختصار `DC` (يُكتب مرة في كل جلسة SSH)

🐧

```bash
cd /opt/ehimaya
DC="docker compose --env-file .env -f infra/compose.yml"                                   # قبل النشر (المراحل 5 إلى 8)
DC="docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml"         # بعد النشر (المرحلة 9 وما بعدها)
```

إن كانت ملفات اختيارية تعمل فأضفها: `DC="$DC --profile search --profile monitoring --profile logs"`، وإلا لا تظهر خدماتها.

### 0.1 أوامر compose الأساسية

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `$DC ps` | حالة الخدمات العاملة | `running` أو `healthy` |
| `$DC ps -a --format 'table {{.Service}}\t{{.Status}}'` | كل الخدمات، ومنها الأحادية المنتهية | الأحادية `Exited (0)` |
| `$DC logs --tail 80 <service>` | آخر 80 سطرا من سجل خدمة | لا `ERROR` ولا `FATAL` |
| `$DC logs -f <service>` | متابعة السجل حيا (`Ctrl+C` للخروج، والخدمة تبقى) | — |
| `$DC up -d` | يشغّل ويعيد إنشاء ما تغيّر إعداده (يقرأ `.env` من جديد) | `Started` أو `Running` |
| `$DC up -d --build` | يعيد بناء الصور التي تغيّرت شيفرتها ثم يشغّل | — |
| `$DC up -d <service>` | يعيد إنشاء خدمة واحدة بإعداد `.env` الجديد | — |
| `$DC restart <service>` | يعيد تشغيل الحاوية نفسها **دون** قراءة `.env` | — |
| `$DC stop` / `$DC start` | إيقاف دون حذف / إعادة تشغيل | — |
| `$DC exec <service> <command>` | أمر داخل حاوية تعمل | — |
| `$DC run --rm <service> <أمر>` | حاوية مؤقتة لأمر واحد ثم تُحذف | — |
| `$DC down --remove-orphans` | يحذف الحاويات والشبكة، والأحجام **تبقى** | — |
| `$DC config --services` | أسماء الخدمات التي يراها هذا الأمر | — |

**ممنوع على الخادم:** `$DC down -v` (يحذف الأحجام، أي القاعدة والوسائط)، و `docker system prune --volumes`.

## المرحلة 0: جهاز الإدارة

🪟

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `ssh -V` | يتحقق من وجود OpenSSH | `OpenSSH_for_Windows_...` |
| `ssh-keygen -t ed25519` | ينشئ مفتاحك (مرة واحدة) | `id_ed25519` و `id_ed25519.pub` في `C:\Users\<you>\.ssh\` |
| `type $env:USERPROFILE\.ssh\id_ed25519.pub` | يعرض المفتاح العام لنسخه في المثبّت | سطر يبدأ بـ `ssh-ed25519` |
| `ssh ehimaya@<SERVER_IP>` | الدخول إلى الخادم | السطر `ehimaya@srv-ehimaya:~$` |
| `Test-NetConnection <SERVER_IP> -Port 22` | هل المنفذ 22 مفتوح | `TcpTestSucceeded : True` |

## المرحلة 1: Ubuntu

🐧 (على الجهاز الذي نزّلت عليه ISO)

```bash
sha256sum -c SHA256SUMS --ignore-missing      # ubuntu-24.04.x-live-server-amd64.iso: OK
```

🐧 (على الخادم بعد التثبيت)

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `lsb_release -d` | إصدار النظام | `Ubuntu 24.04.x LTS` |
| `lsblk -f` | الأقراص والمجموعات | `ubuntu-vg` على قرص النظام، `ehimaya-data` على قرص البيانات |
| `ip -4 addr` | عناوين الخادم | `<SERVER_IP>` على البطاقة |
| `nproc` و `free -g` و `df -h /` | المعالج والذاكرة والقرص | حسب §1 |

## المرحلة 2: تهيئة النظام (السكربت 01)

🐧

```bash
sudo apt update && sudo apt install -y git tmux
sudo mkdir -p /opt/ehimaya && sudo chown $USER: /opt/ehimaya
git clone https://github.com/mouhabouk/e-himaya.git /opt/ehimaya && cd /opt/ehimaya
tmux new -s install                                         # شاشة تبقى إن انقطع SSH
ADMIN_CIDR=<ADMIN_NET>,<VPN_NET> DATA_DIR=/data scripts/install/01-system-prepare.sh
sudo reboot
```

| الأمر (بعد الإقلاع) | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `findmnt /data` | قرص البيانات مركّب | `/dev/mapper/ehimaya--data-data` |
| `findmnt /var/lib/docker` | مجلد Docker على قرص البيانات | المصدر نفسه |
| `findmnt /var/lib/containerd` | مجلد containerd على قرص البيانات | المصدر نفسه |
| `sudo ufw status numbered` | قواعد الجدار الناري | `Status: active`، و 22 من `ADMIN_CIDR` فقط |
| `timedatectl` | الوقت | `System clock synchronized: yes`، المنطقة `Africa/Tunis` |
| `sysctl vm.max_map_count` | إعداد النواة لـ OpenSearch | `262144` |
| `tmux attach -t install` | العودة إلى الشاشة بعد انقطاع | الشاشة كما تُركت |
| `Ctrl+b` ثم `d` | الخروج من `tmux` دون إيقاف ما يجري | — |

## المرحلة 3: Docker (السكربت 02)

🐧

```bash
scripts/install/02-docker-install.sh
exit                                                        # ثم ssh من جديد (مجموعة docker)
```

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `docker version --format '{{.Server.Version}}'` | إصدار المحرك | 27 أو أحدث |
| `docker compose version` | إصدار Compose | 2.24 أو أحدث |
| `docker run --rm hello-world` | تجربة تشغيل حاوية | `Hello from Docker!` |
| `docker run --rm busybox:1.37 nslookup github.com` | هل تحلّ الحاويات الأسماء | عنوان IP |
| `docker info --format '{{.DockerRootDir}}'` | أين يحفظ Docker | `/var/lib/docker` (المربوط بـ `/data`) |
| `DOCKER_DNS=<AD_IP> scripts/install/02-docker-install.sh` | يضبط DNS الحاويات إن فشل `nslookup` | `daemon.json` محدّث |

## المرحلة 4: المستودع والإعداد والأسرار (السكربت 03)

🐧 مفتاح النشر (مستودع خاص):

```bash
ssh-keygen -t ed25519 -C "srv-ehimaya deploy" -f ~/.ssh/ehimaya_deploy -N ""
cat ~/.ssh/ehimaya_deploy.pub                               # يُلصق في GitHub ← Deploy keys (دون كتابة)
printf 'Host github.com\n  HostName github.com\n  User git\n  IdentityFile ~/.ssh/ehimaya_deploy\n  IdentitiesOnly yes\n' >> ~/.ssh/config
chmod 600 ~/.ssh/config
ssh -T git@github.com                                       # Hi ...! You've successfully authenticated
```

🐧 الإعداد:

```bash
cd /opt/ehimaya
WEATHER=open-meteo scripts/install/03-project-fetch.sh      # 25 سرًا جديدًا، Open-Meteo يجيب، لا قيمة مثال متبقية
```

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `ls -l .env` | صلاحية الملف | `-rw-------` |
| `grep -c 'change-me' .env` | قيم مثال متبقية | `0`، أو أسطر `_SIM_` فقط قبل النشر |
| `grep -E '^(FIELD\|CERT\|ANON)' .env` | الأسرار الثلاثة لنسخها إلى الخزنة | ثلاثة أسطر؛ ثم `clear` |
| `git log -1 --oneline` | الإصدار المجلوب | آخر دمج في `main` أو الوسم المعتمد |

## المرحلة 5: التشغيل الأساسي (السكربت 04)

🐧

```bash
scripts/install/04-stack-start.sh                           # داخل tmux؛ البناء الأول 10 إلى 30 دقيقة
```

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `$DC ps -a --format 'table {{.Service}}\t{{.Status}}'` | الحالة | `healthy`، والأحادية `Exited (0)` |
| `curl -sS -w '\nHTTP %{http_code}\n' http://127.0.0.1:8000/health/ready` | جاهزية الواجهة البرمجية | `HTTP 200` و `"status":"ok"` |
| `python3 infra/smoke/smoke_test.py` | اختبار الدخان | `smoke test passed` |
| `$DC logs --tail 40 migrate api db-roles 2>&1 \| grep -iE 'error\|fail\|fatal' \| tail -30` | أخطاء الإقلاع | لا شيء |
| `$DC exec postgres psql -U ehimaya -d ehimaya -c "select tracking_code, status from reports.report order by created_at desc limit 5;"` | البلاغ التجريبي في القاعدة | سطر من اختبار الدخان |

🪟 النفق لرؤية الخدمات قبل النشر (يبقى مفتوحا):

```powershell
ssh -L 8000:localhost:8000 -L 8080:localhost:8080 -L 8090:localhost:8090 -L 8025:localhost:8025 ehimaya@<SERVER_IP>
```

ثم في المتصفح: `localhost:8000/docs` (الواجهة البرمجية)، `localhost:8080/admin` (Keycloak)، `localhost:8090` (الإشعارات [SIM])،
`localhost:8025` (البريد التجريبي).

## المرحلة 6: الحسابات (السكربت 05)

🐧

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
# السلطة
GOUVERNORAT=61 ROLES=governor ADMIN_USER=governor.61 $s
ROLES=minister ADMIN_USER=minister $s
# الإسناد
GOUVERNORAT=61 ROLES=regional_account_admin ADMIN_USER=accounts.61 $s
GOUVERNORAT=61 ROLES=personnel_officer ADMIN_USER=personnel.61 $s
ROLES="security_admin ai_admin" ADMIN_USER=security $s
```

كل أمر يطبع كلمة مرور مؤقتة مرة واحدة. إعادته على حساب موجود تضيف الأدوار فقط.

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `RESET_PASSWORD=1 ADMIN_USER=<user> $s` | كلمة مرور مؤقتة جديدة لحساب موجود | `TEMP PASSWORD: ...` |
| `ROLES=<role> ADMIN_USER=<user> $s` | إضافة دور لحساب موجود | `✔ الأدوار مُسندة` |

🐧 `kcadm` يدويا (الاسم بحروف صغيرة):

```bash
KC="$DC exec -T keycloak /opt/keycloak/bin/kcadm.sh"
$KC config credentials --server http://localhost:8080 --realm master \
  --user "$(grep ^KEYCLOAK_ADMIN= .env | cut -d= -f2)" --password "$(grep ^KEYCLOAK_ADMIN_PASSWORD= .env | cut -d= -f2)"
$KC get users -r ehimaya-staff --fields username,enabled                       # قائمة الحسابات
$KC get-roles -r ehimaya-staff --uusername <user> --effective | grep '"name"'   # أدوار حساب
$KC add-roles -r ehimaya-staff --uusername <user> --rolename <role>             # إضافة دور
# اختياري: ليغلق Keycloak جلسة تُرك تبويبها مغلقا بعد مهلة الخمول
$KC add-roles -r ehimaya-staff --uusername service-account-ehimaya-account-admin --cclientid realm-management --rolename manage-realm
```

## المرحلة 7: الخدمات الاختيارية والبيانات (السكربتان 06 و 07)

🐧

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `scripts/install/06-optional-profiles.sh search` | OpenSearch وربطه بـ `api` وفهرسة المكتبة | `✔` |
| `scripts/install/06-optional-profiles.sh ai vision` | الذكاء الاصطناعي والرؤية (تنزيل النماذج أول مرة) | `✔`، و `AI_SERVICE_URL` و `VISION_SERVICE_URL` في `.env` |
| `scripts/install/06-optional-profiles.sh terrain` | نموذج التضاريس (مرة واحدة) | `✔` |
| `scripts/install/06-optional-profiles.sh routing` | التوجيه (بعد بصمة الخريطة في `.env`) | `✔` |
| `$DC logs -f ai-models` | متابعة تنزيل النماذج | ينتهي بنجاح التحقق من البصمة |
| `$DC exec api python -m app.modules.knowledge.cli status` | محرك البحث المستعمل | `"backend": "opensearch"` |
| `$DC exec api python -m app.modules.knowledge.cli backfill` | فهرسة مكتبة الأحداث | عدد الوثائق المفهرسة |
| `scripts/install/07-data-load.sh layers programmes` | الطبقات والبرامج الموسمية (يعدّ أولا دون كتابة) | العدد ثم التأكيد |
| `$DC cp ~/interventions/corrected api:/tmp/interventions` | نسخ ملفات التدخلات المصحَّحة إلى حاوية الخلفية (§9 «الاستراتيجيات») | لا رسالة |
| `$DC exec api python -m app.modules.snacr.cli load /tmp/interventions` | معاينة سجلّ التدخلات دون كتابة | لكل ملف: المنقول والوصول المقدَّر |
| `$DC exec api python -m app.modules.snacr.cli load /tmp/interventions --apply` | تحميل التدخلات حسب رقم التدخل | `loaded`: المضاف والمحيَّن لكل سنة |

## المرحلة 8: الأسماء (DNS)

🖥️ على خادم AD (بصفة المسؤول):

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `Get-DnsServerZone -Name onpc.himaya` | هل المنطقة موجودة | `ZoneType Primary` |
| `Get-DnsServerResourceRecord -ZoneName onpc.himaya -RRType A` | السجلات الخمسة | `api`، `dashboard`، `portal`، `auth`، `media` ← `<SERVER_IP>` |
| `Resolve-DnsName github.com -Server <NETWORK_DNS>` | هل الطريق إلى DNS الشبكة سليم | عنوان |
| `Set-DnsServerForwarder -IPAddress <NETWORK_DNS>` | يحيل الأسماء الخارجية | — |
| `Clear-DnsServerCache -Force` | يمسح الذاكرة المؤقتة بعد التغيير | — |
| `Resolve-DnsName github.com -Server 127.0.0.1` | خادم AD يحلّ الخارج | عنوان |

🐧 على الخادم:

```bash
nslookup api.onpc.himaya <AD_IP>                           # <SERVER_IP>
nslookup github.com <AD_IP>                                # أي عنوان
sudo cp /etc/netplan/*.yaml ~/                             # نسخة للرجوع
sudo nano /etc/netplan/*.yaml                              # nameservers: addresses: [<AD_IP>]، search: [onpc.himaya]
sudo netplan try                                           # Enter للتأكيد؛ يرجع وحده بعد 120 ثانية إن انقطع SSH
resolvectl status | grep -i 'dns servers'                  # <AD_IP>
getent hosts dashboard.onpc.himaya                         # <SERVER_IP>
sudo systemctl restart docker                              # الحاويات تأخذ DNS الجديد
```

## المرحلة 9: النشر في الإنتاج (السكربت 09)

🐧

```bash
nano .env                                                   # API_HOST ... MEDIA_HOST، CADDY_TLS=internal، TELEPHONY_EXTERNAL_HOST=<SERVER_IP>
BANNER=pilot scripts/install/09-production-deploy.sh        # حتى 7/7
```

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `$DC exec -T caddy cat /data/caddy/pki/authorities/local/root.crt > /tmp/caddy-root.crt` | يستخرج جذر شهادات Caddy (`internal`) | ملف `-----BEGIN CERTIFICATE-----` |
| `curl --cacert /tmp/caddy-root.crt -sS https://api.onpc.himaya/health/ready` | الجاهزية عبر HTTPS | `"status":"ok"` |
| `curl --cacert /tmp/caddy-root.crt -s -o /dev/null -w '%{http_code}\n' https://api.onpc.himaya/docs` | الوثائق مخفية | `404` |
| `curl --cacert /tmp/caddy-root.crt -s -o /dev/null -w '%{http_code}\n' https://api.onpc.himaya/metrics` | المقاييس مخفية من الخارج | `404` |
| `curl --cacert /tmp/caddy-root.crt -sI https://dashboard.onpc.himaya/ \| grep -iE 'strict-transport\|content-security'` | رأسا الأمان | سطران |
| `openssl s_client -connect api.onpc.himaya:443 -servername api.onpc.himaya </dev/null 2>/dev/null \| openssl x509 -noout -issuer -dates` | من أصدر الشهادة ومتى تنتهي | `Caddy Local Authority` وتاريخ مستقبلي |
| `sudo ufw status` | منافذ الإنتاج | 80، 443، 8189/udp، والهاتف من SBC فقط |

🐧 اختبار الدخان على العنوان العام:

```bash
SSL_CERT_FILE=/tmp/caddy-root.crt API_URL=https://api.onpc.himaya TUS_URL=https://api.onpc.himaya/api/v1/uploads/ \
  NOTIFY_SIM_URL= MEDIAMTX_HLS_URL= python3 infra/smoke/smoke_test.py          # smoke test passed
```

🐧 الخطوتان 6 و 7 وحدهما على نسخة قديمة من 09 (دون بناء):

```bash
git pull --ff-only && BANNER=pilot scripts/install/09-production-deploy.sh     # الطريق الموصى به: النسخة الحالية
```

## المرحلة 10: أجهزة المستعملين

🪟 بصفة المسؤول على كل حاسوب:

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `Resolve-DnsName dashboard.onpc.himaya` | هل يحلّ الحاسوب الاسم | `<SERVER_IP>` |
| `Get-DnsClientServerAddress -AddressFamily IPv4` | أي خادم DNS يسأل الحاسوب | `<AD_IP>` (لا الموجّه) |
| `Add-Content C:\Windows\System32\drivers\etc\hosts "<SERVER_IP> api.onpc.himaya dashboard.onpc.himaya portal.onpc.himaya auth.onpc.himaya media.onpc.himaya"` | الحل المؤقت لحاسوب واحد | — |
| `ipconfig /flushdns` | يمسح ذاكرة الأسماء في الحاسوب | `Successfully flushed` |
| `ping -n 1 dashboard.onpc.himaya` | الاسم يشير إلى الخادم | `[<SERVER_IP>]` |
| `Test-NetConnection dashboard.onpc.himaya -Port 443` | المنفذ مفتوح | `TcpTestSucceeded : True` |
| `scp ehimaya@<SERVER_IP>:/tmp/caddy-root.crt $env:USERPROFILE\Downloads\` | ينقل جذر الشهادات | الملف في التنزيلات |
| `Import-Certificate -FilePath $env:USERPROFILE\Downloads\caddy-root.crt -CertStoreLocation Cert:\LocalMachine\Root` | الثقة بالجذر | بصمة الشهادة |
| `Get-ChildItem Cert:\LocalMachine\Root \| Where-Object Subject -like '*Caddy*'` | هل الجذر مستورد | سطر `Caddy Local Authority` |

## المرحلة 11: المراقبة والسجلات (السكربت 10)

🐧

```bash
scripts/install/10-monitoring.sh
grep -q '^LOKI_URL=' .env || echo 'LOKI_URL=http://loki:3100' >> .env
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile monitoring --profile logs up -d
```

🐧 حالة أهداف Prometheus:

```bash
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile monitoring exec -T prometheus \
  wget -qO- http://localhost:9090/api/v1/targets | python3 -c 'import json,sys; [print(t["labels"]["job"], t["health"], t["lastError"][:80]) for t in json.load(sys.stdin)["data"]["activeTargets"]]'
```

النتيجة المنتظرة: كل سطر `up`.

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `ls -ln infra/monitoring/secrets/` | ملكية ملفات الأسرار | `65534 65534` و `-r--------` |
| `sudo chown 65534:65534 infra/monitoring/secrets/*` | يصلح الملكية | ثم الأهداف `up` بعد نصف دقيقة |
| `$DC --profile monitoring ps prometheus alertmanager backup-metrics` | خدمات المراقبة | `running` |
| `$DC --profile logs ps loki alloy` | خدمات السجلات | `running` |
| `$DC up -d api worker` | لتقرأ `api` و `worker` قيمة `LOKI_URL` | — |

## المرحلة 12: النسخ الاحتياطي (السكربت 11)

🐧

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `scripts/install/11-backup-check.sh check` | الإعداد وسجل النسخ في آخر 24 ساعة | نسخة الليلة مذكورة |
| `scripts/install/11-backup-check.sh drill` | تمرين الاستعادة | `DRILL PASSED` |
| `$DC logs --since 24h backup \| tail -20` | سجل خدمة النسخ | سطر النسخة القاعدية |
| `$DC exec postgres psql -U postgres -c "select archived_count, failed_count, last_archived_time from pg_stat_archiver;"` | أرشفة WAL | `failed_count` = 0، و `last_archived_time` حديث |

## المرحلة 13: تطبيقات الهاتف

البناء على GitHub (دون أوامر): Actions ← APK ← Run workflow، بالعناوين و `trust_user_ca`. البناء المحلي على جهاز به Flutter:

🐧 (جهاز البناء)

```bash
SMS_NUMBER=<SMS_NUMBER> scripts/install/13-build-apk.sh
```

على الهاتف عبر USB (أدوات Android Platform-Tools على الحاسوب):

🪟

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `adb devices` | هل الهاتف موصول | سطر `device` |
| `adb install -r app-citizen-release.apk` | يثبّت أو يحدّث التطبيق | `Success` |
| `adb push caddy-root.crt /sdcard/Download/` | ينقل جذر الشهادات إلى الهاتف | — |

## المرحلة 14: القنوات

🐧 بعد كل تعديل في `.env`:

```bash
$DC up -d api worker                                        # لا restart: لا يقرأ .env
$DC logs --tail 50 worker | grep -iE 'sms|fcm|smtp|telephony'
```

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `$DC exec telephony asterisk -rx 'pjsip show registrations'` | تسجيل خط SIP لدى المشغّل | `Registered` |
| `$DC exec telephony asterisk -rx 'pjsip show endpoints'` | الأطراف المعروفة | الخط والمشغّلون المتصلون |
| `$DC exec telephony asterisk -rx 'queue show operators'` | طابور المشغّلين | المشغّلون `Not in use` |

إعداد هاتف أندرويد بوابةً للرسائل (عرض): `docs/sms-phone-gateway.md`.

## المرحلة 15: التحقق النهائي (السكربت 16)

🐧

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `PROD=1 scripts/install/16-final-verify.sh` | كل فحوص القائمة النهائية، قراءة فقط | `✔` في كل سطر |
| `$DC exec postgres psql -U ehimaya -d ehimaya -c "select audit.verify_chain();"` | سلامة سجل التدقيق | فارغ (NULL) |

## المرحلة 16: التشغيل اليومي والتحيين

🐧

| الأمر | ما يفعله | النتيجة المنتظرة |
|---|---|---|
| `git pull --ff-only` | يجلب ما دُمج في `main` (يرفض إن وُجد تعديل محلي) | `Fast-forward` أو `Already up to date` |
| `$DC up -d --build` | يبني ويشغّل؛ `migrate` يطبّق الترحيلات قبل `api` | — |
| `REF=v1.x.y scripts/install/12-upgrade.sh` | ترقية خادم الإنتاج إلى وسم معتمد | `✔` |
| `scripts/install/12-upgrade.sh rollback` | الرجوع إلى الإصدار السابق | `✔` |
| `scripts/deploy.sh vX.Y.Z` | النشر بإصدار موقّع (`docs/cicd.md`) | — |
| `scripts/install/17-sim-badge.sh` | رفع وسم [SIM] عند دخول المعطيات الحقيقية | حسب `docs/guides/sim-badge.md` |
| `df -h /data` | المساحة الباقية | أقل من 80 % |
| `docker system df` | ما تشغله الصور والأحجام | — |
| `docker image prune -f` | يحذف الصور غير المستعملة (لا الأحجام) | المساحة المحرّرة |
| `scripts/install/19-image-mirror.sh setup` | المرآة المحلية `ehimaya-mirror` على `127.0.0.1:5000` و `registry-mirrors` في Docker (§13.5) | `✔ Docker يسحب صور Docker Hub عبر المرآة` |
| `scripts/install/19-image-mirror.sh warm` | يملأ المرآة بكل صورة مثبّتة في `infra/compose*.yml`، بعد كل تحيين يغيّر صورة | `N images, 0 missing` |
| `scripts/install/19-image-mirror.sh check` | يتحقق دون إنترنت أن كل صورة في المرآة (الحالة 19.3.7) | `N images, 0 missing` |

## المرحلة 17: نقل المنظومة إلى خادم آخر (§13.4)

🐧 على الخادم القديم:

```bash
C="docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile ai --profile vision"
mkdir -p ~/ehimaya-move && OUT=~/ehimaya-move
git bundle create $OUT/ehimaya.bundle --all
cp .env $OUT/ && chmod 600 $OUT/.env
$C stop
for v in pgdata s3data aimodels ollamadata visionmodels; do
  docker run --rm -v ehimaya_$v:/v:ro -v $OUT:/out alpine:3.20 tar czf /out/$v.tgz -C /v .
done
$C start
```

🐧 على الخادم الجديد (بعد المراحل 1 إلى 3):

```bash
git clone ~/ehimaya-move/ehimaya.bundle /opt/ehimaya && cd /opt/ehimaya
cp ~/ehimaya-move/.env . && chmod 600 .env
for v in pgdata s3data aimodels ollamadata visionmodels; do
  docker volume create ehimaya_$v
  docker run --rm -v ehimaya_$v:/v -v ~/ehimaya-move:/in:ro alpine:3.20 tar xzf /in/$v.tgz -C /v
done
docker compose --env-file .env -f infra/compose.yml -f infra/compose.prod.yml --profile ai --profile vision up -d --wait
```

## المرحلة 18: أجهزة أخرى: خادم GPU وجهاز المطوّر

| الأمر | أين | ما يفعله | النتيجة المنتظرة |
|---|---|---|---|
| `scripts/install/08-gpu-server.sh` | 🐧 خادم GPU (مرتين: قبل إعادة التشغيل وبعدها) | مشغّل NVIDIA و Container Toolkit والذكاء الاصطناعي على GPU (§10) | `nvidia-smi` يُظهر البطاقة |
| `scripts/install/14-dev-tools.sh all` | 🐧 جهاز المطوّر أو البناء فقط، لا الخادم | Python و uv، و Node.js 22، و Flutter و Java (§15) | الأدوات بإصداراتها |
| `scripts/install/15-quality-checks.sh ci` | 🐧 جهاز المطوّر، قبل كل إصدار | كل مهام CI محليا (§16) | دون فشل |
| `ADMIN_NET=<ADMIN_NET> scripts/install/15-quality-checks.sh harden` | 🐧 الخادم، قبل كل إصدار | فحص تحصين الخادم | دون بند مانع |

## المرحلة 19: الفتح على الإنترنت عبر DMZ (السكربت 18، §20)

| الأمر | أين | ما يفعله | النتيجة المنتظرة |
|---|---|---|---|
| `DMZ_PROXY_IP=<DMZ_HOST> ADMIN_CIDR=<ADMIN_NET> scripts/install/18-dmz-edge.sh inner` | 🐧 الخادم الداخلي | يثق بخادم DMZ في `X-Forwarded-For`، يحصر إدارة Keycloak في شبكة الإدارة، `CADDY_TLS=internal`، ويصدّر جذر Caddy (§20.4.1) | 4 خطوات ✔ و `/tmp/caddy-root.crt` |
| `scp <مستخدم>@<INNER_IP>:/tmp/caddy-root.crt .` ثم `scp caddy-root.crt <مستخدم>@<DMZ_HOST>:/opt/ehimaya/infra/dmz/inner-root.crt` | 🪟 جهاز الإدارة | ينقل الجذر (§20.4.3) | الملف على خادم DMZ |
| `cp infra/dmz/.env.example infra/dmz/.env && nano infra/dmz/.env` | 🐧 خادم DMZ | الأسماء الخمسة، `INNER_IP`، `CADDY_TLS`، `WAF_MODE` (§20.4.2) | لا سر فيه |
| `DMZ_IF=<واجهة> scripts/install/18-dmz-edge.sh edge` | 🐧 خادم DMZ | يفحص الطريق إلى الداخل، يثبّت حفظ السجلات، يبني البوابة ويشغّلها ويفحصها (§20.4.4) | `✔ كل الفحوص ناجحة` |
| `WEBRTC_RELAY=1 DMZ_IF=<واجهة> scripts/install/18-dmz-edge.sh edge` | 🐧 خادم DMZ | مرحّل الفيديو المباشر UDP 8189 (§20.7) | `✔ UDP 8189 ← ...` |
| `DMZ_IF=<واجهة> ADMIN_CIDR=<ADMIN_NET> scripts/install/18-dmz-edge.sh ids` | 🐧 خادم DMZ | Suricata 7 بقواعد ET Open وقواعد المنظومة، تحديث يومي (§20.6) | `✔ Suricata يعمل` |
| `scripts/install/18-dmz-edge.sh check` | 🐧 خادم DMZ | كل الفحوص، قراءة فقط (§20.9.1) | كل الأسطر ✔ |
| `sudo nft -c -f infra/dmz/nftables/inner-fw.nft` | 🐧 جدار Linux | فحص صياغة قواعد الجدار دون تطبيقها (§20.3.3) | لا ناتج |
| `sudo journalctl -k -g 'ehimaya-' --since -10min` | 🐧 جدار Linux | ما منعه الجداران؛ `ehimaya-DMZ-LATERAL` = حادث | لا سطر LATERAL |
| `sudo jq -r '.messages[]? \| "\(.data.id) \(.data.msg)"' /var/log/ehimaya-dmz/coraza/audit.log \| sort \| uniq -c \| sort -rn \| head` | 🐧 خادم DMZ | أكثر قواعد WAF تسجيلا (أسبوع الرصد، §20.5.3) | ماسحات الإنترنت، لا مسارات المنظومة |
| `docker compose --env-file infra/dmz/.env -f infra/dmz/compose.dmz.yml up -d --force-recreate` | 🐧 خادم DMZ | يطبّق تغيير `WAF_MODE` أو استثناء | `Healthy` |
| `sudo jq -r 'select(.event_type=="alert") \| .alert.signature' /var/log/suricata/eve.json \| sort \| uniq -c \| sort -rn \| head` | 🐧 خادم DMZ | ملخص تنبيهات Suricata (§20.6.3) | لا 9900001 ولا 9900003 |
| `nmap -Pn -p 1-10000 <PUBLIC_IP>` | 🪟 حاسوب على 4G (لا على شبكة الديوان) | المنافذ المفتوحة من الإنترنت (§20.9.2) | 80 و 443 وحدهما |
| `curl -sS -o /dev/null -w '%{http_code}\n' https://<AUTH_HOST>/admin/master/console/` | 🪟 حاسوب على 4G (لا على شبكة الديوان) | إدارة Keycloak لا تُفتح من الإنترنت | `403` |
| `curl -sS -o /dev/null -w '%{http_code}\n' https://<GRAFANA_HOST>/login` | 🪟 حاسوب على 4G (لا على شبكة الديوان) | Grafana لا يُفتح من الإنترنت (داخلي فقط، §11.6.1) | لا جواب أو `000` (الاسم ليس على البوابة) |

## ملحق: السكربتات المرقّمة

يُولَّد هذا الجدول عند كل بناء للأدلة من رأس كل سكربت في `scripts/install/` (سطر «الاستعمال»)، فهو مطابق للسكربتات.

<!-- generated:scripts -->
