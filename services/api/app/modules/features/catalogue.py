"""The catalogue of what the system administrator grants and hides (L4, docs/phase-l/design-l4.md §8).

Every page of the dashboard, and under it its tabs and buttons, with the API routes each one guards. A route is
``METHOD /path`` relative to ``/api/v1/staff`` (``WRITE`` = any method but GET, ``*`` = any method). A page owns its
routes by prefix (the longest prefix wins); a tab or a button owns its routes exactly.

Flags (the fixed ceiling, Yamen 2026-10-28: the security rules stay a ceiling nobody lifts):

* ``personal``: shows reporters, callers, victims, citizens or personnel; never granted to a governor or a minister.
* ``national``: needs the national scope; never granted to a regional account or to a role in one gouvernorat.
* ``dormant``: held by nobody by default; a route under it is refused until the administrator grants it (L5a, the
  dry run). Its buttons are dormant with it.
* ``safety``: a button never hidden nor dormant (the stop of a dry run); its handler checks who may press it.
* ``fixed``: never granted at all (sensitive layers, the paid basemap key, accounts, the audit, break-glass, the
  permissions themselves). It can still be hidden.

The finer elements of a page (Yamen 2026-11-17, additions/34-visibility-audiences): a table **column**, a dashboard
**card** and an **item** of a list (a report category, an institution activity). They guard no route: the handlers
that send them ask ``service.visible`` / ``service.hidden_values`` and leave out what is hidden, and the screens hide
them too. «Grant» on one of them only shows it (it lends no role).

``act_as`` is the role a grantee acts as on the routes of the feature (and only there); left out, it is taken from
the roles the routes require (``registry``).
"""

from dataclasses import dataclass, field, replace
from typing import Literal

from app.core.security import Role

# «system» (2026-11-13): one of the 20 systems of the menu (menu.json), a level above its pages.
# «idea» (2026-11-16): an axis of the system (ideas.py), above the pages, tabs and buttons it holds.
# «column», «card», «item» (2026-11-17): the finer elements of a page (``FINE``).
Kind = Literal["page", "tab", "button", "system", "idea", "column", "card", "item"]
FINE_KINDS = frozenset({"column", "card", "item"})
Names = tuple[str, str, str]  # ar, fr, en


@dataclass(frozen=True)
class Spec:
    key: str
    kind: Kind
    names: Names
    routes: tuple[str, ...] = ()
    flags: frozenset[str] = frozenset()
    act_as: Role | None = None
    # The dashboard path of a page or of a tab shown in the menu.
    nav: str | None = None
    group: str | None = None
    children: tuple["Spec", ...] = field(default=())
    # A finer element: the response field a column or a card shows, or the value of a list item; the list an item is
    # part of; the tab a column sits in.
    value: str | None = None
    list_key: str | None = None
    within: str | None = None


def page(
    key: str,
    group: str,
    nav: str,
    names: Names,
    routes: tuple[str, ...] = (),
    *children: Spec,
    flags: str = "",
    act_as: Role | None = None,
) -> Spec:
    # A page of the field app, the citizen app or the portal has no dashboard path (phase 5).
    return Spec(key, "page", names, routes, frozenset(flags.split()), act_as, nav or None, group, children)


def tab(
    key: str, names: Names, *routes: str, flags: str = "", act_as: Role | None = None, nav: str | None = None
) -> Spec:
    return Spec(key, "tab", names, routes, frozenset(flags.split()), act_as, nav)


def button(key: str, names: Names, *routes: str, flags: str = "", act_as: Role | None = None) -> Spec:
    return Spec(key, "button", names, routes, frozenset(flags.split()), act_as)


def column(key: str, names: Names, field: str, *, within: str | None = None, flags: str = "") -> Spec:
    return Spec(key, "column", names, flags=frozenset(flags.split()), value=field, within=within)


def card(key: str, names: Names, field: str, *, flags: str = "") -> Spec:
    return Spec(key, "card", names, flags=frozenset(flags.split()), value=field)


def item(key: str, names: Names, list_key: str, value: str, *, flags: str = "") -> Spec:
    return Spec(key, "item", names, flags=frozenset(flags.split()), value=value, list_key=list_key)


R = Role
_PAR_I = "POST /par/incidents/{incident_id}"
_PAR_M = "POST /@crew/missions/{assignment_id}/par"


def _grafana_cards() -> tuple[Spec, ...]:
    from app.modules.monitoring.stats import BOARDS, STATS, board_key, stat_key

    boards = tuple(
        card(board_key(b.uid), (f"لوحة «{b.names[0]}»", f"Tableau « {b.names[1]} »", f"Board «{b.names[2]}»"), b.uid)
        for b in BOARDS
    )
    stats = tuple(card(stat_key(st.key), st.names, st.key) for st in STATS)
    return boards + stats


