# OS13: the daily fire readiness level of the forest zones

Source: idea OS13 of the open-source study (a daily readiness level per forest zone from the Fire Weather Index
compared with the zone's own history, as the Canadian and Mediterranean services do). Prototyped in isolation
(`/mnt/project-files/additions/24-fire-readiness/`, proposal and seven screens), the five open questions taken at their
recommended answers («واصل», 2026-11-15), then built integrated at Yamen's request of 2026-11-15: «قم بالتنفيذ ولكن
يبقى بيد مدير النظام يقوم بكشف الفكرة أو حجبها». The version before this work is kept on the branch
`backup/pre-os13-20261115`.

## 1. What changes and what stays

- No new standalone page: the level is a tab of the weather suggestions (`/weather/suggestions/readiness`, menu entry
  `fireReadiness` with `tabOf: /weather/suggestions`), an optional layer of the interactive map (folder «المواسم
  والسواحل», off by default, today / tomorrow / the day after), a card of the decision window (tab «الآن»), lines of the
  day's programme, and a raise of the priority of fire reports.
- The FWI is the system's own (`weather/fwi.py`, phase 7) at noon, on the same 0.25° grid and the same 3-day forecast.
- The system administrator reveals or hides the whole idea from the permissions page: page `fire_readiness` (system
  «التنبؤ»), button `fire_readiness.decide`. See §6.

## 2. Zones

A zone is a délégation with 5 km² of forest or more in the OSM forest layer (`data/osm/layers/forests_enriched.geojson`,
snapshot of 2026-10-27): 38 zones, 2 475 km² in all (migration `0116_fire_readiness`, table `weather.fire_zone`). A zone
can be switched off (`enabled`). Its grid points are those within 12 km of the délégation boundary.

## 3. The level

For each grid point and each day (today, D+1, D+2), the noon FWI is compared with the percentiles of the daily FWI of
the same point in the same month over the years of history:

| FWI | Level |
|---|---|
| below the 50th percentile | 1 · normal |
| 50th to 75th | 2 · watch |
| 75th to 90th | 3 · readiness |
| 90th to 97th | 4 · high readiness |
| 97th and above | 5 · maximum readiness |

- A low absolute FWI (below 11.2, the EFFIS «moderate» bound) never goes above level 2, however unusual for the month.
- A point without history yet takes its EFFIS class plus one (low 1 … extreme 5).
- A zone takes the highest of its points. The rank shown («higher than 92 % of the days of this month») is read
  from the four percentiles.

## 4. History

`weather.fwi_climate`: per grid point and month, the 50th, 75th, 90th and 97th percentiles of the daily FWI. It is
computed with the system's own FWI code from the Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0,
`WEATHER_ARCHIVE_URL`), `WEATHER_CLIMATE_YEARS` (20) full years, one request per point, `WEATHER_CLIMATE_POINTS_PER_CYCLE`
(2) points per weather cycle, the points under the largest forests first. A failure leaves the point without history
until a later cycle. By hand: `python -m app.modules.weather.climate load [--limit N]`. With the simulated weather
(`WEATHER_PROVIDER=sim`) the history is five years of the simulator's own climate, marked [SIM].

## 5. The proposal and its decision

After each weather cycle (`weather.worker`), once the local time is past `compute_after` (06:30), each gouvernorat with
a forest zone gets its proposal of the day (`weather.fire_readiness`): the levels of its zones for the three days.

- Every day of the season (June to October, settable, may run over the new year); outside it, only when a zone is
  above level 2.
- A later forecast that changes a level supersedes the current proposal with a new one (`replaces`); nothing is
  deleted, and the decision of the old one stays in the log («المقترحات السابقة لليوم»).
- At `remind_at` (09:00) a proposal still pending is reminded once to the rooms of its gouvernorat (live event
  `fire_readiness.proposal`).

| Action | Who |
|---|---|
| Read (tab, map layer, window card) | the report readers of the gouvernorat, its committees, the governor, the minister, the system administrator; national accounts see every gouvernorat |
| Accept, edit (a zone's level, with a reason) or refuse (with a reason) | the room head (`ops_manager`) and the local committee of the gouvernorat; the central committee for any gouvernorat |
| The season, the hours and the action table (national setting `fire.readiness`) | the system administrator and the central committee |

Accepting or editing adds the activities of the level to the day's programme of the gouvernorat as a draft
(`sched.item`, `suggestion_key = readiness:{proposal}:{action}`, title «[تأهب الحرائق 5] …»); a programme already
submitted or approved is left as it is (`schedule: locked`). When a new forecast supersedes a decided proposal, the
decision on the new one marks the old lines cancelled. Every decision is audited (`fire_readiness.accept|edit|refuse`).

## 6. The administrator's switch

The page `fire_readiness` of the features catalogue:

- hidden for everyone: the tab, the map layer and the window card disappear, the API answers `403 feature_hidden`, and
  nothing is computed (no proposal, no reminder, no history download) and nothing reaches the priority of a report;
- hidden for a role, a gouvernorat or an account: only they stop seeing it;
- the button `fire_readiness.decide` can be granted or hidden on its own;
- revealed again: the next weather cycle computes the day's proposals.

## 7. What it feeds

- The day's programme (above).
- The priority of a fire report: the `weather` component of a fire report in a zone whose accepted level today is 4 or
  5 becomes 0.75 or 1 when higher than the EFFIS class value (detail `source: fire_readiness`).
- The crisis axis: two zones or more at level 5 show «يُقترح فتح محور أزمة» with a link to the axes; the axis itself is
  opened by a person.
- The decision window: one line per gouvernorat with today's level, its status and the next two days.

## 8. Action table [SIM]

The national setting `fire.readiness` holds, per level, seven lines (towers, patrols, pre-positioned teams, burning and
works, shift, citizens' alert, neighbouring gouvernorats' support) in Arabic, French and English. The table of this
version is the proposal of the e-Himaya team, marked [SIM] on every screen (`actions_simulated`) until the Office
adopts its own; the administrator or the central committee unticks the mark when it does.

## 9. API

- `GET /api/v1/staff/fire-readiness?day=&gouvernorat=`: the day's proposals the caller sees, the action table, the
  season and the history coverage.
- `GET /api/v1/staff/fire-readiness/zones?offset=0..2`: GeoJSON of the zones with their level (map layer).
- `GET /api/v1/staff/fire-readiness/zones/{delegation_id}`: one zone, its percentiles and its last 30 days.
- `POST /api/v1/staff/fire-readiness/{proposal_id}/decide` `{decision, reason, levels}`: `403 insufficient_role`,
  `409 already_decided`, `422 unknown_zone` / `reason_required`.
- Live event `fire_readiness.proposal` (`kind`: new, update, reminder, decided).

## 10. Not in this version (backlog §3.21)

- OS13-1: the alert to citizens as CAP through OS1 (merged in #226): an accepted level 4 or 5 opening an alert draft.
- OS13-2: the pre-positioned teams counted in the live coverage (OS3).
- OS13-3: the Office's own action table and the forest service's zones.
