"""The axes of the system in the administrator's hands (Yamen 2026-11-15/16: «كل محور أو فكرة يمكن لمدير النظام أن
يكشفها أو يحجبها»; docs/phase-ax/design-ax.md).

Every idea delivered in the request tracker (``scripts/tracking/requests.py``) is one axis here: its pages, tabs and
buttons in the catalogue, the background loops it runs, the map layers it draws. Its feature key is ``idea.<key>``:

* hidden for a role or an account, its screens close for them only (the chain of every feature it holds reaches it);
* hidden for everyone («موقوف للجميع»), the whole axis stops: its screens everywhere, its map layers, its loops
  (``gated`` in app/main.py), its notifications and its share of the decision engine (``service.off``). Its saved data
  stays, and everything comes back when it is shown again.

What never stops is listed in ``CORE`` with its reason (the security ceiling, 2026-10-28), and what is not a function of
the platform (documents, decks, the design system) in ``NOT_FEATURE``. ``tests/test_ideas.py`` keeps the three lists
whole: every delivered row of the tracker, every page of the catalogue and every background loop is in one of them.
"""

from dataclasses import dataclass

from app.modules.features.catalogue import Names

IDEA_PREFIX = "idea."


@dataclass(frozen=True)
class Idea:
    key: str
    names: Names
    # The rows of the request tracker it delivers (scripts/tracking/requests.py), and merged pull requests.
    codes: tuple[str, ...]
    # The group of the tracker it is filed under.
    group: str
    # Catalogue keys (pages, tabs, buttons) it holds; a key belongs to one idea at most.
    features: tuple[str, ...]
    # Names of the background loops it runs (``WORKER_LOOPS`` in app/main.py).
    loops: tuple[str, ...] = ()
    # Layers of the interactive map it draws (their toggles in apps/dashboard/src/pages/MapPage.tsx).
    layers: tuple[str, ...] = ()
    # What else stops with it, shown before the administrator stops it for everyone (ar, fr, en).
    also: tuple[Names, ...] = ()


def _n(ar: str, fr: str, en: str) -> Names:
    return (ar, fr, en)


