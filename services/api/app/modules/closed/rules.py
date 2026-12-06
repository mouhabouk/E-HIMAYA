"""A closed record is closed for every surface (Yamen 2026-11-18: «nobody may update the data of a closed programme, or
of anything else closed»).

The lock is in the database, so no surface, endpoint or later feature can go around it: a trigger refuses any change
to a row whose status is closed, and any row added, changed or removed under a closed parent (the points of an ended
programme, the needs of a closed crisis axis...). The API answers 409 ``closed_record``.

What the lock lets through, on purpose:

* the transaction that closes the record (the closing summary, the memory draft, the history written with it);
* the system scope (the daily lifecycle, retention and erasure jobs), and a direct connection of the database owner
  (``ehimaya.scope`` unset), both written to the change journal;
* histories written as rows of their own (``crisis.event``, ``programme.revision``...): they are not listed here.

A new idea with a closed state adds its tables here; migrations/env.py attaches the triggers after every upgrade, and
tests/test_closed_records.py checks that every table whose status can be closed is locked or left out with a reason.
"""

# (schema.table) → (status column, the closed values).
CLOSED: dict[str, tuple[str, tuple[str, ...]]] = {
    "programme.programme": ("status", ("ended", "cancelled")),
    "crisis.axis": ("status", ("closed",)),
    "drill.exercise": ("status", ("closed",)),
    "register.dispatch": ("status", ("closed",)),
    "inv.restock_request": ("status", ("closed",)),
    "insp.mission": ("status", ("cancelled",)),
    # OS16: a closed training campaign; its agents' own assignments stay open (OPEN_ON_PURPOSE) so they can finish.
    "training.campaign": ("state", ("closed",)),
    # OS11 package B: a fuel voucher used at its refuel, or cancelled, is closed.
    "tracking.voucher": ("state", ("used", "cancelled")),
    # The fuel month (Yamen 2026-11-30): closing freezes its budget and the figures kept on its lines.
    "tracking.fuel_month": ("state", ("closed",)),
    # A stop the room reviewed (an intervention recorded afterwards, or not an intervention), and an archived site.
    "tracking.stop": ("state", ("intervention", "not_intervention")),
    "tracking.stop_site": ("state", ("archived",)),
    # An Agilis card movement cancelled with its reason (it is never deleted).
    "tracking.card_load": ("state", ("cancelled",)),
    "tracking.card_topup": ("state", ("cancelled",)),
    # قاعدة الأزرار: a sensor, a watch tower or a river point archived keeps its history and changes no more (0140).
    "sensor.device": ("state", ("archived",)),
    "reports.camera_tower": ("state", ("archived",)),
    "weather.river_point": ("state", ("archived",)),
    # Crisis management (Yamen 2026-12-02): an ended national crisis, and an archived incoming instruction.
    "crisis.command_activation": ("state", ("ended",)),
    "ops.incoming_instruction": ("state", ("archived",)),
    # Partner bodies' seats (0156): a frozen seat and an archived update change no more (a new seat, a new update).
    "crisis.seat": ("status", ("frozen",)),
    "crisis.seat_update": ("status", ("archived",)),
    # A closed axis opened to a partner body (Yamen 2026-12-04, 0157): a withdrawn opening is kept as it was.
    "crisis.axis_share": ("status", ("withdrawn",)),
    # A call's transcript approved by the operator (0176, «تفريغ مكالمات 198»): the text is the record of the call.
    "telephony.call_transcript": ("status", ("final",)),
}

# A row that belongs to a closed record: (schema.table) → (parent table, the column that holds the parent's id, the
# type of that id).
CHILDREN: dict[str, tuple[str, str, str]] = {
    "programme.point": ("programme.programme", "programme_id", "uuid"),
    "crisis.need": ("crisis.axis", "axis_id", "uuid"),
    "crisis.evacuation": ("crisis.axis", "axis_id", "uuid"),
    "crisis.sitrep": ("crisis.axis", "axis_id", "uuid"),
    "crisis.directive": ("crisis.axis", "axis_id", "uuid"),
    "crisis.directive_target": ("crisis.axis", "axis_id", "uuid"),
    "crisis.building_sector": ("crisis.axis", "axis_id", "uuid"),
    "crisis.axis_incident": ("crisis.axis", "axis_id", "uuid"),
    "crisis.seat": ("crisis.axis", "axis_id", "uuid"),
    "crisis.seat_update": ("crisis.axis", "axis_id", "uuid"),
    "crisis.seat_routing": ("crisis.axis", "axis_id", "uuid"),
    "drill.inject": ("drill.exercise", "exercise_id", "uuid"),
    "drill.participant": ("drill.exercise", "exercise_id", "uuid"),
    "drill.booking": ("drill.exercise", "exercise_id", "uuid"),
    "register.reply": ("register.dispatch", "dispatch_id", "uuid"),
    "register.attachment": ("register.dispatch", "dispatch_id", "uuid"),
    "tracking.fuel_line": ("tracking.fuel_month", "month_id", "uuid"),
    "telephony.call_transcript_segment": ("telephony.call_transcript", "transcript_id", "uuid"),
}

