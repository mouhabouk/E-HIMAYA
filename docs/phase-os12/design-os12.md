# OS12: the unit activity log (ICS-214 style)

Source: idea OS12 of the open-source study (the ICS-214 «Activity Log» of the American incident command system: one
sheet per unit and operational period, who was there, with what, and what happened hour by hour). Prototyped in
isolation (`/mnt/project-files/additions/31-unit-log/`, [SIM] data of the forest fire of Jebel Beni Mtir, Ain Draham).
Yamen's decisions:

- 2026-11-17, on the idea: «فكرة جميلة انطلق في تنفيذها في بيئة معزولة ولقطات شاشة وستتم الموافقة لاحقا».
- 2026-11-17, on the prototype: «موافق مع احترام مبدأ التكامل والانسجام وعدم التكرار كقاعدة بالمنظومة».

## 1. Integration first: nothing entered twice

The sheet is **computed** from what the mission already holds; only what no other place knows is stored.

| Part of the sheet | Read from (never copied) |
|---|---|
| Header: intervention, number, place, axis | `ops.incident`, `crisis.axis` through the attachment of the intervention |
| Unit and its leader | The unit of the vehicles (`ops.resource.unit_id`); the leader of the earliest vehicle's shift (`ops.shift`) |
| Personnel: name, rank, role, vehicle | The crew of each vehicle's shift (`ops.shift.crew_agent_ids`, `crew_names`), the field agent's card, the rank of the staff file (`inv.agent`) |
| Vehicles and equipment | The vehicles sent (`ops.assignment`), the distance and the consumables of the mission record, the kit used (`inv.kit_item`) |
| Activity lines | The vehicle's steps (`ops.assignment` times), the mission timeline (situation reports, toll, alerts, the room's notes), the team's notes and photos (`ops.field_attachment`), the danger-zone check (`par.event`) |

Stored (migration `0123_unit_log`):

- `ops.unit_log`: one row per unit and intervention, created only when the leader writes, the room reminds or the leader
  confirms. The confirmation keeps its time, the device, the drawn signature (an SVG path), the frozen snapshot of
  the sheet and its SHA-256 digest.
- `ops.unit_log_line`: the leader's lines (a kind among water or fuel, crew change, injured staff, equipment fault,
  coordination, rest, other) and corrections. A correction names the automatic line it corrects, which stays: nothing
  is ever erased. A line after the confirmation is a dated addendum; the frozen sheet does not change.

Row level security: a sheet is visible when its intervention is (`ops.incident`). Both tables are journaled.

## 2. Where it lives (no new page)

| Place | What |
|---|---|
| Dashboard, intervention, «assigned resources» | Beside each vehicle, the button «سجل نشاط الوحدة» with the sheet's state; it opens the unit's sheet under the row: people, vehicles, lines with their source, the confirmation or what is awaited, PDF print, «remind the leader». |
| Dashboard, crisis axis, tab «سجلات نشاط الوحدات» | Counts (units, confirmed, waiting for the leader, drafts), one row per unit of every intervention attached to the axis and its sub-axes, the sheet, and «print the single file»: a cover with the units and the merged timeline, then each unit's sheet, for the official report. |
| Staff app, mission screen | The line «سجل نشاط الوحدة» for the leader, from the scene on: review, add a line, correct a line, then confirm with the statement and the drawn signature (the signature pad of the prevention visits, reused). The sheet as a PDF kept on the phone. |
| Staff app, notification | The room's reminder rings as an ordinary notification, never as the mission alarm. |

No map layer: the sheet is a record in time, not a place.

## 3. The path of a sheet

1. **Automatic draft** while a vehicle of the unit is on the mission.
2. **Waiting for the leader** once every vehicle is released or back: the leader adds what the system could not know
   and corrects without erasing, within the mission record's edit window (7 days).
3. **Confirmed and signed**: frozen (snapshot and digest); later lines are dated addenda.
4. **Printed** (WeasyPrint): an unconfirmed sheet says so on its page; the confirmed one carries its signature and
   digest.

Reminders: the room's button (at most once every 10 minutes), and the loop `unit-log-reminders` that rings the leader
once, two hours after the end, for an intervention attached to a crisis axis.

## 4. In the system administrator's hands

The idea `unit_log` (`features/ideas.py`) holds the tab `incidents.unit_log`, the button `incidents.unit_log_remind`,
the tab `axes.unit_logs`, the staff app page `field_unit_log` with its buttons `field_unit_log.line` and
`field_unit_log.confirm`, and the loop `unit-log-reminders`. Hidden, the server refuses it (`feature_hidden`) and every
surface hides its button, tab or line.

## 5. Tests

- Server: `tests/test_unit_log.py` (the catalogue, the whole path from the mission to the confirmed sheet with its
  errors, the reminder and the axis file, the loop, the hidden idea).
- Dashboard: `src/components/UnitLog.test.tsx`, and in the browser `e2e/phase-os12.spec.ts` (screenshots of this
  folder).
- Staff app: `test/staff/unit_log_test.dart`, and the atlas cases `s-unit-log`, `sw-unit-log-line`,
  `sw-unit-log-confirm`.

## 6. Open question

Does the Office have a Tunisian paper form for the unit activity log or the intervention report, to fit the print to?
Until then the print follows ICS-214.