IDEAS: tuple[Idea, ...] = (
    # ---------------------------------------------------------------- monitoring (Grafana, Yamen 2026-12-07)
    Idea(
        "grafana",
        _n("لوحات المراقبة Grafana", "Tableaux de supervision Grafana", "Grafana monitoring dashboards"),
        ("GRAF",),
        "gov",
        ("system_logs.grafana", "command.grafana", "map.room_grafana", "grafana"),
        loops=("statistics",),
        also=(
            _n("الدخول إلى Grafana نفسه", "La connexion à Grafana", "Signing in to Grafana itself"),
            _n(
                "حوصلة اللجنتين الجهوية والوطنية حسب مستوى الأزمة",
                "Synthèse des comités régional et national selon le niveau de crise",
                "Regional and national committees' summary by crisis level",
            ),
            _n("حالة الطقس في Grafana", "La météo dans Grafana", "Weather in Grafana"),
        ),
    ),
    # ---------------------------------------------------------------- the open ideas wave (os)
    Idea(
        "call_cards",
        _n("بطاقات الاستقبال الموجّهة", "Fiches d'appel guidées", "Guided call-taking cards"),
        ("OS2", "OS2-F"),
        "os",
        ("call_cards", "field_missions.call_card"),
        also=(_n("مربّعات نوع الحادثة في إدخال البلاغ", "Tuiles à la saisie", "Incident tiles at entry"),),
    ),
    Idea(
        "address_warnings",
        _n("تحذيرات العناوين الخطرة", "Alertes d'adresses dangereuses", "Dangerous address warnings"),
        ("OS8",),
        "os",
        ("address_warnings", "field_missions.address_warnings"),
        loops=("address-warning-reminders",),
        layers=("aw",),
        also=(
            _n("لوحة التحذيرات في صفحة الحادثة", "Panneau dans la page de l'incident", "Panel on the incident page"),
            _n("تذكير المراجعة المنبثق", "Rappel de révision", "Review reminder"),
        ),
    ),
    Idea(
        "report_life",
        _n("حياة البلاغ", "Vie du signalement", "Life of a report"),
        ("OS25",),
        "os",
        ("incidents.life", "incidents.life_screen", "incidents.life_export", "field_missions.report_life"),
        also=(
            _n(
                "خط البلاغ في صفحة الحادثة وقائمة الحوادث",
                "Ligne de l'incident et de la liste",
                "Incident and list line",
            ),
            _n("خط البلاغ على الشاشة الكبرى", "Ligne sur le grand écran", "Line on the large screen"),
            _n("حياة البلاغ في بطاقة المهمة", "Vie du signalement dans la mission", "Life in the mission card"),
        ),
    ),
    Idea(
        "fleet",
        _n("الأسطول والتغطية الحية وإعادة التمركز", "Flotte, couverture et repositionnement", "Fleet, coverage, moves"),
        ("OS3",),
        "os",
        ("fleet", "coverage", "map.vehicles", "field_missions.reposition"),
    ),
    Idea(
        "shift_exchange",
        _n(
            "تبادل المناوبات والشواغر وتأكيد الحضور",
            "Échanges de gardes, gardes ouvertes, présence",
            "Shift swaps, open shifts, attendance",
        ),
        ("OS4",),
        "os",
        ("schedule_exchange", "field_roster", "field_attendance"),
        loops=("shift-exchange",),
    ),
    Idea(
        "incident_sites",
        _n(
            "سجل مواقع الحوادث الفعلية والتعداد العام",
            "Lieux réels des interventions et décompte",
            "Actual incident locations and count",
        ),
        ("IL1",),
        "map",
        (
            "analytics.sites",
            "analytics.sites_export",
            "analytics.sites_suggest",
            "analytics.compare",
            "analytics.compare_export",
        ),
        layers=("sites",),
        also=(
            _n(
                "تسجيل الموقع عند «وصلت لمكان الحادث»",
                "Enregistrement du lieu à l'arrivée",
                "Location recorded on arrival",
            ),
            _n("مقترحات العناوين الخطرة", "Propositions d'adresses dangereuses", "Dangerous address proposals"),
        ),
    ),
    Idea(
        "centre_screen",
        _n("شاشة المركز الكبيرة", "Grand écran du centre", "Large centre screen"),
        ("OS17",),
        "os",
        (
            "fleet.screens",
            "fleet.screens_pair",
            "fleet.screens_settings",
            "fleet.screens_items",
            "fleet.screens_kinds",
            "fleet.screens_display",
        ),
        also=(
            _n(
                "الشاشات المربوطة تعرض «الشاشة موقوفة»",
                "Les écrans associés affichent « écran arrêté »",
                "Paired screens show “screen stopped”",
            ),
            _n("إعلان «خروج» على الشاشات", "Annonce « départ » sur les écrans", "“Dispatch” banner on screens"),
        ),
    ),
    Idea(
        "auditor",
        _n("نافذة المدقق", "Fenêtre de l'auditeur", "Auditor's window"),
        ("AU1",),
        "gov",
        (
            "auditor",
            "auditor.changes",
            "auditor.accounts",
            "auditor.permissions",
            "auditor.readiness",
            "auditor.log",
            "auditor.notes",
            "auditor.notes_send",
            "auditor.export",
            "dispatches.auditor_notes",
        ),
        also=(
            _n(
                "ملاحظات المدقق في «المراسلات» وتأكيد فتحها",
                "Notes de l'auditeur dans les courriers et accusés d'ouverture",
                "Auditor's notes in the dispatches and their receipts",
            ),
        ),
    ),
    Idea(
        "data_sync",
        _n("مزامنة البيانات في كل المنظومة", "Synchronisation des données", "Data sync across the platform"),
        ("SY1",),
        "map",
        ("data_sync", "data_sync.monitor", "data_sync.history", "data_sync_app", "data_sync_public"),
        loops=("data-sync",),
        also=(
            _n(
                "التحيين الدوري للتطبيقات والبوابة",
                "Rafraîchissement périodique des apps",
                "Periodic refresh of the apps",
            ),
            _n(
                "نبضة «حُيّنت الآن» على الخريطة",
                "Pulsation « mis à jour » sur la carte",
                "«Updated now» pulse on the map",
            ),
            _n(
                "كل جدول جديد يُزامَن آليًّا إلا ما استُثني بسبب",
                "Toute nouvelle table synchronisée d'office, sauf exception motivée",
                "Every new table synced by default, unless left out with a reason",
            ),
        ),
    ),
    Idea(
        "field_survey",
        _n("المسح الميداني لطبقات الخريطة", "Relevé de terrain des couches", "Field survey of map layers"),
        ("FS1",),
        "map",
        ("field_survey", "field_survey_app"),
    ),
    Idea(
        "consumables",
        _n(
            "المستهلكات وصلاحيتها وعداد الوسيلة",
            "Consommables, péremption et compteur",
            "Consumables, expiry, odometer",
        ),
        ("OS6",),
        "os",
        ("consumables", "field_kit"),
        also=(
            _n(
                "احتساب استهلاك المحروقات وكلفته لكل تدخل ووحدة",
                "Carburant et coût par intervention et par unité",
                "Fuel and its cost by intervention and unit",
            ),
        ),
    ),
    Idea(
        "par",
        _n("نداء الحضور في منطقة الخطر", "Appel nominal en zone de danger", "Roll call in danger zones"),
        ("OS7", "إ17"),
        "os",
        ("par", "field_par", "map.par"),
    ),
    Idea(
        "exposure",
        _n("السكان والمنشآت المعرّضون", "Population et sites exposés", "People and places exposed"),
        ("OS14",),
        "os",
        ("axes.exposure_view", "axes.exposure"),
        layers=("exposure",),
        also=(
            _n("سطر المعرّضين في نافذة القرار", "Ligne de la fenêtre de décision", "Line in the decision window"),
            _n("إعادة الحساب عند تعديل حدود المحور", "Recalcul quand la zone change", "Recompute on a new area"),
        ),
    ),
    Idea(
        "unit_log",
        _n("سجل نشاط الوحدة (ICS-214)", "Journal d'activité de l'unité (ICS-214)", "Unit activity log (ICS-214)"),
        ("OS12",),
        "os",
        ("incidents.unit_log", "incidents.unit_log_remind", "axes.unit_logs", "field_unit_log"),
        loops=("unit-log-reminders",),
        also=(
            _n("الملف المجمّع لمحور الأزمة", "Dossier de l'axe de crise", "The crisis axis file"),
            _n("تذكير القائد بعد نهاية المهمة", "Rappel au chef après la mission", "Leader reminder after the mission"),
        ),
    ),
    Idea(
        "securings",
        _n(
            "التأمينات: الحضور الوقائي والعمليات البيضاء والندوات والتظاهرات الكبرى",
            "Sécurisations : présence préventive, exercices, séances, grands événements",
            "Securings: preventive presence, drills, seminars, large events",
        ),
        ("OS21",),
        "os",
        ("securings", "map.securings", "orgs.securings", "field_securings"),
        loops=("securings-watch",),
        layers=("securings",),
        also=(
            _n("تبويب المؤسسة «العمليات البيضاء والتأمينات»", "Onglet de l'établissement", "The institution's tab"),
            _n("طبقة التأمينات في الخريطة", "Couche de la carte", "The map layer"),
            _n(
                "سجل القائد وتقرير المهمة في تطبيق التدخل الميداني",
                "Journal et rapport du chef",
                "Commander's log and report",
            ),
            _n(
                "إنذار العتبة ونمط الإصابات الجماعية",
                "Alertes de seuil et d'afflux",
                "Threshold and mass-casualty alerts",
            ),
        ),
    ),
    Idea(
        "hospital_capacity",
        _n(
            "طاقة المستشفيات والملاجئ والأزمة الصحية",
            "Capacité hospitalière, hébergement et crise sanitaire",
            "Hospital capacity, shelters and health crisis",
        ),
        ("OS5",),
        "os",
        (
            "orgs.hospitals",
            "orgs.hospitals_decide",
            "orgs.hospitals_lists",
            "orgs.hospitals_proposals",
            "portal_hospitals",
            "axes.capacity",
            "axes.capacity_activate",
            "axes.capacity_transport",
            "map.hospital_capacity",
            "field_missions.hospital_ranking",
            "field_missions.hospital_choice",
        ),
        loops=("hospital-capacity-reminders",),
        layers=("hospital-capacity",),
        also=(
            _n(
                "فضاء المستشفيات في البوابة والتطبيق",
                "L'espace des hôpitaux du portail",
                "The portal's hospitals space",
            ),
            _n("ترتيب «الأنسب» في شاشة النقل", "Le classement de l'écran de transport", "The transport screen ranking"),
            _n("تذكير المستشفيات بالتحيين", "Rappels de mise à jour", "Update reminders"),
        ),
    ),
    Idea(
        "tracking",
        _n("ربط تتبع الآليات مع Traccar", "Suivi des véhicules par Traccar", "Vehicle tracking with Traccar"),
        ("OS11",),
        "os",
        ("tracking",),
        loops=("tracking-traccar",),
        layers=("oil",),
        also=(
            _n(
                "مواقع GPS في طبقة الآليات (يبقى موقع تطبيق التدخل الميداني)",
                "Positions GPS sur la couche des engins (le téléphone reste)",
                "GPS positions on the vehicles layer (the phone stays)",
            ),
            _n("عدّاد المهمة من جهاز التتبع", "Compteur de mission par le traceur", "Mission odometer from the tracker"),
            _n("استقبال المواقع في وضع الدفع", "Réception en mode poussé", "Positions received in push mode"),
            _n(
                "عدّاد الوسائل وتصحيحه", "Compteur des véhicules et sa correction", "Vehicle odometer and its correction"
            ),
            _n("تذكيرات تغيير الزيوت", "Rappels de vidange", "Oil change reminders"),
            _n("جذاذات الوقود والتزوّد", "Bons de carburant et pleins", "Fuel vouchers and refuels"),
            _n("تكاليف الوسائل وورقتا المحاسبة", "Coûts des véhicules", "Vehicle costs and the accounting sheets"),
            _n(
                "شهر الوقود: الميزانية وبطاقة Agilis والمقابلة بين المكتوب وGPS والاعتماد",
                "Mois carburant : budget, Agilis, rapprochement compteur et GPS",
                "Fuel month: budget, Agilis card, odometer and GPS reconciliation",
            ),
            _n("الوقود حسب الوحدة والتدخل", "Carburant par unité et intervention", "Fuel by unit and intervention"),
            _n(
                "بطاقات Agilis: رصيد البطاقة الأساسية وبطاقة كل وسيلة شهريًا وسنويًا",
                "Cartes Agilis : soldes de la carte principale et des véhicules",
                "Agilis cards: main and vehicle card balances by month and year",
            ),
            _n("قطع الغيار بأسمائها عند كل إصلاح", "Pièces de rechange par réparation", "Spare parts of each repair"),
        ),
    ),
    Idea(
        "stops",
        _n("التوقفات خارج الثكنات", "Arrêts hors casernes", "Stops outside the stations"),
        ("OS11-S",),
        "os",
        (
            "tracking.stops",
            "tracking.stops_review",
            "tracking.stop_sites_add",
            "tracking.stop_sites_edit",
            "tracking.stop_sites_archive",
            "tracking.stops_settings",
            "tracking.stops_window",
        ),
        loops=("tracking-stops",),
        layers=("stops",),
        also=(
            _n(
                "تنبيه «تدخل غير مسجّل محتمل» في نافذة القرار",
                "Alerte d'intervention non enregistrée possible",
                "Possible unrecorded intervention alert",
            ),
            _n("القراءة اليومية لمسارات Traccar", "Lecture quotidienne des trajets", "Daily reading of the paths"),
        ),
    ),
    Idea(
        "field_drawing",
        _n("خريطة التدخل الميدانية المشتركة", "Carte d'intervention partagée", "Shared intervention field map"),
        ("OS26",),
        "os",
        ("field_drawing", "field_missions.field_drawing", "map.field_drawings"),
        layers=("field-drawings",),
        also=(
            _n(
                "تنبيه دخول منطقة ساخنة دون نداء الحضور",
                "Alerte d'entrée en zone chaude sans appel nominal",
                "Hot-zone entry alert without roll call",
            ),
            _n("الخريطة على الشاشة الكبيرة", "La carte sur le grand écran", "The map on the big screen"),
            _n("ملحق الخريطة في تقرير التدخل", "L'annexe de la carte au rapport", "The map annex of the report"),
        ),
    ),
    Idea(
        "training",
        _n("التكوين المستمر للأعوان", "Formation continue des agents", "Continuous training of the agents"),
        ("OS16",),
        "os",
        ("training", "field_training"),
        loops=("training-watch",),
        also=(
            _n("قسم التكوين في ملف العون", "Formation dans le dossier de l'agent", "Training in the agent's file"),
            _n("رفع فيديوهات التكوين وملفاته", "Téléversement des médias de formation", "Upload of training media"),
        ),
    ),
    Idea(
        "buildings",
        _n("التقييم السريع لأضرار المباني", "Évaluation rapide des bâtiments", "Rapid building damage assessment"),
        ("OS15",),
        "os",
        ("axes.buildings_view", "axes.buildings", "field_buildings"),
        also=(
            _n("طبقة المباني في خريطة الكوارث", "Couche de la carte des catastrophes", "Layer of the disasters map"),
            _n("سطر المباني في نافذة القرار", "Ligne de la fenêtre de décision", "Line in the decision window"),
            _n(
                "مساعدات القاعة: أولوية الزيارة، التقدير، الجودة، الموجز",
                "Aides : ordre de visite, estimation, qualité, synthèse",
                "Helpers: visit order, estimate, quality, brief",
            ),
        ),
    ),
    Idea(
        "liaison",
        _n("إبلاغ الجهات ونظام الاتصال", "Information des partenaires et liaison", "Partner bodies and liaison"),
        ("OS20", "OS20-E", "X3"),
        "os",
        ("liaison",),
        also=(_n("لوحة الجهات في صفحة الحادثة", "Panneau des partenaires", "Partners panel of an incident"),),
    ),
    Idea(
        "liaison_exchange",
        _n(
            "الربط الآلي مع الجهات الشريكة",
            "Lien automatique avec les organismes partenaires",
            "Automatic link with the partner bodies",
        ),
        ("OS20-1",),
        "os",
        ("liaison.share", "liaison.inbox", "liaison.inbox_decide", "liaison.exchange_log", "liaison.agreements"),
        loops=("liaison-exchange",),
        also=(
            _n(
                "كل الجهات تُقرأ «هاتف فقط» والاتصال الهاتفي يبقى كما هو",
                "Tous les organismes repassent au téléphone",
                "Every body reads as phone only; the phone flow stays",
            ),
            _n(
                "نداءات منظومات الجهات تُرفض (503)", "Appels des organismes refusés (503)", "Bodies' calls refused (503)"
            ),
        ),
    ),
    Idea(
        "cap",
        _n("تصدير التنبيهات بمعيار CAP 1.2", "Export des alertes CAP 1.2", "CAP 1.2 alert export"),
        ("OS1", "#226"),
        "os",
        ("notifications.cap",),
        also=(
            _n("صياغة رسائل CAP عند نشر التنبيه", "Rédaction CAP à la publication", "CAP drafting on publication"),
            _n("التغذية العامة ومفاتيح الشركاء", "Flux public et clés des partenaires", "Public feed and partner keys"),
        ),
    ),
    Idea(
        "fire_readiness",
        _n("مستوى التأهب اليومي للحرائق", "Niveau quotidien de préparation feux", "Daily fire readiness level"),
        ("OS13", "#227"),
        "os",
        ("fire_readiness",),
        layers=("readiness",),
        also=(_n("الحساب اليومي وأثره في أولوية البلاغ", "Calcul quotidien et priorité", "Daily levels and priority"),),
    ),
    Idea(
        "forecast_sources",
        _n("مصادر التنبؤ الإضافية (GloFAS وSPI)", "Prévisions GloFAS et SPI", "Extra forecasts (GloFAS, SPI)"),
        ("OS23",),
        "os",
        (
            "forecast_sources",
            "forecast_sources.spi",
            "forecast_sources.add",
            "forecast_sources.edit",
            "forecast_sources.key",
        ),
        loops=("forecast-sources",),
        layers=("glofas", "spi"),
        also=(
            _n("سطر الوادي في تقدير الفيضان", "Oued dans l'avis de crue", "River line of the flood advisory"),
            _n("مدخل الجفاف في التأهب للحرائق", "Sécheresse et préparation feux", "Drought input of fire readiness"),
            _n("اقتراحات تنبيه الأودية وأولوية بلاغ الفيضان", "Alertes oueds, priorité", "River alerts, priority"),
        ),
    ),
    Idea(
        "inspections",
        _n("التفقّدات المبرمجة", "Inspections programmées", "Scheduled inspections"),
        ("I1", "I2", "I3", "I4"),
        "os",
        ("inspections", "inspection_results", "inspection_admin", "map.inspections"),
    ),
    Idea(
        "softphone",
        _n("الهاتف البرمجي والبلاغ من المكالمة", "Téléphonie et signalement d'un appel", "Softphone and call reports"),
        ("CALL",),
        "os",
        ("calls",),
    ),
    Idea(
        "staff_idle_timeout",
        _n("مهلة الخمول قبل الخروج الآلي", "Délai d'inactivité des sessions", "Staff session idle timeout"),
        ("IDLE",),
        "os",
        ("settings.idle_timeout",),
        also=(
            _n(
                "تبقى المهلة سارية بآخر قيمة محفوظة (حدّ أمني)",
                "Le délai reste appliqué à sa dernière valeur (plancher de sécurité)",
                "The timeout keeps applying at its last value (a security floor)",
            ),
        ),
    ),
    Idea(
        "staff_second_factor_codes",
        _n(
            "التحقق الثنائي برمز عبر البريد أو SMS",
            "Double facteur par code e-mail ou SMS",
            "Second factor by an e-mail or SMS code",
        ),
        ("MFA-CODE",),
        "os",
        ("sign_in", "sign_in.email_code", "sign_in.sms_code"),
        also=(
            _n(
                "يبقى تطبيق المصادقة مفعّلًا للجميع (حدّ أمني)؛ عضو بلا تطبيق لا يدخل إلا بطريقة مكشوفة له",
                "L'application d'authentification reste pour tous (plancher de sécurité) ; un membre sans "
                "application ne se connecte que par un moyen ouvert",
                "The authenticator app stays for everyone (a security floor); a member without the app signs in "
                "only by a way left open",
            ),
        ),
    ),
    Idea(
        "call_transcription",
        _n("تفريغ المكالمات", "Transcription des appels", "Call transcription"),
        ("CALL2",),
        "os",
        ("calls.transcript", "calls.transcript_edit", "calls.transcript_approve", "calls.line"),
        loops=("call-transcripts",),
    ),
    # ---------------------------------------------------------------- map, crisis and decision (map)
    Idea(
        "coastal",
        _n("السلامة الساحلية", "Sécurité du littoral", "Coastal safety"),
        ("L1b",),
        "map",
        ("coastal", "citizen_beaches"),
        loops=("coastal",),
        layers=("coastal",),
        also=(_n("تنبيه الشواطئ بمعيار CAP", "Alerte CAP des plages", "CAP beach alerts"),),
    ),
    Idea(
        "programmes",
        _n("البرامج الموسمية", "Programmes saisonniers", "Seasonal programmes"),
        ("L2",),
        "map",
        ("programmes",),
        loops=("programmes",),
    ),
    Idea(
        "crisis",
        _n("محور الكارثة والأزمة واللجان", "Axe de crise, catastrophes, comités", "Crisis axes and committees"),
        ("L3", "N"),
        "map",
        ("disasters", "axes", "command", "committee"),
        loops=("crisis",),
        layers=("crisis",),
    ),
    Idea(
        "register",
        _n("سجل المخططات والتوجيهات والمراسلات", "Registre, directives et courriers", "Register and dispatches"),
        ("L3b",),
        "map",
        ("register", "dispatches"),
        loops=("register",),
    ),
    Idea(
        "plans",
        _n("مخططات التدخل ومهامها", "Plans d'intervention et tâches", "Intervention plans and tasks"),
        ("PL",),
        "map",
        ("plans", "axes.checklist", "axes.checklist_follow"),
        loops=("plan-checklist",),
    ),
    Idea(
        "map_satellite",
        _n("الخريطة بالساتيليت", "Fond satellite des cartes", "Satellite map background"),
        ("R-S", "MC1"),
        "map",
        ("map.satellite", "app_map_satellite", "portal_map_satellite"),
        also=(
            _n(
                "بطاقة الخلفية في كل الخرائط (اللوحة، البوابة، التطبيقان، الشاشة المركزية)",
                "La vignette de fond sur toutes les cartes",
                "The background chip on every map",
            ),
            _n("العرض الهجين بأسماء الأماكن", "La vue hybride", "The hybrid view"),
        ),
    ),
    Idea(
        "schedule",
        _n("البرمجة اليومية والأسبوعية والشهرية", "Programmation", "Scheduling"),
        ("PL",),
        "map",
        ("schedule",),
    ),
    Idea(
        "window",
        _n("نافذة أصحاب القرار", "Fenêtre des décideurs", "Decision makers' window"),
        ("L4",),
        "map",
        ("window",),
    ),
    Idea(
        "inventory",
        _n("سجل الموارد ونقل الأعوان", "Registre des ressources", "Resource register"),
        ("R1-R2", "R3-R4"),
        "map",
        ("inventory",),
    ),
    Idea(
        "drill",
        _n("العملية البيضاء", "Exercice à blanc", "Dry run"),
        ("L5",),
        "map",
        ("drill",),
    ),
    Idea(
        "sensors",
        _n("الحساسات [SIM]", "Capteurs [SIM]", "Sensors [SIM]"),
        ("L5",),
        "map",
        ("sensors",),
        layers=("sensors",),
        # Report 19 (ب6): a sensor or a tower fallen silent is told to its room.
        loops=("device-silence",),
    ),
    Idea(
        "towers",
        _n("أبراج المراقبة [SIM]", "Tours de guet [SIM]", "Watch towers [SIM]"),
        ("L5",),
        "map",
        ("towers",),
        layers=("towers",),
    ),
    Idea(
        "drones",
        _n("الدرون [SIM]", "Drones [SIM]", "Drones [SIM]"),
        ("L5",),
        "map",
        ("drones",),
        layers=("drones",),
    ),
    Idea(
        "crisis_command",
        _n(
            "إدارة الأزمة: التفعيل والتعليمات الواردة", "Gestion de crise : activation", "Crisis management: activation"
        ),
        (),
        "os",
        (
            "incidents.crisis_activate",
            "incidents.instructions",
            "incidents.instructions_add",
            "incidents.instructions_edit",
            "incidents.instructions_archive",
            "axes.directive_bodies",
            "axes.body_view",
            "liaison.body_mode",
            "axes.lessons",
            "axes.lessons_add",
            "axes.lessons_edit",
            "axes.lessons_drop",
            "axes.lessons_deposit",
            "liaison.body_accounts",
            "liaison.body_accounts_request",
            "liaison.body_accounts_decide",
            "partner_body_app",
            "partner_body_app.receipt",
            "partner_body_app.push",
            "liaison.body_accounts_manager",
            "partner_body_members",
            "partner_body_members.search",
            "partner_body_members.add",
            "partner_body_members.edit",
            "partner_body_members.archive",
            "axes.memory",
            "axes.summary_export",
            "axes.memory_share",
            "axes.memory_withdraw",
            "partner_body_memory",
            "partner_body_memory.search",
        ),
        also=(
            _n(
                "مفتاح صلاحيات اللجان في الإعدادات يبقى كما ضبطه مدير النظام",
                "Le verrou des comités reste tel que réglé",
                "The committees' gate stays as set",
            ),
        ),
    ),
    Idea(
        "partner_app",
        _n("تطبيق ء-حماية شريك", "Application e-Himaya Partenaire", "e-Himaya Partner app"),
        (),
        "os",
        (
            "partner_app",
            "partner_app.requests",
            "partner_app.map",
            "partner_app.directives",
            "partner_app.account",
            "partner_body_requests",
            "partner_body_requests.search",
            "partner_body_requests.add",
            "partner_body_requests.answer",
            "partner_body_requests.message",
            "partner_body_requests.teams",
            "partner_body_requests.push",
            "partner_body_requests.sms",
            "partner_body_requests.handover",
            "liaison.handover",
        ),
        also=(
            _n(
                "نافذة الجهة في تطبيق الأعوان تبقى كما هي، والمعطيات محفوظة",
                "La fenêtre de l'organisme dans l'app des agents reste ; données conservées",
                "The body's window in the staff app stays; data is kept",
            ),
        ),
    ),
    Idea(
        "crisis_seats",
        _n(
            "تمثيلية الجهات في لجنة الأزمة والإلحاق الآلي [SIM]",
            "Représentation des organismes et rattachement automatique [SIM]",
            "Partner bodies' representation and automatic attachment [SIM]",
        ),
        (),
        "os",
        (
            "axes.seats",
            "axes.seats_add",
            "axes.seats_edit",
            "axes.seats_freeze",
            "axes.auto_attach",
            "axes.seat_updates",
            "axes.seat_updates_add",
            "axes.seat_updates_archive",
            "partner_body_seats",
            "partner_body_seats.receipt",
            "partner_body_seats.update",
        ),
        loops=("crisis-seats",),
        also=(
            _n(
                "البلاغات تبقى مقترحة على المحور كما قبل، والتمثيليات وحيثياتها محفوظة",
                "Les incidents restent proposés ; représentations et points conservés",
                "Interventions stay suggested; representations and updates are kept",
            ),
        ),
    ),
    Idea(
        "commander",
        _n("مساعد القائد", "Assistant du commandant", "Commander's assistant"),
        ("AI5",),
        "map",
        ("incidents.commander",),
    ),
    Idea(
        "assistant",
        _n("مساعد القرار الذكي المحلي", "Assistant de décision local", "Local decision assistant"),
        ("AI-L",),
        "map",
        ("incidents.assistant",),
    ),
    Idea(
        "learning",
        _n("التدريب الذاتي على نصوص البلاغات", "Auto-apprentissage sur les signalements", "Self-training on reports"),
        ("SELF",),
        "map",
        ("ai_learning", "reports.learning_label"),
        loops=("learning",),
    ),
    Idea(
        "strategies",
        _n("الاستراتيجيات وتحليل المخاطر SNACR", "Stratégies et SNACR", "Strategies and SNACR"),
        ("S",),
        "map",
        ("strategies", "snacr"),
    ),
    Idea(
        "weather",
        _n("الطقس والتنبؤ ومقترحاته", "Météo et prévision", "Weather and forecast"),
        ("7",),
        "core",
        ("weather", "forecast"),
        layers=("weather",),
    ),
    Idea(
        "analytics",
        _n("التحليلات والتقارير المجدولة", "Analyses et rapports programmés", "Analytics and scheduled reports"),
        ("8",),
        "core",
        ("analytics", "reports_library", "report_templates"),
        loops=("analytics",),
        layers=("hotspots",),
    ),
    Idea(
        "knowledge",
        _n("الذاكرة الوطنية ومكتبة الأحداث", "Mémoire nationale et bibliothèque", "National memory and library"),
        ("8",),
        "core",
        # Self-audit item 6: the one register of lessons and recommendations, deposited into the memory.
        ("memory", "library", "memory.lessons", "memory.lessons_deposit"),
    ),
    # ---------------------------------------------------------------- vision and streams
    Idea(
        "streams",
        _n("البث المباشر وخبر من الميدان", "Directs et infos du terrain", "Live streams and field news"),
        ("6", "LIVE", "V44", "WALL"),
        "field",
        ("streams", "field_missions.stream", "field_missions.news", "citizen_reports.video"),
        layers=("streams",),
    ),
    Idea(
        "vision",
        _n("الرؤية الحاسوبية: النار والدخان والضحايا", "Vision : feu, fumée, victimes", "Vision: fire, smoke, victims"),
        ("V43", "#221"),
        "field",
        ("vision",),
        loops=("vision-images",),
    ),
    Idea(
        "early_cameras",
        _n("كاميرات الإنذار المسبق للمؤسسات", "Caméras d'alerte précoce", "Early-warning cameras"),
        ("#219", "#220"),
        "org",
        ("orgs.cameras", "orgs.camera_licenses", "orgs.camera_payments_refund", "portal_cameras"),
        loops=("camera-licenses", "camera-bridges"),
        layers=("orgcameras",),
    ),
    # ---------------------------------------------------------------- field (field)
    Idea(
        "field_app",
        _n("تطبيق التدخل الميداني: المهام والنوبة", "Application des agents", "Field app: missions and shift"),
        ("P4a", "P4b", "P4d", "F", "S2", "V45", "إ15"),
        "field",
        ("field_missions", "field_shift", "field_agents"),
    ),
    Idea(
        "personnel",
        _n("التصرف في الأفراد", "Gestion du personnel", "Personnel"),
        ("H1",),
        "field",
        ("personnel",),
    ),
    # ---------------------------------------------------------------- institutions and prevention (org)
    Idea(
        "orgs",
        _n("فضاء المؤسسات وبوابتها", "Espace des établissements", "Institutions and their portal"),
        ("4", "P2a", "إ12"),
        "org",
        (
            "orgs",
            "portal_org",
            "portal_team",
            "portal_hazmat",
            "portal_equipment",
            "portal_map",
            "portal_documents",
            "portal_members",
            "portal_activities",
            "portal_reports",
        ),
        layers=("orgs",),
    ),
    Idea(
        "org_prealerts",
        _n("التنبيه المسبق والتوعية والتمارين", "Préalertes, sensibilisation, exercices", "Pre-alerts and exercises"),
        ("P2b",),
        "org",
        ("orgs.prealerts", "portal_prealerts"),
        loops=("org-prealerts",),
    ),
    Idea(
        "certificates",
        _n("الشهادات والشبّاك", "Certificats et guichet", "Certificates and counter"),
        ("P3a", "P3b", "إ13"),
        "org",
        ("certificates", "counter", "portal_certificate"),
    ),
    Idea(
        "prevention",
        _n("الوقاية والزيارات", "Prévention et visites", "Prevention and visits"),
        ("P4c", "V46", "إ14"),
        "org",
        ("prevention", "field_prevention", "portal_prevention"),
    ),
    # ---------------------------------------------------------------- citizens (citizen)
    Idea(
        "doctors",
        _n("الأطباء المتطوعون والملف الطبي", "Médecins bénévoles", "Volunteer doctors"),
        ("C1-a", "C1-b", "C1-c"),
        "citizen",
        ("doctors", "medical_committee", "citizen_doctor"),
    ),
    Idea(
        "volunteers",
        _n("المتطوعون", "Bénévoles", "Volunteers"),
        ("5",),
        "citizen",
        ("volunteers", "citizen_volunteer"),
        layers=("volunteers",),
    ),
    Idea(
        "rewards",
        _n("المكافآت والشارات", "Récompenses", "Rewards"),
        ("5",),
        "citizen",
        ("rewards", "citizen_rewards"),
        loops=("rewards",),
    ),
    Idea(
        "citizen_safety",
        _n("السلامة الشخصية وجهات الاتصال", "Sécurité personnelle", "Personal safety"),
        ("B2", "إ5", "إ8"),
        "citizen",
        ("citizen_safety",),
        also=(_n("نداء الاستغاثة يبقى ظاهرا دائما", "Le SOS reste toujours", "The SOS always stays"),),
    ),
    Idea(
        "citizen_guide",
        _n("مركز الطوارئ والنصائح والأقرب إليّ", "Centre d'urgence et conseils", "Emergency centre and tips"),
        ("B1", "إ10"),
        "citizen",
        ("citizen_guide", "safety_tips", "emergency_guide"),
    ),
    Idea(
        "awareness_booklets",
        _n("كتيّبات التوعية والمشاركة المجتمعية", "Livrets de sensibilisation", "Awareness booklets"),
        ("CB1",),
        "citizen",
        ("citizen_booklets",),
        also=(
            _n(
                "قسم الكتيّبات في مركز الطوارئ وفي فضاء المؤسسات",
                "Section des livrets (centre d'urgence, espace des établissements)",
                "Booklets section (emergency centre, institutions' space)",
            ),
        ),
    ),
)

