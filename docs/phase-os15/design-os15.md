# OS15: rapid building damage assessment in a disaster or crisis axis

Source: idea OS15 of the open-source study (a card per building after a flood or an earthquake, green, yellow or red,
gathered on a map; ATC-20 and the European Macroseismic Scale as models; the BRIGHT satellite model as a later step).
Prototyped in isolation (`/mnt/project-files/additions/28-building-damage/`, flood only, then every disaster). Yamen's
decisions of 2026-11-16:

- «هذه الفكرة تعتمد في كوارث متعددة … ولا نجد تجسيد هذه الفكرة إلا في محور التصرف في الكوارث والأزمات وإمكانية
  إظهارها على الخريطة بالالوان يساعد على أخذ القرار … أنتظر … مقترح لأدوات ذكاء».
- «موافق على هذا الأساس ولا تندرج هذه الفكرة ضمن التدخلات اليومية أو غيرها ولكن تندرج ضمن التدخلات التي ارتقت إلى
  محور الكأو الأزمة وتظهر في الخريطة التفاعلية الخاصة بإدارة الكوارث دون سواها».
- «واصل على أساس هذا الاتفاق». AI helpers 1, 3, 4, 5 and 6 now; 2 (photo second opinion) and 7 (drones and satellite)
  later.

The version before this work is kept on the branch `backup/pre-os15-2026-11-16`.

## 1. Where it lives

| Place | What |
|---|---|
| Staff app, mission screen | The line «تقييم أضرار المباني», only when the mission's intervention is attached to an open axis of a kind that damages buildings. Nothing otherwise (daily work never shows it). |
| Staff app, card screen | Place (GPS or a pin moved by hand), address, neighbourhood, use, storeys, dwellings, what the team saw (the grid of the axis's kind), the suggested colour, the chosen colour (lighter only with a reason), the restriction and «may sleep there» for yellow, people trapped, a dictated or typed note, photos. Kept on the phone and sent in order with the mission's other writes. |
| Axis page, tab «المباني المتضررة» | The colours, the people without a night and the shelter gap, the helpers, the buildings with their file, the neighbourhoods. |
| Axis map and disasters map (`/disasters`) | The coloured layer «المباني المتضررة»; on the disasters map, each disaster card carries its colours. |
| Decision window | One line per axis: red, yellow, green, people without a night. |
| Interactive map (`/map`) | Nothing: an explicit exception to the standing rule «every map datum is also a layer of the interactive map» (Yamen 2026-11-16). |

No new page and no new menu entry. A health crisis opens no cards.

## 2. The grid [SIM]

A code constant (`crisis/buildings.py`) until the Office sends its official grid. Common criteria (collapse, wide
cracks, hazardous materials, fine cracks, elements that may fall, unsafe stairs, the inside not seen) and criteria per
kind: flood and storm (scour, water over 50 cm, ground floor utilities), forest fire and technological (burnt frame,
fallen roof, spalling, soot, fuel against the wall), explosion (blast walls, broken glass), earthquake and landslide
(lean, slope).

A red criterion suggests red, a yellow one yellow, the inside not seen caps at yellow. The leader may choose a darker
colour freely and a lighter one only with a reason (`ck_card_lighter_reason`). Yellow and red need a photo, yellow a
restriction. A position worse than 30 m needs the building placed by hand on the map.

## 3. Data (migration `0121_building_cards`)

- `crisis.building`: one building of an axis, numbered B-001 …, with the state of its latest card (colour, use,
  dwellings, «may sleep there», number of cards) and the confirmed collapse warning (`aw.marker`, OS8).
- `crisis.building_card`: a card as the leader sent it, keyed by the phone's id (sent twice, kept once). A card with
  the same address within 12 m, or with the building chosen from «assessed near you», is a re-assessment; a card older
  than the building's latest only joins its history.
- `crisis.building_sector`: the neighbourhoods of an axis and the buildings the room expects in each.

Row level security: what the caller sees of the axis (`crisis.sees_axis`). Every table is journaled.

## 4. The room's helpers (advisory)

| # | Helper | How |
|---|---|---|
| 1 | The dictated note read into criteria | A lexicon (Arabic, Derja in both scripts, French; accents and negation handled), then the local model adds what it missed, never removes. Online only; the leader ticks or unticks. |
| 3 | Where to go next | The neighbourhoods still to visit, ordered by the buildings left times the share of red and yellow its teams saw (the axis's share for one not visited). |
| 4 | Estimate of what is not visited | Per neighbourhood, the share seen applied to what is left, a Wilson interval at 90 %: a range, never a count. Shown from five cards. |
| 5 | Questions on the cards | Two touching buildings under two addresses, a leader often lighter than the grid, buildings placed by hand, sensitive buildings not green. Questions, never corrections. |
| 6 | The paragraph for the situation report | A template filled from the figures (Arabic); the room copies and edits it. |

## 5. Who

| Action | Who |
|---|---|
| Fill a card, read a note | The team leader of a mission of the axis (`field_buildings`, its buttons `field_buildings.card` and `field_buildings.read`) |
| Read the tab, the file, the layers, the window line | Everyone who reads the axis (`axes.buildings_view`) |
| Confirm the collapse warning, set the neighbourhoods | The rooms that manage the axis, while it is open (`axes.buildings`) |

The whole idea is `idea.buildings` in `features/ideas.py`.

## 6. API

- `GET /api/v1/crew/missions/{id}/buildings?lat&lon`: axis (null outside an axis), grid, my cards, buildings near.
- `POST /api/v1/crew/missions/{id}/buildings`: a card; `409 not_in_axis`, `422` with the code of the rule broken.
- `POST /api/v1/crew/missions/{id}/buildings/read`: `{seen, reader, suggested}`.
- `GET /api/v1/staff/crisis/buildings/grid/{kind}`, `GET /api/v1/staff/crisis/axes/{id}/buildings`,
  `GET /api/v1/staff/crisis/axes/{id}/buildings/{number}`, `POST …/buildings/{number}/warning`,
  `PUT …/buildings/sectors`, `GET /api/v1/staff/crisis/buildings/map`.
- `GET /api/v1/staff/window/now`: each axis carries `buildings`.
- Audit: `crisis.building_card`; timeline events `building_card`, `building_warning`, `building_sectors`.

## 7. Later

- OS15-1: the photo second opinion (AI 2) on the local vision service.
- OS15-2: drones and satellite (BRIGHT) for the areas teams cannot reach (AI 7).
- OS15-3: an SMS to the room for each red card with people trapped.
- OS15-4: the grid edited from the settings once the Office sends it.
