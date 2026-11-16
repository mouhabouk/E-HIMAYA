# FS1: field survey of map layers

Source: Yamen's request of 2026-11-16 (agents survey hotels, schools, blue points ... on the ground; the system
administrator settles and publishes). Prototyped in isolation (`/mnt/project-files/additions/29-field-survey/`: rules,
mockup and seventeen screens), then «واصل في عملية التطوير دون المرور للبيئة المعزولة». Decisions:

1. Only the system administrator creates a survey layer: name, the name of one point, colour, icon, merge radius,
   accuracy limit, area (gouvernorats, empty = the whole country), campaign and the card's fields.
2. Layer kinds with their merge radius are a settings table: hotels 20 m, schools 30 m, hospitals 40 m, blue points
   50 m (built in), and any kind the administrator adds (name and distance); a built-in kind can be edited, an added one
   deleted.
3. Assignment to agents, centres, gouvernorats or named groups. «مسح ميداني» shows in the staff app to assigned agents
   only.
4. The phone checks nothing: the agent sees their live position, presses «أضف موقعي», fills the card and confirms. The
   capture waits on the phone until the server has it. The agent deletes a capture still on the phone, or withdraws one
   already sent; both ask first.
5. The server refuses an unassigned agent or a closed campaign, isolates a weak accuracy, merges the captures of one
   layer within the radius (place weighted by 1/accuracy²) and draws the conflicts: two layers at one place, a pair on
   the edge of the radius (0.9 R to 1.1 R), weak accuracy, cards that differ, a capture withdrawn from an approved
   point, and the update of a registered point.
6. Proposal: «مؤكدة» (two agents or more), «مقترحة» (one agent), «في تعارض». The administrator splits a merged point
   into two or more, merges points (at their mean or at one of them), edits a card, approves and rejects.
7. Coordinates with five decimals (about one metre) everywhere: tables, card, app, export.
8. An integrity check before registering (blocking: open conflicts, undecided points, two points closer than the
   radius, a point outside the area; warning: accuracy, single confirmation, missing required fields, campaign still
   open, a published point of another layer nearby).
9. Registering makes an ordinary layer of the interactive map (`geo.layer` and `geo.layer_feature`) with a version:
   «تسجيل وكشف» or «تسجيل مع الإبقاء محجوبة»; hide and reveal afterwards. No second layers page.
10. An existing layer (beaches, hospitals ...) is called up: its points enter approved and locked, the agents or a file
    add new points or updates, and registering writes a new version of the same layer. Shapes (delegations) stay a
    reference.
11. Adding points to a layer shown in the rooms needs it hidden first. A file (CSV or GeoJSON) goes through the same
    path as the agents' captures; a row that joins an approved point with a different card becomes an «update»
    conflict (update the card or keep it).
12. The administrator lends a layer to a mapping team (map, conflicts, approval, export, adding a point by hand marked
    «أضافها فريق رسم الخرائط»). Registering, showing and hiding stay with the administrator. The administrator
    reveals or withholds the delete button for the team, per layer; the team deletes the survey only, never the
    registered map layer.
13. Every delete asks for confirmation (a dialog, and the layer's name typed to delete a layer).

## 1. What changes and what stays

- One new dashboard screen, «المسح الميداني» (`/survey`, GIS system, after the map layers): tabs layers, assignment,
  map, conflicts, proposal, registering. It is the whole idea's page, so the administrator holds it in the permissions.
- The published result is a layer of the interactive map, with its existing visibility rules and its revisions; the
  map layers page keeps managing it.
- The staff app gets the card «مسح ميداني» on the shift and missions screens, only when a layer is assigned.

## 2. Data (migration `0122_field_survey`, after `0121_building_cards`)

| Table | What |
|---|---|
| `survey.preset` | The layer kinds and their merge radius and card (built-in ones overridden, added ones). |
| `survey.layer` | A survey layer: settings, card fields, the map layer it updates or creates, the mapping team and whether it may delete, the campaign's state and the last registered version. |
| `survey.team_group`, `survey.team_member` | Named groups of agents. |
| `survey.assignee` | Who is assigned: an agent, a centre, a gouvernorat or a group. |
| `survey.point` | A point of the proposal: place, card, origin (field, existing, admin, team), state, locked, place fixed by a decision. |
| `survey.capture` | One capture as the phone sent it (client id, place, accuracy, phone time, card), its status (ok, weak, withdrawn) and its point. |
| `survey.conflict` | The conflicts and how each was settled; a settled pair is never raised again. |

Row level security: an agent reads their own captures; the national tables are read by staff and written by national
or system accounts. The journal covers every survey table: presets, layers, groups and their members, assignment, points, captures and conflicts.

## 3. The rules (`survey/domain.py`, pure functions)

`merge` attaches each free capture to the nearest target point within the radius or starts a new point; approved,
existing and decided points do not move. `pair_conflicts` scans a grid of cells for pairs across layers and on the
radius edge, skipping rejected points, pairs both approved and pairs a decision kept apart. `merged_values` keeps the
most frequent value of each field and reports the fields that differ.

## 4. Routes

- Staff (`/api/v1/staff/survey`): overview; kinds; layers (create, call up, settings, delete with the name typed);
  team; assignment and groups; map; conflicts and resolve; split and merge; decide and approve the confirmed; card
  edit; add a point; add a file; check; register; hide or reveal; export GeoJSON or CSV.
- Crew (`/api/v1/crew/survey`): my layers and captures; send captures (each answered: received, weak, duplicate,
  refused, closed); withdraw my capture.
- A push «survey» tells a newly assigned agent (keys `id` and `what` only).

## 5. In the administrator's hands

The idea `field_survey` (FS1) joins `features/ideas.py`: the page `field_survey` with its tabs (map, conflicts,
registering) and buttons (layers, delete, assign, resolve, approve, add points, show, export), and the app page
`field_survey_app` with its button `capture`. Hidden, the server answers 403 and the screens disappear.

## 6. Not in this phase

- Photos taken in the app: a photo field shows in the card and is added from the dashboard for now.
- An offline map for the agents: the app uses the online tiles, the position works without them.
