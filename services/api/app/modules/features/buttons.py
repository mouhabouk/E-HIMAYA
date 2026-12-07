"""قاعدة الأزرار (Yamen 2026-11-19, standing rule): every page of the platform is reviewed within its scope for its
four buttons, search, update (edit), add, and delete (or archive where the record must be kept), each one in the
system administrator's hands (a key of ``catalogue.py`` he reveals, withholds or grants from the permissions page), with
the same shape and behaviour on every page.

One row per page of the catalogue (the dashboard, the field app, the citizen app and the portal), its four slots in the
order ``search, edit, add, delete``. A slot is one of:

* ``k:<key>``   present: the screen shows it and the catalogue key ``<key>`` (a button or a tab) holds it;
* ``ui:<key>``  the key holds the route but the screen has no button for it yet (a gap);
* ``nokey``     the screen shows it but only the page key guards it: the administrator cannot hide it alone (a gap);
* ``miss``      neither the button nor its key exists (a gap);
* ``na:<why>``  not applicable, with its written reason (a read-only log, a printed document, a closed record ...).

A page reached through another page shows that page's slots. ``tests/test_buttons.py`` fails on a catalogue page with no
row, on an unknown key, on a reason left empty and when the count of gaps moves without this file following; every fix
lowers ``GAPS``. The audit table (docs/buttons-audit.html) is generated from this file by
``scripts/buttons_audit.py``.
"""

from typing import Literal

Slot = Literal["search", "edit", "add", "delete"]
SLOTS: tuple[Slot, ...] = ("search", "edit", "add", "delete")
GAP_KINDS = ("ui", "nokey", "miss")

# Reasons said many times.
_LIVE = "na:لوحة متابعة آنية للقراءة"
_BOARD = "na:لوحة مؤشرات للقراءة"
_LOG = "na:سجل للقراءة فقط لا يعدَّل ولا يحذف (أثر التدقيق)"
_ONE = "na:صفحة إعداد واحدة لا قائمة فيها"
_FROM_APP = "na:السجل ينشئه صاحبه من تطبيقه (المواطن أو المؤسسة)"
_OFFICIAL = "na:سجل رسمي لا يحذف؛ يغلق ويبقى للقراءة (قاعدة الغلق)"
_SIGNED = "na:سجل ميداني موقّع لا يعدَّل بعد إرساله"
_SHORT = "na:قائمة شخصية قصيرة لا تحتاج بحثا"
_AUTO = "na:العناصر يولّدها النظام آليا"
_SYNC = "na:خدمة خلفية بلا شاشة"

