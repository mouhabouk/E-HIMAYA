# OS21: securings (التأمينات)

Source: idea OS21 «تأمين التظاهرات». Prototyped in isolation (`/mnt/project-files/additions/39-event-coverage/`, plan
and sixteen [SIM] screens), refined with Yamen's notes in the thread, then approved on 2026-11-18 («نفذ الفكرة»).

## 1. Where it lives

- No new page. The programmes page (L2) gets a second tab «التأمينات» (`/programmes/securings`) with three halves:
  الجارية (running and planned), المغلقة (closed, `/programmes/securings/closed`, with its own archive map) and, for the
  central room only, القاعة المركزية.
- The interactive map gets an optional layer «التأمينات» (running and planned securings and the last position of their
  vehicles). A closed securing leaves that layer and the staff app; it stays on the archive map of the closed half.
- The institution card gets the section «العمليات البيضاء والتأمينات»: the securings held there and their open
  recommendations.
- The staff app: the leader who commands a securing sees a card on the home and the commander's screen.
- The P3b prevention visits are untouched.

## 2. Types

| Type | Key | Notes |
|---|---|---|
| حضور وقائي | `presence` | normal by default; the room raises it to «حضور وقائي (تظاهرة كبرى)» with reasons (attendance, value, VIP, broadcast, risk) and a note, and can bring it back |
| عملية بيضاء | `drill` | |
| ندوة تحسيسية | `seminar` | |
| تأمينات خاصة | any key | made by the administrator or the room head (`ops_manager`): a base type, extra fields (text, number, date, line, point), colour and icon, and a secret flag (seen only by its creator and its commander) |

Each type is an item of the permissions catalogue (`securings.type_presence`, `…_drill`, `…_seminar`, `…_special`):
the administrator hides one for some accounts or for everyone; its securings are kept and come back when it is shown.

## 3. Data (migration `0132_securings`, schema `programme`)

`securing_type`, `securing`, `securing_disclosure`, `securing_resource`, `securing_document`, `securing_case`,
`securing_log`, `securing_report`, `securing_lesson`. Every table is journaled (`audit.journal_attach`). Row security:

- A regional room reads and writes its own gouvernorat (and the extra gouvernorats of a securing that spans several).
- The central room reads every gouvernorat, or the subset it chose (`PUT /securings/scope`, rows of
  `securing_disclosure` of kind `selection`); unticking a gouvernorat takes effect at once and can be undone.
- The administrator grants a room another gouvernorat (`grant`) and revokes it with a reason. Every opening and closing
  is logged with who and when.
- The children follow their securing (`EXISTS` on the parent).

## 4. Life cycle

1. Planned: created by the room (`POST /securings`) or from a declared activity of an institution
   (`/from-activity/{id}`). Reference `SEC-{gouvernorat}-{year}-NNNN`.
2. Resources: agents and vehicles linked to a named post. Conflicts are shown before linking: another open securing that
   overlaps, a vehicle in maintenance or on an intervention, an agent unavailable or on a shift with a vehicle. Linking
   over a conflict with another securing needs a written reason (409 `resource_conflict` otherwise).
3. Description and documents (PDF or image), each with its visibility: room only, or room and field commander.
4. Running: started by the room, or by the background loop `securings-watch` at the start time.
5. Field: the commander (a team leader) keeps the log on the staff app (arrival, post left, back, real attendance,
   incident, support request, PAR check, note) and records the cases without a name (kind, number, severity, post,
   outcome). Lines and cases carry a `client_id`: written without network they wait on the phone, sealed with the key
   of the missions' box, and are kept once by the server when they arrive.
6. A case can be turned into an intervention by the room (`/cases/{id}/convert`): a report and an incident are opened
   and the nearest hospitals suggested.
7. Alerts (`securings-watch`, every 2 minutes): the number of cases over the threshold in 30 minutes, and a mass-casualty
   pattern (the same kind of case, a lost child aside, three times or more in ten minutes). Each alert is logged once.
8. Mission report: the commander writes how it went, the difficulties, the recommendations and the real attendance,
   adds photos, then certifies and signs with the finger. The report is frozen with its SHA-256 digest; the room
   approves it or returns it with a note (the digest is cleared and the commander signs again).
9. Closing: every closure needs a summary; a securing with a commander also needs its approved report. The closure is a
   frozen snapshot with its digest, printed as an Arabic A4 PDF with a QR code (`/closure?format=pdf`).
   The closure records the room agent who closed it, by name and professional number (the `matricule` claim, else the
   user name), shown in the closed half and printed in the PDF (Yamen 2026-11-19). Recommendations neither done nor
   dropped are listed to that agent in the closing window; the closure then needs the agent's written reason
   (`pending_reason`, 409 `pending_recommendations` otherwise), kept in the frozen snapshot with the list and printed.
10. Lessons and recommendations (what worked, what to improve, what to share, recommendation); a recommendation has an
    owner, a deadline and a status, and needs a proof to be marked done. Late ones are flagged.

## 4b. Data sync and the frozen closure

- Every securing table is in the data sync (`sync/domain.py`, kind `securing`; a resource, document, case, log line,
  report or lesson names its securing). A change made by a regional room (a third agent added to a programme of two)
  reaches the central room, the map layer, the institution card and the staff app by itself (`e2e` screenshots
  `os21-05-sync-before.png` and `os21-06-sync-after.png`).
- A closed or cancelled securing is frozen (Yamen 2026-11-18): the API refuses every change (409 `securing_closed`)
  and the database refuses it too (trigger `programme.securing_frozen` on the securing and its resources, documents,
  cases, log and report), whoever writes. Only the lessons and recommendations are followed after the closure.

## 5. The central room

- Its choice of gouvernorats (all, or a subset with undo).
- The running large events of the chosen gouvernorats, the counts of running and planned securings.
- Personnel compliance per gouvernorat, from data already recorded: resources on post, arrival within 10 minutes of the
  start, staying on post, mission reports signed within 24 hours, PAR checks, late and away now. Thresholds [SIM].

## 6. Resource suggestion [SIM]

`GET /securings/{id}/suggestion`: agents, ambulances, fire vehicles and first-aid posts from the attendance and the
level, by local ratios until the Office sets them, with the lessons of similar securings. It never links a resource by
itself.

## 7. In the administrator's hands

Idea `securings` in `ideas.py` (code OS21): the page `securings` with its tabs (closed, national, ai) and buttons
(disclose, edit, from_declaration, upgrade, convert, review, close, lessons, types), the map tab `map.securings`, the
institution tab `orgs.securings`, the field page `field_securings` (log, report), the loop `securings-watch` and the map
layer `securings`. Stopping the idea stops the loop and hides every surface; the server refuses what is hidden.

## 8. Tests

- API: `services/api/tests/test_securings.py` (full flow, scopes and disclosures, hidden and secret types, alerts,
  suggestion and conversion, the idea stopped).
- Dashboard: `src/components/Securings.test.tsx`, and in Chromium `e2e/phase-os21.spec.ts` (the screenshots below).
- Staff app: `test/staff/securings_test.dart` (arrival, attendance, a case written offline then sent once, the report
  signed) and three atlas screens.

Screenshots: `os21-01-current.png`, `os21-07-close-pending.png`, `os21-02-securing.png`, `os21-03-closed.png`, `os21-04-central.png`,
`os21-app-s-securing.png`, `os21-app-sw-securing-case.png`, `os21-app-s-securing-report.png`.