# Locked by a trigger of their own, as strict (no bypass): (schema.table) → where. They count as locked.
LOCKED_ELSEWHERE: dict[str, str] = {
    "programme.securing": "programme.securing_frozen (migration 0132_securings, OS21)",
    "tracking.odo_fix": "tracking.odo_fix_frozen (migration 0138_fleet_costs, OS11): append-only, undone by another",
    # OS26: the field map of a closed, merged or dissolved intervention (ops.incident stays open on purpose, _LIVE):
    # nothing is drawn, edited or removed; a drawing the phone made before the closing and sends after it is kept and
    # marked late.
    "ops.field_drawing": "ops.field_drawing_frozen (migration 0141_field_drawing, OS26): frozen with the intervention",
    "ops.field_drawing_event": "ops.field_drawing_frozen (migration 0141_field_drawing, OS26): its history follows it",
    **{
        f"programme.{t}": "programme.securing_frozen (migration 0132_securings, OS21)"
        for t in ("securing_resource", "securing_document", "securing_case", "securing_log", "securing_report")
    },
}

# Tables with a closed-like state that stay open on purpose, and why.
_REOPEN = "can be reopened from its window: closing is a state of the work, not the end of the record"
_FIELD = "written by the field apps from an offline queue: a capture that arrives after closing is kept and flagged"
_LIVE = "an operational record whose later steps (archives, reviews, retention) still write to it after it ends"
_DECIDED = "a request or a decision: its final state is the end of its own life, nothing edits it afterwards"
_CATALOGUE = "a catalogue entry retired from use: retiring hides it from new work and keeps the old ones readable"
OPEN_ON_PURPOSE: dict[str, str] = {
    # A point closed or postponed while its programme is live comes back in a new version; the programme's end locks
    # it with the programme (CHILDREN).
    "programme.point": _REOPEN,
    # OS21: the lessons and recommendations of a securing are followed after its closure (owner, deadline, proof).
    "programme.securing_lesson": "followed after the securing closes: owner, deadline, status and proof",
    # After the crisis (0149): followed after the axis closes, like the lessons of a securing.
    "crisis.axis_lesson": "followed after the axis closes: owner, deadline, status and proof",
    "ops.reposition_order": _DECIDED,
    "survey.layer": _REOPEN,
    "survey.point": _FIELD,
    "crisis.checklist": _REOPEN,
    "crisis.checklist_task": _REOPEN,
    "crisis.directive": _LIVE,
    # 0148: a body's receipt follows its calls until the axis closes (then CHILDREN locks it with the axis).
    "crisis.directive_target": _LIVE,
    "ops.incident": _LIVE,
    "ops.callout": _LIVE,
    "ops.assignment": _LIVE,
    "reports.report": _LIVE,
    "reports.live_stream": _LIVE,
    "reports.stream_segment": _LIVE,
    "telephony.call": _LIVE,
    "contact.request": _LIVE,
    "notify.message": _LIVE,
    "notify.dispatch": _LIVE,
    "safety.safety_check": _LIVE,
    "cap.status": _LIVE,
    "cap.transport": _DECIDED,
    "cap.account_request": _DECIDED,
    "org.organization": _DECIDED,
    "org.certificate": _DECIDED,
    "org.prevention_visit": _DECIDED,
    "org.prealert": _DECIDED,
    "org.camera_request": _DECIDED,
    "org.camera_license": _DECIDED,
    "org.camera_payment": _DECIDED,
    "identity.volunteer": _DECIDED,
    "identity.doctor": _DECIDED,
    "ops.resource_request": _DECIDED,
    "inv.transfer": _DECIDED,
    "rewards.nomination": _DECIDED,
    "sched.exchange": _DECIDED,
    "sched.period": _REOPEN,
    "sched.item": _LIVE,
    "register.recommendation": _REOPEN,
    "knowledge.memory_entry": _REOPEN,
    "geo.layer_import": _DECIDED,
    "insp.inspector": _DECIDED,
    "aw.marker": _REOPEN,
    "liaison.body": _REOPEN,
    "liaison.official": _REOPEN,
    # OS20-1: a share and its messages follow the report (ops.incident, _LIVE): the API refuses a new share, message or
    # update once the report is closed (409 closed_record) and a body's late answer is kept in the log only.
    "liaison.share": "follows its report: refused by the API once the report is closed, late answers kept in the log",
    "liaison.inbound": _DECIDED,
    "ops.report_template": _CATALOGUE,
    "reports.call_card": _CATALOGUE,
    "snacr.plan": _CATALOGUE,
    "snacr.study": _CATALOGUE,
    "ai.analysis": _LIVE,
    "ai.training_job": _LIVE,
    "ai.learning_model": _CATALOGUE,
    "analytics.scenario": _DECIDED,
    # OS16 continuous training.
    "training.lesson": _CATALOGUE,
    "training.assignment": "an agent's own training: it is finished after its campaign closes, and a done one carries "
    "the certificate whose validity and reminders are written to it until it lapses",
    "training.slot": _DECIDED,
}

# The words of a status that mean «closed»: a CHECK constraint naming one of them makes a table a candidate.
CLOSED_WORDS: tuple[str, ...] = ("closed", "ended", "cancelled", "archived", "retired", "done")

# The SQLSTATE of the refusal (migration 0133); app/main.py answers 409 ``closed_record``.
CLOSED_SQLSTATE = "EH409"
