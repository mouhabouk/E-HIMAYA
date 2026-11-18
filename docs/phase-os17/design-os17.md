# OS17: the large screen of a centre

Source: idea OS17 «شاشة المركز الكبيرة». Prototyped in isolation (`/mnt/project-files/additions/35-centre-screen/`,
proposal and nine [SIM] screens), approved by Yamen on 2026-11-17 («موافق على تجسيد الفكرة نفذ»), then built integrated
with three additions the same day: the map rule (+ and − buttons, hand panning, satellite when online), what the room
agent writes on the screen with the day's programme and a moving news bar in the screen's language, and the news bar's
colours set by the room agent from legible pairs. The version before this work is kept in
`/mnt/project-files/backups/centre-screen-2026-11-17/` (bundle of `main` at `e64f326`).

## 1. What changes and what stays

- No new data is drawn twice. The board is read from what the platform already holds: the vehicles and their states
  (`inventory.domain.vehicle_state`), the assignments and their stage, the shifts (leader and crew), the agents'
  availability, the open incidents, the approved schedule items of the day, the weather of the nearest grid point and
  the fire readiness level (OS13), the published alerts (`notify.message`).
- The only new data is what the room writes for the screens (`ops.display_item`): important facts pinned on the board,
  news, instructions, information and the shift handover, which run in the news bar. No shift-handover record existed
  before.
- The dashboard gets one tab, «شاشات العرض» of the fleet (`/fleet/screens`), and the television one page outside the
  agents' sign-in (`/screen`). One drawing (`components/ScreenBoard.tsx`) serves the television and the room's preview.
- The operations room wall (`/map/room`) needs a staff sign-in and stays as it is. The screen of a gouvernorat
  («الولاية كلها») is the same board aggregated over its centres (one row per centre), not the wall on a television.

## 2. Pairing a television

1. The television opens `/screen`. It asks `POST /api/v1/screen/pairings` and shows a six-character code («K7Q-4M2»,
   an alphabet without 0/O, 1/I/L), valid ten minutes and renewed by itself. It keeps the pairing secret.
2. A manager (ops manager, field commander, system administrator) enters the code in «ربط شاشة», names the screen,
   chooses a centre or the whole gouvernorat, and its settings (`POST /api/v1/staff/screens`, audited `screen.pair`).
3. The television, polling `GET /api/v1/screen/pairings/{id}` with its secret, receives its token once. The server keeps
   only its HMAC fingerprint. The television stores it and reads `GET /api/v1/screen/board` with `X-Screen-Token`.
4. Revoking (`DELETE`) clears the token: the television gets 401 `screen_unpaired`, forgets it and shows a new code.

A screen is «online» when seen in the last two minutes. The board is read every 15 seconds.

## 3. What the screen shows

- Header: the centre (or gouvernorat), the weather with the fire danger and readiness level ([SIM] when simulated),
  the clock and date of Tunis.
- Board page: the vehicles by state with their stage and minutes, leader (full name, initials or hidden, a setting)
  and crew; the ongoing interventions (category, délégation, minutes, vehicles; no free text, no caller); the pinned
  facts; the duty (teams, crew, availability of the agents); the day's programme.
- Map page: the interactive map with its + and − buttons, hand panning and zoom, the satellite and hybrid backgrounds
  when the television is online (sources carried by the board, the same as `GET /staff/basemap`), and a return to the
  centre after a minute without a touch. The shared map control of the platform (`MapControls`, thread «توحيد أدوات
  التحكم في كل الخرائط») replaces the screen's own switch once it is merged.
- A vehicle sent out (an «ordered» assignment younger than three minutes) lifts a full-screen banner for 45 seconds,
  once per order, with the alert tone when the room allowed sound.
- The news bar: published alerts first, then the room's lines in the screen's language (Arabic text when the line has
  no translation). It moves so the start of a line comes in first: from the left towards the right in Arabic, from the
  right towards the left in French and English.

## 4. Settings (the room agent)

`PATCH /api/v1/staff/screens/{id}` is open to the readers (operator included): pages and seconds per page, dispatch
banner and sound, night colours (auto 19:00 to 07:00, always, never), agent names, language, the day's programme, and
the news bar's colours, speed and size. The colours are eight fixed pairs of the design system, each at 4.5:1 or more
(navy, red, green, purple, teal, amber, night, light), so no setting can make the bar unreadable. The size (small,
medium, large; Yamen: «اختيار عرض للشريط بتناسق بين المحتوى») is set in the board's own units: small is the cards'
text, large their titles, and the board gives the bar the room it takes, so nothing slides under it. Each line carries
its axis as a chip in the axis's solid tone, legible on every pair.