# What never stops: the security ceiling (Yamen 2026-10-28), people's lives and the protection of data. A tracker
# code, a catalogue page or a background loop listed here is part of the base of the platform.
CORE_CODES: dict[str, str] = {
    "1": "الأساس التقني",
    "2": "مسار البلاغ",
    "3": "قراءة البلاغ وتصنيفه",
    "5": "العمليات والتنبيهات",
    "5.5": "الأمن",
    "9": "فصل الصلاحيات",
    "10": "التحصين",
    "A": "الدخول والواجهة الرئيسية",
    "P3c": "النفاذ حق لذوي الإعاقة",
    "P5a": "النفاذ حق لذوي الإعاقة",
    "P5b": "النفاذ حق لذوي الإعاقة",
    "UI-3": "ترتيب القائمة",
    "L1a": "إدارة الطبقات",
    "M": "الخرائط والتقسيم الإداري",
    "PERM": "الصلاحيات",
    "T": "الأمن",
    "G": "الحوكمة",
    "H5": "السجلات وسجل التغييرات",
    "SQL": "أداة مدير النظام",
    "DEV": "أداة مدير النظام",
    "PRINT": "طباعة ما يُقرأ على الورق",
    "إ2": "شروط الاستعمال (أساس قانوني)",
    "إ3": "التحديث مع حفظ البيانات",
    "إ4": "شرح الأذونات (أساس قانوني)",
    "إ6": "الدخول",
    "إ6b": "الدخول",
    "إ7": "التعريف والشروط",
    "إ7b": "الملف الطبي والموقع (أساس قانوني)",
    "إ9": "أرقام الطوارئ",
    "إ11": "التنبيه الحرج فوق شاشة القفل",
    "إ16": "أداة مدير النظام",
    "Derja": "فلتر الألفاظ المسيئة وقاموس الدارجة يحميان الأعوان ويصنّفان البلاغ",
}

