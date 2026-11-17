# IL1: the actual incident locations and the general count

Source: Yamen's idea (2026-11-17): every press of «وصلت لمكان الحادث» records where the intervention really happened,
with its kind, time and mission, so the commander sees on a board where the incidents of each kind happen in a period.
Prototyped in isolation (`/mnt/project-files/additions/33-incident-locations/`, [SIM] data around Sfax). Yamen's
decisions:

- 2026-11-17, on the idea: a 50 m circle the administrator can change, the incident's kind, a point map coloured by
  kind (beach rescues, drownings, every kind, with the possibility to add a kind), filters by period, gouvernorat and
  station, the recurring places, PDF and Excel with the coordinates.
- 2026-11-17, on the prototype: «موافق على التنفيذ مع إمكانية إضافة تعداد عام للحوادث مع مقارنة بين فترتين أو ثلاث
  فترات ... وكذلك تعداد خاص بكل ولاية».

## 1. The rules (`app/modules/incident_sites/domain.py`)

1. **The first vehicle only.** The phone's fix sent with «وصلت لمكان الحادث» (`POST /crew/missions/{id}/status`,
   now with `accuracy_m`) is the intervention's place. A later vehicle that arrives does not move it; an earlier one
   recorded late replaces it.
2. **Weak fix: the report position, approximate.** A fix weaker than 30 m (setting) keeps the report position and is
   marked «تقريبي». A fix of unknown accuracy (an older app) is kept as GPS.
3. **Kinds.** The administrator's kinds give each intervention its kind from its category and classification: an exact
   classification first, then the whole category, then the catch-all «*». Fourteen kinds at the start (forest fire
   200 m, crop fire 100 m, home or building fire, other fires, road accident, beach rescue, sea rescue 300 m, drowning,
   flood, landslide,
   gas leak, hazardous leak, medical, other interventions).
4. **Merge.** Interventions of one kind inside the merge radius (50 m, or the kind's own radius) are one place with a
   repeat counter, at the accuracy-weighted mean of its exact points (the field survey's rule, FS1); an approximate
   point joins a place but never moves it. Places are computed at read time: changing the radius or the kinds needs no
   migration and applies to the past.
5. **Recurring.** A place with 3 interventions or more (setting) in the period read is recurring. One of a kind marked
   «يُقترح للعناوين الخطرة» with 3 or more in the last 12 months can be proposed to the dangerous addresses.

## 2. Integration first: nothing entered twice

| Data | Read from |
|---|---|
| Kind, time, gouvernorat, title | The intervention (`ops.incident`) |
| Station, first vehicle | The assignment (`ops.assignment`, `ops.resource.unit_id`) |
| The report position (approximate) | The intervention's centroid |
| The general count | `ops.incident` itself (every intervention, with or without an arrival) |

Stored (migration `0124_incident_sites`): `ops.incident_site`, one row per intervention (the first arrival's fix, its
accuracy, its source `gps` or `report`). Row level security follows the intervention; the table is journaled. The
dangerous addresses gain the category «حوادث متكررة» (`rep`, icon repeat, 80 m, review 12 months) and the source
`sites` for the marks proposed from here (pending until decided there, OS8).

## 3. Where it lives (no new page)

| Place | What |
|---|---|
| Dashboard, analytics, tab «المواقع الفعلية» | Period presets (day, week, month, season, year) or dates, gouvernorat, station, kind chips with their counts; counts (interventions, places, recurring, approximate); the map, one point per place in its kind's colour with its counter; the recurring places; a place's card (each intervention, its first vehicle, its accuracy) with the proposal to the dangerous addresses; PDF (the recurring places) and Excel (every place and every intervention) with WGS84 coordinates. |
| Dashboard, analytics, tab «التعداد والمقارنة» | One to three periods; per kind and per gouvernorat: the count, the share of the period, the change against the first period; PDF and Excel. |
| Interactive map | The optional layer «المواقع الفعلية للحوادث (30 يوما)» beside the hotspots, each point opening its card in the tab. |
| Dashboard, national settings | The card «المواقع الفعلية للحوادث»: merge radius, accepted accuracy, repeat, the months counted for a proposal, and the kinds (colour, names in three languages, category and sub-type, own radius, proposed, shown). |
| Staff app | Nothing new to press: «وصلت لمكان الحادث» now sends the fix's accuracy. The dangerous addresses show the new category's icon. |

## 4. API

`/api/v1/staff/analytics/sites`: `GET` (the board), `GET /places/{key}`, `POST /suggest`, `GET /export?format=pdf|xlsx`,
`GET /compare?period=YYYY-MM-DD..YYYY-MM-DD` (one to three, repeated or comma-joined), `GET /compare/export`. Readers:
the analytics read roles, scoped to their gouvernorat; the proposal: the planners. The setting `incident.sites` is
edited by the system administrator only.

## 5. In the system administrator's hands

The idea `incident_sites` (`features/ideas.py`, axis `idea.incident_sites`) holds the tabs `analytics.sites` and
`analytics.compare`, the buttons `analytics.sites_export`, `analytics.sites_suggest` and `analytics.compare_export`,
and the map layer `sites`. Stopped for everyone, no arrival is recorded and every surface hides it.

## 6. Limits and open questions

- A kind gathers existing categories and classifications. A truly new nature needs a new classification of the report
  vocabulary first: on Yamen's answer (2026-11-17, «نعم واصل») the drowning reports gained `open_sea` («عرض البحر»),
  gathered by the kind «إنقاذ في البحر».
- The general count reads every intervention; the board reads only the interventions with an arrival recorded since
  this phase (older interventions have no first-vehicle fix).