# page: (search, edit, add, delete)
BUTTONS: dict[str, tuple[str, str, str, str]] = {
    # ------------------------------------------------------------------ dashboard: operations
    "home": ("na:الرئيسية لوحة مؤشرات", _BOARD, _BOARD, _BOARD),
    "reports": (
        "k:reports.search",
        "k:reports.status",
        "k:reports.enter",
        "na:البلاغ سجل رسمي؛ يغلق بتغيير حالته ولا يحذف",
    ),
    "room_guide": ("na:دليل قراءة قصير", "na:دليل قراءة يحرَّر من بطاقات الاستقبال", "na:دليل قراءة", "na:دليل قراءة"),
    "call_cards": ("na:بطاقة واحدة لكل صنف", "k:call_cards.edit", "k:call_cards.add", "k:call_cards.delete"),
    "address_warnings": (
        "k:address_warnings.search",
        "k:address_warnings.edit",
        "k:address_warnings.add",
        "k:address_warnings.delete",
    ),
    # نظام الاتصال: خيط مستقل «إكمال أزرار نظام الاتصال».
    "liaison": ("nokey", "k:liaison.contacts", "k:liaison.contacts", "k:liaison.contacts"),
    "par": (
        "na:لوحة تفقّد آنية لحادث واحد",
        "k:par.timing",
        "na:الفرق تأتي من تعيينات الحادث",
        "na:التفقّد يغلق بزر par.close ولا يحذف",
    ),
    "field_drawing": (
        "na:خريطة تدخل واحد تعرض كل عناصرها",
        "k:field_drawing.edit",
        "k:field_drawing.add",
        "k:field_drawing.delete",
    ),
    "incidents": ("k:incidents.search", "k:incidents.edit", "na:الحادث ينشأ من بلاغ (reports.link)", _OFFICIAL),
    "map": ("k:map.search", "k:map.edit", "k:map.add", "k:map.delete"),
    "streams": ("k:streams.search", "na:بث مباشر لا يعدَّل", "k:streams.share", "k:streams.stop"),
    "sensors": ("k:sensors.search", "k:sensors.edit", "k:sensors.add", "k:sensors.delete"),
    "towers": ("k:towers.search", "k:towers.edit", "k:towers.add", "k:towers.delete"),
    "drones": ("k:drones.search", "k:drones.edit", "k:drones.register", "k:drones.delete"),
    "calls": (
        "k:calls.search",
        "na:سجل المكالمات لا يعدَّل؛ الربط ببلاغ بزر calls.link، ونص التفريغ بزر calls.transcript_edit",
        "k:calls.dial",
        _LOG,
    ),
    "resource_requests": (
        "k:resource_requests.search",
        "na:الطلب يقرَّر بالقبول أو الرفض (resource_requests.decide)",
        "k:incidents.resource_request",
        "k:resource_requests.cancel",
    ),
    "resources": ("k:resources.search", "k:resources.edit", "k:resources.add", "k:resources.delete"),
    "coverage": (_LIVE, _LIVE, _LIVE, _LIVE),
    "inventory": ("k:inventory.search", "k:inventory.edit", "k:inventory.add", "k:inventory.delete"),
    "fleet": ("k:fleet.search", "k:fleet.edit", "k:fleet.add", "k:fleet.delete"),
    "tracking": ("k:tracking.search", "k:tracking.oil_edit", "k:tracking.oil_add", "k:tracking.oil_delete"),
    "consumables": ("k:consumables.search", "k:consumables.edit", "k:consumables.add", "k:consumables.delete"),
    "crew": (_LIVE, _LIVE, "na:الفرق تتكوّن من النوبات (البرمجة)", "k:crew.devices"),
    "field_agents": ("k:field_agents.search", "k:field_agents.edit", "k:field_agents.add", "k:field_agents.disable"),
    "schedule": ("na:جدول شهري بالأيام", "k:schedule.edit", "k:schedule.add", "k:schedule.delete"),
    "schedule_exchange": (
        "na:جدول شهري بالأيام",
        "k:schedule_exchange.crew",
        "k:schedule_exchange.add",
        "k:schedule_exchange.delete",
    ),
    "drill": ("k:drill.search", "k:drill.edit", "k:drill.add", "na:التمرين يغلق ويؤرشف (drill.edit) ولا يحذف"),
    "window": ("k:window.search", "na:نافذة قراءة وتحليل", "na:نافذة قراءة وتحليل", "na:نافذة قراءة وتحليل"),
    "command": (
        "k:command.search",
        "na:التعليمة لا تعدَّل بعد إرسالها",
        "k:command.directive",
        "na:التعليمة سجل قيادة لا يحذف",
    ),
    "disasters": (_BOARD, _BOARD, _BOARD, _BOARD),
    "axes": ("k:axes.search", "k:axes.edit", "k:axes.add", "na:المحور يغلق (axes.edit) ويبقى للقراءة"),
    "plans": ("k:plans.search", "k:plans.hazards", "k:register.add", "k:register.repeal"),
    "register": ("k:register.search", "k:register.edit", "k:register.add", "k:register.delete"),
    "dispatches": (
        "k:dispatches.search",
        "na:المراسلة الرسمية لا تعدَّل بعد إرسالها",
        "k:dispatches.send",
        "na:المراسلة تغلق (dispatches.close) ولا تحذف",
    ),
    "committee": ("na:سجل مستويات قصير", "na:المستوى المعلن لا يعدَّل؛ يعلن مستوى جديد", "k:committee.level", _OFFICIAL),
    "programmes": ("k:programmes.search", "k:programmes.edit", "k:programmes.add", "k:programmes.delete"),
    "securings": ("k:securings.search", "k:securings.edit", "k:securings.add", "k:securings.delete"),
    "strategies": ("k:strategies.search", "k:strategies.edit", "k:strategies.edit", "k:strategies.delete"),
    "snacr": ("na:صفحة تحليل", "k:snacr.edit", "k:snacr.edit", "k:snacr.delete"),
    "coastal": (
        "na:لوحة تنبيهات آنية",
        "k:coastal.settings",
        "na:التنبيهات يولّدها النظام",
        "na:التنبيه يقرأ (coastal.ack)",
    ),
    "notifications": (
        "k:notifications.search",
        "k:notifications.edit",
        "k:notifications.add",
        "k:notifications.delete",
    ),
    "weather": (_AUTO, "k:weather.rules", _AUTO, "na:المقترح يرفض (weather.decide) ولا يحذف"),
    "fire_readiness": (_AUTO, "k:fire_readiness.decide", _AUTO, "na:المقترح يرفض ولا يحذف"),
    "forecast_sources": (
        "na:نقاط قليلة",
        "k:forecast_sources.edit",
        "k:forecast_sources.add",
        "k:forecast_sources.delete",
    ),
    "safety_tips": ("k:safety_tips.search", "k:safety_tips.edit", "k:safety_tips.add", "k:safety_tips.delete"),
    "emergency_guide": (
        "na:دليل قصير مرتب بالمواضيع",
        "k:emergency_guide.edit",
        "k:emergency_guide.add",
        "k:emergency_guide.delete",
    ),
    "contact": ("k:contact.search", "k:contact.act", "na:الرسائل تصل من المواطنين", "k:contact.act"),
    # ------------------------------------------------------------------ dashboard: people and institutions
    "volunteers": (
        "k:volunteers.search",
        "k:volunteers.review",
        _FROM_APP,
        "na:يعلَّق بقرار volunteers.review؛ الحساب ملك المواطن",
    ),
    "personnel": ("k:personnel.search", "k:personnel.edit", "k:personnel.add", "k:personnel.delete"),
    "training": ("k:training.search", "k:training.edit", "k:training.add", "k:training.delete"),
    "inspections": ("k:inspections.search", "k:inspections.settings.edit", "k:inspections.add", "k:inspections.delete"),
    "inspection_results": (_LIVE, _LIVE, _LIVE, _LIVE),
    "doctors": ("k:doctors.search", "k:doctors.review", _FROM_APP, "na:يعلَّق بقرار doctors.review؛ الحساب ملك الطبيب"),
    "medical_committee": (
        "k:medical_committee.search",
        "k:medical_committee.edit",
        "k:medical_committee.edit",
        "k:medical_committee.delete",
    ),
    "rewards": ("na:قواعد قليلة، قاعدة لكل سبب", "k:rewards.edit", "k:rewards.add", "k:rewards.delete"),
    "orgs": (
        "k:orgs.search",
        "k:orgs.review",
        _FROM_APP,
        "na:المؤسسة تعلَّق أو ترفض (orgs.review) ولا تحذف: مرجع شهاداتها",
    ),
    "certificates": ("k:certificates.search", "k:certificates.review", _FROM_APP, "k:certificates.delete"),
    "counter": (
        "na:الشباك يبحث برمز الشهادة، وهو عمله",
        "na:الشباك يسلّم ما صودق عليه",
        "na:الطلبات تأتي من البوابة",
        "na:وثيقة مطبوعة",
    ),
    "prevention": ("k:prevention.search", "k:prevention.edit", "k:prevention.add", "k:prevention.delete"),
    # ------------------------------------------------------------------ dashboard: analysis and references
    "analytics": ("na:صفحة تحليل", "na:صفحة تحليل", "k:analytics.scenario", "na:صفحة تحليل"),
    "reports_library": (
        "k:reports_library.search",
        "k:reports_library.schedules",
        "k:reports_library.create",
        "na:التقرير المولَّد وثيقة مطبوعة",
    ),
    "report_templates": (
        "na:نموذج واحد لكل صنف",
        "k:report_templates.edit",
        "k:report_templates.add",
        "k:report_templates.delete",
    ),
    "memory": ("k:memory.search", "k:memory.edit", "k:memory.add", "k:memory.delete"),
    "library": ("k:library.search", "na:مكتبة قراءة", "na:مكتبة قراءة", "na:مكتبة قراءة"),
    "layers": ("k:layers.search", "k:layers.edit", "k:layers.add", "k:layers.delete"),
    "field_survey": (
        "na:خرائط مسح قليلة لكل حملة",
        "k:field_survey.edit",
        "k:field_survey.add",
        "k:field_survey.delete",
    ),
    "inspection_admin": (
        "na:صفحة حذف واسترجاع بنطاق ومدة",
        "na:صفحة حذف واسترجاع",
        "na:صفحة حذف واسترجاع",
        "k:inspection_admin.delete",
    ),
    "references": ("k:references.search", "k:references.edit", "k:references.add", "k:references.edit"),
    # ------------------------------------------------------------------ dashboard: administration
    "settings": ("na:صفحة إعدادات", "k:settings.edit", "k:settings.add", "k:settings.delete"),
    "ai_settings": (_ONE, "k:ai_settings.edit", _ONE, _ONE),
    "ai_models": ("na:بطاقات قليلة", "k:ai_models.decide", "na:النماذج تأتي مع المنظومة", "na:بطاقة النموذج أثر تدقيق"),
    "ai_learning": ("na:مركز تدريب", "na:مهمة التدريب لا تعدَّل", "k:ai_learning.launch", "k:ai_learning.archive_import"),
    "accounts": ("k:accounts.search", "k:accounts.edit", "k:accounts.add", "k:accounts.delete"),
    # Keycloak's sign-in page (2026-12-07): no list; each way by a code is a tab the administrator reveals or withholds.
    "sign_in": (
        "na:صفحة دخول لا قائمة فيها",
        "na:يختار العضو طريقة التحقق عند كل دخول؛ رقم الجوال يحيَّن من صفحة الحسابات",
        "na:الطرق ثابتة (التطبيق، البريد، SMS) يكشفها المدير أو يحجبها",
        "na:لا يحذف شيء؛ حجب الطريقة من صفحة الصلاحيات",
    ),
    "audit": ("k:audit.search", _LOG, _LOG, _LOG),
    "system_logs": ("k:system_logs.search", _LOG, _LOG, _LOG),
    # The pieces of Grafana (dashboards, statistics) are rows of the permissions page, not a page of their own.
    "grafana": ("na:مفاتيح تُدار من صفحة الصلاحيات", _BOARD, _BOARD, _BOARD),
    "sql_console": (
        "k:sql_console.search",
        "k:sql_console.edit",
        "na:الاستعلام يحفظ من نافذة التنفيذ",
        "k:sql_console.delete",
    ),
    "repo_map": (
        "k:repo_map.search",
        "na:خريطة مولّدة من الشيفرة",
        "na:خريطة مولّدة من الشيفرة",
        "na:خريطة مولّدة من الشيفرة",
    ),
    "changes": ("k:changes.search", _LOG, _LOG, _LOG),
    "auditor": ("k:auditor.search", "na:المدقق يقرأ فقط", "k:auditor.notes_send", "na:المدقق يقرأ فقط"),
    "break_glass": ("na:منح قليلة وقتية", "na:المنحة لا تعدَّل؛ تلغى", "k:break_glass.add", "k:break_glass.delete"),
    "permissions": ("k:permissions.search", "k:permissions.edit", "k:permissions.add", "k:permissions.delete"),
    "vision": (_BOARD, _BOARD, _BOARD, _BOARD),
    "forecast": (_BOARD, _BOARD, _BOARD, _BOARD),
    "citizens": (_BOARD, _BOARD, _BOARD, _BOARD),
    "admin_board": (_BOARD, _BOARD, _BOARD, _BOARD),
    "systems": (
        "na:عشرون نظاما في شبكة واحدة",
        "k:systems.edit",
        "na:الأنظمة ثابتة في القائمة",
        "na:الأنظمة ثابتة في القائمة",
    ),
    "data_sync": ("na:لوحة متابعة", "k:data_sync.links.decide", _AUTO, _LOG),
    "menu_order": (_ONE, "k:menu_order.edit", _ONE, _ONE),
    # ------------------------------------------------------------------ field app (agents)
    "field_roster": (_SHORT, "na:المناوبة تعدَّل من البرمجة", "k:field_roster.add", "k:field_roster.delete"),
    "field_attendance": (_SHORT, _SIGNED, "k:field_attendance.checkin", _SIGNED),
    "field_training": (
        "k:field_training.search",
        "na:المحاولة لا تعدَّل",
        "k:field_training.quiz",
        "na:المحاولة سجل تكوين",
    ),
    "field_kit": (_SHORT, "k:field_kit.edit", "k:field_kit.add", "k:field_kit.delete"),
    "data_sync_app": (_SYNC, _SYNC, _SYNC, _SYNC),
    "partner_body_app": (
        "na:تعليمات جهته فقط، قائمة قصيرة مرتبة بالأحدث",
        "k:partner_body_app.receipt",
        "na:التعليمات تصدرها لجنة الأزمة لا الجهة",
        "na:التعليمة لا تُحذف ولا تُعدَّل، يسجَّل استلامها فقط",
    ),
    "partner_body_seats": (
        "na:تمثيليات جهته فقط، قائمة قصيرة مرتبة بالأحدث",
        "na:الحيثية المرفوعة لا تعدَّل؛ تُرفع حيثية جديدة تحلّ محلّها",
        "k:partner_body_seats.update",
        "na:التمثيلية تفتحها وتجمّدها لجنة الأزمة لا الجهة، والحيثية تؤرشفها اللجنة",
    ),
    "partner_body_memory": (
        "k:partner_body_memory.search",
        "na:المحور مغلق، للقراءة فقط",
        "na:القائد يفتح المحور للجهة من لوحة القيادة",
        "na:القائد يسحب الفتح من لوحة القيادة",
    ),
    "partner_body_members": (
        "k:partner_body_members.search",
        "k:partner_body_members.edit",
        "k:partner_body_members.add",
        "k:partner_body_members.archive",
    ),
    "partner_body_requests": (
        "k:partner_body_requests.search",
        "k:partner_body_requests.answer",
        "k:partner_body_requests.add",
        "na:الطلب سجل لا يُحذف: يُرفض بسبب، ويُغلق بغلق بلاغه",
    ),
    # «ء-حماية شريك»: the frame of four tabs; each tab's buttons are those of its own page (partner_body_*).
    "partner_app": (
        "na:إطار تبويبات؛ البحث في صفحة كل تبويب",
        "na:إطار تبويبات؛ التحيين في صفحة كل تبويب",
        "na:إطار تبويبات؛ الإضافة في صفحة كل تبويب",
        "na:إطار تبويبات؛ الأرشفة في صفحة كل تبويب",
    ),
    "field_survey_app": (
        _SHORT,
        "na:الالتقاط المرسل لا يعدَّل؛ يسحب ويلتقط من جديد",
        "k:field_survey_app.add",
        "k:field_survey_app.delete",
    ),
    "field_missions": (_SHORT, "k:field_missions.steps", "k:field_missions.open", _OFFICIAL),
    "field_shift": (_SHORT, "na:النوبة تنهى وتبدأ أخرى", "k:field_shift.manage", "na:النوبة تنهى ولا تحذف"),
    "field_par": (_SHORT, "k:field_par.check", "k:field_par.report", _SIGNED),
    "field_unit_log": (_SHORT, _SIGNED, "k:field_unit_log.line", _SIGNED),
    "field_securings": (_SHORT, "k:field_securings.report", "k:field_securings.log", _SIGNED),
    "field_buildings": (_SHORT, _SIGNED, "k:field_buildings.card", _SIGNED),
    "field_prevention": (_SHORT, "k:field_prevention.visit", "na:الزيارة تبرمج من اللوحة", _SIGNED),
    # ------------------------------------------------------------------ citizen app
    "data_sync_public": (_SYNC, _SYNC, _SYNC, _SYNC),
    "citizen_reports": (_SHORT, "na:البلاغ لا يعدَّل بعد إرساله", "k:citizen_reports.send", _OFFICIAL),
    "citizen_safety": (
        _SHORT,
        "na:جهات الاستغاثة والملف الطبي على الهاتف وحده؛ صاحبها يعدّلها (سلامة)",
        "k:citizen_safety.sos",
        "na:جهات الاستغاثة والملف الطبي على الهاتف وحده؛ صاحبها يحذفها (سلامة)",
    ),
    "citizen_volunteer": (_SHORT, "k:citizen_volunteer.edit", "k:citizen_volunteer.edit", "k:citizen_volunteer.delete"),
    "citizen_doctor": (_SHORT, "k:citizen_doctor.edit", "k:citizen_doctor.edit", "k:citizen_doctor.delete"),
    "citizen_beaches": (
        "k:citizen_beaches.search",
        "na:الشاطئ يعدَّل من اللوحة",
        "k:citizen_beaches.add",
        "na:الحضور يمحى آليا",
    ),
    "citizen_rewards": (_SHORT, "na:الرصيد يحسب آليا", "na:الرصيد يحسب آليا", "na:الرصيد يحسب آليا"),
    "citizen_guide": (
        "na:دليل قصير مرتب بالمواضيع",
        "na:الدليل يحرَّر من اللوحة",
        "na:الدليل يحرَّر من اللوحة",
        "na:الدليل يحرَّر من اللوحة",
    ),
    "citizen_booklets": (
        "na:قائمة قصيرة من كتيّبين",
        "na:وثيقة مطبوعة؛ طبعة جديدة تنشر بملف جديد (docs/booklets)",
        "na:وثيقة مطبوعة؛ كتيّب جديد يضاف بملفه (docs/booklets)",
        "na:وثيقة مطبوعة؛ يحجبها مدير النظام بزرّها (citizen_booklets.community، citizen_booklets.facilitator)",
    ),
    "app_map_satellite": ("na:خلفية خريطة", "na:خلفية خريطة", "na:خلفية خريطة", "na:خلفية خريطة"),
    "citizen_contact": (
        _SHORT,
        "na:الرسالة لا تعدَّل بعد إرسالها",
        "k:citizen_contact.add",
        "na:الرسالة سجل لدى الإدارة",
    ),
    # ------------------------------------------------------------------ portal (institutions)
    "portal_org": (
        "na:بطاقة مؤسسة واحدة",
        "k:portal_org.edit",
        "k:portal_org.add",
        "na:المؤسسة تغلق من الإدارة ولا تحذف نفسها",
    ),
    "portal_team": ("k:portal_team.search", "k:portal_team.edit", "k:portal_team.add", "k:portal_team.delete"),
    "portal_hazmat": (
        "k:portal_hazmat.search",
        "k:portal_hazmat.edit",
        "k:portal_hazmat.add",
        "k:portal_hazmat.delete",
    ),
    "portal_equipment": (
        "k:portal_equipment.search",
        "k:portal_equipment.edit",
        "k:portal_equipment.add",
        "k:portal_equipment.delete",
    ),
    "portal_map": ("na:عناصر على الخريطة", "k:portal_map.edit", "k:portal_map.add", "k:portal_map.delete"),
    "portal_map_satellite": ("na:خلفية خريطة", "na:خلفية خريطة", "na:خلفية خريطة", "na:خلفية خريطة"),
    "portal_documents": (
        "k:portal_documents.search",
        "k:portal_documents.edit",
        "k:portal_documents.add",
        "k:portal_documents.delete",
    ),
    "portal_members": (
        "k:portal_members.search",
        "k:portal_members.edit",
        "k:portal_members.add",
        "k:portal_members.delete",
    ),
    "portal_activities": (
        "k:portal_activities.search",
        "k:portal_activities.edit",
        "k:portal_activities.add",
        "k:portal_activities.delete",
    ),
    "portal_reports": (
        "k:portal_reports.search",
        "na:البلاغ يقرأ ويؤكَّد استلامه",
        "na:البلاغات تأتي من القاعة",
        _OFFICIAL,
    ),
    "portal_prealerts": (_SHORT, "k:portal_prealerts.edit", _AUTO, "na:التنبيه يقرَّر ولا يحذف"),
    "portal_cameras": (_SHORT, "na:الطلب لا يعدَّل؛ يسحب ويقدَّم غيره", "k:portal_cameras.add", "k:portal_cameras.delete"),
    "portal_certificate": ("na:شهادة واحدة", "na:وثيقة مطبوعة", "k:portal_certificate.add", "na:وثيقة مطبوعة"),
    "portal_hospitals": (
        "k:portal_hospitals.search",
        "k:portal_hospitals.edit",
        "k:portal_hospitals.add",
        "k:portal_hospitals.delete",
    ),
    "portal_prevention": (_SHORT, "k:portal_prevention.edit", "k:portal_prevention.add", "k:portal_prevention.delete"),
}

