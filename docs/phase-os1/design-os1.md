# OS1: the alerts also as OASIS CAP 1.2 XML

Source: idea OS1 of the open-source study (export the alerts in the Common Alerting Protocol, the base for the link
with the weather service and cell broadcast). Prototyped in isolation with screenshots
(`/mnt/project-files/additions/23-cap-export/`, proposal `proposal-os1.html`), then approved by Yamen on 2026-11-15:
«في بلادنا المعهد الوطني للرصد الجوي هو من يقوم بالتنبيه في مرحلة أولى وليس الحماية المدنية ولكن لا بأس قم بتنفيذ
هذه الفكرة واجعلها ضمن إعدادات مدير النظام يكشفها أو يحجبها».

## 1. What changes and what stays

- **Export only.** Nothing is sent from the platform: partners and receivers read a link. Publishing to the public,
  to a cell broadcast operator or to a WMO register is a decision of the Office, outside the platform.
- **Shown or hidden by the system administrator** (setting `alerts.cap`, hidden by default). Hidden, nothing appears
  in the dashboard and the public links answer 404.
- **No new page and no new menu entry**: the planned `/notifications/cap` entry is removed from `menu.json`. The export
  joins what exists: the composer of an alert, the page of a sent alert, the notifications register, the beach alerts
  and the national settings.
- **First warning by the weather service.** Weather and climate alerts name the weather authority of the setting
  (by default the Institut national de la météorologie) as the first warning, in a `parameter`
  `e-himaya:first_warning_by` of each `info`, in the three languages.
- Institution camera warnings (early warning of institutions) are not exported: they reach the institution and the
  room, not the public.

## 2. What is exported

| Source | When | CAP message |
|---|---|---|
| Alert (kind `alert`, audience everyone or an area) | published | `Alert` |
| The same alert | cancelled | `Cancel` referencing the earlier copies (`AllClear`, `Past`, `Minor`, `Observed`) |
| Beach alert (yellow or red flag, rules of the coast) | opened | `Alert`; a rise on the same beach and day is an `Update` referencing it; it expires at the end of the day |

Information messages, targeted messages (one user, organizations) and drafts are not exported. A published alert cannot
be edited, so there is no `Update` for messages.

Each copy is built once and stored (`notify.cap_alert`): the XML read later is the XML of that moment, even if the
settings change.

## 3. The message

| CAP field | From |
|---|---|
| `identifier` | `TN-ONPC-A-<message id>-alert` or `-cancel`, `TN-ONPC-B-<beach alert id>-<level>` (stable, stored) |
| `sender`, `senderName` | the setting (sender id, sender name ar/fr/en) |
| `status` | the setting: `Test` during the trial, `Actual` after the Office's approval; a simulated beach alert is always `Test` |
| `info` | one per language: `ar-TN`, `fr-TN`, and `en` when the English text exists |
| `category` | from the hazard (`Met`, `Fire`, `Geo`, `Health`, `Env`, `CBRNE`, `Safety`...), else from the message category |
| `severity` | high `Severe`, medium `Moderate`, low `Minor`; red flag `Severe`, yellow flag `Moderate` |
| `urgency`, `certainty`, `responseType` | chosen in the composer, or proposed from the hazard (forest fire: Immediate, Observed, Avoid; chemical: Immediate, Observed, Shelter; flood: Expected, Likely, Prepare; otherwise Expected, Likely, Monitor) |
| `instruction` | the new instructions of the alert (ar/fr/en), optional |
| `area` | the drawn polygon (simplified to at most 100 points, closed ring, `lat,lon`), else the outline of the delegations or gouvernorats; `geocode` ISO 3166-2 and INS delegation codes; a beach is a circle of the setting's radius (1.5 km by default) |
| `web`, `contact` | the setting |

The documents are checked against the official CAP 1.2 schema in the tests (`xmlschema`, dev only).

## 4. Who

| Action | Who |
|---|---|
| Show or hide the export, the status, the sender, the weather authority, the beaches | system administrator (national) |
| Open the public feed | system administrator, only with the Office's approval reference and date |
| Add or revoke a partner key | system administrator (national), audited (`cap.partner_add`, `cap.partner_revoke`) |
| Choose the CAP values of an alert | whoever writes the alert |
| Read the CAP copy of an alert or a beach alert | whoever reads it, while the export is shown |

## 5. API

- Public: `GET /api/v1/cap/feed.atom` (Atom index of the active messages, the latest copy of each source) and
  `GET /api/v1/cap/alerts/{identifier}.xml`. Rate limited (120 a minute per address). Hidden export: 404. While the
  feed is closed a partner key is required (`X-CAP-Key` header or `?key=`; 401 `cap_key_required` or
  `invalid_cap_key`); with a key the partner also reads the `Test` messages. Public answers are cached 60 s, partner
  answers are not cached.
- Staff: `GET /api/v1/staff/notifications/{id}/cap` (settings state, exportable, proposed values, copies),
  `GET /api/v1/staff/coastal/alerts/{id}/cap`, `GET|POST /api/v1/staff/settings/cap/partners`,
  `POST /api/v1/staff/settings/cap/partners/{id}/revoke`.
- Messages: `instruction`, `cap_urgency`, `cap_certainty`, `cap_response` in, and `cap` (the copies, without XML) out.
  Beach alerts carry `cap_msg_type` and `cap_identifier`.
- Migration `0115_cap_export`: the four message columns, `notify.cap_alert`, `notify.cap_partner` (key stored as a
  SHA-256 digest, only the last four characters shown; the key itself is shown once).

## 6. Dashboard

- Composer of an alert: «حقول CAP (اختيارية)» (urgency, certainty, response, instructions in three languages).
- Sent alert: the card «نسخة CAP 1.2» with the proposed values, the feed state, each copy with show XML, download and
  copy link.
- Register: a CAP column and the filter «ما له نسخة CAP فقط».
- Beach alerts: a CAP pill and the copies on demand.
- National settings: the card of the setting and the card of the partners.