CATALOGUE: tuple[Spec, ...] = (
    # ------------------------------------------------------------------ operations
    page("home", "home", "/", ("الرئيسية", "Accueil", "Home"), ("GET /kpis",)),
    page(
        "reports",
        "reports",
        "/reports",
        ("البلاغات", "Signalements", "Reports"),
        ("* /reports",),
        tab(
            "reports.late",
            ("البلاغات المتأخرة", "Signalements en retard", "Late reports"),
            "GET /reports/late",
            flags="national",
            nav="/reports/late",
        ),
        tab(
            "reports.geo_queue",
            ("المواقع غير المؤكدة", "Lieux à vérifier", "Locations to verify"),
            "GET /reports/geo-queue",
            flags="national",
            nav="/reports/geo-queue",
        ),
        button(
            "reports.claim",
            ("التكفل بالبلاغ وتركه", "Prendre en charge", "Claim and release"),
            "POST /reports/{report_id}/claim",
            "DELETE /reports/{report_id}/claim",
            act_as=R.OPERATOR,
        ),
        button(
            "reports.enter",
            ("إدخال بلاغ من القاعة", "Saisir un signalement", "Enter a report"),
            "POST /reports",
            act_as=R.OPERATOR,
        ),
        # Report 19 (ب3): a watch tower's suggestion opens an intervention at the estimated place.
        button(
            "reports.from_tower",
            ("فتح تدخل من اقتراح برج", "Ouvrir une intervention (tour)", "Open an intervention from a tower"),
            "POST /reports/from-tower/{suggestion_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "reports.status",
            ("تغيير حالة البلاغ", "Changer le statut", "Change the status"),
            "POST /reports/{report_id}/status",
            act_as=R.OPERATOR,
        ),
        button(
            "reports.learning_label",
            ("تأكيد القراءة للتدريب", "Confirmer la lecture pour l'entraînement", "Confirm the reading for training"),
            "PUT /reports/{report_id}/learning-label",
            act_as=R.OPERATOR,
        ),
        button(
            "reports.link",
            ("ربط البلاغ بحادث", "Rattacher à un incident", "Link to an incident"),
            "POST /reports/{report_id}/incident",
            "DELETE /reports/{report_id}/incident",
            "POST /reports/{report_id}/suggestion/dismiss",
            act_as=R.OPERATOR,
        ),
        button(
            "reports.refer",
            ("إحالة البلاغ إلى ولاية", "Renvoyer à un gouvernorat", "Refer to a gouvernorat"),
            "POST /reports/{report_id}/refer",
            flags="national",
            act_as=R.OPERATOR,
        ),
        button(
            "reports.referral",
            ("قبول الإحالة أو رفضها", "Accepter ou refuser un renvoi", "Accept or refuse a referral"),
            "POST /reports/{report_id}/referral/accept",
            "POST /reports/{report_id}/referral/refuse",
            act_as=R.OPERATOR,
        ),
        button(
            "reports.geo_verify",
            ("تأكيد الموقع", "Vérifier le lieu", "Verify the location"),
            "POST /reports/{report_id}/geo-verify",
            flags="national",
            act_as=R.OPERATOR,
        ),
        button("reports.search", ("البحث", "Recherche", "Search")),
        # The shaded words of a citizen's text (Yamen 2026-12-05): the server never sends them; nobody reads one, nor
        # prints the text without shading, until the system administrator grants it (to the room head, a group...).
        button(
            "reports.reveal_word",
            ("كشف الكلمة المظلّلة", "Lire un mot masqué", "Read a shaded word"),
            "POST /reports/{report_id}/masked-word",
            flags="dormant",
        ),
        button(
            "reports.print_clear",
            ("الطباعة دون تظليل", "Imprimer sans masquage", "Print without shading"),
            "POST /reports/{report_id}/clear-text",
            flags="dormant",
        ),
        flags="personal",
    ),
    # OS2 (Yamen 2026-11-10): the guided call-taking cards the rooms answer at intake, and the room agent's guide.
    page(
        "room_guide",
        "opscentres",
        "/room-guide",
        ("دليل إجراءات عون القاعة", "Guide de l'agent de salle", "Room agent's guide"),
    ),
    page(
        "call_cards",
        "reports",
        "/call-cards",
        ("بطاقات الاستقبال", "Fiches d'appel", "Call-taking cards"),
        ("* /call-cards",),
        button(
            "call_cards.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /call-cards/{category}/draft",
            flags="national",
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "call_cards.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /call-cards/{card_id}",
            "POST /call-cards/{category}/confirm",
            "POST /call-cards/{card_id}/submit",
            "PUT /call-cards/{category}/reviewers",
            flags="national",
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "call_cards.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /call-cards/{card_id}",
            flags="national",
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "call_cards.medical",
            ("المصادقة الطبية", "Validation médicale", "Medical validation"),
            "POST /call-cards/{card_id}/medical-validation",
            flags="national",
            act_as=R.MEDICAL_COORDINATOR,
        ),
        # OS2-4: the doctor or the room manager sends a handed-over draft back to the Office with a note.
        button(
            "call_cards.return",
            ("إرجاع إلى المكتب", "Renvoyer au bureau", "Send back to the Office"),
            "POST /call-cards/{card_id}/return",
            flags="national",
            act_as=R.MEDICAL_COORDINATOR,
        ),
        button(
            "call_cards.approve",
            ("اعتماد البطاقة", "Approuver la fiche", "Approve the card"),
            "POST /call-cards/{card_id}/approve",
            flags="national",
            act_as=R.OPS_MANAGER,
        ),
    ),
    # Address warnings (OS8, Yamen 2026-11-12): the marks on dangerous addresses shown when a report falls near.
    page(
        "address_warnings",
        "gis",
        "/address-warnings",
        ("تحذيرات العناوين", "Alertes d'adresse", "Address warnings"),
        ("* /address-warnings",),
        button(
            "address_warnings.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /address-warnings/markers",
            "POST /address-warnings/import-orgs",
            act_as=R.OPERATOR,
        ),
        button(
            "address_warnings.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /address-warnings/markers/{marker_id}",
            "POST /address-warnings/markers/{marker_id}/{action}",
            "POST /address-warnings/markers/{marker_id}/check",
            act_as=R.OPERATOR,
        ),
        button(
            "address_warnings.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "POST /address-warnings/markers/{marker_id}/archive",
            act_as=R.OPERATOR,
        ),
        button(
            "address_warnings.ack",
            ("الاطلاع على تحذيرات البلاغ", "Lu : alertes de l'incident", "Read the incident's warnings"),
            "POST /address-warnings/incidents/{incident_id}/ack",
            act_as=R.OPERATOR,
        ),
        button(
            "address_warnings.reveal",
            ("كشف اسم صاحب علامة شخصية وهاتفه", "Nom et téléphone d'une marque personnelle", "Personal mark's owner"),
            "POST /address-warnings/incidents/{incident_id}/reveal/{marker_id}",
            flags="personal",
            act_as=R.OPERATOR,
        ),
        button(
            "address_warnings.settings",
            ("إعدادات الأصناف", "Réglages des catégories", "Category settings"),
            "PUT /address-warnings/categories/{key}",
            flags="national",
            act_as=R.OPS_MANAGER,
        ),
        button("address_warnings.search", ("البحث", "Recherche", "Search")),
    ),
    # Informing the partner bodies by phone (OS20, Yamen 2026-11-12): the contact system, the level of a report, the
    # bodies informed and their calls.
    page(
        "liaison",
        "partners",
        "/liaison",
        ("نظام الاتصال", "Système de contact", "Contact system"),
        ("* /liaison",),
        button(
            "liaison.contacts",
            (
                "إضافة الجهات والمسؤولين وتعديلهم وأرشفتهم واسترجاعهم",
                "Ajouter, modifier, archiver",
                "Add, edit, archive",
            ),
            "POST /liaison/bodies",
            "PATCH /liaison/bodies/{body_id}",
            "POST /liaison/bodies/{body_id}/archive",
            "POST /liaison/bodies/{body_id}/restore",
            "POST /liaison/bodies/{body_id}/officials",
            "PATCH /liaison/officials/{official_id}",
            "DELETE /liaison/officials/{official_id}",
            "POST /liaison/officials/{official_id}/restore",
            act_as=R.OPERATOR,
        ),
        # Crisis management (0148): the system administrator alone makes a body work inside the platform, or not.
        button(
            "liaison.body_mode",
            ("جهة تعمل داخل المنظومة", "Organisme dans la plateforme", "Body inside the platform"),
            "PUT /liaison/bodies/{body_id}/mode",
        ),
        # Crisis management, phase 3 (0150): the accounts of a body inside the platform. The room enters the list the
        # body's manager sent; the system administrator alone accepts, refuses, suspends or activates them again.
        tab(
            "liaison.body_accounts",
            ("حسابات الجهة", "Comptes de l'organisme", "Body accounts"),
            "GET /liaison/bodies/{body_id}/accounts",
        ),
        button(
            "liaison.body_accounts_request",
            ("طلب حساب لعضو جهة", "Demander un compte", "Request an account"),
            "POST /liaison/bodies/{body_id}/accounts",
            act_as=R.OPERATOR,
        ),
        button(
            "liaison.body_accounts_decide",
            (
                "قبول حسابات الجهات ورفضها وإيقافها وإعادة تفعيلها",
                "Décider des comptes des organismes",
                "Decide the bodies' accounts",
            ),
            "GET /liaison/body-accounts",
            "GET /liaison/body-accounts/export",
            "POST /liaison/body-accounts/{account_id}/approve",
            "POST /liaison/body-accounts/{account_id}/refuse",
            "POST /liaison/body-accounts/{account_id}/suspend",
            "POST /liaison/body-accounts/{account_id}/reactivate",
            flags="national",
        ),
        # Phase 3c (0152): the body's accounts manager, proposed by its head, and the cap on its accounts. Once named,
        # the manager keeps the body's list from its window (partner_body_members); the room no longer enters it.
        button(
            "liaison.body_accounts_manager",
            (
                "تعيين مسؤول حسابات الجهة وسقف الحسابات",
                "Nommer le gestionnaire des comptes",
                "Name the accounts manager",
            ),
            "PUT /liaison/bodies/{body_id}/accounts-manager",
            "DELETE /liaison/bodies/{body_id}/accounts-manager",
            flags="national",
        ),
        button(
            "liaison.inform",
            ("مستوى البلاغ وإبلاغ الجهات وتسجيل المكالمات", "Niveau, organismes informés, appels", "Level and calls"),
            "PUT /liaison/incidents/{incident_id}/level",
            "POST /liaison/incidents/{incident_id}/parties",
            "PATCH /liaison/incidents/{incident_id}/parties/{party_id}",
            "DELETE /liaison/incidents/{incident_id}/parties/{party_id}",
            "POST /liaison/incidents/{incident_id}/parties/{party_id}/calls",
            "POST /liaison/calls/{call_id}/follow-up-done",
            act_as=R.OPERATOR,
        ),
        # The automatic link with the bodies that have a system (OS20-1, Yamen 2026-11-19): one axis of its own
        # (ideas.py «liaison_exchange»), hidden by the administrator until the agreements are signed.
        button(
            "liaison.share",
            (
                "مشاركة البلاغ آليا مع جهة ومتابعتها والرسائل",
                "Partage automatique avec un organisme",
                "Automatic share",
            ),
            "GET /liaison/incidents/{incident_id}/parties/{party_id}/share",
            "POST /liaison/incidents/{incident_id}/parties/{party_id}/share",
            "POST /liaison/incidents/{incident_id}/parties/{party_id}/share/update",
            "POST /liaison/incidents/{incident_id}/parties/{party_id}/messages",
            act_as=R.OPERATOR,
        ),
        # «ء-حماية شريك» (Yamen 2026-12-06): the room hands a shared report over to the body (the injured to health).
        button(
            "liaison.handover",
            ("تسليم المهمة إلى الجهة", "Passation à l'organisme", "Hand over to the body"),
            "POST /liaison/incidents/{incident_id}/parties/{party_id}/share/handover",
            act_as=R.OPERATOR,
        ),
        tab(
            "liaison.inbox",
            ("الوارد من الجهات", "Reçu des organismes", "Inbox from the bodies"),
            "GET /liaison/inbox",
        ),
        button(
            "liaison.inbox_decide",
            ("إنشاء بلاغ من الوارد أو ربطه أو الاعتذار", "Créer, lier ou décliner", "Create, link or decline"),
            "POST /liaison/inbox/{inbound_id}/create",
            "POST /liaison/inbox/{inbound_id}/link",
            "POST /liaison/inbox/{inbound_id}/decline",
            "POST /liaison/inbox/sim",
            act_as=R.OPERATOR,
        ),
        tab(
            "liaison.exchange_log",
            ("سجل التبادل", "Journal des échanges", "Exchange log"),
            "GET /liaison/exchange",
            "GET /liaison/exchange/{exchange_id}",
        ),
        button(
            "liaison.agreements",
            ("قناة الجهة واتفاقها ومفتاحها واختبار الاتصال", "Canal et accord d'un organisme", "Channel and agreement"),
            "GET /liaison/bodies/{body_id}/agreement",
            "PUT /liaison/bodies/{body_id}/agreement",
            "POST /liaison/bodies/{body_id}/agreement/key",
            "POST /liaison/bodies/{body_id}/agreement/test",
            flags="national",
            act_as=R.OPS_MANAGER,
        ),
    ),
    # Crew accountability in danger zones (OS7, Yamen 2026-11-12): the board of the teams inside, the timing of the
    # checks, the pause, the missing resources, the word from the scene and the end of the check.
    page(
        "par",
        "par",
        "/par",
        ("نداء الحضور في منطقة الخطر", "Appel nominal en zone de danger", "Roll call"),
        ("* /par",),
        button(
            "par.settings",
            (
                "مدد نداء الحضور والنداء الآلي",
                "Intervalles et appels automatiques",
                "Intervals and automatic roll calls",
            ),
            "PUT /par/settings",
            act_as=R.FIELD_COMMANDER,
        ),
        button(
            "par.timing",
            ("توقيت نداء الحضور القادم وإيقافه واستئنافه", "Prochain appel, pause, reprise", "Next roll call, pause"),
            f"{_PAR_I}/next",
            f"{_PAR_I}/next/clear",
            f"{_PAR_I}/pause",
            f"{_PAR_I}/resume",
            f"{_PAR_I}/check-all",
            act_as=R.FIELD_COMMANDER,
        ),
        button(
            "par.teams",
            ("نداء فريق وتأكيده وخروجه باللاسلكي", "Appel, confirmation, sortie par radio", "Radio call and confirm"),
            f"{_PAR_I}/teams/{{team_id}}/{{action}}",
            f"{_PAR_I}/missing/{{missing_id}}/{{action}}",
            act_as=R.FIELD_COMMANDER,
        ),
        button(
            "par.close",
            ("إنهاء نداء الحضور وأرشفته", "Clore et archiver l'appel", "End and archive the roll call"),
            f"{_PAR_I}/close",
            act_as=R.FIELD_COMMANDER,
        ),
    ),
    # OS26 (Yamen 2026-11-19, additions/41-field-map): the shared intervention field map, a section of the incident
    # file (and of the mission on the field app, field_missions.field_drawing). The field commander, the team leader
    # and the head of the regional room draw; everyone who sees the intervention watches; the system administrator
    # sets the list of symbols.
    page(
        "field_drawing",
        "reports",
        "/incidents/field-map",
        ("خريطة التدخل الميدانية المشتركة", "Carte d'intervention partagée", "Shared intervention field map"),
        ("* /field-drawings",),
        button(
            "field_drawing.add",
            ("رسم رمز على خريطة التدخل", "Dessiner un symbole", "Draw a symbol"),
            "POST /field-drawings/incidents/{incident_id}/drawings",
            act_as=R.FIELD_COMMANDER,
        ),
        button(
            "field_drawing.edit",
            ("تعديل رمز على خريطة التدخل", "Modifier un symbole", "Edit a symbol"),
            "PATCH /field-drawings/drawings/{drawing_id}",
            act_as=R.FIELD_COMMANDER,
        ),
        button(
            "field_drawing.delete",
            ("حذف رمز من خريطة التدخل", "Retirer un symbole", "Remove a symbol"),
            "DELETE /field-drawings/drawings/{drawing_id}",
            act_as=R.FIELD_COMMANDER,
        ),
        button(
            "field_drawing.propose",
            (
                "اقتراح منطقة خطر عنوانا خطرا",
                "Proposer une zone comme adresse dangereuse",
                "Propose a zone as a dangerous address",
            ),
            "POST /field-drawings/drawings/{drawing_id}/address-warning",
            act_as=R.FIELD_COMMANDER,
        ),
        tab(
            "field_drawing.history",
            ("إعادة تشغيل تطوّر الخريطة", "Rejouer l'évolution de la carte", "Replay of the map"),
            "GET /field-drawings/incidents/{incident_id}/history",
        ),
        button(
            "field_drawing.symbols",
            ("قائمة رموز الحماية المدنية", "Liste des symboles", "List of the symbols"),
            "POST /field-drawings/symbols",
            "PUT /field-drawings/symbols/{key}",
            flags="national fixed",
        ),
    ),
    page(
        "incidents",
        "reports",
        "/incidents",
        ("الحوادث", "Incidents", "Incidents"),
        ("* /incidents", "* /assignments", "* /callouts", "* /conferences", "* /safety", "* /instructions"),
        # Crisis management, first step (Yamen 2026-12-02): the head of the central room makes an intervention a
        # national crisis; until then the room writes down what a committee or a body ordered.
        button(
            "incidents.crisis_activate",
            ("تفعيل إدارة الأزمة (أزمة وطنية)", "Activer la gestion de crise", "Activate crisis management"),
            "POST /incidents/{incident_id}/crisis-command/activate",
            "POST /incidents/{incident_id}/crisis-command/end",
            flags="national",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "incidents.instructions",
            ("التعليمات الواردة", "Instructions reçues", "Incoming instructions"),
            "GET /incidents/{incident_id}/instructions",
            "GET /incidents/{incident_id}/instructions/export",
        ),
        button(
            "incidents.instructions_add",
            ("تدوين تعليمة واردة", "Noter une instruction", "Record an instruction"),
            "POST /incidents/{incident_id}/instructions",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.instructions_edit",
            ("تعديل التعليمة الواردة", "Modifier l'instruction", "Edit the instruction"),
            "PUT /instructions/{instruction_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.instructions_archive",
            ("أرشفة التعليمة الواردة", "Archiver l'instruction", "Archive the instruction"),
            "POST /instructions/{instruction_id}/archive",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.edit",
            ("تعديل الحادث وإضافة ملاحظة", "Modifier, ajouter une note", "Edit, add a note"),
            "PATCH /incidents/{incident_id}",
            "POST /incidents/{incident_id}/notes",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.assign",
            ("تكليف الوحدات", "Engager des moyens", "Assign units"),
            "POST /incidents/{incident_id}/assignments",
            "POST /assignments/{assignment_id}/status",
            "PUT /assignments/{assignment_id}/target",
            "POST /incidents/{incident_id}/hospitals",
            act_as=R.OPERATOR,
        ),
        # Report 15 (ح8): the lead room ends the mission of a vehicle another gouvernorat sent it.
        button(
            "incidents.release_incoming",
            ("إنهاء مهمة وسيلة وافدة", "Libérer un renfort reçu", "Release an incoming vehicle"),
            "POST /assignments/{assignment_id}/release-incoming",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.record",
            ("سجل تواقيت المهمة وأعوانها ومواردها", "Relevé de la mission", "Mission record"),
            "PUT /assignments/{assignment_id}/record",
            "POST /assignments/{assignment_id}/record/suggestions",
            act_as=R.OPERATOR,
        ),
        # OS12 (Yamen 2026-11-17): the unit activity log in the mission (read and print), and the room's reminder.
        tab(
            "incidents.unit_log",
            ("سجل نشاط الوحدة في المهمة", "Journal d'activité de l'unité", "Unit activity log"),
            "GET /incidents/{incident_id}/unit-logs",
            "GET /incidents/{incident_id}/unit-logs/{unit_id}",
            "GET /incidents/{incident_id}/unit-logs/{unit_id}/print",
        ),
        button(
            "incidents.unit_log_remind",
            ("تذكير القائد بتأكيد سجل الوحدة", "Rappel au chef : confirmer le journal", "Remind the leader to confirm"),
            "POST /incidents/{incident_id}/unit-logs/{unit_id}/remind",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.callout",
            ("استنفار المتطوعين", "Appeler des bénévoles", "Call volunteers out"),
            "POST /incidents/{incident_id}/callouts",
            "POST /callouts/{callout_id}/cancel",
            "POST /callouts/{callout_id}/targets/{volunteer_id}/arrived",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.close",
            ("إغلاق الحادث", "Clôturer", "Close the incident"),
            "POST /incidents/{incident_id}/close",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "incidents.participants",
            ("الولايات المشاركة", "Gouvernorats participants", "Participating gouvernorats"),
            "POST /incidents/{incident_id}/participants",
            "DELETE /incidents/{incident_id}/participants/{gouvernorat_code}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "incidents.merge",
            ("دمج الحوادث", "Fusionner", "Merge incidents"),
            "POST /incidents/{incident_id}/merge",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "incidents.lead",
            ("نقل القيادة ومستوى القيادة", "Direction et niveau de commandement", "Lead and command level"),
            "POST /incidents/{incident_id}/lead",
            "POST /incidents/{incident_id}/command-level",
            flags="national",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "incidents.forecast",
            ("توقع انتشار الحريق أو الفيضان", "Prévision de propagation", "Spread forecast"),
            "POST /incidents/{incident_id}/forecast/fire",
            "POST /incidents/{incident_id}/forecast/flood",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.assistant",
            ("المساعد الذكي", "Assistant IA", "AI assistant"),
            "POST /incidents/{incident_id}/assistant",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.commander",
            ("مساعد القائد: الأوامر واعتماد الاقتراحات", "Assistant du commandant", "Commander's assistant"),
            "POST /incidents/{incident_id}/command",
            "POST /incidents/{incident_id}/command/voice",
            "POST /command/decisions/{decision_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "incidents.conference",
            ("ندوة الأزمة الصوتية", "Conférence de crise", "Crisis conference"),
            "POST /incidents/{incident_id}/conference",
            "DELETE /incidents/{incident_id}/conference/{room}",
            "POST /conferences/{conference_id}/end",
            "POST /conferences/{conference_id}/invite",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.resource_request",
            ("طلب موارد", "Demander des moyens", "Request resources"),
            "POST /incidents/{incident_id}/resource-requests",
            act_as=R.OPERATOR,
        ),
        button(
            "incidents.location_history",
            ("البحث في سجل المواقع", "Historique des positions", "Location history search"),
            "POST /safety/history/search",
            act_as=R.OPERATOR,
        ),
        button("incidents.search", ("البحث", "Recherche", "Search")),
        # The life of a report (OS25, Yamen 2026-11-19, «حياة البلاغ»): the stages of every intervention read from the
        # times already kept, on this page, the incidents list, the large screen and the staff app. Read only.
        tab(
            "incidents.life",
            ("حياة البلاغ", "Vie du signalement", "Life of a report"),
            "GET /life/incidents",
            "GET /life/incidents/{incident_id}",
        ),
        card(
            "incidents.life_units",
            ("خطوط الوحدات المسخّرة", "Lignes des moyens engagés", "Engaged units' lines"),
            "units",
        ),
        card(
            "incidents.life_partners",
            ("خطوط الجهات المُبلَّغة", "Lignes des organismes informés", "Informed bodies' lines"),
            "partners",
        ),
        tab(
            "incidents.life_screen",
            (
                "حياة البلاغ على الشاشة الكبرى",
                "Vie du signalement au grand écran",
                "Life of a report on the large screen",
            ),
        ),
        button(
            "incidents.life_export",
            ("تصدير سجل المراحل", "Exporter le journal des étapes", "Export the stages log"),
            "GET /life/incidents/{incident_id}/export",
        ),
        flags="personal",
    ),
    page(
        "map",
        "gis",
        "/map",
        ("الخريطة", "Carte", "Map"),
        ("GET /layers", "GET /route", "GET /weather", "GET /places"),
        # The satellite background of every map of the dashboard, the field app and the centre screen (phase R; one
        # control on every map, Yamen 2026-11-17). Hidden, the background chip leaves every map and the API refuses
        # the imagery; the street map, the + and − buttons and the hand stay (the base of every map).
        tab(
            "map.satellite",
            ("الخريطة بالساتيليت", "Fond satellite", "Satellite background"),
            "GET /basemap",
        ),
        # Phase M (design-m §7): the room's saved places, with a name, a kind and a note.
        button(
            "map.add",
            ("إضافة مكان محفوظ", "Ajouter un lieu", "Add a saved place"),
            "POST /places",
            act_as=R.OPERATOR,
        ),
        button(
            "map.edit",
            ("تحيين مكان محفوظ", "Modifier un lieu", "Edit a saved place"),
            "PUT /places/{place_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "map.delete",
            ("حذف مكان محفوظ", "Supprimer un lieu", "Delete a saved place"),
            "DELETE /places/{place_id}",
            act_as=R.OPERATOR,
        ),
        # The platform pulse on the operations room wall view (map/room, the room's large screen; Grafana,
        # app/modules/monitoring).
        tab(
            "map.room_grafana",
            (
                "نبض المنظومة على شاشة القاعة",
                "Pouls de la plateforme au mur de la salle",
                "Platform pulse on the room wall",
            ),
            "GET /monitoring/room",
        ),
        # OS5 (Yamen 2026-11-17): the layer «طاقة المستشفيات» of the interactive map (the cards, and the live status
        # inside an activated crisis axis).
        tab(
            "map.hospital_capacity",
            ("طبقة طاقة المستشفيات", "Couche capacité hospitalière", "Hospital capacity layer"),
            "GET /hospital-capacity/map",
        ),
        # The field layers (Yamen 2026-11-13): the places of the inspections for the general inspectorate, the vehicles'
        # last positions and the PAR teams for the inspector general, the head of the room and the field commander
        # only. The administrator reveals each one to another role or account, or hides it, here.
        tab(
            "map.inspections",
            ("طبقة أماكن التفقّدات الدورية", "Couche des lieux d'inspection", "Inspection places layer"),
            "GET /field-map/inspections",
            act_as=R.INSPECTOR_GENERAL,
        ),
        tab(
            "map.vehicles",
            ("طبقة آخر موقع للآليات", "Couche des dernières positions des engins", "Vehicles' last positions layer"),
            "GET /field-map/vehicles",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "map.par",
            ("طبقة فرق نداء الحضور", "Couche des équipes en appel nominal", "Roll-call teams layer"),
            "GET /field-map/par",
            act_as=R.OPS_MANAGER,
        ),
        # OS26: the drawings of the running interventions' field maps (a closed intervention leaves the layer).
        tab(
            "map.field_drawings",
            ("طبقة خرائط التدخلات الجارية", "Couche des cartes d'intervention", "Running interventions' field maps"),
            "GET /field-drawings/map",
        ),
        # OS21: the running and planned securings with their vehicles; a closed one leaves the layer.
        tab(
            "map.securings",
            ("طبقة التأمينات", "Couche des sécurisations", "Securings layer"),
            "GET /securings/map",
        ),
        button("map.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "streams",
        "vision",
        "/streams",
        ("البث المباشر", "Directs", "Live streams"),
        ("* /streams", "* /media"),
        button(
            "streams.watch", ("مشاهدة البث", "Regarder", "Watch"), "POST /streams/{stream_id}/viewer", act_as=R.OPERATOR
        ),
        button(
            "streams.share",
            (
                "بدء بث وتسجيل الكاميرات",
                "Lancer un direct, enregistrer les caméras",
                "Start a stream, register cameras",
            ),
            "POST /streams",
            # The signing key of a camera's bridge, renewed by whoever registers cameras.
            "POST /streams/{stream_id}/event-key",
            act_as=R.OPERATOR,
        ),
        button(
            "streams.stop",
            ("إيقاف البث", "Arrêter le direct", "Stop the stream"),
            "POST /streams/{stream_id}/stop",
            act_as=R.OPERATOR,
        ),
        button("streams.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    # Sensors of the local network (L5b): rain gauges, water levels and temperatures relayed by the gateway beside
    # MediaMTX; a crossed threshold becomes a suggestion in the alert centre, never a message to citizens by itself.
    page(
        "sensors",
        "forecast",
        "/sensors",
        ("الحساسات", "Capteurs", "Sensors"),
        ("* /sensors",),
        button(
            "sensors.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /sensors",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "sensors.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /sensors/{sensor_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "sensors.key",
            ("تجديد مفتاح الحساس", "Renouveler la clé", "Rotate the key"),
            "POST /sensors/{sensor_id}/key",
            act_as=R.OPS_MANAGER,
            flags="safety",
        ),
        button(
            "sensors.delete",
            ("أرشفة", "Archiver", "Archive"),
            "POST /sensors/{sensor_id}/archive",
            act_as=R.OPS_MANAGER,
        ),
        button("sensors.search", ("البحث", "Recherche", "Search")),
    ),
    # Phase L5b (design-l5 §3.2): the watch towers, their field of view on the map and the fire or smoke their edge
    # computers confirm; an event becomes a suggestion in the alert centre, never an automatic report.
    page(
        "towers",
        "vision",
        "/towers",
        ("أبراج المراقبة", "Tours de guet", "Watch towers"),
        ("* /towers",),
        button(
            "towers.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /towers",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "towers.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /towers/{tower_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "towers.key",
            ("تجديد مفتاح حاسوب البرج", "Renouveler la clé de la tour", "Rotate the tower key"),
            "POST /towers/{tower_id}/key",
            act_as=R.OPS_MANAGER,
            flags="safety",
        ),
        button(
            "towers.delete",
            ("أرشفة", "Archiver", "Archive"),
            "POST /towers/{tower_id}/archive",
            act_as=R.OPS_MANAGER,
        ),
        button("towers.search", ("البحث", "Recherche", "Search")),
    ),
    # Phase L5b (design-l5 §3.3): the drones as read-only sources, their position and camera cone on the map, the
    # work areas and no-fly zones the room draws, and the alerts. Nothing is ever sent to a drone.
    page(
        "drones",
        "vision",
        "/drones",
        ("الدرون", "Drones", "Drones"),
        ("* /drones",),
        button(
            "drones.register",
            ("تسجيل درون", "Enregistrer un drone", "Register a drone"),
            "POST /drones",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "drones.zones",
            ("رسم مناطق العمل والحظر", "Zones de travail et d'exclusion", "Work and no-fly zones"),
            "POST /drones/zones",
            "PUT /drones/zones/{zone_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "drones.ack",
            ("الإقرار بتنبيه الدرون", "Accuser réception d'une alerte", "Acknowledge an alert"),
            "POST /drones/alerts/{alert_id}/ack",
            act_as=R.OPERATOR,
        ),
        button(
            "drones.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /drones/{drone_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "drones.delete",
            ("أرشفة", "Archiver", "Archive"),
            "POST /drones/{drone_id}/archive",
            act_as=R.OPS_MANAGER,
        ),
        button("drones.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "calls",
        "reports",
        "/calls",
        ("المكالمات", "Appels", "Calls"),
        ("* /calls", "* /telephony"),
        button(
            "calls.dial",
            ("الهاتف", "Téléphone", "Softphone"),
            "POST /calls/dial",
            "POST /telephony/credentials",
            act_as=R.OPERATOR,
        ),
        button(
            "calls.link",
            ("ربط المكالمة", "Rattacher l'appel", "Link the call"),
            "POST /calls/{call_id}/link",
            act_as=R.OPERATOR,
        ),
        button(
            "calls.transfer",
            ("التحويل إلى 198", "Transférer au 198", "Transfer to 198"),
            "POST /calls/{call_id}/transfer-198",
            act_as=R.OPERATOR,
        ),
        # Call transcription (Yamen 2026-12-06): the text of the call, live and after it, reviewed then approved.
        button(
            "calls.transcript",
            ("تفريغ المكالمة", "Transcription de l'appel", "Call transcript"),
            "GET /calls/{call_id}/transcript",
            "GET /calls/{call_id}/transcript/export",
            act_as=R.OPERATOR,
        ),
        button(
            "calls.transcript_edit",
            ("تحيين النص", "Corriger le texte", "Edit the text"),
            "PUT /calls/{call_id}/transcript",
            act_as=R.OPERATOR,
        ),
        button(
            "calls.transcript_approve",
            ("اعتماد النص", "Valider le texte", "Approve the text"),
            "POST /calls/{call_id}/transcript/approve",
            act_as=R.OPERATOR,
        ),
        button(
            "calls.line",
            ("مكالمة على الخط القار", "Appel sur la ligne fixe", "Desk-line call"),
            "POST /calls/line",
            "POST /calls/{call_id}/line/end",
            "POST /calls/{call_id}/transcript/audio",
            act_as=R.OPERATOR,
        ),
        button("calls.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    page(
        "resource_requests",
        "reports",
        "/resource-requests",
        ("طلبات الموارد", "Demandes de moyens", "Resource requests"),
        ("* /resource-requests",),
        button(
            "resource_requests.decide",
            ("قبول الطلب أو رفضه", "Accepter ou refuser", "Approve or refuse"),
            "POST /resource-requests/{request_id}/approve",
            "POST /resource-requests/{request_id}/refuse",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "resource_requests.cancel",
            ("إلغاء الطلب", "Annuler la demande", "Cancel the request"),
            "POST /resource-requests/{request_id}/cancel",
            act_as=R.OPERATOR,
        ),
        button("resource_requests.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "resources",
        "fleet",
        "/resources",
        ("الوحدات والموارد", "Unités et moyens", "Units and resources"),
        ("* /resources", "* /units"),
        button(
            "resources.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /units",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "resources.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /units/{unit_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "resources.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /units/{unit_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "resources.cards",
            ("بطاقات الوسائل (إدارة الصيانة)", "Fiches des véhicules (maintenance)", "Vehicle cards (maintenance)"),
            "POST /resources",
            "PUT /resources/{resource_id}",
            "DELETE /resources/{resource_id}",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button("resources.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "coverage",
        "opscentres",
        "/coverage",
        ("التغطية الحية", "Couverture en direct", "Live coverage"),
        ("* /coverage",),
    ),
    page(
        "inventory",
        "fleet",
        "/inventory",
        ("سجل الموارد", "Inventaire", "Inventory"),
        ("* /inventory",),
        tab("inventory.agents", ("الأعوان", "Agents", "Personnel"), "GET /inventory/agents", flags="personal"),
        # OS3 (Yamen 2026-11-11): the staff belong to the personnel department, the vehicles and the equipment to the
        # maintenance department (page "fleet"); the rooms read them.
        button(
            "inventory.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /inventory/agents",
            flags="personal",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "inventory.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /inventory/agents/{agent_id}",
            flags="personal",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "inventory.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /inventory/agents/{agent_id}",
            flags="personal",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "inventory.transfer",
            ("نقلة الأعوان بين الولايات", "Mutations entre gouvernorats", "Transfers between gouvernorats"),
            "POST /inventory/agents/{agent_id}/transfers",
            "POST /inventory/transfers/{transfer_id}/accept",
            "POST /inventory/transfers/{transfer_id}/refuse",
            "POST /inventory/transfers/{transfer_id}/cancel",
            flags="personal",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "inventory.catalogue",
            ("أصناف الموارد", "Catalogue", "Catalogue"),
            "POST /inventory/catalogue",
            "PATCH /inventory/catalogue/{key}",
            flags="national",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "inventory.import",
            ("استيراد ملف", "Importer", "Import a file"),
            "POST /inventory/imports",
            "POST /inventory/import-profiles",
            "DELETE /inventory/import-profiles/{profile_id}",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "inventory.verify",
            ("تأكيد سجل الوحدة", "Valider l'unité", "Verify a unit"),
            "POST /inventory/units/{unit_id}/verify",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "inventory.search",
            ("البحث عبر الولايات وتصديره", "Recherche et export", "Search and export"),
            "POST /inventory/search",
            "POST /inventory/search/export",
            act_as=R.OPERATOR,
        ),
    ),
    # ------------------------------------------------------------------ fleet and maintenance (OS3)
    page(
        "fleet",
        "fleet",
        "/fleet",
        ("الأسطول", "Parc de véhicules", "Fleet"),
        ("* /inventory/vehicles", "* /inventory/stock", "* /inventory/vehicle-events"),
        tab(
            "fleet.maintenance",
            ("الأعطاب والصيانة", "Pannes et entretien", "Faults and maintenance"),
            nav="/fleet/maintenance",
        ),
        tab("fleet.archive", ("أرشيف الوسائل المطروحة", "Véhicules réformés", "Decommissioned"), nav="/fleet/archive"),
        # OS3-3: readiness and the cost of maintenance per gouvernorat and month.
        tab(
            "fleet.report",
            ("التقرير الشهري: الجاهزية والكلفة", "Rapport mensuel : disponibilité et coût", "Monthly report"),
            "GET /inventory/fleet-report",
            nav="/fleet/report",
        ),
        tab(
            "fleet.log",
            ("سجل الوسائل", "Journal des véhicules", "Vehicle log"),
            "GET /inventory/vehicle-events",
            nav="/fleet/log",
        ),
        button(
            "fleet.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /inventory/vehicles",
            "POST /inventory/stock",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "fleet.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /inventory/vehicles/{vehicle_id}",
            "PATCH /inventory/stock/{stock_id}",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "fleet.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /inventory/vehicles/{vehicle_id}",
            "DELETE /inventory/stock/{stock_id}",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "fleet.maintenance_actions",
            ("الصيانة والطرح", "Entretien et réforme", "Maintenance and decommissioning"),
            "POST /inventory/vehicles/{vehicle_id}/maintenance",
            "POST /inventory/vehicles/{vehicle_id}/maintenance/end",
            "POST /inventory/vehicles/{vehicle_id}/retire",
            # OS3-3: the cost of a stay entered later, when the invoice arrives.
            "POST /inventory/vehicle-events/{event_id}/cost",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "fleet.state",
            ("تغيير وضعية الوسيلة (القاعة)", "État opérationnel (salle)", "Operational state (room)"),
            "POST /inventory/vehicles/{vehicle_id}/state",
            act_as=R.OPERATOR,
        ),
        # OS17 (Yamen 2026-11-17): the large screen of a centre or of the operations room, bound to a device.
        tab(
            "fleet.screens",
            ("شاشات العرض", "Écrans d'affichage", "Display screens"),
            "GET /screens",
            "GET /screens/items",
            "GET /screens/kinds",
            nav="/fleet/screens",
        ),
        button(
            "fleet.screens_pair",
            ("ربط شاشة وسحب ربطها", "Associer et retirer un écran", "Pair and revoke a screen"),
            "POST /screens",
            "DELETE /screens/{screen_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "fleet.screens_settings",
            ("إعدادات الشاشة (الصفحات، الألوان، اللغة)", "Réglages de l'écran", "Screen settings"),
            "PATCH /screens/{screen_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "fleet.screens_items",
            (
                "معطيات مهمة وأخبار وتعليمات وتسليم المناوبة",
                "Faits importants, nouvelles, consignes, relève",
                "Key facts, news, instructions, handover",
            ),
            "POST /screens/items",
            "PATCH /screens/items/{item_id}",
            "DELETE /screens/items/{item_id}",
            act_as=R.OPERATOR,
        ),
        # The kinds of those lines (alert, handover, a team leader's or the regional director's instruction ...): the
        # managers add others, rename them, give them a tone and an icon, set them aside, remove an added one or hide a
        # built-in one for their room (in cascade, after a warning).
        button(
            "fleet.screens_kinds",
            ("أنواع الأخبار والمعطيات (المحاور)", "Types d'informations (axes)", "Kinds of lines (axes)"),
            "POST /screens/kinds",
            "PATCH /screens/kinds/{kind_key}",
            "DELETE /screens/kinds/{kind_key}",
            "POST /screens/kinds/{kind_key}/hide",
            "DELETE /screens/kinds/{kind_key}/hide",
            act_as=R.OPS_MANAGER,
        ),
        # What the bound devices read (their own route is outside the catalogue): hidden for everyone, nationally or in
        # one gouvernorat, the televisions there show «الشاشة موقوفة»; the room's preview follows it.
        button(
            "fleet.screens_display",
            ("عرض الشاشة على الأجهزة المربوطة", "Affichage sur les écrans associés", "Display on the paired screens"),
            "GET /screens/{screen_id}/board",
        ),
        button("fleet.search", ("البحث", "Recherche", "Search")),
    ),
    # OS11 (Yamen 2026-11-17/19): the link with the Office's Traccar server, the tab «أجهزة التتبع» of the fleet and
    # the vehicle card of the map. The system administrator holds the link (national); the maintenance department
    # links the devices of its gouvernorat; the card is shown to whoever sees the vehicles layer.
    page(
        "tracking",
        "fleet",
        "/fleet/tracking",
        ("أجهزة التتبع (Traccar)", "Traceurs (Traccar)", "Trackers (Traccar)"),
        ("* /tracking",),
        tab(
            "tracking.devices",
            ("الأجهزة والوسائل المرتبطة بها", "Traceurs et véhicules", "Devices and their vehicles"),
            "GET /tracking/devices",
            "GET /tracking/devices/export",
            "GET /tracking/link",
            nav="/fleet/tracking",
        ),
        button(
            "tracking.link",
            (
                "إعدادات الربط: العنوان والرمز وطريقة النقل (سحب أو دفع)",
                "Réglages du lien : adresse, jeton, mode (tirer ou pousser)",
                "Link settings: address, token, transfer mode (pull or push)",
            ),
            "PUT /tracking/link",
            "POST /tracking/link/test",
            "POST /tracking/link/push-secret",
            "POST /tracking/sync",
            "GET /tracking/groups",
            "PATCH /tracking/groups/{traccar_id}",
            flags="national fixed",
        ),
        button(
            "tracking.match",
            ("ربط جهاز بوسيلة أو تجاهله", "Associer un traceur à un véhicule", "Link a device to a vehicle"),
            "PATCH /tracking/devices/{traccar_id}",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        tab(
            "tracking.card",
            (
                "بطاقة الوسيلة على الخريطة: السرعة والعدّاد والمسافة والزمن",
                "Fiche du véhicule sur la carte",
                "Vehicle card on the map",
            ),
            "GET /tracking/vehicles/{resource_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.path",
            ("مسار الوسيلة (48 ساعة على الأكثر)", "Trajet du véhicule (48 h)", "Vehicle path (48 h at most)"),
            "GET /tracking/vehicles/{resource_id}/path",
            act_as=R.OPS_MANAGER,
        ),
        # OS11 package B (Yamen 2026-11-19): the odometer and its correction, the oil changes, the fuel vouchers and
        # refuels, the consumption and the costs of the vehicles. Each directorate sees its own vehicles; the central
        # room and the inspector general see all; the odometer correction is the system administrator's or a grantee's.
        tab(
            "tracking.odometer",
            ("المواقع والعدّاد", "Positions et compteur", "Positions and odometer"),
            "GET /tracking/odometer",
            "GET /tracking/odometer/export",
            "GET /tracking/odometer/fixes",
            "GET /tracking/odometer/fixes/export",
            nav="/fleet/tracking/odometer",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.odo_fix",
            (
                "تصحيح عدّاد جهاز التتبع (القراءة الصحيحة وسببها)",
                "Corriger le compteur du traceur",
                "Correct the tracker's odometer",
            ),
            "POST /tracking/vehicles/{resource_id}/odometer-fix",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        tab(
            "tracking.oil",
            ("تغيير الزيوت", "Vidanges", "Oil changes"),
            "GET /tracking/oil",
            "GET /tracking/oil/export",
            "GET /tracking/oil/summary",
            "GET /tracking/oil/summary/export",
            "GET /tracking/vehicles/{resource_id}/oil",
            nav="/fleet/tracking/oil",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.oil_add",
            ("تسجيل تغيير زيت", "Enregistrer une vidange", "Record an oil change"),
            "POST /tracking/vehicles/{resource_id}/oil",
            act_as=R.OPERATOR,
        ),
        button(
            "tracking.oil_edit",
            ("تعديل تغيير زيت", "Modifier une vidange", "Edit an oil change"),
            "PATCH /tracking/oil/{change_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "tracking.oil_delete",
            ("حذف تغيير زيت سُجّل خطأ", "Supprimer une vidange erronée", "Delete an oil change recorded by mistake"),
            "DELETE /tracking/oil/{change_id}",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "tracking.vouchers",
            ("جذاذات الوقود", "Bons de carburant", "Fuel vouchers"),
            "GET /tracking/vouchers",
            "GET /tracking/vouchers/export",
            "GET /tracking/vouchers/{voucher_id}/pdf",
            nav="/fleet/tracking/vouchers",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.voucher_issue",
            ("إصدار جذاذة وقود", "Émettre un bon de carburant", "Issue a fuel voucher"),
            "POST /tracking/vouchers",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.refuel",
            ("تسجيل التزوّد بالجذاذة", "Enregistrer le plein sur bon", "Record the refuel on its voucher"),
            "POST /tracking/vouchers/{voucher_id}/refuel",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.voucher_cancel",
            ("إلغاء جذاذة لم تُستعمل", "Annuler un bon non utilisé", "Cancel an unused voucher"),
            "POST /tracking/vouchers/{voucher_id}/cancel",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "tracking.fuel",
            ("الوقود والاستهلاك", "Carburant et consommation", "Fuel and consumption"),
            "GET /tracking/fuel",
            "GET /tracking/fuel/export",
            nav="/fleet/tracking/fuel",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "tracking.costs",
            ("تكاليف الوسائل", "Coûts des véhicules", "Vehicle costs"),
            "GET /tracking/costs",
            "GET /tracking/costs/export",
            nav="/fleet/tracking/costs",
            act_as=R.OPS_MANAGER,
        ),
        # The fuel month (Yamen 2026-11-30, the ideas of the Sfax «Gazoil» application): the month's budget against the
        # Agilis card, and the reconciliation of each vehicle (km written, read by the GPS, kept); then the same litres
        # by unit and by intervention. The directorate types the budget and the tanks; the maintenance department
        # decides a disagreement and closes the month.
        tab(
            "tracking.fuel_month",
            (
                "شهر الوقود: الميزانية والمقابلة والاعتماد",
                "Mois carburant : budget et rapprochement",
                "Fuel month: budget and reconciliation",
            ),
            "GET /tracking/fuel-month",
            "GET /tracking/fuel-month/export",
            "GET /tracking/fuel-month/report",
            nav="/fleet/tracking/month",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.fuel_budget",
            (
                "إدخال ميزانية الشهر ورصيد بطاقة Agilis",
                "Saisir le budget du mois et le solde Agilis",
                "Enter the month's budget and the Agilis balance",
            ),
            "PUT /tracking/fuel-month/budget",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.fuel_tank",
            (
                "إدخال مستوى الخزان أو خروج الوسيلة من الخدمة",
                "Saisir le niveau du réservoir ou la mise hors service",
                "Enter the tank level or the vehicle out of service",
            ),
            "PUT /tracking/fuel-month/vehicles/{resource_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.fuel_decide",
            (
                "قرار قسم الصيانة في خلاف بين المكتوب وGPS",
                "Décision de la maintenance sur un écart compteur et GPS",
                "Maintenance decision on a gap between the odometer and the GPS",
            ),
            "POST /tracking/fuel-month/vehicles/{resource_id}/decision",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "tracking.fuel_close",
            ("إغلاق شهر الوقود واعتماده", "Clôturer le mois carburant", "Close the fuel month"),
            "POST /tracking/fuel-month/close",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        # The Agilis cards (Yamen 2026-11-30): the main card of the directorate loaded at the start of the year, the
        # card of each vehicle fed from it as needed; each card's balance, the vehicles' interventions and km (the
        # tracker's beside the written), by month and by year.
        tab(
            "tracking.fuel_cards",
            (
                "بطاقات Agilis: الرصيد والتغذية",
                "Cartes Agilis : soldes et recharges",
                "Agilis cards: balances and top-ups",
            ),
            "GET /tracking/cards",
            "GET /tracking/cards/export",
            "GET /tracking/cards/movements",
            "GET /tracking/cards/movements/export",
            "GET /tracking/cards/overview",
            "GET /tracking/cards/overview/export",
            nav="/fleet/tracking/cards",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.card_load",
            ("تزويد البطاقة الأساسية", "Charger la carte principale", "Load the main card"),
            "POST /tracking/cards/loads",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.card_topup",
            ("تغذية بطاقة وسيلة أو إرجاع رصيد", "Recharger la carte d'un véhicule", "Top up a vehicle's card"),
            "POST /tracking/cards/topups",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.card_number",
            ("رقم البطاقة الأساسية وبطاقات الوسائل", "Numéros des cartes", "Card numbers"),
            "PUT /tracking/cards/numbers",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.card_cancel",
            ("إلغاء حركة بطاقة مع سببها", "Annuler un mouvement de carte", "Cancel a card movement"),
            "POST /tracking/cards/movements/{move_id}/cancel",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "tracking.fuel_consumption",
            (
                "استهلاك الوقود حسب الوحدة والتدخل",
                "Consommation par unité et par intervention",
                "Fuel by unit and by intervention",
            ),
            "GET /tracking/fuel-month/consumption",
            "GET /tracking/fuel-month/consumption/export",
            nav="/fleet/tracking/consumption",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.fleet_settings",
            (
                "إعدادات الأسطول: عتبات الزيت ومعايير الوقود وسعره والآجال",
                "Réglages de la flotte : vidanges, normes, prix, délais",
                "Fleet settings: oil plans, fuel norms and price, delays",
            ),
            "GET /tracking/settings",
            "PUT /tracking/settings",
            flags="national",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        # Stops outside the stations (Yamen 2026-11-30, additions/gasoil-app): the stops of the tracked vehicles far
        # from any unit or excluded site, set against the interventions recorded, for verification only (never counted
        # as an intervention). The room reviews them; the administrator sets the thresholds and the excluded sites.
        tab(
            "tracking.stops",
            ("التوقفات خارج الثكنات", "Arrêts hors casernes", "Stops outside the stations"),
            "GET /tracking/stops",
            "GET /tracking/stops/export",
            "GET /tracking/stops/summary",
            "GET /tracking/stops/summary/export",
            "GET /tracking/stops/monthly",
            "GET /tracking/stops/monthly/export",
            "GET /tracking/stops/hotspots",
            "GET /tracking/stops/hotspots/export",
            "GET /tracking/stops/layer",
            "GET /tracking/stops/settings",
            "GET /tracking/stops/{stop_id}/candidates",
            "GET /tracking/stop-sites",
            "GET /tracking/stop-sites/export",
            nav="/fleet/tracking/stops",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.stops_review",
            (
                "التحقق من توقف: تدخل سُجّل أو ليس تدخلًا وسببه",
                "Vérifier un arrêt : intervention enregistrée ou non",
                "Review a stop: a recorded intervention or not",
            ),
            "POST /tracking/stops/{stop_id}/review",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.stop_sites_add",
            ("إضافة موقع مستثنى", "Ajouter un site exclu", "Add an excluded site"),
            "POST /tracking/stop-sites",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.stop_sites_edit",
            ("تحيين موقع مستثنى", "Modifier un site exclu", "Edit an excluded site"),
            "PATCH /tracking/stop-sites/{site_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.stop_sites_archive",
            ("أرشفة موقع مستثنى", "Archiver un site exclu", "Archive an excluded site"),
            "POST /tracking/stop-sites/{site_id}/archive",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "tracking.stops_settings",
            (
                "عتبات التوقفات (المدة والشعاع والبعد عن الثكنة) وإعادة قراءة فترة",
                "Seuils des arrêts et relecture d'une période",
                "Stop thresholds and reading a period again",
            ),
            "PUT /tracking/stops/settings",
            "POST /tracking/stops/scan",
            flags="national",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "tracking.stops_window",
            (
                "تنبيه «تدخل غير مسجّل محتمل» في نافذة القرار",
                "Alerte « intervention non enregistrée possible » (fenêtre de décision)",
                "«Possible unrecorded intervention» in the decision window",
            ),
            act_as=R.OPS_MANAGER,
        ),
        button("tracking.search", ("البحث", "Recherche", "Search")),
    ),
    # OS6 (Yamen 2026-11-16): the consumables on the vehicles and their expiry, a tab of the fleet and of the vehicle
    # card. The system administrator reveals or withdraws the whole idea here (hidden for everyone, the mission
    # records take nothing from the vehicles), and grants each button to whoever he chooses.
    page(
        "consumables",
        "fleet",
        "/fleet/consumables",
        ("المستهلكات والصلاحية", "Consommables et péremption", "Consumables and expiry"),
        ("* /consumables",),
        button(
            "consumables.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /consumables/vehicles/{vehicle_id}/lots",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "consumables.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /consumables/lots/{lot_id}",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "consumables.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /consumables/lots/{lot_id}",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        button(
            "consumables.standard",
            ("القائمة النموذجية لكل صنف", "Dotation type par véhicule", "Standard kit per vehicle type"),
            "PUT /consumables/standard/{category_key}",
            act_as=R.OPS_MANAGER,
        ),
        # Yamen 2026-11-16: the general inventory by unit and its export for analytical accounting, and the odometer
        # of the mission record, each revealed or withheld by the system administrator.
        tab(
            "consumables.accounting",
            ("الجرد العام للاستهلاك وتصديره", "Inventaire général et export", "General inventory and export"),
            "GET /consumables/accounting",
            "GET /consumables/accounting.xlsx",
            "GET /consumables/accounting/export",
        ),
        button(
            "consumables.odometer",
            ("عداد الوسيلة في تقرير المهمة", "Compteur dans le compte rendu", "Odometer in the mission record"),
        ),
        # Yamen 2026-11-30: the price of one unit of each consumable, set by the maintenance department and read by
        # everyone else (the agents included); the estimated cost of each mission, unit and intervention follows.
        tab(
            "consumables.prices",
            (
                "أسعار الوحدات والكلفة التقديرية للتدخلات",
                "Prix unitaires et coût estimé des interventions",
                "Unit prices and the estimated cost of interventions",
            ),
            "GET /consumables/prices",
            "GET /consumables/prices/export",
        ),
        button(
            "consumables.prices_edit",
            (
                "تحيين أسعار الوحدات (قسم الصيانة)",
                "Mettre à jour les prix (maintenance)",
                "Update the unit prices (maintenance)",
            ),
            "PUT /consumables/prices",
            flags="national",
            act_as=R.MAINTENANCE_OFFICER,
        ),
        # Yamen 2026-11-30 (the «Gazoil» application): the engine or pump hour meter, for a vehicle that works standing.
        button(
            "consumables.hours",
            (
                "عدّاد ساعات المحرك أو المضخة في تقرير المهمة",
                "Compteur horaire du moteur ou de la pompe",
                "Engine or pump hour meter in the mission record",
            ),
        ),
        # Yamen 2026-11-30: the fuel of each mission and its cost (litres typed, else the distance at the norm of the
        # vehicle's type), by intervention and by unit, in the general inventory and its export.
        button(
            "consumables.fuel",
            ("احتساب استهلاك المحروقات وكلفته", "Consommation de carburant et coût", "Fuel consumption and its cost"),
        ),
        button("consumables.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "crew",
        "opscentres",
        "/crew",
        ("الفرق الميدانية", "Équipes", "Crews"),
        ("* /crew-devices", "* /crew-alerts", "* /shifts"),
        button(
            "crew.devices",
            ("سحب جهاز", "Révoquer un appareil", "Revoke a device"),
            "POST /crew-devices/{device_id}/revoke",
            flags="fixed",
        ),
        button(
            "crew.alerts",
            ("الاطلاع على تنبيه", "Marquer vue", "Mark seen"),
            "POST /crew-alerts/{alert_id}/seen",
            act_as=R.OPERATOR,
        ),
        flags="personal",
    ),
    page(
        "field_agents",
        "opscentres",
        "/crew/agents",
        ("فريق النوبة وأجهزة الأعوان", "Agents et appareils", "Agents and phones"),
        ("GET /field-agents",),
        button(
            "field_agents.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /field-agents",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "field_agents.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /field-agents/{agent_id}",
            "POST /field-agents/{agent_id}/code",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "field_agents.disable",
            ("تعطيل جهاز أو حذف حساب", "Désactiver, supprimer", "Disable, delete"),
            "POST /field-agents/{agent_id}/disable",
            "POST /field-agents/{agent_id}/delete",
            flags="fixed",
            act_as=R.OPS_MANAGER,
        ),
        button("field_agents.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    page(
        "schedule",
        "opscentres",
        "/schedule",
        ("البرمجة", "Programme", "Programme"),
        ("* /schedule",),
        tab("schedule.progress", ("نسبة الإنجاز", "Taux de réalisation", "Completion"), "GET /schedule/progress"),
        button(
            "schedule.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /schedule/periods",
            "POST /schedule/periods/{period_id}/items",
            act_as=R.OPERATOR,
        ),
        button(
            "schedule.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /schedule/periods/{period_id}",
            "PUT /schedule/items/{item_id}",
            "POST /schedule/periods/{period_id}/copy-previous",
            "POST /schedule/periods/{period_id}/apply-template",
            act_as=R.OPERATOR,
        ),
        button(
            "schedule.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /schedule/periods/{period_id}",
            "DELETE /schedule/items/{item_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "schedule.suggestions",
            ("الأنشطة المقترحة", "Activités suggérées", "Suggested activities"),
            "POST /schedule/periods/{period_id}/suggestions/{key}/accept",
            "POST /schedule/periods/{period_id}/suggestions/{key}/dismiss",
            act_as=R.OPERATOR,
        ),
        button(
            "schedule.templates",
            ("النماذج", "Modèles", "Templates"),
            "POST /schedule/periods/{period_id}/template",
            "PATCH /schedule/templates/{template_id}",
            "DELETE /schedule/templates/{template_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "schedule.submit",
            ("إرسال للاعتماد", "Envoyer", "Send for approval"),
            "POST /schedule/periods/{period_id}/submit",
            act_as=R.OPERATOR,
        ),
        button(
            "schedule.approve",
            ("الاعتماد والإرجاع", "Approuver ou renvoyer", "Approve or return"),
            "POST /schedule/periods/{period_id}/approve",
            "POST /schedule/periods/{period_id}/return",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "schedule.follow",
            ("متابعة الأنشطة", "Suivi des activités", "Follow activities up"),
            "POST /schedule/items/{item_id}/status",
            act_as=R.OPERATOR,
        ),
        button(
            "schedule.settings",
            ("طريقة الاعتماد", "Mode d'approbation", "Approval path"),
            "PUT /schedule/settings/{gouvernorat_code}",
            act_as=R.OPS_MANAGER,
        ),
    ),
    # OS4 (Yamen 2026-11-16): the swaps between agents, the open shifts and the attendance at the start of a duty, a
    # tab of the programmes. The system administrator reveals or withholds the whole idea here, and each button and the
    # «who was on the vehicle» look (personal data, every look logged) to whoever he chooses.
    page(
        "schedule_exchange",
        "opscentres",
        "/schedule/exchange",
        ("التبادل والشواغر والحضور", "Échanges, gardes ouvertes et présence", "Swaps, open shifts and attendance"),
        ("* /schedule/exchange",),
        button(
            "schedule_exchange.approve",
            ("اعتماد التبادل أو رفضه", "Approuver ou refuser un échange", "Approve or refuse a swap"),
            "POST /schedule/exchange/requests/{exchange_id}/approve",
            "POST /schedule/exchange/requests/{exchange_id}/refuse",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "schedule_exchange.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /schedule/exchange/open",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "schedule_exchange.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "POST /schedule/exchange/requests/{exchange_id}/withdraw",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "schedule_exchange.crew",
            ("الطاقم بالأسماء", "Équipage nominatif", "Named crew"),
            "PUT /schedule/exchange/items/{item_id}/slots",
            "POST /schedule/exchange/periods/{period_id}/rotate",
            act_as=R.OPERATOR,
        ),
        button(
            "schedule_exchange.rules",
            ("قواعد التبادل والحضور", "Règles des échanges et de la présence", "Swap and attendance rules"),
            "PUT /schedule/exchange/rules/{gouvernorat_code}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "schedule_exchange.attendance",
            ("تسجيل الحضور ورمز المركز", "Présence et code du centre", "Attendance and station code"),
            "POST /schedule/exchange/attendance/{slot_id}",
            "GET /schedule/exchange/station-code/{unit_id}",
            act_as=R.OPERATOR,
        ),
        tab(
            "schedule_exchange.crew_log",
            ("من كان على الوسيلة", "Qui était à bord", "Who was on the vehicle"),
            "GET /schedule/exchange/crew-log",
        ),
        flags="personal",
    ),
    # ------------------------------------------------------------------ crisis
    # The digital dry run (L5a): dormant, nobody holds it until the administrator grants it (Yamen 2026-10-28); the
    # stop button is never hidden from a room taking part in a run (design-l5.md §7).
    page(
        "drill",
        "disasters",
        "/drills",
        ("العملية البيضاء", "Exercice à blanc", "Dry run"),
        ("* /drills",),
        button(
            "drill.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /drills",
        ),
        button(
            "drill.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /drills/{exercise_id}",
            "POST /drills/{exercise_id}/submit",
            "POST /drills/{exercise_id}/close",
            "POST /drills/{exercise_id}/stress",
        ),
        button(
            "drill.scenario",
            ("السيناريو والحقن", "Scénario et injects", "Scenario and injects"),
            "POST /drills/{exercise_id}/injects",
            "PUT /drills/{exercise_id}/injects/{inject_id}",
            "DELETE /drills/{exercise_id}/injects/{inject_id}",
            "POST /drills/{exercise_id}/generate",
            "POST /drills/{exercise_id}/checklist/read",
            "POST /drills/{exercise_id}/checklist/tasks",
            "POST /drills/{exercise_id}/checklist/tasks/{task_id}/review",
            "POST /drills/{exercise_id}/checklist/approve",
        ),
        button(
            "drill.approve",
            ("موافقة الولاية وسحبها", "Accord du gouvernorat", "Gouvernorat approval"),
            "POST /drills/{exercise_id}/approvals",
        ),
        button("drill.start", ("بدء العملية", "Démarrer", "Start"), "POST /drills/{exercise_id}/start"),
        button("drill.stop", ("إيقاف العملية", "Arrêter", "Stop"), "POST /drills/{exercise_id}/stop", flags="safety"),
        button(
            "drill.respond",
            ("الرد على الحقن", "Répondre", "Answer injects"),
            "POST /drills/{exercise_id}/injects/{inject_id}/responses",
            "POST /drills/{exercise_id}/responses/{response_id}/release",
            "POST /drills/{exercise_id}/checklist/tasks/{task_id}/status",
        ),
        button(
            "drill.evaluate",
            ("التقييم", "Évaluer", "Evaluate"),
            "PUT /drills/{exercise_id}/injects/{inject_id}/evaluation",
        ),
        button("drill.search", ("البحث", "Recherche", "Search")),
        flags="dormant",
    ),
    # The decision window opens through delegations (L4 §5), never through a grant: it can only be hidden.
    page(
        "window",
        "decision",
        "/window",
        ("نافذة القرار", "Fenêtre de décision", "Decision window"),
        ("* /window",),
        tab("window.now", ("الوضع الآن", "Situation actuelle", "Situation now"), "GET /window/now", flags="fixed"),
        tab(
            "window.search",
            ("البحث", "Recherche", "Search"),
            "GET /window/search",
            "GET /window/searches",
            "POST /window/searches",
            "DELETE /window/searches/{search_id}",
            flags="fixed",
        ),
        tab("window.compare", ("المقارنة", "Comparaison", "Comparison"), "GET /window/compare", flags="fixed"),
        button(
            "window.summary",
            ("ملخص مكتوب بالذكاء الاصطناعي", "Synthèse rédigée par l'IA", "AI written summary"),
            "POST /window/summary",
            flags="fixed",
        ),
        button(
            "window.export",
            ("تصدير تقرير", "Exporter un rapport", "Export a report"),
            "POST /window/export",
            flags="fixed",
        ),
        button(
            "window.delegations",
            ("التفويضات", "Délégations", "Delegations"),
            "GET /window/delegates",
            "GET /window/delegations",
            "POST /window/delegations",
            "POST /window/delegations/{delegation_id}/events",
            "POST /window/delegations/{delegation_id}/revoke",
            flags="fixed",
        ),
        button(
            "window.synonyms",
            ("قاموس المرادفات", "Dictionnaire des synonymes", "Synonym dictionary"),
            "POST /window/synonyms",
            "DELETE /window/synonyms/{synonym_id}",
            flags="fixed",
        ),
        flags="fixed",
    ),
    page(
        "command",
        "decision",
        "/command",
        ("لوحة القيادة", "Commandement", "Command"),
        ("GET /crisis/command", "* /directives"),
        button(
            "command.directive",
            ("إصدار تعليمات", "Donner une directive", "Issue a directive"),
            "POST /directives",
            act_as=R.GOVERNOR,
        ),
        button(
            "command.ack",
            ("الاطلاع على التعليمات", "Accuser réception", "Acknowledge"),
            "POST /directives/{directive_id}/ack",
            act_as=R.OPS_MANAGER,
        ),
        # Self-audit item 3 (2026-12-04): the search of the one register of directives.
        button("command.search", ("البحث", "Recherche", "Search")),
        # The platform pulse (Grafana, app/modules/monitoring): the health of reception and of the services for the
        # commander, in light or dark as the screen is.
        tab(
            "command.grafana",
            ("نبض المنظومة (Grafana)", "Pouls de la plateforme (Grafana)", "Platform pulse (Grafana)"),
            "GET /monitoring/command",
        ),
    ),
    page(
        "disasters",
        "disasters",
        "/disasters",
        ("الكوارث: الحوصلة والخريطة", "Catastrophes : bilan et carte", "Disasters: summary and map"),
        ("GET /crisis/disasters",),
    ),
    page(
        "axes",
        "disasters",
        "/axes",
        ("محاور الأزمة", "Axes de crise", "Crisis axes"),
        ("* /crisis",),
        button(
            "axes.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /crisis/axes",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /crisis/axes/{axis_id}",
            "POST /crisis/axes/{axis_id}/escalate",
            "POST /crisis/axes/{axis_id}/close",
            # 0157: the commander's order to reopen a partially closed axis.
            "POST /crisis/axes/{axis_id}/reopen",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.incidents",
            ("حوادث المحور", "Incidents de l'axe", "Axis incidents"),
            "POST /crisis/axes/{axis_id}/incidents",
            "POST /crisis/axes/{axis_id}/incidents/{incident_id}/detach",
            "POST /crisis/axes/{axis_id}/suggestions/{incident_id}/dismiss",
            act_as=R.OPERATOR,
        ),
        button(
            "axes.directives",
            ("تعليمات المحور", "Directives de l'axe", "Axis directives"),
            "POST /crisis/axes/{axis_id}/directives",
            "POST /crisis/directives/{directive_id}/status",
            act_as=R.OPS_MANAGER,
        ),
        # Crisis management, second step (0148): a directive for all the bodies or for listed ones; the room records
        # each contacted body's receipt and execution after its call, and reads what one body is given.
        button(
            "axes.directive_bodies",
            ("استلام الجهات وتنفيذها", "Réception par les organismes", "Bodies' receipt"),
            "POST /crisis/directives/{directive_id}/bodies/{body_id}/status",
            act_as=R.OPERATOR,
        ),
        # After the crisis (0149): lessons learned and recommendations, followed after the axis closes and deposited
        # into its national memory draft.
        tab(
            "axes.lessons",
            ("الدروس المستفادة", "Enseignements", "Lessons learned"),
            "GET /crisis/axes/{axis_id}/lessons",
            "GET /crisis/axes/{axis_id}/lessons/export",
        ),
        button(
            "axes.lessons_add",
            ("إضافة درس أو توصية", "Ajouter un enseignement", "Add a lesson"),
            "POST /crisis/axes/{axis_id}/lessons",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.lessons_edit",
            ("تحيين الدرس ومتابعته", "Modifier, suivre", "Edit, follow up"),
            "PATCH /crisis/lessons/{lesson_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.lessons_drop",
            ("ترك الدرس مع السبب", "Abandonner avec motif", "Drop with a reason"),
            "POST /crisis/lessons/{lesson_id}/drop",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.lessons_deposit",
            ("الإيداع في الذاكرة الوطنية", "Verser à la mémoire nationale", "Deposit into the national memory"),
            "POST /crisis/axes/{axis_id}/lessons/deposit",
            act_as=R.OPS_MANAGER,
        ),
        # Partner bodies' seats in the crisis committee (0156): opened while crisis management is active on the axis,
        # each scoped to its body, sub-unit and field; their structured updates; the automatic attachment of the
        # incoming interventions (off by default) and their routing to the seat whose field covers them.
        tab(
            "axes.seats",
            ("تمثيلية الجهات في لجنة الأزمة", "Représentation des organismes", "Partner bodies' representation"),
            "GET /crisis/axes/{axis_id}/seats",
            "GET /crisis/axes/{axis_id}/seats/export",
            "GET /crisis/axes/{axis_id}/seat-routings",
            "GET /crisis/axes/{axis_id}/seat-routings/export",
        ),
        button(
            "axes.seats_add",
            ("فتح تمثيلية جهة", "Ouvrir une représentation", "Open a representation"),
            "POST /crisis/axes/{axis_id}/seats",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.seats_edit",
            ("تحيين التمثيلية ومجالها", "Modifier la représentation", "Edit the representation"),
            "PATCH /crisis/seats/{seat_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.seats_freeze",
            ("تجميد التمثيلية مع السبب", "Geler avec motif", "Freeze with a reason"),
            "POST /crisis/seats/{seat_id}/freeze",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.auto_attach",
            ("الإلحاق الآلي للبلاغات", "Rattachement automatique", "Automatic attachment"),
            "PUT /crisis/axes/{axis_id}/auto-attach",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "axes.seat_updates",
            ("حيثيات الجهات", "Points des organismes", "Bodies' updates"),
            "GET /crisis/axes/{axis_id}/seat-updates",
            "GET /crisis/axes/{axis_id}/seat-updates/export",
        ),
        button(
            "axes.seat_updates_add",
            ("تدوين حيثيات جهة بالهاتف", "Saisir un point reçu", "Record a phoned update"),
            "POST /crisis/seats/{seat_id}/updates",
            act_as=R.OPERATOR,
        ),
        button(
            "axes.seat_updates_archive",
            ("أرشفة الحيثية مع السبب", "Archiver avec motif", "Archive with a reason"),
            "POST /crisis/seat-updates/{update_id}/archive",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "axes.body_view",
            ("ما تستلمه كل جهة", "Ce que reçoit chaque organisme", "What each body receives"),
            "GET /crisis/bodies/{body_id}/directives",
        ),
        # Yamen 2026-12-04 (0157): a closed axis, a national memory for the partner bodies: the commander opens it,
        # read-only, to the body that asked (or to all of them), and withdraws the opening with its reason.
        # Yamen 2026-12-04: the crisis summary (PDF, Excel, CSV) through the reports engine.
        button(
            "axes.summary_export",
            ("تصدير حوصلة الأزمة", "Exporter la synthèse de crise", "Export the crisis summary"),
            "GET /crisis/axes/{axis_id}/summary/export",
        ),
        tab(
            "axes.memory",
            ("فتح المحور المغلق للجهات", "Axe clos ouvert aux organismes", "Closed axis opened to bodies"),
            "GET /crisis/axes/{axis_id}/shares",
            "GET /crisis/axes/{axis_id}/shares/export",
        ),
        button(
            "axes.memory_share",
            ("فتح المحور لجهة بطلبها", "Ouvrir l'axe à un organisme", "Open the axis to a body"),
            "POST /crisis/axes/{axis_id}/shares",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.memory_withdraw",
            ("سحب الفتح مع السبب", "Retirer l'ouverture", "Withdraw the opening"),
            "POST /crisis/axes/{axis_id}/shares/{share_id}/withdraw",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.relief",
            ("الإجلاء والإيواء والحاجيات", "Évacuation, hébergement, besoins", "Evacuation, shelters, needs"),
            "POST /crisis/axes/{axis_id}/evacuations",
            "PATCH /crisis/axes/{axis_id}/evacuations/{evacuation_id}",
            "POST /crisis/axes/{axis_id}/shelters",
            "PATCH /crisis/axes/{axis_id}/shelters/{shelter_id}",
            "POST /crisis/axes/{axis_id}/needs",
            "POST /crisis/axes/{axis_id}/needs/{need_id}/met",
            act_as=R.OPERATOR,
        ),
        button(
            "axes.sitrep",
            ("تقرير الوضع", "Point de situation", "Situation report"),
            "POST /crisis/axes/{axis_id}/sitreps",
            "POST /crisis/sitreps/{sitrep_id}/send",
            act_as=R.OPS_MANAGER,
        ),
        # OS14 read side (2026-11-16): the axis tab, the map layer and the decision window's line read these routes, so
        # hiding the estimate hides all of them, not only its button.
        tab(
            "axes.exposure_view",
            ("المعرّضون للخطر: التبويب والطبقة", "Population exposée : onglet et couche", "Exposure: tab and layer"),
            "GET /crisis/axes/{axis_id}/exposure",
            "GET /crisis/exposure/map",
        ),
        button(
            "axes.exposure",
            ("حساب المعرّضين للخطر", "Calcul de la population exposée", "Exposure estimate"),
            "POST /crisis/axes/{axis_id}/exposure",
            act_as=R.OPS_MANAGER,
        ),
        # OS12 (2026-11-17): the sheets of every unit of the axis' interventions, and their file for the report.
        tab(
            "axes.unit_logs",
            (
                "سجلات نشاط الوحدات: التبويب والملف",
                "Journaux des unités : onglet et dossier",
                "Unit logs: tab and file",
            ),
            "GET /crisis/axes/{axis_id}/unit-logs",
            "GET /crisis/axes/{axis_id}/unit-logs/print",
        ),
        # OS5 (Yamen 2026-11-17): «الطاقة والإيواء»: the hospitals' capacity activated in the axis, the shelters and
        # isolation centres, the health crisis' figures and suggestions; the commander activates, the room answers.
        tab(
            "axes.capacity",
            ("تبويب الطاقة والإيواء", "Onglet capacité et hébergement", "Capacity and shelter tab"),
            "GET /crisis/axes/{axis_id}/capacity",
        ),
        button(
            "axes.capacity_activate",
            ("تفعيل طاقة المستشفيات وإيقافها", "Activer la capacité hospitalière", "Activate hospital capacity"),
            "POST /crisis/axes/{axis_id}/capacity/activate",
            "POST /crisis/axes/{axis_id}/capacity/stop",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.capacity_transport",
            ("الرد على طلبات المستشفيات للنقل", "Répondre aux demandes de transport", "Answer transport requests"),
            "POST /crisis/axes/{axis_id}/capacity/transports/{transport_id}",
            act_as=R.OPS_MANAGER,
        ),
        # OS15 (2026-11-16): the building cards of the axis, read in its tab and on the disasters map only.
        tab(
            "axes.buildings_view",
            (
                "المباني: التبويب وخريطة الكوارث",
                "Bâtiments : onglet et carte des catastrophes",
                "Buildings: tab and map",
            ),
            "GET /crisis/axes/{axis_id}/buildings",
            "GET /crisis/axes/{axis_id}/buildings/{number}",
            "GET /crisis/buildings/map",
            "GET /crisis/buildings/grid/{kind}",
        ),
        button(
            "axes.buildings",
            (
                "المباني: تحذير العنوان والأحياء",
                "Bâtiments : alerte d'adresse et quartiers",
                "Buildings: address warning and neighbourhoods",
            ),
            "POST /crisis/axes/{axis_id}/buildings/{number}/warning",
            "PUT /crisis/axes/{axis_id}/buildings/sectors",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.checklist",
            ("قراءة المخطط ومراجعة المهام", "Lecture du plan et revue des tâches", "Plan reading and task review"),
            "POST /crisis/axes/{axis_id}/checklist/read",
            "POST /crisis/axes/{axis_id}/checklist/tasks",
            "POST /crisis/axes/{axis_id}/checklist/tasks/{task_id}/review",
            "POST /crisis/axes/{axis_id}/checklist/approve",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "axes.checklist_follow",
            ("متابعة مهام المخطط", "Suivi des tâches du plan", "Follow the plan's tasks"),
            "POST /crisis/axes/{axis_id}/checklist/tasks/{task_id}/status",
            act_as=R.OPERATOR,
        ),
        button(
            "axes.requests",
            ("طلبات الدعم بين الولايات", "Demandes de renfort", "Reinforcement requests"),
            "POST /crisis/requests",
            "POST /crisis/requests/{request_id}/decide",
            act_as=R.OPS_MANAGER,
        ),
        button("axes.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "plans",
        "strategies",
        "/plans",
        ("مخططات التدخل", "Plans d'intervention", "Intervention plans"),
        ("GET /register/plans", "* /register/hazards"),
        button(
            "plans.hazards",
            ("أخطار الولاية", "Risques du gouvernorat", "Gouvernorat hazards"),
            "PUT /register/hazards/{key}",
            act_as=R.OPS_MANAGER,
        ),
        button("plans.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "register",
        "strategies",
        "/register",
        ("السجل", "Registre", "Register"),
        ("* /register",),
        button(
            "register.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /register/documents",
            "POST /register/documents/{document_id}/links",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "register.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /register/documents/{document_id}",
            "PUT /register/documents/{document_id}/file",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "register.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /register/documents/{document_id}",
            "DELETE /register/documents/{document_id}/links/{other_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "register.recommendations",
            ("التوصيات ومتابعتها", "Recommandations", "Recommendations"),
            "POST /register/documents/{document_id}/recommendations",
            "POST /register/recommendations/{recommendation_id}/status",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "register.repeal",
            ("إلغاء وثيقة", "Abroger", "Repeal"),
            "POST /register/documents/{document_id}/repeal",
            act_as=R.OPS_MANAGER,
        ),
        button("register.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "dispatches",
        "strategies",
        "/register/dispatches",
        ("المراسلات", "Envois", "Dispatches"),
        ("* /register/dispatches",),
        button(
            "dispatches.send",
            ("إرسال مراسلة", "Envoyer", "Send"),
            "POST /register/dispatches",
            "PUT /register/dispatches/{dispatch_id}/attachments",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "dispatches.reply",
            ("الرد", "Répondre", "Reply"),
            "POST /register/dispatches/{dispatch_id}/replies",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "dispatches.close",
            ("غلق المراسلة", "Clore", "Close"),
            "POST /register/dispatches/{dispatch_id}/close",
            act_as=R.OPS_MANAGER,
        ),
        # AU1 (Yamen 2026-11-17): the auditor's notes and recommendations reach their recipients here; opening one is
        # the receipt the auditor sees (date and time). Every staff member reads the notes sent to them.
        tab(
            "dispatches.auditor_notes",
            ("ملاحظات المدقق وتوصياته", "Notes et recommandations de l'auditeur", "Auditor's notes"),
            "GET /auditor-notes",
            "POST /auditor-notes/{note_id}/open",
            act_as=R.OPERATOR,
        ),
        button("dispatches.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "committee",
        "decision",
        "/committee",
        ("اللجنة", "Comité", "Committee"),
        ("* /committee",),
        button(
            "committee.level",
            ("مستوى الإنذار", "Niveau d'alerte", "Alert level"),
            "POST /levels",
            act_as=R.LOCAL_COMMITTEE,
        ),
    ),
    page(
        "programmes",
        "strategies",
        "/programmes",
        ("البرامج الموسمية", "Programmes saisonniers", "Seasonal programmes"),
        ("* /programmes",),
        button(
            "programmes.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /programmes",
            "POST /programmes/imports",
            "POST /programmes/{programme_id}/points",
            "POST /programmes/{programme_id}/copy",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "programmes.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /programmes/{programme_id}",
            "PATCH /programmes/{programme_id}/points/{point_id}",
            "POST /programmes/{programme_id}/revisions/{number}/restore",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "programmes.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /programmes/{programme_id}",
            "DELETE /programmes/{programme_id}/points/{point_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "programmes.approve",
            ("الاعتماد والإلغاء", "Approuver ou annuler", "Approve or cancel"),
            "POST /programmes/{programme_id}/approve",
            "POST /programmes/{programme_id}/cancel",
            act_as=R.OPS_MANAGER,
        ),
        button("programmes.search", ("البحث", "Recherche", "Search")),
    ),
    # OS21 (Yamen 2026-11-18, additions/39-event-coverage): the room's securings, a tab «التأمينات» of the programmes
    # in two halves (running, closed). Each type (base or special) is an item of the list ``securing_type`` the
    # administrator hides alone; the central room's view is national; every button below is withheld on its own.
    page(
        "securings",
        "strategies",
        "/programmes/securings",
        ("التأمينات", "Sécurisations", "Securings"),
        ("* /securings",),
        tab(
            "securings.closed",
            ("التأمينات المغلقة وتقارير الغلق", "Sécurisations clôturées et rapports", "Closed securings and reports"),
            "GET /securings/closed",
            "GET /securings/{securing_id}/closure",
            nav="/programmes/securings/closed",
        ),
        tab(
            "securings.national",
            (
                "القاعة المركزية: كل الولايات والتزام الأفراد",
                "Salle centrale : gouvernorats et conformité",
                "Central room: gouvernorats and compliance",
            ),
            "GET /securings/national",
            "PUT /securings/scope",
            "GET /securings/disclosures",
            "POST /securings/disclosures/{disclosure_id}/revoke",
            flags="national",
        ),
        button(
            "securings.disclose",
            ("كشف ولاية لقاعة أو حساب", "Ouvrir un gouvernorat à une salle", "Disclose a gouvernorat to a room"),
            "POST /securings/disclosures",
            flags="national",
        ),
        button(
            "securings.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /securings",
            "POST /securings/{securing_id}/resources",
            "POST /securings/{securing_id}/documents",
            act_as=R.OPERATOR,
        ),
        button(
            "securings.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /securings/{securing_id}",
            "POST /securings/{securing_id}/start",
            "POST /securings/{securing_id}/notes",
            act_as=R.OPERATOR,
        ),
        button(
            "securings.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "POST /securings/{securing_id}/cancel",
            "DELETE /securings/{securing_id}/resources/{link_id}",
            "DELETE /securings/{securing_id}/documents/{doc_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "securings.from_declaration",
            (
                "تحويل تصريح مؤسسة إلى حضور وقائي",
                "Déclaration → présence préventive",
                "Declaration → preventive presence",
            ),
            "POST /securings/from-activity/{activity_id}",
            act_as=R.OPERATOR,
        ),
        button(
            "securings.upgrade",
            ("الترقية إلى تظاهرة كبرى والإرجاع", "Passer en grand événement", "Upgrade to a large event"),
            "POST /securings/{securing_id}/level",
            act_as=R.OPERATOR,
        ),
        button(
            "securings.convert",
            ("تحويل حالة إلى تدخّل", "Convertir un cas en intervention", "Convert a case into an intervention"),
            "POST /securings/{securing_id}/cases/{case_id}/convert",
            act_as=R.OPERATOR,
        ),
        button(
            "securings.review",
            ("اعتماد تقرير القائد أو إعادته", "Approuver ou renvoyer le rapport", "Approve or return the report"),
            "POST /securings/{securing_id}/report/approve",
            "POST /securings/{securing_id}/report/return",
            act_as=R.OPERATOR,
        ),
        button(
            "securings.close",
            ("غلق التأمين بتقرير PDF", "Clôturer avec un rapport PDF", "Close with a PDF report"),
            "POST /securings/{securing_id}/close",
            act_as=R.OPERATOR,
        ),
        button(
            "securings.lessons",
            ("الدروس المستفادة والتوصيات", "Leçons et recommandations", "Lessons and recommendations"),
            "POST /securings/{securing_id}/lessons",
            "PATCH /securings/{securing_id}/lessons/{lesson_id}",
            act_as=R.OPERATOR,
        ),
        tab(
            "securings.ai",
            ("اقتراح الموارد (للاستئناس)", "Suggestion de ressources", "Resource suggestion"),
            "GET /securings/{securing_id}/suggestion",
        ),
        button(
            "securings.types",
            ("إحداث الأنواع الخاصة", "Créer des types spéciaux", "Create special types"),
            "POST /securings/types",
            "PATCH /securings/types/{type_id}",
            act_as=R.OPS_MANAGER,
        ),
        button("securings.search", ("البحث", "Recherche", "Search")),
    ),
    # Phase S (docs/phase-s/design-s.md §2.2): the strategies menu; its own items are the system administrator's.
    page(
        "strategies",
        "strategies",
        "/strategies",
        ("الاستراتيجيات", "Stratégies", "Strategies"),
        ("* /strategies",),
        button(
            "strategies.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /strategies/{key}",
            flags="fixed",
        ),
        button(
            "strategies.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /strategies/{key}",
            flags="fixed",
        ),
        button("strategies.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "snacr",
        "strategies",
        "/snacr",
        ("تحليل المخاطر وتغطيتها", "Analyse et couverture des risques", "Risk analysis and coverage"),
        ("* /snacr",),
        tab(
            "snacr.archive",
            ("أرشيف التدخلات", "Archive des interventions", "Intervention archive"),
            "POST /snacr/datasets",
            "POST /snacr/datasets/preview",
            "POST /snacr/datasets/simulate",
            "POST /snacr/datasets/live",
            "DELETE /snacr/datasets/{year}",
            "POST /snacr/aliases",
            "POST /snacr/damages",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "snacr.edit",
            ("تحيين", "Modifier", "Edit"),
            "POST /snacr/special-risks",
        ),
        button(
            "snacr.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /snacr/special-risks/{risk_id}",
        ),
        button(
            "snacr.plan",
            ("إعداد المخطط واعتماده", "Préparer et approuver le schéma", "Prepare and approve the plan"),
            "POST /snacr/plans",
            "POST /snacr/plans/{plan_id}/approve",
        ),
        button(
            "snacr.study",
            ("إطلاق دراسة SNACR", "Lancer une étude SNACR", "Launch a SNACR study"),
            "POST /snacr/studies",
        ),
    ),
    page(
        "coastal",
        "coastal",
        "/coastal",
        ("الشريط الساحلي", "Littoral", "Coast"),
        ("* /coastal",),
        button(
            "coastal.ack",
            ("الاطلاع على التنبيه", "Accuser réception", "Acknowledge"),
            "POST /coastal/alerts/{alert_id}/ack",
            act_as=R.OPERATOR,
        ),
        button(
            "coastal.settings",
            ("قواعد الشريط الساحلي", "Règles du littoral", "Coast rules"),
            "PUT /coastal/settings",
            flags="national",
            act_as=R.OPS_MANAGER,
        ),
    ),
    # ------------------------------------------------------------------ alerts and content
    page(
        "notifications",
        "alerts",
        "/notifications",
        ("الإشعارات", "Notifications", "Notifications"),
        ("* /notifications", "* /alerts"),
        # OS1 (2026-11-16): the CAP 1.2 side of a message, under the axis of the CAP export.
        tab(
            "notifications.cap",
            ("رسالة CAP 1.2 للإشعار", "Message CAP 1.2 de la notification", "CAP 1.2 message of a notification"),
            "GET /notifications/{message_id}/cap",
        ),
        button(
            "notifications.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /notifications",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "notifications.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /notifications/{message_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "notifications.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /notifications/{message_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "notifications.publish",
            ("النشر والإلغاء", "Publier ou annuler", "Publish or cancel"),
            "POST /notifications/{message_id}/publish",
            "POST /notifications/{message_id}/cancel",
            act_as=R.LOCAL_COMMITTEE,
        ),
        button(
            "notifications.ack",
            ("الاطلاع", "Accuser réception", "Acknowledge"),
            "POST /notifications/{message_id}/acknowledge",
            act_as=R.OPS_MANAGER,
        ),
        # Report 18 (م5): from an institution on fire, its neighbours and the alert form prefilled for them.
        button(
            "notifications.neighbours",
            ("إنذار المؤسسات المجاورة", "Alerter les institutions voisines", "Alert the neighbouring institutions"),
            "GET /notifications/neighbours/{org_id}",
            act_as=R.OPS_MANAGER,
        ),
        # Report 18 (م1, م2): the acknowledgements of a message exported, and a reminder to those still waiting.
        button(
            "notifications.acks_export",
            ("تصدير تأكيدات الاطلاع", "Exporter les accusés de lecture", "Export the read confirmations"),
            "GET /notifications/{message_id}/acks/export",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "notifications.acks_remind",
            ("تذكير من لم يؤكد", "Relancer ceux qui n'ont pas confirmé", "Remind those who have not confirmed"),
            "POST /notifications/{message_id}/acks/remind",
            act_as=R.OPS_MANAGER,
        ),
        # Report 19 (إ4): a published alert updated (CAP «Update»), its earlier versions kept and exported.
        button(
            "notifications.revise",
            ("تحيين إنذار منشور", "Mettre à jour une alerte publiée", "Update a published alert"),
            "POST /notifications/{message_id}/revise",
            act_as=R.LOCAL_COMMITTEE,
        ),
        tab(
            "notifications.revisions",
            ("نسخ الإنذار", "Versions de l'alerte", "Alert versions"),
            "GET /notifications/{message_id}/revisions",
            "GET /notifications/{message_id}/revisions/export",
        ),
        button("notifications.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "weather",
        "forecast",
        "/weather/suggestions",
        ("مقترحات الطقس", "Suggestions météo", "Weather suggestions"),
        ("GET /weather/suggestions", "* /weather/rules", "WRITE /weather/suggestions", "GET /anomalies"),
        button(
            "weather.decide",
            ("قبول المقترح أو رفضه", "Accepter ou écarter", "Accept or dismiss"),
            "POST /weather/suggestions/{suggestion_id}/accept",
            "POST /weather/suggestions/{suggestion_id}/dismiss",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "weather.rules",
            ("قواعد الطقس", "Règles météo", "Weather rules"),
            "PUT /weather/rules",
            act_as=R.OPS_MANAGER,
        ),
        # Report 20 (ط3, ط4): the forecast against what was observed, and what followed each suggestion.
        tab(
            "weather.skill",
            ("نجاعة التنبؤ", "Fiabilité de la prévision", "Forecast skill"),
            "GET /weather/skill",
            "GET /weather/skill/export",
        ),
    ),
    # OS13 (Yamen 2026-11-15): the daily fire readiness level; the administrator reveals or hides the whole idea here.
    page(
        "fire_readiness",
        "forecast",
        "/weather/suggestions/readiness",
        ("مستوى التأهب للحرائق", "Niveau de préparation aux feux", "Fire readiness level"),
        ("* /fire-readiness",),
        button(
            "fire_readiness.decide",
            ("قبول المستوى أو تعديله أو رفضه", "Accepter, modifier ou refuser", "Accept, edit or refuse"),
            "POST /fire-readiness/{proposal_id}/decide",
            act_as=R.OPS_MANAGER,
        ),
    ),
    # OS23 (Yamen 2026-11-17): the extra forecasting sources, GloFAS river discharge and the SPI drought index; the
    # administrator reveals or hides the whole idea here (its map layers, the river window, the river line of the
    # flood advisory, the drought input of the fire readiness level, the river alert suggestions).
    page(
        "forecast_sources",
        "forecast",
        "/weather/suggestions/rivers",
        ("مصادر التنبؤ الإضافية", "Sources de prévision supplémentaires", "Extra forecasting sources"),
        ("GET /forecast-sources",),
        tab(
            "forecast_sources.spi",
            ("مؤشر الجفاف SPI", "Indice de sécheresse SPI", "SPI drought index"),
            "GET /forecast-sources/spi",
            nav="/weather/suggestions/rivers/spi",
        ),
        button(
            "forecast_sources.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /forecast-sources/rivers",
            flags="fixed",
        ),
        button(
            "forecast_sources.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /forecast-sources/rivers/{point_id}",
            flags="fixed",
        ),
        button(
            "forecast_sources.delete",
            ("أرشفة", "Archiver", "Archive"),
            "POST /forecast-sources/rivers/{point_id}/archive",
            flags="fixed",
        ),
        button(
            "forecast_sources.key",
            ("مفاتيح Copernicus و Open-Meteo", "Clés Copernicus et Open-Meteo", "Copernicus and Open-Meteo keys"),
            "GET /forecast-sources/key/{source}",
            "PUT /forecast-sources/key/{source}",
            "POST /forecast-sources/key/{source}/test",
            flags="fixed",
        ),
    ),
    page(
        "safety_tips",
        "alerts",
        "/safety-tips",
        ("نصائح السلامة", "Conseils de sécurité", "Safety tips"),
        ("* /safety-tips",),
        button(
            "safety_tips.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /safety-tips",
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "safety_tips.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /safety-tips/{tip_id}",
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "safety_tips.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /safety-tips/{tip_id}",
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "safety_tips.publish",
            ("النشر والسحب", "Publier ou retirer", "Publish or withdraw"),
            "POST /safety-tips/{tip_id}/publish",
            "POST /safety-tips/{tip_id}/unpublish",
            act_as=R.CONTENT_EDITOR,
        ),
        button("safety_tips.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "emergency_guide",
        "alerts",
        "/emergency-guide",
        ("دليل الطوارئ", "Guide d'urgence", "Emergency guide"),
        ("* /emergency-guide",),
        button(
            "emergency_guide.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /emergency-guide/topics",
            "POST /emergency-guide/topics/{topic_id}/items",
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "emergency_guide.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /emergency-guide/topics/{topic_id}",
            "POST /emergency-guide/topics/{topic_id}/move",
            "PATCH /emergency-guide/items/{item_id}",
            "POST /emergency-guide/items/{item_id}/move",
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "emergency_guide.delete",
            ("إخفاء", "Masquer", "Hide"),
            act_as=R.CONTENT_EDITOR,
        ),
        button(
            "emergency_guide.validate",
            ("المصادقة الطبية", "Validation médicale", "Medical validation"),
            "POST /emergency-guide/items/{item_id}/validate",
            act_as=R.CONTENT_EDITOR,
        ),
    ),
    page(
        "contact",
        "alerts",
        "/contact",
        ("اتصل بنا", "Contact", "Contact"),
        ("* /contact",),
        button(
            "contact.act",
            ("معالجة الطلب", "Traiter la demande", "Handle the request"),
            "POST /contact/{request_id}/actions",
            act_as=R.OPS_MANAGER,
        ),
        button("contact.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    # ------------------------------------------------------------------ people
    page(
        "volunteers",
        "citizens",
        "/volunteers",
        ("المتطوعون", "Bénévoles", "Volunteers"),
        ("* /volunteers",),
        button(
            "volunteers.review",
            ("دراسة الطلب", "Examiner", "Review"),
            "POST /volunteers/{volunteer_id}/review",
            act_as=R.OPS_MANAGER,
        ),
        button("volunteers.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    page(
        "personnel",
        "hr",
        "/personnel",
        ("التصرف في الأفراد", "Gestion du personnel", "Personnel management"),
        ("* /personnel",),
        tab(
            "personnel.absences",
            ("الغيابات والإجازات", "Absences et congés", "Absences and leave"),
            "GET /personnel/absences",
            nav="/personnel/absences",
        ),
        tab(
            "personnel.strength",
            ("الموجود العام", "Effectif général", "General strength"),
            "GET /personnel/strength",
            nav="/personnel/strength",
        ),
        button(
            "personnel.file",
            ("الملف الإداري للعون", "Dossier administratif", "Administrative file"),
            "GET /personnel/agents/{agent_id}",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "personnel.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /personnel/agents",
            "POST /personnel/absences",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "personnel.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /personnel/agents/{agent_id}",
            "POST /personnel/agents/{agent_id}/events",
            "PATCH /personnel/absences/{absence_id}",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "personnel.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "POST /personnel/events/{event_id}/cancel",
            "POST /personnel/absences/{absence_id}/cancel",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button("personnel.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    # OS16 (Yamen 2026-11-18): the continuous training, a tab of the personnel management. The system administrator
    # grants the whole page to the training team (a group) acting as the personnel department on these routes only.
    page(
        "training",
        "hr",
        "/personnel/training",
        ("التكوين المستمر: المكتبة بالمحاور", "Formation continue : bibliothèque", "Continuous training: library"),
        ("* /training",),
        tab(
            "training.bank",
            ("قاعدة الأسئلة والإجابات", "Banque de questions", "Question bank"),
            "GET /training/questions",
            nav="/personnel/training/bank",
        ),
        tab(
            "training.media",
            ("الفيديوهات وملفات PDF", "Vidéos et PDF", "Videos and PDF files"),
            "GET /training/media",
            "GET /training/media/{media_id}/url",
            nav="/personnel/training/media",
        ),
        tab(
            "training.campaigns",
            ("الحملات التحسيسية", "Campagnes", "Campaigns"),
            "GET /training/campaigns",
            "GET /training/campaigns/{campaign_id}",
            nav="/personnel/training/campaigns",
        ),
        tab(
            "training.board",
            ("متابعة المراكز", "Suivi des centres", "Centres follow-up"),
            "GET /training/board",
            nav="/personnel/training/board",
        ),
        tab(
            "training.results",
            ("كشف النتائج للفترة", "Relevé des résultats", "Results sheet"),
            "GET /training/results",
            "GET /training/results.xlsx",
            "GET /training/results/export",
            nav="/personnel/training/results",
        ),
        tab(
            "training.suggestions",
            ("مقترحات الأدوات المحلية", "Propositions des outils locaux", "Local tools' proposals"),
            "GET /training/suggestions",
            nav="/personnel/training/suggestions",
        ),
        tab(
            "training.slots",
            ("أوقات التكوين في المناوبات", "Créneaux dans les gardes", "Training times in duties"),
            "GET /training/slots",
            nav="/personnel/training/slots",
        ),
        tab(
            "training.sync",
            ("المزامنة مع التطبيقات", "Synchronisation des applications", "Sync with the apps"),
            "GET /training/sync",
            nav="/personnel/training/sync",
        ),
        button(
            "training.agent",
            ("تكوين العون في ملفه", "Formation de l'agent", "The agent's training"),
            "GET /training/agents/{agent_id}",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.add",
            ("إضافة محور", "Ajouter un axe", "Add a topic"),
            "POST /training/topics",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.topics",
            ("إضافة المحاور وتحيينها", "Gérer les axes", "Manage the axes"),
            "PATCH /training/topics/{topic_id}",
            "POST /training/topics/{topic_id}/visibility",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.delete",
            ("حذف محور", "Supprimer un axe", "Delete a topic"),
            "DELETE /training/topics/{topic_id}",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.edit",
            ("تحرير الدروس ونشر التحيين", "Rédiger et publier les leçons", "Write and publish lessons"),
            "POST /training/lessons",
            "PATCH /training/lessons/{lesson_id}",
            "PUT /training/lessons/{lesson_id}/questions",
            "POST /training/lessons/{lesson_id}/publish",
            "POST /training/lessons/{lesson_id}/discard-update",
            "POST /training/lessons/{lesson_id}/archive",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.bank_edit",
            ("تحرير الأسئلة والإجابات واستيرادها", "Rédiger et importer les questions", "Write and import questions"),
            "POST /training/questions",
            "PATCH /training/questions/{question_id}",
            "POST /training/questions/{question_id}/review",
            "POST /training/questions/{question_id}/publish",
            "POST /training/questions/{question_id}/discard-update",
            "POST /training/questions/import",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.upload",
            ("رفع فيديو أو PDF وربطه", "Téléverser une vidéo ou un PDF", "Upload a video or a PDF"),
            "PATCH /training/media/{media_id}",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.visibility",
            ("إظهار المحتوى أو حجبه أو سحبه", "Afficher, masquer ou retirer", "Show, hide or withdraw"),
            "POST /training/lessons/{lesson_id}/visibility",
            "POST /training/questions/{question_id}/visibility",
            "POST /training/media/{media_id}/visibility",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.ai_questions",
            ("صياغة أسئلة بالنموذج المحلي", "Questions proposées par le modèle local", "Local model drafts questions"),
            "POST /training/lessons/{lesson_id}/draft-questions",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.campaign_launch",
            ("إطلاق حملة تحسيسية وإغلاقها", "Lancer une campagne", "Launch a campaign"),
            "POST /training/campaigns",
            "POST /training/campaigns/{campaign_id}/close",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.assign",
            ("إسناد درس لعون أو إلغاؤه", "Assigner une leçon", "Assign a lesson"),
            "POST /training/agents/{agent_id}/assign",
            "POST /training/assignments/{assignment_id}/cancel",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.suggest_decide",
            ("قبول المقترحات أو رفضها", "Décider des propositions", "Decide the proposals"),
            "POST /training/suggestions/{suggestion_id}/decide",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.slot_edit",
            ("حجز وقت تكوين في مناوبة", "Réserver un créneau", "Book a training time"),
            "POST /training/slots",
            "POST /training/slots/{slot_id}/cancel",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button(
            "training.settings",
            (
                "قواعد التكوين وأنواعه ورؤساء المراكز",
                "Règles, types et chefs de centre",
                "Rules, kinds and centre heads",
            ),
            "PUT /training/settings",
            "PUT /training/kinds/{key}",
            "PUT /training/units/{unit_id}/head",
            act_as=R.PERSONNEL_OFFICER,
        ),
        button("training.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    # The periodic inspections (phase I, Yamen 2026-11-11): the general inspectorate's page, national only.
    page(
        "inspections",
        "inspections",
        "/inspections",
        ("التفقّدات الدورية", "Inspections périodiques", "Periodic inspections"),
        ("* /inspections",),
        tab(
            "inspections.missions",
            ("البرمجة وأوامر المهمة", "Programme et ordres de mission", "Programme and mission orders"),
            "GET /inspections/missions",
            "GET /inspections/missions/{mission_id}/order.pdf",
            nav="/inspections/missions",
        ),
        tab(
            "inspections.records",
            ("سجل التفقّدات", "Registre des inspections", "Inspection records"),
            "GET /inspections/records",
            "GET /inspections/records/{inspection_id}",
            nav="/inspections/records",
        ),
        tab(
            "inspections.accounts",
            ("حسابات المتفقّدين", "Comptes des inspecteurs", "Inspectors' accounts"),
            "GET /inspections/inspectors",
            nav="/inspections/accounts",
        ),
        tab(
            "inspections.settings",
            ("الإعدادات", "Paramètres", "Settings"),
            "GET /inspections/profile",
            "GET /inspections/order-notes",
            "GET /inspections/policy",
            nav="/inspections/settings",
        ),
        button(
            "inspections.add",
            ("برمجة مهمة تفقّد", "Programmer une mission", "Plan a mission"),
            "POST /inspections/missions",
            act_as=R.INSPECTOR_GENERAL,
        ),
        button(
            "inspections.delete",
            ("إلغاء مهمة تفقّد", "Annuler une mission", "Cancel a mission"),
            "POST /inspections/missions/{mission_id}/cancel",
            act_as=R.INSPECTOR_GENERAL,
        ),
        button(
            "inspections.accounts.decide",
            ("تفعيل الحسابات وإيقافها", "Activer, bloquer les comptes", "Activate and stop accounts"),
            "POST /inspections/inspectors/{inspector_id}/activate",
            "POST /inspections/inspectors/{inspector_id}/reject",
            "POST /inspections/inspectors/{inspector_id}/code",
            "POST /inspections/inspectors/{inspector_id}/lost",
            "POST /inspections/inspectors/{inspector_id}/close",
            act_as=R.INSPECTOR_GENERAL,
        ),
        button(
            "inspections.disclose",
            ("الكشف للقاعات وحجبه", "Divulguer aux salles", "Disclose to the rooms"),
            "PUT /inspections/records/{inspection_id}/disclosure",
            "PUT /inspections/records/{inspection_id}/audience",
            act_as=R.INSPECTOR_GENERAL,
        ),
        button(
            "inspections.settings.edit",
            ("تعديل النموذج والسياسة", "Modifier le modèle et la politique", "Edit the model and the policy"),
            "PUT /inspections/profile",
            "PUT /inspections/order-notes",
            "PUT /inspections/policy",
            "POST /inspections/policy/apply",
            act_as=R.INSPECTOR_GENERAL,
        ),
        button("inspections.search", ("البحث", "Recherche", "Search")),
        flags="personal national",
    ),
    # What the operations rooms read of the inspections of the rooms; the live ones are dormant until granted.
    page(
        "inspection_results",
        "inspections",
        "/inspection-results",
        ("نتائج تفقّد القاعات", "Résultats des inspections des salles", "Room inspection results"),
        ("* /inspection-results",),
        tab(
            "inspection_results.live",
            ("التفقّدات الجارية", "Inspections en cours", "Inspections in progress"),
            "GET /inspection-results/live",
            flags="national dormant",
            nav="/inspection-results/live",
        ),
        tab(
            "inspection_results.upcoming",
            ("البرنامج القادم", "Programme à venir", "Upcoming programme"),
            "GET /inspection-results/upcoming",
            flags="national",
            nav="/inspection-results/upcoming",
        ),
    ),
    page(
        "doctors",
        "citizens",
        "/doctors",
        ("الأطباء", "Médecins", "Doctors"),
        ("* /doctors",),
        button(
            "doctors.review",
            ("دراسة التسجيل", "Examiner", "Review"),
            "POST /doctors/{doctor_id}/review",
            act_as=R.MEDICAL_COORDINATOR,
        ),
        button("doctors.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    page(
        "medical_committee",
        "citizens",
        "/medical-committee",
        ("اللجنة الطبية", "Comité médical", "Medical committee"),
        ("* /medical-committee",),
        button(
            "medical_committee.edit",
            ("تعيين عضو وتحيينه", "Nommer, modifier", "Appoint, edit"),
            "PUT /medical-committee/{doctor_id}",
        ),
        button(
            "medical_committee.delete",
            ("إنهاء العضوية", "Révoquer", "Revoke"),
            "POST /medical-committee/{doctor_id}/revoke",
        ),
        button("medical_committee.search", ("البحث", "Recherche", "Search")),
        flags="personal fixed",
    ),
    page(
        "rewards",
        "citizens",
        "/rewards",
        ("المكافآت", "Récompenses", "Rewards"),
        ("* /rewards",),
        button(
            "rewards.badges",
            ("الشارات", "Badges", "Badges"),
            "POST /rewards/badges/{badge_id}/confirm",
            "POST /rewards/badges/{badge_id}/reject",
            "POST /rewards/badges/{badge_id}/revoke",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "rewards.nominations",
            ("الترشيحات", "Propositions", "Nominations"),
            "POST /rewards/nominations",
            "PATCH /rewards/nominations/{nomination_id}",
            "DELETE /rewards/nominations/{nomination_id}",
            "POST /rewards/nominations/{nomination_id}/approve",
            "POST /rewards/nominations/{nomination_id}/reject",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "rewards.certificates",
            ("شهادات الشكر", "Certificats", "Certificates"),
            "POST /rewards/certificates",
            "POST /rewards/certificates/{cert_id}/revoke",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "rewards.points",
            ("النقاط", "Points", "Points"),
            "POST /rewards/citizens/{citizen_id}/adjust",
            "POST /rewards/interventions/{incident_id}/rescue",
            "POST /rewards/ledger/{entry_id}/revoke",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "rewards.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /rewards/rules",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "rewards.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /rewards/rules/{rule_id}",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "rewards.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /rewards/rules/{rule_id}",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        flags="personal",
    ),
    # ------------------------------------------------------------------ institutions
    page(
        "orgs",
        "orgs",
        "/orgs",
        ("المؤسسات", "Établissements", "Institutions"),
        ("* /orgs", "* /org-events", "GET /org-kinds/menu", "GET /prealerts", "GET /camera-licenses"),
        button(
            "orgs.review",
            ("دراسة التسجيل", "Examiner l'inscription", "Review the registration"),
            "POST /orgs/{org_id}/review",
            act_as=R.ORG_AUDITOR,
        ),
        # Early-warning cameras (Yamen 2026-11-14): the written requests, the codes and their withdrawal; the
        # setting ``orgs.license_issuers`` (the system administrator) names the roles that hold them.
        # OS21: the tab «العمليات البيضاء والتأمينات» of an institution's card.
        tab(
            "orgs.securings",
            ("العمليات البيضاء والتأمينات", "Exercices et sécurisations", "Drills and securings"),
            "GET /securings/by-org/{org_id}",
        ),
        tab(
            "orgs.prealerts",
            ("التنبيهات المسبقة للمؤسسات", "Préalertes des établissements", "Institutions' pre-alerts"),
            "GET /prealerts",
        ),
        tab(
            "orgs.cameras",
            ("كاميرات الإنذار المسبق", "Caméras d'alerte précoce", "Early-warning cameras"),
            "GET /camera-licenses",
            "GET /camera-licenses/requests",
            "GET /camera-licenses/payments",
            "GET /camera-licenses/payments/export",
            "GET /camera-licenses/cameras",
        ),
        button(
            "orgs.camera_licenses",
            (
                "قبول طلبات تفعيل الكاميرات وإصدار الرموز",
                "Activer les caméras, émettre les codes",
                "Approve camera activations, issue codes",
            ),
            "POST /camera-licenses/requests/{request_id}/approve",
            "POST /camera-licenses/requests/{request_id}/reject",
            "POST /camera-licenses/{license_id}/revoke",
            act_as=R.ORG_AUDITOR,
        ),
        # The auditor's panel of the online payments (Yamen 2026-11-15): reading and exporting it is the page's
        # ``GET /camera-licenses``; recording a refund is this button. ``orgs.payment_auditors`` names the roles.
        button(
            "orgs.camera_payments_refund",
            (
                "تسجيل استرداد مبلغ دفع إلكتروني",
                "Enregistrer un remboursement en ligne",
                "Record an online payment refund",
            ),
            "POST /camera-licenses/payments/{payment_id}/refunded",
            act_as=R.INSPECTOR_GENERAL,
        ),
        # OS5 (Yamen 2026-11-17): the health institutions are institutions like the others, singled out in this list.
        # Their accounts (one account for the app and the portal) are activated by the system administrator only, for
        # the people of the nominative list; what the portal sends to the field survey and the shared lists sit here.
        tab(
            "orgs.hospitals",
            ("المؤسسات الاستشفائية", "Établissements de santé", "Health institutions"),
            "GET /hospital-accounts",
            "GET /hospital-accounts/orgs",
            "GET /hospital-accounts/orgs/{org_id}/list",
            "GET /hospital-accounts/proposals",
            "GET /hospital-accounts/specialties",
            flags="fixed",
        ),
        button(
            "orgs.hospitals_decide",
            ("تفعيل الحسابات وإسنادها وتعليقها", "Activer, affecter, suspendre", "Activate, assign, suspend"),
            "POST /hospital-accounts/{request_id}/activate",
            "POST /hospital-accounts/{request_id}/refuse",
            "POST /hospital-accounts/{request_id}/suspend",
            flags="fixed",
        ),
        button(
            "orgs.hospitals_lists",
            ("تسجيل القائمة الاسمية", "Saisir la liste nominative", "Record the nominative list"),
            "POST /hospital-accounts/orgs/{org_id}/list",
            flags="fixed",
        ),
        button(
            "orgs.hospitals_proposals",
            ("البت في مقترحات المسح الميداني", "Décider les propositions", "Decide the survey proposals"),
            "POST /hospital-accounts/proposals/{proposal_id}/decide",
            "POST /hospital-accounts/specialties/{specialty_id}/merge",
            flags="fixed",
        ),
        button("orgs.search", ("البحث", "Recherche", "Search")),
        flags="personal",
    ),
    page(
        "certificates",
        "orgs",
        "/orgs/certificates",
        ("الشهادات", "Certificats", "Certificates"),
        ("* /certificates",),
        button(
            "certificates.review",
            ("دراسة الشهادة وسحبها", "Examiner ou retirer", "Review or revoke"),
            "POST /certificates/{cert_id}/review",
            act_as=R.ORG_AUDITOR,
        ),
        button(
            "certificates.delete",
            ("سحب الشهادة", "Retirer le certificat", "Revoke the certificate"),
            "POST /certificates/{cert_id}/revoke",
            act_as=R.ORG_AUDITOR,
        ),
        button(
            "certificates.stamps",
            ("الأختام", "Cachets", "Stamps"),
            "POST /certificates/{cert_id}/stamps",
            "PUT /certificates/{cert_id}/stamps/{stamp_id}/photo",
            act_as=R.ORG_AUDITOR,
        ),
        button("certificates.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "counter", "orgs", "/orgs/certificates/counter", ("الشباك", "Guichet", "Counter"), ("GET /certificates/lookup",)
    ),
    page(
        "prevention",
        "orgs",
        "/orgs/prevention",
        ("الوقاية", "Prévention", "Prevention"),
        ("* /prevention", "* /orgs/{org_id}/prevention"),
        button(
            "prevention.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /orgs/{org_id}/prevention/visits",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "prevention.edit",
            ("تحيين", "Modifier", "Edit"),
            "POST /prevention/visits/{visit_id}/schedule",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "prevention.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "POST /prevention/visits/{visit_id}/cancel",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "prevention.inspect",
            ("المعاينة والقرار", "Inspection et décision", "Inspection and decision"),
            "POST /prevention/visits/{visit_id}/inspection",
            "POST /prevention/visits/{visit_id}/decision",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "prevention.lift",
            ("رفع الحجز", "Lever la réserve", "Lift a reservation"),
            "POST /prevention/reservations/{reservation_id}/lift",
            act_as=R.OPS_MANAGER,
        ),
        button("prevention.search", ("البحث", "Recherche", "Search")),
    ),
    # ------------------------------------------------------------------ knowledge
    page(
        "analytics",
        "decision",
        "/analytics",
        ("التحليلات", "Analyses", "Analytics"),
        ("* /analytics",),
        button(
            "analytics.scenario",
            ("سيناريو افتراضي", "Scénario", "What-if scenario"),
            "POST /analytics/scenarios",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "analytics.read",
            ("وسم التنبيه مقروءا", "Marquer lu", "Mark read"),
            "POST /analytics/notifications/{notification_id}/read",
            act_as=R.OPERATOR,
        ),
        # IL1 (Yamen 2026-11-17): where the interventions really happened, from the first vehicle on scene; and the
        # general count of the interventions compared between two or three periods, per kind and per gouvernorat.
        tab(
            "analytics.sites",
            ("المواقع الفعلية للحوادث", "Lieux réels des interventions", "Actual incident locations"),
            "GET /analytics/sites",
            "GET /analytics/sites/places/{key}",
            nav="/analytics/sites",
        ),
        button(
            "analytics.sites_export",
            ("تصدير المواقع بإحداثياتها", "Exporter les lieux et coordonnées", "Export the places and coordinates"),
            "GET /analytics/sites/export",
        ),
        button(
            "analytics.sites_suggest",
            ("اقتراح مكان متكرر للعناوين الخطرة", "Proposer un lieu récurrent", "Propose a recurring place"),
            "POST /analytics/sites/suggest",
            act_as=R.OPS_MANAGER,
        ),
        tab(
            "analytics.compare",
            ("التعداد العام ومقارنة الفترات", "Décompte et comparaison des périodes", "Count and period comparison"),
            "GET /analytics/sites/compare",
            nav="/analytics/compare",
        ),
        button(
            "analytics.compare_export",
            ("تصدير المقارنة", "Exporter la comparaison", "Export the comparison"),
            "GET /analytics/sites/compare/export",
        ),
    ),
    page(
        "reports_library",
        "knowledge",
        "/reports-library",
        ("مكتبة التقارير", "Bibliothèque des rapports", "Reports library"),
        ("* /reports-library", "* /report-schedules"),
        button(
            "reports_library.create",
            ("إنشاء تقرير", "Générer un rapport", "Generate a report"),
            "POST /reports-library",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "reports_library.schedules",
            ("التقارير المجدولة", "Rapports planifiés", "Scheduled reports"),
            "POST /report-schedules",
            "PATCH /report-schedules/{schedule_id}",
            "DELETE /report-schedules/{schedule_id}",
            act_as=R.OPS_MANAGER,
        ),
        button("reports_library.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "report_templates",
        "knowledge",
        "/report-templates",
        ("قوالب التقارير", "Modèles de rapport", "Report templates"),
        ("* /report-templates",),
        button(
            "report_templates.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /report-templates",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "report_templates.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /report-templates/{template_id}",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "report_templates.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /report-templates/{template_id}",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "report_templates.approve",
            ("الاعتماد والسحب", "Approuver ou retirer", "Approve or retire"),
            "POST /report-templates/{template_id}/approve",
            "POST /report-templates/{template_id}/retire",
            act_as=R.CENTRAL_COMMITTEE,
        ),
    ),
    page(
        "memory",
        "knowledge",
        "/memory",
        ("الذاكرة الوطنية", "Mémoire nationale", "National memory"),
        ("* /memory",),
        button(
            "memory.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /memory",
            "POST /memory/from-incident/{incident_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "memory.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /memory/{entry_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "memory.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /memory/{entry_id}",
            act_as=R.OPS_MANAGER,
        ),
        button(
            "memory.review",
            ("المراجعة والنشر", "Relire et publier", "Review and publish"),
            "POST /memory/{entry_id}/transition",
            act_as=R.OPS_MANAGER,
        ),
        button("memory.search", ("البحث", "Recherche", "Search")),
        # Self-audit item 6 (2026-12-05): one register of the lessons and recommendations of every source (crisis
        # axis, securing, register document, inspection, virtual exercise), each deposited into the national memory.
        tab(
            "memory.lessons",
            ("سجل الدروس والتوصيات", "Registre des enseignements", "Lessons register"),
            "GET /memory/lessons",
            "GET /memory/lessons/export",
        ),
        button(
            "memory.lessons_deposit",
            ("الإيداع في الذاكرة الوطنية", "Verser à la mémoire nationale", "Deposit into the national memory"),
            "POST /memory/lessons/deposit",
            act_as=R.OPS_MANAGER,
        ),
    ),
    page(
        "library",
        "knowledge",
        "/library",
        ("مكتبة الأحداث", "Bibliothèque des événements", "Events library"),
        ("* /library",),
        button("library.search", ("البحث", "Recherche", "Search")),
    ),
    # ------------------------------------------------------------------ system
    page(
        "layers",
        "gis",
        "/layers",
        ("الطبقات", "Couches", "Layers"),
        (
            "WRITE /layers",
            "GET /layers/template",
            "GET /layers/{key}/export",
            "GET /layers/{key}/imports",
            "GET /layers/{key}/review",
            "GET /layers/{key}/revisions",
        ),
        button("layers.search", ("البحث", "Recherche", "Search")),
        # قاعدة الأزرار (Yamen 2026-11-19): a layer or a place is added, updated, deleted (restorable) by its own key.
        button(
            "layers.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /layers/{key}",
            "PATCH /layers/groups/{gkey}",
            "PATCH /layers/{key}/features/{feature_id}",
            "POST /layers/{key}/revisions/{number}/restore",
            "POST /layers/{key}/imports/{import_id}/apply",
            "POST /layers/{key}/imports/{import_id}/discard",
            "POST /layers/{key}/imports/{import_id}/undo",
            "POST /layers/{key}/review",
        ),
        button(
            "layers.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /layers",
            "POST /layers/groups",
            "POST /layers/{key}/imports",
            "POST /layers/{key}/features",
        ),
        button(
            "layers.delete",
            ("حذف", "Supprimer", "Delete"),
            "DELETE /layers/{key}",
            "POST /layers/{key}/restore",
            "DELETE /layers/{key}/purge",
            "DELETE /layers/groups/{gkey}",
            "DELETE /layers/{key}/features/{feature_id}",
            "POST /layers/{key}/features/{feature_id}/restore",
        ),
        flags="fixed",
    ),
    # FS1 (Yamen 2026-11-16): the field survey, the system administrator's screen. Fixed: nobody is granted it here;
    # the administrator lends a layer to a mapping team on the layer itself (map, conflicts, approval, export), while
    # publishing and hiding stay his. Each tab and button can still be hidden.
    page(
        "field_survey",
        "gis",
        "/survey",
        ("المسح الميداني", "Relevé de terrain", "Field survey"),
        ("* /survey",),
        button(
            "field_survey.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /survey/layers",
            "POST /survey/layers/from-existing",
        ),
        button(
            "field_survey.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /survey/layers/{layer_id}",
            "PUT /survey/presets/{key}",
            "DELETE /survey/presets/{key}",
        ),
        button(
            "field_survey.delete",
            ("حذف خريطة المسح", "Supprimer une carte de relevé", "Delete a survey map"),
            "DELETE /survey/layers/{layer_id}",
        ),
        button(
            "field_survey.assign",
            (
                "تكليف الأعوان وفريق رسم الخرائط",
                "Affecter les agents et l'équipe SIG",
                "Assign agents and mapping team",
            ),
            "PUT /survey/layers/{layer_id}/assignees",
            "PUT /survey/layers/{layer_id}/team",
            "POST /survey/groups",
            "PUT /survey/groups/{group_id}",
        ),
        tab(
            "field_survey.map",
            ("خريطة المسح", "Carte du relevé", "Survey map"),
            "GET /survey/layers/{layer_id}/map",
        ),
        tab(
            "field_survey.conflicts",
            ("جدول المتعارضات والتكرارات", "Conflits et doublons", "Conflicts and duplicates"),
            "GET /survey/conflicts",
        ),
        button(
            "field_survey.resolve",
            ("حسم المتعارضات والدمج والفك", "Trancher, fusionner, séparer", "Settle, merge, split"),
            "POST /survey/conflicts/{conflict_id}/resolve",
            "POST /survey/points/{point_id}/split",
            "POST /survey/points/merge",
            "PATCH /survey/points/{point_id}",
        ),
        button(
            "field_survey.approve",
            ("اعتماد المقترح", "Valider la proposition", "Approve the proposal"),
            "POST /survey/layers/{layer_id}/decide",
            "POST /survey/layers/{layer_id}/approve-confirmed",
        ),
        button(
            "field_survey.add_points",
            ("إضافة نقطة أو مجموعة نقاط", "Ajouter un point ou un fichier", "Add a point or a file of points"),
            "POST /survey/layers/{layer_id}/points",
            "POST /survey/layers/{layer_id}/points/bulk",
        ),
        tab(
            "field_survey.publish",
            ("التحقق من السلامة والنشر", "Contrôle et publication", "Integrity check and publishing"),
            "GET /survey/layers/{layer_id}/check",
        ),
        button(
            "field_survey.show",
            ("التسجيل والكشف والحجب", "Enregistrer, afficher, masquer", "Register, show, hide"),
            "POST /survey/layers/{layer_id}/publish",
            "POST /survey/layers/{layer_id}/visibility",
        ),
        button(
            "field_survey.export",
            ("تصدير GeoJSON / CSV", "Export GeoJSON / CSV", "Export GeoJSON / CSV"),
            "GET /survey/layers/{layer_id}/export",
        ),
        flags="fixed personal",
    ),
    # Deleting inspection reports and restoring them: the system administrator's (phase I, Yamen 2026-11-11), who can
    # grant it to the inspection officer when needed (Yamen 2026-11-13); national, as the bin is.
    page(
        "inspection_admin",
        "inspections",
        "/inspection-admin",
        ("حذف التفقّدات واسترجاعها", "Suppression des inspections", "Delete and restore inspections"),
        ("GET /inspection-admin/bin",),
        button(
            "inspection_admin.delete",
            ("حذف التفقّدات", "Supprimer des inspections", "Delete inspections"),
            "POST /inspection-admin/delete",
            flags="national",
            act_as=R.INSPECTOR_GENERAL,
        ),
        button(
            "inspection_admin.restore",
            ("استرجاع التفقّدات", "Restaurer des inspections", "Restore inspections"),
            "POST /inspection-admin/bin/{inspection_id}/restore",
            flags="national",
            act_as=R.INSPECTOR_GENERAL,
        ),
        flags="national",
        act_as=R.INSPECTOR_GENERAL,
    ),
    page(
        "references",
        "settings",
        "/references",
        ("القوائم المرجعية", "Listes de référence", "Reference lists"),
        ("* /references",),
        button(
            "references.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /references/{key}/items",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "references.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /references/items/{item_id}",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button("references.search", ("البحث", "Recherche", "Search")),
    ),
    page(
        "settings",
        "settings",
        "/settings",
        ("الإعدادات", "Paramètres", "Settings"),
        ("* /settings", "* /basemap/settings", "* /app-feedback", "* /evidence"),
        button(
            "settings.edit",
            ("تعديل الإعدادات", "Modifier", "Edit settings"),
            "PUT /settings/{key}",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "settings.add",
            ("إضافة شريك CAP", "Ajouter un partenaire CAP", "Add a CAP partner"),
            "POST /settings/cap/partners",
            flags="fixed",
        ),
        button(
            "settings.delete",
            ("سحب شريك CAP", "Retirer un partenaire CAP", "Revoke a CAP partner"),
            "POST /settings/cap/partners/{partner_id}/revoke",
            flags="fixed",
        ),
        button(
            "settings.basemap",
            ("الخريطة الأساسية ومفتاحها", "Fond de carte et clé", "Basemap and key"),
            "PUT /basemap/settings",
            "POST /basemap/settings/test",
            flags="fixed",
        ),
        # Idle timeout of the staff sessions (Yamen 2026-12-07): the card that changes it; the timeout itself always
        # applies (a security floor), at its last saved value.
        tab(
            "settings.idle_timeout",
            ("مهلة الخمول قبل الخروج الآلي", "Délai d'inactivité", "Idle timeout"),
            flags="national",
        ),
    ),
    page(
        "ai_settings",
        "settings",
        "/settings/ai",
        ("الذكاء الاصطناعي", "Intelligence artificielle", "AI"),
        # Phase D (review point 19): the corrections log of the dictation, read with the AI settings.
        ("* /ai", "GET /dictation"),
        button(
            "ai_settings.edit",
            ("تعديل إعدادات الذكاء الاصطناعي", "Modifier", "Edit"),
            "PUT /ai/settings",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        # Report 21 (ص1): two steps of the analysis pipeline, stopped for everyone from the permissions page.
        tab(
            "ai_settings.more_languages",
            ("ترجمة اللغات الأخرى إلى العربية", "Traduction des autres langues", "Other languages translated"),
            flags="national",
        ),
        tab(
            "ai_settings.formal_ar",
            ("صياغة اللهجة بالعربية الفصحى", "Dialecte rendu en arabe standard", "Dialect in standard Arabic"),
            flags="national",
        ),
    ),
    page(
        "ai_models",
        "vision",
        "/settings/ai/models",
        ("بطاقات النماذج", "Fiches des modèles", "Model cards"),
        ("* /ai/models",),
        button(
            "ai_models.decide",
            ("اعتماد اللجنة", "Approbation du comité", "Committee approval"),
            "POST /ai/models/{model}/decisions",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        button(
            "ai_models.train",
            ("تدريب نموذج الغرق", "Entraîner le modèle de noyade", "Train the drowning model"),
            "POST /ai/models/drowning/train",
            flags="national",
            act_as=R.CENTRAL_COMMITTEE,
        ),
        flags="national",
    ),
    page(
        "ai_learning",
        "knowledge",
        "/settings/ai/learning",
        ("مركز التدريب", "Centre d'entraînement", "Training centre"),
        ("* /learning",),
        button(
            "ai_learning.launch",
            ("إطلاق التدريبات وتصدير البيانات", "Lancer les entraînements et exporter", "Launch trainings and export"),
            "POST /learning/jobs",
            "POST /learning/jobs/{job_id}/trainer-result",
            "GET /learning/datasets/{task}",
            flags="national",
        ),
        # The trial space (Yamen 2026-11-16): the Office's archive of intervention photos and videos; victims may show.
        tab(
            "ai_learning.archive",
            (
                "فضاء التجربة: أرشيف الديوان",
                "Espace d'essai : archives de l'Office",
                "Trial space: the Office's archive",
            ),
            "GET /learning/archive",
            flags="national",
        ),
        button(
            "ai_learning.archive_import",
            ("جلب صور وفيديوهات التدخلات", "Importer photos et vidéos d'interventions", "Bring in intervention media"),
            "POST /learning/archive/batches",
            "POST /learning/archive/batches/{batch_id}/files",
            "DELETE /learning/archive/batches/{batch_id}",
            flags="national personal",
        ),
        button(
            "ai_learning.archive_sample",
            ("سحب عينة التدريب وتصديرها", "Tirer et exporter l'échantillon", "Draw and export the training sample"),
            "POST /learning/archive/sample",
            "DELETE /learning/archive/sample/{task}",
            "GET /learning/archive/sample/{task}",
            flags="national personal",
        ),
        flags="national",
    ),
    page(
        "accounts",
        "settings",
        "/accounts",
        ("الحسابات", "Comptes", "Accounts"),
        ("* /accounts",),
        button("accounts.search", ("البحث", "Recherche", "Search")),
        button(
            "accounts.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /accounts/{account_id}",
            "POST /accounts/{account_id}/reset-credentials",
            "POST /accounts/{account_id}/sign-out",
        ),
        button("accounts.add", ("إضافة", "Ajouter", "Add"), "POST /accounts"),
        # An account is kept for the audit trail: «delete» disables it (PATCH enabled, refused when this key is hidden).
        button("accounts.delete", ("تعطيل", "Désactiver", "Disable")),
        flags="personal fixed",
    ),
    # The second factor of the staff sign-in (Yamen 2026-12-07: «طريقة الدخول الثنائي أريدها مفعلة إلى جانب حرية
    # الاختيار بينها وبين رمز يرسل للبريد الاكتروني»): Keycloak's own page, on every surface that signs a member in
    # (the dashboard, the staff app, the portal). The authenticator app is a security floor and is never hidden; each
    # way by a code is revealed or withheld here, and POST /internal/auth/staff-code refuses a withheld one. Filed with
    # the staff app's pages (no dashboard path, no system of the menu): hiding a system or a menu page never closes a
    # way of signing in by accident.
    page(
        "sign_in",
        "field_app",
        "",
        ("الدخول والتحقق الثنائي", "Connexion et double facteur", "Sign-in and second factor"),
        (),
        tab("sign_in.email_code", ("رمز الدخول عبر البريد الإلكتروني", "Code par e-mail", "Code by e-mail")),
        tab("sign_in.sms_code", ("رمز الدخول عبر رسالة قصيرة SMS", "Code par SMS", "Code by SMS")),
    ),
    page(
        "audit",
        "settings",
        "/audit",
        ("التدقيق", "Audit", "Audit"),
        ("* /audit",),
        button("audit.search", ("البحث", "Recherche", "Search")),
        flags="personal fixed",
    ),
    # The technical administrators' windows (Yamen, 2026-11-08): their routes are under /api/v1/admin, outside the
    # staff surface this catalogue guards; the pages are listed so that the administrator can hide them.
    # What Grafana shows, piece by piece (Yamen, 2026-12-07: «أريد إلحاق محتويات Grafana ضمن الاعدادات مدير النظام يقرر
    # ما يظهره لكل دور أو حساب»; app/modules/monitoring/stats.py): each dashboard and each statistic, hidden here for a
    # role, a group or an account, leaves the frames of the platform and the panels of Grafana itself.
    page(
        "grafana",
        "settings",
        # The Grafana tab of the system logs page, where these dashboards are framed.
        "/system-logs/grafana",
        ("محتويات لوحات Grafana", "Contenu des tableaux Grafana", "Grafana dashboards' content"),
        (),
        *_grafana_cards(),
    ),
    page(
        "system_logs",
        "settings",
        "/system-logs",
        ("سجلات المنظومة", "Journaux système", "System logs"),
        (),
        button("system_logs.search", ("البحث", "Recherche", "Search")),
        # The monitoring dashboards (Grafana fed by Prometheus, Yamen 2026-12-07; app/modules/monitoring): every
        # dashboard of the platform, framed in this page. Hidden, the tab leaves and Grafana refuses the sign-in.
        tab(
            "system_logs.grafana",
            ("لوحات المراقبة", "Tableaux de supervision", "Monitoring dashboards"),
            "GET /monitoring/technical",
        ),
        flags="national fixed",
    ),
    # The «تطوير النظام» menu (Yamen, 2026-11-09): the SQL window and the repository map.
    page(
        "sql_console",
        "settings",
        "/sql",
        ("نافذة SQL", "Console SQL", "SQL console"),
        (),
        button("sql_console.search", ("البحث", "Recherche", "Search")),
        # The saved queries (the routes are under /api/v1/admin/sql/history, which checks these keys itself).
        button("sql_console.edit", ("تحيين", "Modifier", "Edit")),
        button("sql_console.delete", ("حذف", "Supprimer", "Delete")),
        flags="national fixed",
    ),
    page(
        "repo_map",
        "settings",
        "/dev/map",
        ("خريطة المنظومة", "Carte du système", "System map"),
        (),
        button("repo_map.search", ("البحث", "Recherche", "Search")),
        flags="national fixed",
    ),
    page(
        "changes",
        "settings",
        "/changes",
        ("سجل التغييرات", "Journal des modifications", "Change journal"),
        (),
        button("changes.search", ("البحث", "Recherche", "Search")),
        flags="national fixed",
    ),
    # AU1 (Yamen 2026-11-17, additions/38-auditor): the auditor's window, read-only. Dormant: nobody holds it until the
    # system administrator grants it (to an account, a group or the role «auditor»), tab by tab, for one gouvernorat or
    # all, until a date. Its only write is a note or a recommendation whose opening is recorded per recipient.
    page(
        "auditor",
        "settings",
        "/auditor",
        ("نافذة المدقق", "Fenêtre de l'auditeur", "Auditor's window"),
        ("GET /auditor",),
        tab(
            "auditor.changes",
            ("الحذف والتحيين", "Suppressions et mises à jour", "Deletions and updates"),
            "GET /auditor/changes",
            act_as=R.AUDITOR,
        ),
        tab(
            "auditor.accounts",
            ("الحسابات", "Comptes", "Accounts"),
            "GET /auditor/accounts",
            "GET /auditor/accounts/{account_id}/history",
            flags="personal",
            act_as=R.AUDITOR,
        ),
        tab(
            "auditor.permissions",
            ("الصلاحيات", "Autorisations", "Permissions"),
            "GET /auditor/permissions",
            act_as=R.AUDITOR,
        ),
        tab(
            "auditor.readiness",
            ("الفرق الجاهزة والموارد المتاحة", "Équipes prêtes et moyens disponibles", "Ready teams and resources"),
            "GET /auditor/readiness",
            act_as=R.AUDITOR,
        ),
        tab(
            "auditor.log",
            ("سجل العمليات", "Journal des opérations", "Action log"),
            "GET /auditor/log",
            act_as=R.AUDITOR,
        ),
        tab(
            "auditor.notes",
            ("الملاحظات والتوصيات", "Notes et recommandations", "Notes and recommendations"),
            "GET /auditor/notes",
            "GET /auditor/notes/{note_id}",
            act_as=R.AUDITOR,
        ),
        button(
            "auditor.notes_send",
            ("إرسال ملاحظة أو توصية", "Envoyer une note", "Send a note"),
            "POST /auditor/notes",
            act_as=R.AUDITOR,
        ),
        button(
            "auditor.export",
            ("تصدير", "Exporter", "Export"),
            "GET /auditor/export",
            act_as=R.AUDITOR,
        ),
        button("auditor.search", ("البحث", "Recherche", "Search")),
        flags="dormant",
        act_as=R.AUDITOR,
    ),
    page(
        "break_glass",
        "settings",
        "/break-glass",
        ("الوصول الاستثنائي", "Accès d'urgence", "Break-glass"),
        ("* /break-glass",),
        button("break_glass.add", ("طلب وصول استثنائي", "Demander l'accès", "Request access"), "POST /break-glass"),
        button("break_glass.delete", ("إلغاء المنحة", "Révoquer", "Revoke"), "POST /break-glass/{grant_id}/revoke"),
        flags="personal fixed",
    ),
    page(
        "permissions",
        "settings",
        "/permissions",
        ("الصلاحيات", "Autorisations", "Permissions"),
        (
            "* /features/rules",
            "* /features/preview",
            "* /features/catalogue",
            # The axes of the system (2026-11-16, ideas.py).
            "* /features/ideas",
            "* /features/profiles",
            "* /features/profile-assignments",
            # The kinds of the portal's drop-down (OS5, Yamen 2026-11-17: «القائمة وصبغ المؤسسات باللوحة الأم»).
            "* /features/org-kinds",
        ),
        # Who sees what (Yamen 2026-11-17): the groups of agents a rule reaches, and the two questions of the page.
        tab(
            "permissions.audiences",
            (
                "المجموعات: مراكز وفرق وقوائم أعوان",
                "Groupes : centres, équipes, listes",
                "Groups: centres, teams, lists",
            ),
            "GET /features/audiences",
            "POST /features/audiences",
            "PUT /features/audiences/{audience_id}",
        ),
        tab(
            "permissions.who",
            ("من يرى ماذا", "Qui voit quoi", "Who sees what"),
            "GET /features/explain",
            "GET /features/sees",
        ),
        button("permissions.search", ("البحث", "Recherche", "Search")),
        button(
            "permissions.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /features/profiles/{profile_id}",
            "PATCH /features/org-kinds/{kind}",
            "PUT /features/org-kinds/menu",
        ),
        button(
            "permissions.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /features/rules",
            "POST /features/profiles",
            "POST /features/profiles/{profile_id}/assign",
        ),
        button(
            "permissions.delete",
            ("إلغاء", "Révoquer", "Revoke"),
            "POST /features/rules/{rule_id}/revoke",
            "DELETE /features/profiles/{profile_id}",
            "POST /features/profile-assignments/{assignment_id}/revoke",
        ),
        flags="fixed",
    ),
    # ------------------------------------------------------------------ the screens of the 20 systems (2026-11-13)
    # Yamen approved the menu of 20 systems in 4 blocks (apps/dashboard/src/menu/menu.json): four screens it lacked.
    page(
        "vision",
        "vision",
        "/vision",
        ("مركز تحليل الصور والفيديو", "Centre d'analyse d'images et de vidéos", "Image and video analysis centre"),
        ("* /vision",),
    ),
    page(
        "forecast",
        "forecast",
        "/forecast",
        ("التنبؤ: الحرائق والفيضانات", "Prévision : feux et crues", "Forecast: fires and floods"),
        ("* /forecast",),
    ),
    page(
        "citizens",
        "citizens",
        "/citizens",
        ("المواطنون", "Citoyens", "Citizens"),
        ("* /citizens",),
    ),
    page(
        "admin_board",
        "admin",
        "/admin",
        ("اللوحة الأم لمدير النظام", "Tableau mère de l'administrateur", "Administrator's mother board"),
        ("* /admin-board",),
        # Self-audit item 8 (2026-12-05): one queue of the account requests of every flow (doctors, volunteers,
        # health institutions' accounts, partner bodies' members, institutions), sorted by type; each row opens the
        # screen where its flow decides.
        tab(
            "admin_board.requests",
            ("طلبات الحسابات", "Demandes de comptes", "Account requests"),
            "GET /admin-board/account-requests",
            "GET /admin-board/account-requests/export",
        ),
        flags="fixed national",
    ),
    page(
        "systems",
        "settings",
        "/settings/systems",
        ("الأنظمة الفرعية", "Sous-systèmes", "Subsystems"),
        ("* /features/systems",),
        # Close, grant or restyle a system (its look is saved in the menu order, PUT /settings/menu.order).
        button("systems.edit", ("تحيين", "Modifier", "Edit"), "POST /features/systems/{key}/grant"),
        flags="fixed national",
    ),
    # Data sync (Yamen 2026-11-17): a point or a card updated anywhere reaches every map, layer, screen and app; the
    # system administrator sets the period of each surface and follows the screens and phones. The changes feed is
    # read by every staff screen (its own scope), the monitor by the national system administrator.
    page(
        "data_sync",
        "settings",
        "/settings/sync",
        ("مزامنة البيانات", "Synchronisation des données", "Data sync"),
        ("* /sync",),
        tab(
            "data_sync.monitor",
            ("مراقبة المزامنة", "Suivi de la synchronisation", "Sync monitor"),
            "GET /sync/monitor",
        ),
        tab(
            "data_sync.history",
            ("سجلّ «من حيّن ومتى» في البطاقة", "Historique de la fiche", "Who updated the card and when"),
            "GET /sync/history",
        ),
        tab(
            "data_sync.links",
            ("ربط الأماكن بمعالم الخريطة", "Lier les lieux à la carte", "Link places to the map"),
            "GET /sync/links",
        ),
        button(
            "data_sync.links.decide",
            ("ربط المكان أو فكّه أو تجاهل الاقتراح", "Lier, délier ou écarter", "Link, unlink or set aside"),
            "PUT /sync/links/{kind}/{row_id}",
            "POST /sync/links/{kind}/{row_id}/dismiss",
        ),
    ),
    page(
        "menu_order",
        "settings",
        "/settings/menu",
        ("ترتيب القائمة", "Ordre du menu", "Menu order"),
        (),
        # PUT /settings/menu.order checks this key (or systems.edit, which saves the systems' look there).
        button("menu_order.edit", ("تحيين", "Modifier", "Edit")),
        flags="fixed national",
    ),
    # ------------------------------------------------------------------ the field app (phase 5, Yamen 2026-11-01)
    # The team leader's phone: what the administrator hides from a team, or lends to an agent (task distribution).
    # The phone's own plumbing (``/me``, the device, the charter) stays out: the app must always start.
    # OS4 (Yamen 2026-11-16): «my shifts» in the staff app (the swap asked and accepted, the open shift signed up for)
    # and the confirmation at the start of a duty.
    # Crisis management, phase 3 (0150): the window of a partner body's member on the staff app: the directives for
    # its body only and their receipt recorded by the body itself; phase 3b (0151): the push of a new directive.
    page(
        "partner_body_app",
        "field_app",
        "",
        ("نافذة الجهة الشريكة", "Fenêtre de l'organisme partenaire", "Partner body window"),
        ("* /body",),
        button(
            "partner_body_app.receipt",
            ("تسجيل استلام التعليمة وتنفيذها", "Accuser réception et exécution", "Record receipt and execution"),
            "POST /body/directives/{directive_id}/status",
        ),
        # Phase 3b (0151): a new directive for the body rings the member's phone; hidden, the phone is not rung
        # (and registers no token), the window still lists the directive.
        button(
            "partner_body_app.push",
            ("إشعار فوري بالتعليمات الجديدة", "Notification immédiate des directives", "Instant directive alert"),
            "PUT /body/device",
            "DELETE /body/device",
        ),
    ),
    # Partner bodies' seats (0156): the member's seat in the crisis committee: the interventions routed to its field
    # (and their receipt), its structured updates and the other seats' shared ones.
    page(
        "partner_body_seats",
        "field_app",
        "",
        ("تمثيليتي في لجنة الأزمة", "Ma représentation au comité de crise", "My crisis committee representation"),
        ("GET /body/seats", "GET /body/seats/{seat_id}/incidents", "GET /body/seats/{seat_id}/updates"),
        button(
            "partner_body_seats.receipt",
            ("تسجيل استلام البلاغ", "Accuser réception", "Record receipt"),
            "POST /body/seats/{seat_id}/incidents/{incident_id}/receipt",
        ),
        button(
            "partner_body_seats.update",
            ("رفع الحيثيات", "Envoyer un point", "Post an update"),
            "POST /body/seats/{seat_id}/updates",
        ),
    ),
    # Yamen 2026-12-04 (0157): the closed crisis axes the commander opened to the body, read-only: a national memory.
    page(
        "partner_body_memory",
        "field_app",
        "",
        ("ذاكرة المحاور المغلقة", "Mémoire des axes clos", "Closed axes memory"),
        ("* /body/memory",),
        button("partner_body_memory.search", ("البحث", "Recherche", "Search")),
    ),
    # Phase 3c (0152): the body's accounts manager keeps the list of its own members on the staff app: it submits a
    # member (the system administrator accepts or refuses it), corrects its details, or takes it off the list
    # (suspended or withdrawn, never deleted), within the cap. Only the member named manager reaches it.
    page(
        "partner_body_members",
        "field_app",
        "",
        ("أعضاء الجهة (مسؤول الحسابات)", "Membres de l'organisme", "Body members"),
        ("* /body/members",),
        button("partner_body_members.search", ("البحث", "Recherche", "Search")),
        button("partner_body_members.add", ("إضافة", "Ajouter", "Add"), "POST /body/members"),
        button("partner_body_members.edit", ("تحيين", "Modifier", "Edit"), "PATCH /body/members/{account_id}"),
        button(
            "partner_body_members.archive",
            ("أرشفة", "Archiver", "Archive"),
            "POST /body/members/{account_id}/archive",
        ),
    ),
    # «ء-حماية شريك» phase 2 (0172, Yamen 2026-12-06, PTN-01/PTN-03): a request in every direction. The member reads
    # the reports the room shared with its body, the requests another body asked of it and its own; it answers with
    # the steps of a share, writes short messages, asks the room or another body; our teams' positions only inside a
    # request addressed to it. The same records as the room's liaison panel and inbox (one source).
    page(
        "partner_body_requests",
        "field_app",
        "",
        ("طلبات الجهة", "Demandes de l'organisme", "Body requests"),
        ("GET /body/requests", "GET /body/requests/export", "GET /body/peers"),
        button("partner_body_requests.search", ("البحث", "Recherche", "Search")),
        button("partner_body_requests.add", ("طلب جديد", "Nouvelle demande", "New request"), "POST /body/requests"),
        button(
            "partner_body_requests.answer",
            ("الإجابة عن الطلب", "Répondre à la demande", "Answer the request"),
            "POST /body/requests/{request_id}/answer",
        ),
        button(
            "partner_body_requests.message",
            ("رسالة قصيرة", "Message court", "Short message"),
            "POST /body/requests/{request_id}/messages",
        ),
        button("partner_body_requests.teams", ("مواقع فرقنا داخل الطلب", "Positions des équipes", "Team positions")),
        button("partner_body_requests.push", ("إشعار فوري بالطلبات", "Notification des demandes", "Request alert")),
        # Hand-over between bodies (Yamen 2026-12-06): a request of nature handover, on the request handed over.
        button("partner_body_requests.handover", ("تسليم المهمة", "Passation de la mission", "Hand the mission over")),
        # Short SMS codes (Yamen 2026-12-06): R/A/E/S/D answer a request without internet, signed EH4 (body_sms).
        button(
            "partner_body_requests.sms",
            ("الرد برموز SMS قصيرة", "Réponse par SMS court", "Answer by short SMS"),
            "POST /body/sms-key",
        ),
    ),
    # «ء-حماية شريك» (Yamen 2026-12-06, PTN-V phase 1): the partner body's own app (flavor ``partners``), the same
    # account and the same /body routes as the window above, laid out in four tabs. The tabs read what the pages
    # above already serve (one source): hiding a tab hides it in the app, hiding its page refuses its routes.
    page(
        "partner_app",
        "field_app",
        "",
        ("تطبيق ء-حماية شريك", "Application e-Himaya Partenaire", "e-Himaya Partner app"),
        (),
        tab("partner_app.requests", ("الطلبات", "Demandes", "Requests")),
        tab("partner_app.map", ("الخريطة", "Carte", "Map")),
        tab("partner_app.directives", ("التعليمات", "Directives", "Directives")),
        tab("partner_app.account", ("حسابي", "Mon compte", "My account")),
    ),
    page(
        "field_roster",
        "field_app",
        "",
        ("مناوباتي والتبادل", "Mes gardes et échanges", "My shifts and swaps"),
        ("* /@crew/roster",),
        button(
            "field_roster.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /@crew/roster/swaps",
        ),
        button(
            "field_roster.edit",
            ("تحيين", "Modifier", "Edit"),
            "GET /@crew/roster/slots/{slot_id}/candidates",
            "POST /@crew/roster/swaps/{exchange_id}/accept",
            "POST /@crew/roster/swaps/{exchange_id}/decline",
        ),
        button(
            "field_roster.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "POST /@crew/roster/swaps/{exchange_id}/cancel",
        ),
        button(
            "field_roster.signup",
            ("التسجيل في مناوبة شاغرة", "S'inscrire à une garde ouverte", "Sign up for an open shift"),
            "POST /@crew/roster/open/{exchange_id}/signup",
            "POST /@crew/roster/open/{exchange_id}/withdraw",
        ),
        flags="personal",
    ),
    page(
        "field_attendance",
        "field_app",
        "",
        ("تأكيد الحضور في بداية المناوبة", "Présence à la prise de garde", "Attendance at the start of a shift"),
        ("* /@crew/attendance",),
        button(
            "field_attendance.checkin",
            ("«حاضر» برمز المركز أو بالموقع", "« Présent » par code ou position", "«Present» by code or place"),
            "POST /@crew/attendance/checkin",
        ),
        button(
            "field_attendance.leader",
            ("قائد الفريق يؤكد حضور طاقمه", "Le chef confirme son équipage", "The leader confirms the crew"),
            "GET /@crew/attendance/crew",
            "POST /@crew/attendance/{slot_id}",
        ),
        flags="personal",
    ),
    # OS16 (Yamen 2026-11-18): «تكويني» in the staff app, the library by axis kept offline and the quizzes.
    page(
        "field_training",
        "field_app",
        "",
        ("تكويني", "Ma formation", "My training"),
        ("* /@crew/training",),
        button("field_training.search", ("البحث", "Recherche", "Search")),
        button(
            "field_training.quiz",
            ("اجتياز الاختبارات", "Passer les quiz", "Take the quizzes"),
            "POST /@crew/training/attempts",
        ),
        flags="personal",
    ),
    # OS6 (Yamen 2026-11-16): the vehicle's kit on the leader's phone: the check at the start of a shift, and what the
    # leader (or whoever is granted it) records or removes as found on board.
    page(
        "field_kit",
        "field_app",
        "",
        ("محتوى الآلية ومستهلكاتها", "Dotation du véhicule", "Vehicle kit"),
        ("* /@crew/kit",),
        button(
            "field_kit.check",
            ("تأكيد المحتوى في بداية المناوبة", "Vérifier la dotation à la prise de garde", "Check the kit"),
            "POST /@crew/kit/check",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_kit.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /@crew/kit/lots",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_kit.edit",
            ("تحيين", "Modifier", "Edit"),
            "PATCH /@crew/kit/lots/{lot_id}",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_kit.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "DELETE /@crew/kit/lots/{lot_id}",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_kit.odometer",
            ("عداد الوسيلة قبل التدخل وبعده", "Compteur avant et après", "Odometer before and after"),
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_kit.hours",
            (
                "عدّاد ساعات المحرك أو المضخة قبل التدخل وبعده",
                "Compteur horaire avant et après",
                "Hour meter before and after",
            ),
            act_as=R.TEAM_LEADER,
        ),
    ),
    # FS1 (Yamen 2026-11-16): «مسح ميداني» in the staff app, for the agents assigned to a survey layer only.
    # Data sync (Yamen 2026-11-17): the staff app and the survey phones follow what changed, on the period set.
    page(
        "data_sync_app",
        "field_app",
        "",
        ("مزامنة تطبيق الفرق", "Synchronisation de l'app terrain", "Field app sync"),
        ("* /@crew/sync",),
    ),
    page(
        "field_survey_app",
        "field_app",
        "",
        ("مسح ميداني", "Relevé de terrain", "Field survey"),
        ("* /@crew/survey",),
        button(
            "field_survey_app.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /@crew/survey/captures",
        ),
        button(
            "field_survey_app.delete",
            ("حذف أو أرشفة", "Supprimer ou archiver", "Delete or archive"),
            "POST /@crew/survey/captures/{client_id}/withdraw",
        ),
        flags="personal",
    ),
    page(
        "field_missions",
        "field_app",
        "",
        ("المهام الميدانية", "Missions de terrain", "Field missions"),
        ("* /@crew/missions", "* /@crew/streams", "* /@crew/repositions"),
        # OS5 (Yamen 2026-11-17): the transport screen's hospitals with their card, and «الأنسب» in an activated axis.
        tab(
            "field_missions.hospital_ranking",
            ("المستشفى الأنسب في شاشة النقل", "Hôpital le plus adapté", "Best hospital on the transport screen"),
            "GET /@crew/missions/{assignment_id}/hospitals/ranked",
        ),
        button(
            "field_missions.hospital_choice",
            ("تسجيل المستشفى الذي اختاره الطاقم", "Enregistrer l'hôpital choisi", "Record the chosen hospital"),
            "POST /@crew/missions/{assignment_id}/hospitals/choice",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_missions.steps",
            ("مراحل المهمة", "Étapes de la mission", "Mission steps"),
            "POST /@crew/missions/{assignment_id}/ack",
            "POST /@crew/missions/{assignment_id}/status",
            "POST /@crew/missions/{assignment_id}/milestone",
            "POST /@crew/missions/{assignment_id}/skip",
            "POST /@crew/missions/{assignment_id}/no-intervention",
            "POST /@crew/missions/{assignment_id}/nature",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_missions.reposition",
            ("أوامر التمركز: اطلعنا، انطلقنا، وصلنا", "Ordres de repositionnement", "Repositioning orders"),
            "POST /@crew/repositions/{order_id}/{step}",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_missions.open",
            ("فتح مهمة من الميدان", "Ouvrir une mission sur le terrain", "Open a mission from the field"),
            "POST /@crew/missions/open",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_missions.record",
            ("الطاقم والموارد والأضرار", "Équipage, ressources et dégâts", "Crew, resources and damage"),
            "POST /@crew/missions/{assignment_id}/record",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_missions.reports",
            ("تقارير الوضع والحصيلة", "Points de situation et bilan", "Situation reports and toll"),
            "POST /@crew/missions/{assignment_id}/first-report",
            "POST /@crew/missions/{assignment_id}/situation",
            "POST /@crew/missions/{assignment_id}/detailed-report",
            "POST /@crew/missions/{assignment_id}/toll",
            "POST /@crew/missions/{assignment_id}/report",
            act_as=R.TEAM_LEADER,
        ),
        # The call-taking card completed from the scene (OS2-F): its own button so the axis of the call cards hides it
        # (Yamen 2026-11-16: every axis in the administrator's hands).
        button(
            "field_missions.call_card",
            ("بطاقة الاستقبال في الميدان", "Fiche d'appel sur le terrain", "Call-taking card in the field"),
            "POST /@crew/missions/{assignment_id}/call-card",
            act_as=R.TEAM_LEADER,
        ),
        # The life of the report in the mission card (Yamen 2026-11-19): the report's line and the team's own.
        tab(
            "field_missions.report_life",
            ("حياة البلاغ في بطاقة المهمة", "Vie du signalement dans la mission", "Life of the report in the mission"),
            "GET /@crew/missions/{assignment_id}/life",
        ),
        button(
            "field_missions.address_warnings",
            ("تحذيرات العنوان واقتراح علامة", "Alertes d'adresse et proposition", "Address warnings and proposals"),
            "GET /@crew/missions/{assignment_id}/address-warnings",
            "POST /@crew/missions/{assignment_id}/address-warnings/ack",
            "POST /@crew/missions/{assignment_id}/address-warnings/propose",
            act_as=R.TEAM_LEADER,
        ),
        # OS26: the mission's field map on the leader's phone (what they draw from the scene, the hot-zone alert); a
        # button, as every write of the field app is.
        button(
            "field_missions.field_drawing",
            ("خريطة التدخل في المهمة", "Carte d'intervention de la mission", "The mission's field map"),
            "GET /@crew/missions/{assignment_id}/field-map",
            "POST /@crew/missions/{assignment_id}/field-map/drawings",
            "PATCH /@crew/missions/{assignment_id}/field-map/drawings/{drawing_id}",
            "DELETE /@crew/missions/{assignment_id}/field-map/drawings/{drawing_id}",
            "POST /@crew/missions/{assignment_id}/field-map/drawings/{drawing_id}/address-warning",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_missions.casualties",
            ("المصابون والنقل للمستشفى", "Blessés et évacuations", "Casualties and transports"),
            "POST /@crew/missions/{assignment_id}/casualties",
            "POST /@crew/missions/{assignment_id}/transports",
            "GET /@crew/missions/{assignment_id}/hospitals",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_missions.media",
            ("الصور والصوت والملاحظات", "Photos, voix et notes", "Photos, voice and notes"),
            "POST /@crew/missions/{assignment_id}/attachments",
            "POST /@crew/missions/{assignment_id}/voice",
            "POST /@crew/missions/{assignment_id}/notes",
            "POST /@crew/missions/{assignment_id}/stage-voice",
            "POST /@crew/missions/{assignment_id}/stage-message",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_missions.stream",
            ("البث المباشر من الميدان", "Direct vidéo du terrain", "Live video from the field"),
            "POST /@crew/missions/{assignment_id}/stream",
            "POST /@crew/streams/{stream_id}/location",
            "POST /@crew/streams/{stream_id}/stop",
            act_as=R.TEAM_LEADER,
        ),
        # Yamen 2026-11-09: any agent on shift streams news from the field, without a mission.
        button(
            "field_missions.news",
            ("بث خبر من الميدان", "Info en direct du terrain", "Live news from the field"),
            "POST /@crew/streams",
        ),
        # The team's alerts and positions keep the crew safe: never hidden.
        button(
            "field_missions.alerts",
            ("طلب الدعم وخطر على الطاقم", "Renforts et danger pour l'équipe", "Backup and crew danger"),
            "POST /@crew/missions/{assignment_id}/alerts",
            "POST /@crew/missions/{assignment_id}/positions",
            flags="safety",
            act_as=R.TEAM_LEADER,
        ),
    ),
    page(
        "field_shift",
        "field_app",
        "",
        ("النوبة والعربة", "Garde et engin", "Shift and vehicle"),
        ("* /@crew/shifts", "GET /@crew/agents", "GET /@crew/resources"),
        button(
            "field_shift.manage",
            ("بدء النوبة وإنهاؤها", "Ouvrir et clore la garde", "Start and end the shift"),
            "POST /@crew/shifts",
            "POST /@crew/shifts/current/end",
            act_as=R.TEAM_LEADER,
        ),
    ),
    # The danger-zone check of the team leader (OS7).
    page(
        "field_par",
        "field_app",
        "",
        ("نداء الحضور في منطقة الخطر", "Appel nominal en zone de danger", "Danger-zone roll call"),
        ("* /@crew/missions/{assignment_id}/par",),
        button(
            "field_par.check",
            ("الدخول والتأكيد والخروج المؤقت", "Entrée, confirmation, sortie temporaire", "Enter, confirm, away"),
            f"{_PAR_M}/enter",
            f"{_PAR_M}/confirm",
            f"{_PAR_M}/away",
            f"{_PAR_M}/back",
            f"{_PAR_M}/exit",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_par.report",
            ("مورد مفقود وردّ الخبر", "Ressource manquante et compte rendu", "Missing resource and sitrep"),
            f"{_PAR_M}/missing",
            f"{_PAR_M}/sitrep",
            act_as=R.TEAM_LEADER,
        ),
    ),
    page(
        "field_unit_log",
        "field_app",
        "",
        ("سجل نشاط الوحدة", "Journal d'activité de l'unité", "Unit activity log"),
        ("GET /@crew/missions/{assignment_id}/unit-log", "GET /@crew/missions/{assignment_id}/unit-log/print"),
        button(
            "field_unit_log.line",
            ("إضافة سطر أو تصحيح", "Ajout d'une ligne ou correction", "Adding a line or a correction"),
            "POST /@crew/missions/{assignment_id}/unit-log/lines",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_unit_log.confirm",
            ("تأكيد السجل وتوقيعه", "Confirmation et signature", "Confirm and sign"),
            "POST /@crew/missions/{assignment_id}/unit-log/confirm",
            act_as=R.TEAM_LEADER,
        ),
    ),
    page(
        "field_securings",
        "field_app",
        "",
        ("التأمينات: القائد الميداني", "Sécurisations : chef sur le terrain", "Securings: field commander"),
        (
            "GET /@crew/securings",
            "GET /@crew/securings/{securing_id}",
            "GET /@crew/securings/{securing_id}/documents/{doc_id}",
        ),
        button(
            "field_securings.log",
            ("سجل القائد والحالات", "Journal du chef et cas", "Commander's log and cases"),
            "POST /@crew/securings/{securing_id}/log",
            "POST /@crew/securings/{securing_id}/cases",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_securings.report",
            ("تقرير المهمة وتوقيعه", "Rapport de mission et signature", "Mission report and signature"),
            "PUT /@crew/securings/{securing_id}/report",
            "POST /@crew/securings/{securing_id}/report/photos",
            "POST /@crew/securings/{securing_id}/report/sign",
            act_as=R.TEAM_LEADER,
        ),
    ),
    page(
        "field_buildings",
        "field_app",
        "",
        (
            "تقييم المباني في محور الكارثة",
            "Évaluation des bâtiments (axe de crise)",
            "Building assessment (crisis axis)",
        ),
        ("GET /@crew/missions/{assignment_id}/buildings",),
        button(
            "field_buildings.card",
            ("إرسال بطاقة مبنى", "Envoi d'une fiche de bâtiment", "Sending a building card"),
            "POST /@crew/missions/{assignment_id}/buildings",
            act_as=R.TEAM_LEADER,
        ),
        button(
            "field_buildings.read",
            ("قراءة الملاحظة الصوتية", "Lecture de la note dictée", "Reading the dictated note"),
            "POST /@crew/missions/{assignment_id}/buildings/read",
            act_as=R.TEAM_LEADER,
        ),
    ),
    page(
        "field_prevention",
        "field_app",
        "",
        ("زيارات الوقاية", "Visites de prévention", "Prevention visits"),
        ("* /@crew/prevention",),
        button(
            "field_prevention.visit",
            ("تسلّم الزيارة والمعاينة والقرار", "Prendre, inspecter et décider", "Take, inspect and decide"),
            "POST /@crew/prevention/visits/{visit_id}/claim",
            "POST /@crew/prevention/visits/{visit_id}/inspection",
            "POST /@crew/prevention/visits/{visit_id}/photos",
            "POST /@crew/prevention/visits/{visit_id}/decision",
            act_as=R.ORG_AUDITOR,
        ),
    ),
    # ------------------------------------------------------------------ the citizen app (phase 5)
    # A window closed for everyone, or for a public role (citizen, volunteer). Nothing is ever granted here; the
    # emergency report, the SOS and the person's own rights (export, deletion) are never hidden.
    # Data sync (Yamen 2026-11-18): the citizen app, the institution's app and the portal follow what changed on the
    # public map and on the institution's own card, on the period the administrator set.
    page(
        "data_sync_public",
        "citizen_app",
        "",
        ("مزامنة التطبيقات العامة والبوابة", "Synchronisation des apps publiques", "Public apps sync"),
        ("* /@public/sync",),
    ),
    page(
        "citizen_reports",
        "citizen_app",
        "",
        ("البلاغات", "Signalements", "Reports"),
        ("* /@public/reports", "* /@public/streams", "* /@public/live"),
        button(
            "citizen_reports.send",
            ("إرسال بلاغ", "Envoyer un signalement", "Send a report"),
            "POST /@public/reports",
            flags="safety",
        ),
        button(
            "citizen_reports.video",
            ("البث المباشر مع البلاغ", "Vidéo en direct avec le signalement", "Live video with the report"),
            "POST /@public/reports/{report_id}/streams",
            "POST /@public/streams/{stream_id}/location",
            "POST /@public/streams/{stream_id}/stop",
            "POST /@public/live/view",
        ),
        flags="fixed",
    ),
    page(
        "citizen_safety",
        "citizen_app",
        "",
        ("سلامتي", "Ma sécurité", "My safety"),
        ("* /@public/safety",),
        button(
            "citizen_safety.sos",
            ("نداء الاستغاثة", "Appel de détresse", "Distress call"),
            "POST /@public/safety/alerts",
            "POST /@public/safety/alerts/{alert_id}/seen",
            flags="safety",
        ),
        flags="fixed",
    ),
    page(
        "citizen_volunteer",
        "citizen_app",
        "",
        ("التطوع", "Bénévolat", "Volunteering"),
        ("* /@public/me/volunteer", "* /@public/me/callouts", "* /@public/me/availability"),
        # قاعدة الأزرار: signing up or updating is one route (PUT), withdrawing its own key.
        button(
            "citizen_volunteer.edit",
            ("التسجيل أو التحيين", "S'inscrire ou modifier", "Sign up or update"),
            "PUT /@public/me/volunteer",
        ),
        button("citizen_volunteer.delete", ("الانسحاب", "Se retirer", "Withdraw"), "DELETE /@public/me/volunteer"),
        flags="fixed",
    ),
    page(
        "citizen_doctor",
        "citizen_app",
        "",
        ("الأطباء المتطوعون", "Médecins bénévoles", "Volunteer doctors"),
        ("* /@public/me/doctor", "* /@public/me/medical", "* /@public/medical", "* /@public/doctors"),
        button(
            "citizen_doctor.edit",
            ("الانضمام أو التحيين", "Rejoindre ou modifier", "Join or update"),
            "PUT /@public/me/doctor",
        ),
        button("citizen_doctor.delete", ("الانسحاب", "Se retirer", "Withdraw"), "DELETE /@public/me/doctor"),
        flags="fixed",
    ),
    page(
        "citizen_beaches",
        "citizen_app",
        "",
        ("الشواطئ", "Plages", "Beaches"),
        ("* /@public/coastal",),
        button("citizen_beaches.search", ("البحث", "Recherche", "Search")),
        button(
            "citizen_beaches.add",
            ("أنا هنا", "Je suis ici", "I am here"),
            "POST /@public/coastal/beaches/{feature_id}/presence",
        ),
        flags="fixed",
    ),
    page(
        "citizen_rewards",
        "citizen_app",
        "",
        ("المكافآت والشهادات", "Récompenses et certificats", "Rewards and certificates"),
        ("* /@public/me/rewards", "* /@public/rewards"),
        flags="fixed",
    ),
    page(
        "citizen_guide",
        "citizen_app",
        "",
        ("دليل الطوارئ والنصائح", "Guide d'urgence et conseils", "Emergency guide and tips"),
        ("* /@public/emergency-guide", "* /@public/safety-tips", "* /@public/weather", "* /@public/alerts"),
        flags="fixed",
    ),
    # Awareness booklets (Yamen 2026-12-06): shown in the emergency centre of the app and in the institutions' space of
    # the portal; each booklet is hidden alone, the list leaves it out (app/modules/content/booklets.py).
    page(
        "citizen_booklets",
        "citizen_app",
        "",
        ("كتيّبات التوعية", "Livrets de sensibilisation", "Awareness booklets"),
        ("GET /@public/booklets",),
        button(
            "citizen_booklets.community",
            ("كتيّب «شركاء في الوقاية»", "Livret « Partenaires de la prévention »", "Booklet «Partners in prevention»"),
            "GET /@public/booklets/community",
        ),
        button(
            "citizen_booklets.facilitator",
            ("كتيّب «دليل الميسّر»", "Livret « Guide de l'animateur »", "Booklet «Facilitator's guide»"),
            "GET /@public/booklets/facilitator",
        ),
        flags="fixed",
    ),
    page(
        "app_map_satellite",
        "citizen_app",
        "",
        ("الخريطة بالساتيليت", "Fond satellite", "Satellite background"),
        ("GET /@public/map-background/app",),
        flags="fixed",
    ),
    page(
        "citizen_contact",
        "citizen_app",
        "",
        ("اتصل بنا", "Nous contacter", "Contact us"),
        ("* /@public/contact",),
        button("citizen_contact.add", ("إرسال الطلب", "Envoyer", "Send"), "POST /@public/contact"),
        flags="fixed",
    ),
    # ------------------------------------------------------------------ the portal of the organisations (phase 5)
    page(
        "portal_org",
        "portal",
        "",
        ("بطاقة المؤسسة", "Fiche de l'établissement", "Organisation card"),
        ("* /@public/orgs", "* /@public/invitations", "* /@public/public"),
        button(
            "portal_org.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /@public/orgs/{org_id}",
            "POST /@public/orgs/{org_id}/resubmit",
        ),
        button(
            "portal_org.add",
            ("تسجيل مؤسسة", "Inscrire un établissement", "Register an organisation"),
            "POST /@public/orgs",
        ),
        flags="fixed",
    ),
    page(
        "portal_team",
        "portal",
        "",
        ("فريق السلامة", "Équipe de sécurité", "Safety team"),
        ("* /@public/orgs/{org_id}/team",),
        button("portal_team.search", ("البحث", "Recherche", "Search")),
        button("portal_team.edit", ("تحيين", "Modifier", "Edit"), "PUT /@public/orgs/{org_id}/team/{item_id}"),
        button("portal_team.add", ("إضافة", "Ajouter", "Add"), "POST /@public/orgs/{org_id}/team"),
        button("portal_team.delete", ("حذف", "Supprimer", "Delete"), "DELETE /@public/orgs/{org_id}/team/{item_id}"),
        flags="fixed",
    ),
    page(
        "portal_hazmat",
        "portal",
        "",
        ("المواد الخطرة", "Matières dangereuses", "Hazardous materials"),
        ("* /@public/orgs/{org_id}/hazmat",),
        button("portal_hazmat.search", ("البحث", "Recherche", "Search")),
        button("portal_hazmat.edit", ("تحيين", "Modifier", "Edit"), "PUT /@public/orgs/{org_id}/hazmat/{item_id}"),
        button("portal_hazmat.add", ("إضافة", "Ajouter", "Add"), "POST /@public/orgs/{org_id}/hazmat"),
        button(
            "portal_hazmat.delete", ("حذف", "Supprimer", "Delete"), "DELETE /@public/orgs/{org_id}/hazmat/{item_id}"
        ),
        flags="fixed",
    ),
    page(
        "portal_equipment",
        "portal",
        "",
        ("التجهيزات", "Équipements", "Equipment"),
        ("* /@public/orgs/{org_id}/equipment",),
        button("portal_equipment.search", ("البحث", "Recherche", "Search")),
        button(
            "portal_equipment.edit", ("تحيين", "Modifier", "Edit"), "PUT /@public/orgs/{org_id}/equipment/{item_id}"
        ),
        button("portal_equipment.add", ("إضافة", "Ajouter", "Add"), "POST /@public/orgs/{org_id}/equipment"),
        button(
            "portal_equipment.delete",
            ("حذف", "Supprimer", "Delete"),
            "DELETE /@public/orgs/{org_id}/equipment/{item_id}",
        ),
        flags="fixed",
    ),
    page(
        "portal_map",
        "portal",
        "",
        ("خريطة المؤسسة", "Carte de l'établissement", "Organisation map"),
        ("* /@public/orgs/{org_id}/features",),
        button("portal_map.edit", ("تحيين", "Modifier", "Edit"), "PUT /@public/orgs/{org_id}/features/{item_id}"),
        button("portal_map.add", ("إضافة", "Ajouter", "Add"), "POST /@public/orgs/{org_id}/features"),
        button("portal_map.delete", ("حذف", "Supprimer", "Delete"), "DELETE /@public/orgs/{org_id}/features/{item_id}"),
        flags="fixed",
    ),
    page(
        "portal_map_satellite",
        "portal",
        "",
        ("الخريطة بالساتيليت", "Fond satellite", "Satellite background"),
        ("GET /@public/map-background/portal",),
        flags="fixed",
    ),
    page(
        "portal_documents",
        "portal",
        "",
        ("الوثائق", "Documents", "Documents"),
        ("* /@public/orgs/{org_id}/documents",),
        button("portal_documents.search", ("البحث", "Recherche", "Search")),
        button("portal_documents.edit", ("تحيين", "Modifier", "Edit"), "PUT /@public/orgs/{org_id}/documents/{doc_id}"),
        button("portal_documents.add", ("إضافة", "Ajouter", "Add"), "POST /@public/orgs/{org_id}/documents"),
        button(
            "portal_documents.delete",
            ("حذف", "Supprimer", "Delete"),
            "DELETE /@public/orgs/{org_id}/documents/{doc_id}",
        ),
        flags="fixed",
    ),
    page(
        "portal_members",
        "portal",
        "",
        ("الأعضاء والدعوات", "Membres et invitations", "Members and invitations"),
        (
            "* /@public/orgs/{org_id}/members",
            "* /@public/orgs/{org_id}/invitations",
        ),
        button("portal_members.search", ("البحث", "Recherche", "Search")),
        button(
            "portal_members.edit",
            ("تحيين", "Modifier", "Edit"),
            "PUT /@public/orgs/{org_id}/members/{user_id}",
            "PUT /@public/orgs/{org_id}/members/{user_id}/safety-officer",
        ),
        button("portal_members.add", ("دعوة", "Inviter", "Invite"), "POST /@public/orgs/{org_id}/invitations"),
        button(
            "portal_members.delete",
            ("سحب", "Retirer", "Remove"),
            "DELETE /@public/orgs/{org_id}/invitations/{invitation_id}",
        ),
        flags="fixed",
    ),
    page(
        "portal_activities",
        "portal",
        "",
        ("الأنشطة", "Activités", "Activities"),
        ("* /@public/orgs/{org_id}/activities",),
        button("portal_activities.search", ("البحث", "Recherche", "Search")),
        button(
            "portal_activities.edit", ("تحيين", "Modifier", "Edit"), "PUT /@public/orgs/{org_id}/activities/{item_id}"
        ),
        button("portal_activities.add", ("إضافة", "Ajouter", "Add"), "POST /@public/orgs/{org_id}/activities"),
        button(
            "portal_activities.delete",
            ("حذف", "Supprimer", "Delete"),
            "DELETE /@public/orgs/{org_id}/activities/{item_id}",
        ),
        flags="fixed",
    ),
    page(
        "portal_reports",
        "portal",
        "",
        ("البلاغات والرسائل", "Signalements et messages", "Reports and messages"),
        (
            "* /@public/orgs/{org_id}/reports",
            "* /@public/orgs/{org_id}/messages",
        ),
        button("portal_reports.search", ("البحث", "Recherche", "Search")),
        flags="fixed",
    ),
    # Own windows (2026-11-16) so the axes of the pre-alerts and of the early-warning cameras hide them.
    page(
        "portal_prealerts",
        "portal",
        "",
        ("التنبيهات المسبقة", "Préalertes", "Pre-alerts"),
        ("* /@public/orgs/{org_id}/prealerts",),
        # The decision on a pre-alert is a safety step (it escalates to the room on its own): never hidden.
        button(
            "portal_prealerts.edit",
            ("القرار", "Décider", "Decide"),
            "POST /@public/orgs/{org_id}/prealerts/{prealert_id}/decision",
            flags="safety",
        ),
        flags="fixed",
    ),
    page(
        "portal_cameras",
        "portal",
        "",
        ("كاميرات الإنذار المسبق", "Caméras d'alerte précoce", "Early-warning cameras"),
        # Early-warning cameras (Yamen 2026-11-14): the trial, the written request, the codes.
        (
            "* /@public/orgs/{org_id}/cameras",
            "* /@public/orgs/{org_id}/camera-requests",
            "* /@public/orgs/{org_id}/camera-licenses",
        ),
        button(
            "portal_cameras.add",
            ("إضافة", "Ajouter", "Add"),
            "POST /@public/orgs/{org_id}/cameras",
            "POST /@public/orgs/{org_id}/camera-requests",
            "POST /@public/orgs/{org_id}/camera-orders",
        ),
        button(
            "portal_cameras.delete",
            ("سحب الطلب", "Retirer la demande", "Withdraw the request"),
            "POST /@public/orgs/{org_id}/camera-requests/{request_id}/withdraw",
        ),
        flags="fixed",
    ),
    page(
        "portal_certificate",
        "portal",
        "",
        ("شهادة السلامة", "Certificat de sécurité", "Safety certificate"),
        (
            "* /@public/orgs/{org_id}/certificate",
            "* /@public/orgs/{org_id}/certificates",
        ),
        button(
            "portal_certificate.add",
            ("طلب الشهادة", "Demander le certificat", "Request the certificate"),
            "POST /@public/orgs/{org_id}/certificate",
            "POST /@public/orgs/{org_id}/certificates/{cert_id}/submit",
        ),
        flags="fixed",
    ),
    # OS5 (Yamen 2026-11-17): the space of the health institutions (one account with the app): the hospitals picked
    # from the field survey, their cards, the live capacity in an activated axis, the map, the nominative list.
    page(
        "portal_hospitals",
        "portal",
        "",
        ("فضاء المؤسسات الاستشفائية", "Espace des établissements de santé", "Health institutions' space"),
        (
            "* /@public/orgs/{org_id}/hospitals",
            "* /@public/orgs/{org_id}/hospital-proposals",
            "* /@public/orgs/{org_id}/specialties",
            "* /@public/orgs/{org_id}/bed-types",
            "* /@public/orgs/{org_id}/nominal-list",
            "* /@public/hospitals",
            "* /@public/hospital-accounts",
        ),
        button("portal_hospitals.search", ("البحث", "Recherche", "Search")),
        tab(
            "portal_hospitals.capacity",
            ("إدخال الطاقة الاستيعابية", "Saisie de la capacité", "Capacity entry"),
            "GET /@public/orgs/{org_id}/hospitals/{hospital_id}/capacity",
            "POST /@public/orgs/{org_id}/hospitals/{hospital_id}/capacity",
        ),
        button(
            "portal_hospitals.transport",
            ("طلب نقل من الحماية المدنية", "Demande de transport", "Transport request"),
            "POST /@public/orgs/{org_id}/hospitals/{hospital_id}/transport",
        ),
        tab(
            "portal_hospitals.map",
            ("خريطة المستشفيات", "Carte des hôpitaux", "Hospitals map"),
            "GET /@public/hospitals/map",
        ),
        button(
            "portal_hospitals.edit", ("تحيين", "Modifier", "Edit"), "PUT /@public/orgs/{org_id}/hospitals/{hospital_id}"
        ),
        button("portal_hospitals.add", ("إضافة", "Ajouter", "Add"), "POST /@public/orgs/{org_id}/hospitals"),
        button(
            "portal_hospitals.delete",
            ("أرشفة", "Archiver", "Archive"),
            "POST /@public/orgs/{org_id}/hospitals/{hospital_id}/archive",
        ),
        flags="fixed",
    ),
    page(
        "portal_prevention",
        "portal",
        "",
        ("الوقاية", "Prévention", "Prevention"),
        ("* /@public/orgs/{org_id}/prevention",),
        button(
            "portal_prevention.edit",
            ("الرد على التحفظ", "Répondre à la réserve", "Answer the reservation"),
            "POST /@public/orgs/{org_id}/prevention/reservations/{reservation_id}/response",
        ),
        button(
            "portal_prevention.add",
            ("طلب زيارة", "Demander une visite", "Ask for a visit"),
            "POST /@public/orgs/{org_id}/prevention/visits",
        ),
        button(
            "portal_prevention.delete",
            ("إلغاء الزيارة", "Annuler la visite", "Cancel the visit"),
            "POST /@public/orgs/{org_id}/prevention/visits/{visit_id}/cancel",
        ),
        flags="fixed",
    ),
)


# ---------------------------------------------------------------------- the finer elements of the pages (2026-11-17)
# Report categories the administrator can withhold from a list (SOS stays: the safety ceiling).
_REPORT_CATEGORIES: tuple[tuple[str, Names], ...] = (
    ("fire", ("حريق", "Incendie", "Fire")),
    ("flood", ("فيضان", "Inondation", "Flood")),
    ("traffic_accident", ("حادث مرور", "Accident de la route", "Traffic accident")),
    ("drowning", ("غرق", "Noyade", "Drowning")),
    ("landslide", ("انزلاق تربة", "Glissement de terrain", "Landslide")),
    ("chemical_leak", ("تسرب كيميائي", "Fuite chimique", "Chemical leak")),
    ("medical", ("حالة صحية", "Urgence médicale", "Medical emergency")),
    ("earthquake", ("زلزال", "Séisme", "Earthquake")),
    ("other", ("غيرها", "Autre", "Other")),
)
_ORG_KINDS: tuple[tuple[str, Names], ...] = (
    ("health", ("صحة", "Santé", "Health")),
    ("industrial", ("صناعة", "Industrie", "Industrial")),
    ("energy", ("طاقة", "Énergie", "Energy")),
    ("tourism", ("سياحة", "Tourisme", "Tourism")),
    ("education", ("تعليم", "Éducation", "Education")),
    ("social_care", ("رعاية اجتماعية", "Action sociale", "Social care")),
    ("public_admin", ("إدارة عمومية", "Administration publique", "Public administration")),
    ("culture_sport", ("ثقافة ورياضة", "Culture et sport", "Culture and sport")),
    ("commercial", ("تجارة", "Commerce", "Commercial")),
    ("transport", ("نقل", "Transport", "Transport")),
    ("religious", ("ديني", "Culte", "Religious")),
    ("other", ("أخرى", "Autre", "Other")),
)

# OS21: every type of securing is hidden alone; the special types the managers build are one item together.
_SECURING_TYPES: tuple[tuple[str, Names], ...] = (
    ("presence", ("حضور وقائي", "Présence préventive", "Preventive presence")),
    ("drill", ("عملية بيضاء", "Exercice", "Drill")),
    ("seminar", ("ندوة تحسيسية", "Séance de sensibilisation", "Awareness seminar")),
    ("special", ("تأمينات خاصة", "Sécurisations spéciales", "Special securings")),
)

FINE: dict[str, tuple[Spec, ...]] = {
    "home": (
        card(
            "home.card_high_priority",
            ("بطاقة «أولوية عالية»", "Carte « priorité haute »", "Card «high priority»"),
            "high_priority",
        ),
        card(
            "home.card_response_time",
            ("بطاقة «زمن الاستجابة الأول»", "Carte « première réponse »", "Card «first response time»"),
            "avg_first_response_s",
        ),
        card(
            "home.card_analysis_pending",
            ("بطاقة «في انتظار التحليل»", "Carte « analyse en attente »", "Card «analysis pending»"),
            "analysis_pending",
        ),
        card(
            "home.card_orgs_pending",
            ("بطاقة «مؤسسات وشهادات في الانتظار»", "Carte « institutions en attente »", "Card «institutions waiting»"),
            "orgs_pending_review",
        ),
    ),
    "reports": (
        column(
            "reports.col_reporter_phone",
            ("عمود «هاتف المبلّغ»", "Colonne « téléphone du signaleur »", "Column «reporter's phone»"),
            "reporter.phone",
        ),
        column(
            "reports.col_reporter_name",
            ("عمود «اسم المبلّغ»", "Colonne « nom du signaleur »", "Column «reporter's name»"),
            "reporter.name",
        ),
        *(
            item(
                f"reports.cat_{value}",
                (f"بند «{n[0]}»", f"Élément « {n[1]} »", f"Item «{n[2]}»"),
                "report_category",
                value,
            )
            for value, n in _REPORT_CATEGORIES
        ),
    ),
    "securings": tuple(
        item(f"securings.type_{value}", (f"نوع «{n[0]}»", f"Type « {n[1]} »", f"Type «{n[2]}»"), "securing_type", value)
        for value, n in _SECURING_TYPES
    ),
    "orgs": tuple(
        item(f"orgs.kind_{value}", (f"بند «{n[0]}»", f"Élément « {n[1]} »", f"Item «{n[2]}»"), "org_kind", value)
        for value, n in _ORG_KINDS
    ),
}


def _with_fine(catalogue: tuple[Spec, ...]) -> tuple[Spec, ...]:
    return tuple(replace(s, children=s.children + FINE.get(s.key, ())) for s in catalogue)


CATALOGUE = _with_fine(CATALOGUE)
