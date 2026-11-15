# AX: every axis of the system in the administrator's hands

Source: Yamen, 2026-11-15/16: «كل محور أو فكرة يمكن لمدير النظام أن يكشفها أو يحجبها» and «كقاعدة أساسية كل فكرة تم
إنجازها بيد مدير النظام». Proposal approved with «متفق معك … قم بالتنفيذ» and «جميع مقترحاتك … مقبولة»; the word
«فكرة» becomes «محور» on screen. Proposal and mock-up: `additions/26-admin-control/` in the project files.

## 1. What an axis is

Every delivered idea of the request tracker (`scripts/tracking/requests.py`, status done, approved or review) is either
one of the **43 axes** in `services/api/app/modules/features/ideas.py`, or part of the **fixed base** (`CORE_CODES`: the
report path, the SOS, security, permissions, audit, accessibility, legal bases, the Derja and offensive-word filter …),
or not a feature at all (`NOT_FEATURE`: documents, studies). An axis names:

| Field | Meaning |
|---|---|
| `features` | the pages, tabs and buttons of the catalogue it owns (every page belongs to one axis or to `CORE_PAGES`) |
| `loops` | the background loops of `app.main.WORKER_LOOPS` it owns (every loop belongs to one axis or to `CORE_LOOPS`) |
| `layers` | the optional layers of the interactive map that draw its data |
| `also` | other effects (a line in the decision window, a CAP feed, a notification) shown before stopping it |

Each axis is a catalogue element of kind `idea` with the key `idea.<key>`. The chain of every element it owns ends with
its axis (`registry.chain`), so the existing rules (hide, grant, suspend; for everyone, a role in every gouvernorat or
one, an account; with an end date and a reason in the audit) apply to it unchanged. Safety buttons (`safety=True`: the
SOS, the report, the crew's alerts) are never hidden, whatever the axis.

## 2. Hidden for some, stopped for everyone

- **Hidden** for a role or an account: their screens and routes close (`403 feature_hidden`); nothing else changes.
- **Stopped** (a hide or suspend rule for everyone, no gouvernorat): `features.off(key)` is true. The screens close for
  all, the map layers and the decision-window lines go, the axis's loops are cancelled within 30 s by
  `features.loops.gated` and start again when the rule is revoked or ends. Stored data is never deleted.

`GET /api/v1/staff/features/ideas` (administrator) lists the axes with their state (`shown`, `hidden`, `off`), the
rules on them, their parts, layers and loops, and the fixed base.

## 3. Side effects joined to the axes

| Axis | What stops with it |
|---|---|
| `cap` | the CAP 1.2 feed and messages (the old on/off switch of the `alerts.cap` setting moved here; migration 0117 keeps the stored state) |
| `exposure` | the automatic recompute when an axis area changes, the exposure tab and layer, the decision-window line |
| `fire_readiness` | the proposals, reminders and history loading (`readiness_service.hidden_for_everyone` now reads the axis) |
| `address_warnings` | the review reminders loop, the toast, the incident panel, the field-app card |
| `call_cards` | the call card in the room report and in the field app (`field_missions.call_card`) |
| others | their loops (coastal, programmes, crisis, register, plan checklist, learning, analytics, vision images, camera licences and bridges, org pre-alerts, rewards) and their map layers |

New catalogue elements split out so an axis owns only its own routes: `field_missions.call_card`,
`axes.exposure_view`, `notifications.cap`, `orgs.prealerts`, `orgs.cameras`, `portal_prealerts`, `portal_cameras`.

## 4. The screen

On the permissions page, first card «محاور المنظومة»: search, a filter by state, the axes grouped (open-source wave,
map and operations, base systems, field, institutions, citizen), each with its codes, counts and state; «حجب أو إيقاف»
opens a form (who, until, reason). With «الجميع» the form lists what stops before the red button «إيقاف المحور للجميع».
The fixed base is listed below, locked. No new page.

## 5. The rule that keeps it true

`tests/test_ideas.py` fails when a delivered tracker idea has no axis or base entry, when a page or a loop belongs to no
axis (or to two), or when an axis names a layer the map does not draw. A new idea therefore joins `ideas.py` before it
is merged (CLAUDE.md).