# One key for two buttons of a page only where one route does both (Yamen 2026-11-19: four keys per page otherwise).
SHARED: dict[str, str] = {
    "liaison.contacts": "يعالجه خيط «إكمال أزرار نظام الاتصال»",
    "strategies.edit": "PUT /strategies/{key} يضيف الاستراتيجية أو يحيّنها بمسار واحد",
    "snacr.edit": "POST /snacr/special-risks يضيف الخطر الخاص أو يحيّنه بمسار واحد",
    "contact.act": "POST /contact/{request_id}/actions يحمل كل إجراءات الرسالة ومنها الأرشفة",
    "medical_committee.edit": "PUT /medical-committee/{doctor_id} يعيّن العضو أو يحيّنه بمسار واحد",
    "citizen_volunteer.edit": "PUT /me/volunteer يسجّل المتطوع أو يحيّن ملفه بمسار واحد",
    "citizen_doctor.edit": "PUT /me/doctor يسجّل الطبيب أو يحيّن ملفه بمسار واحد",
    "references.edit": "PATCH /references/items/{item_id} يحيّن العنصر أو يوقفه بمسار واحد",
}

# The gaps left (ui, nokey, miss). Every fix lowers it; a new page cannot raise it (tests/test_buttons.py).
GAPS = 1

# Buttons held by a key that their screen still shows when the key is withheld (tests/test_buttons.py): none left. A new
# button joins its screen hidden with its key.
UNHIDDEN = 0


def parse(slot: str) -> tuple[str, str]:
    """``k:reports.enter`` → (``k``, ``reports.enter``); ``nokey`` → (``nokey``, ``""``)."""
    kind, _, rest = slot.partition(":")
    return kind, rest


def gaps() -> list[tuple[str, Slot, str]]:
    return [
        (page, name, kind)
        for page, slots in BUTTONS.items()
        for name, slot in zip(SLOTS, slots, strict=True)
        if (kind := parse(slot)[0]) in GAP_KINDS
    ]