# Not a function of the platform: documents, decks, design, process.
NOT_FEATURE: dict[str, str] = {
    "UI": "نظام التصميم",
    "UI-2": "نظام التصميم",
    "UI-3b": "نظام التصميم",
    "LOGO": "الهوية",
    "DS-AR": "الهوية",
    "إ1": "الهوية",
    "D": "عرض أمام اللجنة",
    "REV": "طريقة عمل",
    "FIX": "إصلاحات",
    "DEP": "تحديث التبعيات",
    "GH": "نقل المستودع",
    "VIS": "قاعدة عمل",
    "OSI": "دراسة",
    "إ-صور": "مراجع",
}

CORE_PAGES: dict[str, str] = {
    "home": "الرئيسية",
    "reports": "البلاغات",
    "room_guide": "دليل الإجراءات",
    "incidents": "الحوادث",
    "map": "الخريطة",
    "resource_requests": "طلبات الموارد",
    "resources": "الوحدات والموارد",
    "crew": "الفرق الميدانية",
    "notifications": "التنبيهات",
    "contact": "اتصل بنا",
    "citizens": "المواطنون",
    "layers": "الطبقات",
    "references": "القوائم المرجعية",
    "settings": "الإعدادات",
    "ai_settings": "الذكاء الاصطناعي",
    "ai_models": "بطاقات النماذج",
    "accounts": "الحسابات",
    "audit": "التدقيق",
    "system_logs": "السجلات",
    "sql_console": "نافذة SQL",
    "repo_map": "خريطة المنظومة",
    "changes": "سجل التغييرات",
    "break_glass": "الوصول الاستثنائي",
    "permissions": "الصلاحيات",
    "admin_board": "لوحة مدير النظام",
    "systems": "الأنظمة",
    "menu_order": "ترتيب القائمة",
    "citizen_reports": "إرسال البلاغ",
    "citizen_contact": "اتصل بنا",
}

