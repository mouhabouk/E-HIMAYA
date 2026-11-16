# OS4: shift swaps, open shifts and attendance at the start of a duty

Source: idea OS4 of the open-source study (the swap marketplace and self-scheduling of crew rostering tools).
Prototyped in isolation (`/mnt/project-files/additions/27-shift-swaps/`, proposal and twelve screens), approved by Yamen
on 2026-11-16 («على أساس هذا الاتفاق واصل التنفيذ موافق»), with these decisions:

1. Named crew posts on each duty of a programme (leader, driver, medic, firefighter, diver, operator, other).
2. The head of the room (`ops_manager`) approves; each gouvernorat may choose automatic approval.
3. Rules [SIM] until the Office sends its own: 24 h rest between duties, 2 swaps a month, 12 h notice.
4. Volunteers are closed by default and always come after the staff.
5. Check-in by the station's daily code (poster with a QR) or by the place read once at the tap; only the distance
   is kept, nothing follows the agent.
6. «من كان على الوسيلة»: a look the system administrator can withhold, and every look is logged.
7. The axis is visible after the merge; «عون» everywhere, never «زميل».

## 1. What changes and what stays

- No new standalone page. The room's side is a tab «التبادل والشواغر والحضور» of the programmes (`/schedule/exchange`);
  the named crew also shows in an activity's details; «who was on the vehicle» is a panel of the fleet's log.
- The staff app gets a card «مناوباتي» on the shift and missions screens, the check-in card when a duty starts, and the
  leader's crew screen. No new app.
- The official programme (PL2) stays the reference: a swap or an open shift changes it only when the head of the room
  approves (or the gouvernorat chose automatic approval), and every change keeps its author and the agent who was
  planned before it.

## 2. Data (migration `0120_shift_exchange`, after `0119_learning_archive`)

| Table / column | What |
|---|---|
| `sched.duty_slot` | One line per post of a duty activity: post, speciality, vehicle, agent of the register, `planned_agent_id` (before the first change), how and by whom it last changed. |
| `sched.exchange` | A swap (to one agent or to any eligible one) or an open shift, its path (asked, accepted, approved; refused, declined, cancelled, expired; open, filled, withdrawn) and the reasons it was checked against. |
| `sched.exchange_signup` | The agents who signed up for an open shift, in their order of arrival. |
| `sched.attendance` | The confirmation at the start of a duty: method (code, place, leader, room), distance only, late alert, absence. |
| `sched.crew_lookup` | Every look at «who was on the vehicle» (personal data read on purpose). |
| `sched.setting` + 11 columns | The rules of each gouvernorat: approval, rest, monthly cap, notice, volunteers, widening, check-in method, radius, late and absent thresholds. [SIM]. |

Row level security follows the gouvernorat of the programme, like the programmes (migration 0062).

## 3. The rules (`schedule/roster.py`, pure functions)

An agent is eligible for a post when: the speciality is held and its certificate valid; no other duty overlaps; the rest
before and after is at least `min_rest_h`; not on leave; the notice is respected; the monthly cap of swaps is not
reached; no other request is under way on the slot. Volunteers only when the gouvernorat opened them, and after the
staff. Each refusal carries its reason code, shown to the agent and to the room.

## 4. Routes

- Room: `GET /api/v1/staff/schedule/exchange` (overview), `POST …/requests/{id}/approve|refuse|withdraw`,
  `POST …/open`, `PUT …/items/{id}/slots`, `POST …/periods/{id}/rotate`, `PUT …/rules/{code}`,
  `POST …/attendance/{slot}`, `GET …/stats`, `GET …/station-code/{unit}`, `GET …/crew-log`.
- Staff app: `GET /api/v1/crew/roster`, swaps (`POST /roster/swaps`, `…/accept|decline|cancel`), open shifts
  (`…/signup|withdraw`), `POST /attendance/checkin`, the leader's `GET /attendance/crew` and `POST /attendance/{slot}`.
- Worker loop `shift-exchange`: expires stale requests, widens an open shift after `widen_after_min`, alerts the
  leader of a late agent, marks the absent.

## 5. In the administrator's hands

Idea `shift_exchange` (`features/ideas.py`, code OS4) gathers the page `schedule_exchange` (buttons approve, post, crew,
rules, attendance; tab `crew_log`), and the field pages `field_roster` (swap, signup) and `field_attendance` (checkin,
leader), with the loop `shift-exchange`. Hidden, the server refuses with `feature_hidden` and every surface hides it.

## 6. Not in this phase

- Scanning the QR with the camera in the app: the code is typed for now.
- Volunteers signing up from the citizen app: closed by default; the rule exists, the screen will follow.