## 5. What the room writes

`POST /api/v1/staff/screens/items`: the axis (kind), Arabic text (280 characters) with optional French and English, all
screens of the gouvernorat or one centre, an optional end. Withdrawn with `DELETE` (the row stays, `withdrawn_at`). At
most six pinned facts and twenty lines are shown.

The axes (Yamen 2026-11-17: «اختيار المحور: تنبيه أو تسليم مناوبة أو تعليمات رئيس فرقة أو تعليمات مدير جهوي مع إمكانية
إضافة محاور أخرى») are a national list, `ops.display_item_kind`: alert, handover, team leader's instruction, regional
director's instruction, news, information (all in the news bar) and key fact (pinned on the board), each with its name
in three languages, a design-system tone and an icon. The board carries each line's label, tone and icon. A manager
adds an axis (`POST /staff/screens/kinds`, button `fleet.screens_kinds`), renames it, changes its tone, icon or place,
or sets it aside (`PATCH /staff/screens/kinds/{key}`); lines already written under an axis set aside stay until they end.

Each gouvernorat handles its own bar (Yamen 2026-11-17: «كل ولاية تتصرف في شريط الأخبار جهويا ... ولا دخل لباقي الجهات
بإعدادات جهات أخرى»): the axes a regional manager adds carry its gouvernorat and no other gouvernorat sees or uses them;
its screens, settings and lines are its own (row-level security on screens, axes and items). The basic axes are
national and set by the central room.

The central room reads every gouvernorat's lines and changes none of them (403 `screen_regional`). It writes for one
gouvernorat, several or all (`targets`, `everywhere`; the row has no gouvernorat and names its targets, null for all),
under the urgent national axis «توجيهات قيادية من القاعة المركزية» (`central_directive`, red, `crisisAlert`) or another
national axis. An urgent axis is the central room's only (403 `screen_kind_central`). Its urgent lines lead the news
bar and cross the board on a red band under its head (`board.directives`, at most three), so a room cannot miss them.
The central room has its own large screen (`content = national`, no gouvernorat): its news, the open interventions of
the country and one row per gouvernorat with its vehicles by state and its open interventions (`board.regions`).

![A directive across a centre's board](os17-15-directive.png)
![The central room's screen](os17-16-central-screen.png)
![The central room sends to chosen gouvernorats](os17-17-central-send.png)

«تحيين»: `PATCH /staff/screens/items/{id}` corrects a published line (text, axis, end) with its version; the scope does
not change once published. The screens show it at their next reading.

![The form: choosing the axis](os17-11-items-axis.png)
![Updating a published line](os17-12-item-update.png)
![The axes, and adding one](os17-13-kinds.png)
![A large news bar](os17-14-ticker-large.png)

## 6. In the system administrator's hands

Axis `idea.centre_screen` (`ideas.py`), on the fleet page of the catalogue: tab `fleet.screens`, buttons
`fleet.screens_pair`, `fleet.screens_settings`, `fleet.screens_items` and `fleet.screens_display`. Hiding or suspending
`fleet.screens_display` (or the axis) for everyone, nationally or in a gouvernorat, stops the paired televisions:
they show «الشاشة موقوفة» (403 `screen_stopped`) and come back by themselves. The screens and their settings are kept.

## 7. Data

Migration `0131_display_screens` (after `0129_auditor` and `0130_place_links`, joining them): `ops.display_screen`, `ops.display_pairing`,
`ops.display_item`, with row-level security by gouvernorat (screens, items) and the journal on screens and items.

## 8. Tests

`services/api/tests/test_screens.py` (pairing, reading, writing, revoking, an expired code, the axis stopping every
screen), `apps/dashboard/src/pages/ScreenPage.test.tsx` (pairing, revoked token, stopped screens, the dispatch banner,
the colour pairs' contrast, the fleet tab) and `apps/dashboard/e2e/centre-screen.spec.ts` (Chromium with MapLibre; with
`CENTRE_SCREEN_SHOTS=<folder>` it saves the screenshots of the report).
