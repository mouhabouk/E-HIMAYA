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
    "reports": ("nokey", "k:reports.status", "k:reports.enter", "na:البلاغ سجل رسمي؛ يغلق بتغيير حالته ولا يحذف"),
    "room_guide": ("miss", "na:دليل قراءة يحرَّر من بطاقات الاستقبال", "na:دليل قراءة", "na:دليل قراءة"),
    "call_cards": ("miss", "k:call_cards.edit", "k:call_cards.edit", "k:call_cards.edit"),
    "address_warnings": ("miss", "k:address_warnings.edit", "k:address_warnings.edit", "k:address_warnings.edit"),
    # نظام الاتصال: خيط مستقل «إكمال أزرار نظام الاتصال».
    "liaison": ("nokey", "k:liaison.contacts", "k:liaison.contacts", "k:liaison.contacts"),
    "par": (
        "na:لوحة تفقّد آنية لحادث واحد",
        "k:par.timing",
        "na:الفرق تأتي من تعيينات الحادث",
        "na:التفقّد يغلق بزر par.close ولا يحذف",
    ),
    "incidents": ("miss", "k:incidents.edit", "na:الحادث ينشأ من بلاغ (reports.link)", _OFFICIAL),
    "map": ("nokey", "k:map.places", "k:map.places", "k:map.places"),
    "streams": ("miss", "na:بث مباشر لا يعدَّل", "k:streams.share", "k:streams.stop"),
    "sensors": ("miss", "k:sensors.manage", "k:sensors.manage", "miss"),
    "towers": ("miss", "k:towers.manage", "k:towers.manage", "miss"),
    "drones": ("miss", "miss", "k:drones.register", "miss"),
    "calls": ("nokey", "na:سجل المكالمات لا يعدَّل؛ الربط ببلاغ بزر calls.link", "k:calls.dial", _LOG),
    "resource_requests": (
        "miss",
        "na:الطلب يقرَّر بالقبول أو الرفض (resource_requests.decide)",
        "k:incidents.resource_request",
        "k:resource_requests.cancel",
    ),
    "resources": ("miss", "k:resources.manage", "k:resources.manage", "k:resources.manage"),
    "coverage": (_LIVE, _LIVE, _LIVE, _LIVE),
    "inventory": (
        "k:inventory.search",
        "k:inventory.agents_edit",
        "k:inventory.agents_edit",
        "k:inventory.agents_edit",
    ),
    "fleet": ("nokey", "k:fleet.edit", "k:fleet.edit", "k:fleet.edit"),
    "consumables": ("nokey", "k:consumables.manage", "k:consumables.manage", "k:consumables.manage"),
    "crew": (_LIVE, _LIVE, "na:الفرق تتكوّن من النوبات (البرمجة)", "k:crew.devices"),
    "field_agents": ("miss", "k:field_agents.manage", "k:field_agents.manage", "k:field_agents.disable"),
    "schedule": ("na:جدول شهري بالأيام", "k:schedule.edit", "k:schedule.edit", "k:schedule.edit"),
    "schedule_exchange": (
        "na:جدول شهري بالأيام",
        "k:schedule_exchange.crew",
        "k:schedule_exchange.post",
        "k:schedule_exchange.post",
    ),
    "drill": ("miss", "k:drill.plan", "k:drill.plan", "na:التمرين يغلق ويؤرشف (drill.plan) ولا يحذف"),
    "window": ("k:window.search", "na:نافذة قراءة وتحليل", "na:نافذة قراءة وتحليل", "na:نافذة قراءة وتحليل"),
    "command": (
        "na:لوحة قيادة آنية",
        "na:التعليمة لا تعدَّل بعد إرسالها",
        "k:command.directive",
        "na:التعليمة سجل قيادة لا يحذف",
    ),
    "disasters": (_BOARD, _BOARD, _BOARD, _BOARD),
    "axes": ("miss", "k:axes.manage", "k:axes.manage", "na:المحور يغلق (axes.manage) ويبقى للقراءة"),
    "plans": ("nokey", "k:plans.hazards", "k:register.edit", "k:register.repeal"),
    "register": ("nokey", "k:register.edit", "k:register.edit", "k:register.edit"),
    "dispatches": (
        "nokey",
        "na:المراسلة الرسمية لا تعدَّل بعد إرسالها",
        "k:dispatches.send",
        "na:المراسلة تغلق (dispatches.close) ولا تحذف",
    ),
    "committee": (
        "na:سجل مستويات قصير",
        "na:المستوى المعلن لا يعدَّل؛ يعلن مستوى جديد",
        "k:committee.level",
        _OFFICIAL,
    ),
    "programmes": ("miss", "k:programmes.edit", "k:programmes.edit", "k:programmes.edit"),
    "securings": ("miss", "k:securings.edit", "k:securings.edit", "k:securings.edit"),
    "strategies": ("miss", "k:strategies.manage", "k:strategies.manage", "k:strategies.manage"),
    "snacr": ("na:صفحة تحليل", "k:snacr.special", "k:snacr.special", "k:snacr.special"),
    "coastal": (
        "na:لوحة تنبيهات آنية",
        "k:coastal.settings",
        "na:التنبيهات يولّدها النظام",
        "na:التنبيه يقرأ (coastal.ack)",
    ),
    "notifications": ("miss", "k:notifications.draft", "k:notifications.draft", "k:notifications.draft"),
    "weather": (_AUTO, "k:weather.rules", _AUTO, "na:المقترح يرفض (weather.decide) ولا يحذف"),
    "fire_readiness": (_AUTO, "k:fire_readiness.decide", _AUTO, "na:المقترح يرفض ولا يحذف"),
    "forecast_sources": ("na:نقاط قليلة", "k:forecast_sources.points", "k:forecast_sources.points", "miss"),
    "safety_tips": ("miss", "k:safety_tips.edit", "k:safety_tips.edit", "k:safety_tips.edit"),
    "emergency_guide": ("miss", "k:emergency_guide.edit", "k:emergency_guide.edit", "k:emergency_guide.edit"),
    "contact": ("miss", "k:contact.act", "na:الرسائل تصل من المواطنين", "k:contact.act"),
    # ------------------------------------------------------------------ dashboard: people and institutions
    "volunteers": ("nokey", "k:volunteers.review", _FROM_APP, "na:يعلَّق بقرار volunteers.review؛ الحساب ملك المواطن"),
    "personnel": ("nokey", "k:personnel.edit", "k:personnel.edit", "k:personnel.edit"),
    "training": ("nokey", "k:training.edit", "k:training.topics", "k:training.topics"),
    "inspections": ("nokey", "k:inspections.settings.edit", "k:inspections.plan", "k:inspections.plan"),
    "inspection_results": (_LIVE, _LIVE, _LIVE, _LIVE),
    "doctors": ("nokey", "k:doctors.review", _FROM_APP, "na:يعلَّق بقرار doctors.review؛ الحساب ملك الطبيب"),
    "medical_committee": (
        "nokey",
        "k:medical_committee.manage",
        "k:medical_committee.manage",
        "k:medical_committee.manage",
    ),
    "rewards": ("miss", "k:rewards.rules", "k:rewards.rules", "k:rewards.rules"),
    "orgs": ("nokey", "k:orgs.review", _FROM_APP, "na:المؤسسة تعلَّق أو ترفض (orgs.review) ولا تحذف: مرجع شهاداتها"),
    "certificates": ("miss", "k:certificates.review", _FROM_APP, "k:certificates.review"),
    "counter": ("miss", "na:الشباك يسلّم ما صودق عليه", "na:الطلبات تأتي من البوابة", "na:وثيقة مطبوعة"),
    "prevention": ("miss", "k:prevention.visits", "k:prevention.visits", "k:prevention.visits"),
    # ------------------------------------------------------------------ dashboard: analysis and references
    "analytics": ("na:صفحة تحليل", "na:صفحة تحليل", "k:analytics.scenario", "na:صفحة تحليل"),
    "reports_library": (
        "nokey",
        "k:reports_library.schedules",
        "k:reports_library.create",
        "na:التقرير المولَّد وثيقة مطبوعة",
    ),
    "report_templates": ("miss", "k:report_templates.edit", "k:report_templates.edit", "k:report_templates.edit"),
    "memory": ("nokey", "k:memory.author", "k:memory.author", "k:memory.author"),
    "library": ("nokey", "na:مكتبة قراءة", "na:مكتبة قراءة", "na:مكتبة قراءة"),
    "layers": ("nokey", "nokey", "nokey", "nokey"),
    "field_survey": ("miss", "k:field_survey.layers", "k:field_survey.layers", "k:field_survey.delete"),
    "inspection_admin": ("miss", "na:صفحة حذف واسترجاع", "na:صفحة حذف واسترجاع", "k:inspection_admin.delete"),
    "references": ("nokey", "k:references.manage", "k:references.manage", "k:references.manage"),
    # ------------------------------------------------------------------ dashboard: administration
    "settings": ("na:صفحة إعدادات", "k:settings.edit", "k:settings.cap_partners", "k:settings.cap_partners"),
    "ai_settings": (_ONE, "k:ai_settings.edit", _ONE, _ONE),
    "ai_models": ("na:بطاقات قليلة", "k:ai_models.decide", "na:النماذج تأتي مع المنظومة", "na:بطاقة النموذج أثر تدقيق"),
    "ai_learning": ("na:مركز تدريب", "na:مهمة التدريب لا تعدَّل", "k:ai_learning.launch", "k:ai_learning.archive_import"),
    "accounts": ("nokey", "nokey", "nokey", "nokey"),
    "audit": ("nokey", _LOG, _LOG, _LOG),
    "system_logs": ("nokey", _LOG, _LOG, _LOG),
    "sql_console": ("nokey", "nokey", "na:الاستعلام يحفظ من نافذة التنفيذ", "nokey"),
    "repo_map": ("nokey", "na:خريطة مولّدة من الشيفرة", "na:خريطة مولّدة من الشيفرة", "na:خريطة مولّدة من الشيفرة"),
    "changes": ("nokey", _LOG, _LOG, _LOG),
    "auditor": ("nokey", "na:المدقق يقرأ فقط", "k:auditor.notes_send", "na:المدقق يقرأ فقط"),
    "break_glass": ("na:منح قليلة وقتية", "na:المنحة لا تعدَّل؛ تلغى", "nokey", "nokey"),
    "permissions": ("miss", "nokey", "nokey", "nokey"),
    "vision": (_BOARD, _BOARD, _BOARD, _BOARD),
    "forecast": (_BOARD, _BOARD, _BOARD, _BOARD),
    "citizens": (_BOARD, _BOARD, _BOARD, _BOARD),
    "admin_board": (_BOARD, _BOARD, _BOARD, _BOARD),
    "systems": ("na:عشرون نظاما في شبكة واحدة", "nokey", "na:الأنظمة ثابتة في القائمة", "na:الأنظمة ثابتة في القائمة"),
    "data_sync": ("na:لوحة متابعة", "k:data_sync.links.decide", _AUTO, _LOG),
    "menu_order": (_ONE, "nokey", _ONE, _ONE),
    # ------------------------------------------------------------------ field app (agents)
    "field_roster": (_SHORT, "na:المناوبة تعدَّل من البرمجة", "k:field_roster.swap", "k:field_roster.swap"),
    "field_attendance": (_SHORT, _SIGNED, "k:field_attendance.checkin", _SIGNED),
    "field_training": ("miss", "na:المحاولة لا تعدَّل", "k:field_training.quiz", "na:المحاولة سجل تكوين"),
    "field_kit": (_SHORT, "k:field_kit.manage", "k:field_kit.manage", "k:field_kit.manage"),
    "data_sync_app": (_SYNC, _SYNC, _SYNC, _SYNC),
    "field_survey_app": (_SHORT, "miss", "k:field_survey_app.capture", "k:field_survey_app.capture"),
    "field_missions": (_SHORT, "k:field_missions.steps", "k:field_missions.open", _OFFICIAL),
    "field_shift": (_SHORT, "na:النوبة تنهى وتبدأ أخرى", "k:field_shift.manage", "k:field_shift.manage"),
    "field_par": (_SHORT, "k:field_par.check", "k:field_par.report", _SIGNED),
    "field_unit_log": (_SHORT, _SIGNED, "k:field_unit_log.line", _SIGNED),
    "field_securings": (_SHORT, "k:field_securings.report", "k:field_securings.log", _SIGNED),
    "field_buildings": (_SHORT, _SIGNED, "k:field_buildings.card", _SIGNED),
    "field_prevention": (_SHORT, "k:field_prevention.visit", "na:الزيارة تبرمج من اللوحة", _SIGNED),
    # ------------------------------------------------------------------ citizen app
    "data_sync_public": (_SYNC, _SYNC, _SYNC, _SYNC),
    "citizen_reports": (_SHORT, "na:البلاغ لا يعدَّل بعد إرساله", "k:citizen_reports.send", _OFFICIAL),
    "citizen_safety": (_SHORT, "nokey", "k:citizen_safety.sos", "nokey"),
    "citizen_volunteer": (_SHORT, "nokey", "nokey", "nokey"),
    "citizen_doctor": (_SHORT, "nokey", "nokey", "nokey"),
    "citizen_beaches": ("miss", "na:الشاطئ يعدَّل من اللوحة", "nokey", "na:الحضور يمحى آليا"),
    "citizen_rewards": (_SHORT, "na:الرصيد يحسب آليا", "na:الرصيد يحسب آليا", "na:الرصيد يحسب آليا"),
    "citizen_guide": ("miss", "na:الدليل يحرَّر من اللوحة", "na:الدليل يحرَّر من اللوحة", "na:الدليل يحرَّر من اللوحة"),
    "app_map_satellite": ("na:خلفية خريطة", "na:خلفية خريطة", "na:خلفية خريطة", "na:خلفية خريطة"),
    "citizen_contact": (_SHORT, "na:الرسالة لا تعدَّل بعد إرسالها", "nokey", "na:الرسالة سجل لدى الإدارة"),
    # ------------------------------------------------------------------ portal (institutions)
    "portal_org": ("na:بطاقة مؤسسة واحدة", "nokey", "nokey", "na:المؤسسة تغلق من الإدارة ولا تحذف نفسها"),
    "portal_team": ("miss", "nokey", "nokey", "nokey"),
    "portal_hazmat": ("miss", "nokey", "nokey", "nokey"),
    "portal_equipment": ("miss", "nokey", "nokey", "nokey"),
    "portal_map": ("na:عناصر على الخريطة", "nokey", "nokey", "nokey"),
    "portal_map_satellite": ("na:خلفية خريطة", "na:خلفية خريطة", "na:خلفية خريطة", "na:خلفية خريطة"),
    "portal_documents": ("miss", "nokey", "nokey", "nokey"),
    "portal_members": ("miss", "nokey", "nokey", "nokey"),
    "portal_activities": ("miss", "miss", "nokey", "nokey"),
    "portal_reports": ("miss", "na:البلاغ يقرأ ويؤكَّد استلامه", "na:البلاغات تأتي من القاعة", _OFFICIAL),
    "portal_prealerts": (_SHORT, "nokey", _AUTO, "na:التنبيه يقرَّر ولا يحذف"),
    "portal_cameras": (_SHORT, "na:الطلب لا يعدَّل؛ يسحب ويقدَّم غيره", "nokey", "nokey"),
    "portal_certificate": ("na:شهادة واحدة", "na:وثيقة مطبوعة", "nokey", "na:وثيقة مطبوعة"),
    "portal_hospitals": ("miss", "nokey", "nokey", "nokey"),
    "portal_prevention": (_SHORT, "nokey", "nokey", "nokey"),
}

# The gaps left (ui, nokey, miss). Every fix lowers it; a new page cannot raise it (tests/test_buttons.py).
GAPS = 131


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