CORE_LOOPS: dict[str, str] = {
    "outbox-relay": "ترحيل الأحداث",
    "media-verify": "تحقق الوسائط",
    "ai-analysis": "قراءة البلاغ",
    "notify-delivery": "تسليم الإشعارات",
    "retention": "الاحتفاظ بالبيانات",
    "stream-segments": "تسجيل البث",
    "stream-lifecycle": "دورة البث",
    "weather-grid": "شبكة الطقس تغذّي عدة محاور (التأهب يوقف جزأه)",
    "procedures-index": "مكتبة الإجراءات لمحرّك القرار",
    "telephony-events": "الهاتف",
    "telephony-recordings": "الهاتف",
    "telephony-endpoints": "الهاتف",
    "knowledge": "البحث الموحّد",
    "sla-escalation": "تصعيد البلاغات المتأخرة",
    "breakglass": "الوصول الاستثنائي",
    "evidence": "ختم الأدلة",
}

BY_KEY: dict[str, Idea] = {i.key: i for i in IDEAS}


def idea_of_features() -> dict[str, str]:
    """Catalogue key → idea key."""
    return {f: i.key for i in IDEAS for f in i.features}


def idea_of_loop(name: str) -> str | None:
    return next((i.key for i in IDEAS if name in i.loops), None)
