# OS23: the extra forecasting sources (GloFAS river discharge, SPI drought index)

Source: idea OS23 of the open-source study (add the river discharge forecast of the Copernicus Emergency Management
Service and a standard drought index to the inputs the system already has). Prototyped in isolation
(`/mnt/project-files/additions/35-forecast-sources/`, proposal `proposal-os23.html` and seven [SIM] screens), approved
«موافق كما هو» on 2026-11-17 with the four points of the proposal, then built integrated. The version before this work
is kept as a git bundle of `main` at `e64f326` in `/mnt/project-files/backups/forecast-sources-2026-11-17/`.

## 1. What changes and what stays

- No standalone page and no hazard drawn twice. The two sources are a tab of the weather suggestions
  (`/weather/suggestions/rivers`, sub-tab `/weather/suggestions/rivers/spi`, menu entry `forecastSources` with
  `tabOf: /weather/suggestions`), two optional layers of the interactive map (folder «المواسم والسواحل», off by
  default), a line of the flood advisory of an incident (decision window), a kind of alert suggestion (the existing
  weather suggestions), a raise of the priority of flood reports, and an input of the daily fire readiness level (OS13).
- The flood advisory (`forecast/flood.py`, phase 7) keeps its rain level; the river level is added beside it and the
  advisory takes the higher of the two, saying which one (`level_from`: `rain` or `river`).
- The system administrator holds the whole idea: page `forecast_sources` (system «التنبؤ»), tab `forecast_sources.spi`,
  buttons `forecast_sources.points` and `forecast_sources.key`, the background loop `forecast-sources` and the map layers
  `glofas` and `spi` (axis `idea.forecast_sources` in `features/ideas.py`). Hidden for everyone, the loop fetches nothing
  and the stored data stays.

## 2. GloFAS river discharge

**Points.** 14 river points on the large oueds (Medjerda from Ghardimaou to El Battan, Mellègue, Tessa, Siliana,
Miliane, Chiba, Nebhana, Zeroud, Merguellil, El Hatab), table `weather.river_point` with their names in the three
languages and their gouvernorat (by `ST_Contains`). The administrator switches a point off or adds one
(`POST /rivers`).

**Source.** By default the Open-Meteo Flood API (`FLOOD_API_URL`), which serves GloFAS v4 without a key: the 51-member
ensemble over 30 days (`daily=river_discharge`, `ensemble=true`) and the reanalysis since 1984 for the thresholds. The
administrator enters two optional keys (encrypted at rest, `weather.source_key`, never sent back to the browser,
each testable): the Open-Meteo key of the commercial plan (else `WEATHER_API_KEY`; with a key the calls go to the
`customer-` host with `apikey`), and the Copernicus EWDS Personal Access Token, only stored and tested in this
version (the data itself comes through Open-Meteo). Setup, commands and tools: `docs/guides/forecast-sources.md`.

**Thresholds.** For each point, the discharge of the 2, 5 and 20-year return periods by a Gumbel fit (method of moments)
of the annual maxima of the reanalysis (40 years). Kept on the point; the simulator's thresholds are never kept once
the real source answers.

**Level.** For each day of the next `horizon_days` (10), the share of the 51 members above each threshold. The level is
the highest return period whose threshold at least `probability` (30 %) of the members cross on one day:

| Members over the threshold (≥ 30 %) | Level |
|---|---|
| none | minimal («تحت العتبات») |
| 2-year | low |
| 5-year | moderate |
| 20-year | high |

**Cycle.** One fetch a day per point after 06:00 UTC (`GLOFAS_POINTS_PER_CYCLE`, 14), claimed with `SKIP LOCKED`, the
request made outside the transaction, a failure retried after an hour. A forecast is fresh for 2 days.

**Uses.**
- Flood advisory of an incident: the enabled river point within `river_distance_km` (15 km) with the highest fresh
  level (`ST_DWithin`).
- Alert suggestion: from `alert_from` (moderate) up, one suggestion per point and issue in the weather suggestions,
  hazard `flood`, severity medium (moderate) or high (high), its evidence (point, river, level, return period, share,
  day, peak) and the Copernicus credit. Accepting it opens the prefilled alert form as for the other suggestions.
- Priority of a flood report: the weather component takes the river signal (0, 0.25, 0.5, 1) when higher.

## 3. SPI drought index

**Data.** The monthly rain of every grid point of the weather grid (0.25°), table `weather.rain_month`, from the
Open-Meteo historical archive (ERA5, `WEATHER_ARCHIVE_URL`), loaded progressively (`SPI_POINTS_PER_CYCLE`, 4 points per
cycle; then only the new months). No new provider.

**Index.** SPI of McKee et al. (1993) as the WMO user guide (2012): the rain of the last 1, 3, 6 or 12 months against
the same months of the `reference_years` (30) before, a gamma fit (Thom's maximum likelihood) with the share of dry
months, then the standard normal; bounded at ±3.09; at least 10 reference years. Classes: ≤ −2 extreme dry, ≤ −1.5
severe dry, ≤ −1 moderate dry, < 1 normal, < 1.5 moderate wet, < 2 severe wet, else extreme wet. Table `weather.spi`,
one row per point, scale and month.

**Uses.**
- Fire readiness (OS13): a zone whose SPI-3 is at or below `fire_raise_at` (−1.5) is raised one level from
  `fire_from_level` (2) up, never above 5; the zone row says why («جفاف شديد SPI-3 = −1.8»).
- Flood advisory: the SPI-3 of the place, for information only (`flood_note`).

## 4. Settings

National setting `forecast.sources` (system administrator only, with a reason), card on the tab:

| Key | Default | Range |
|---|---|---|
| `glofas_enabled` | true | |
| `glofas_method` | `open_meteo` | `open_meteo`, `ewds` |
| `probability` | 0.3 | 0.1 – 0.9 |
| `horizon_days` | 10 | 3 – 30 |
| `river_distance_km` | 15 | 1 – 50 |
| `alert_from` | `moderate` | `moderate`, `high` |
| `spi_enabled` | true | |
| `spi_scales` | [1, 3, 6] | from 1, 3, 6, 12; 3 always |
| `reference_years` | 30 | 10 – 40 |
| `fire_raise_at` | −1.5 | −3 – −1 |
| `fire_from_level` | 2 | 1 – 4 |
| `flood_note` | true | |

Environment: `FLOOD_API_URL`, `EWDS_API_URL`, `SPI_POINTS_PER_CYCLE` (4), `GLOFAS_POINTS_PER_CYCLE` (14).

## 5. API

Prefix `/api/v1/staff/forecast-sources`, the staff who read reports (the dashboard shows the tab to the readers of the
fire readiness), refused with
`features.FEATURE_HIDDEN` when the idea is hidden:

- `GET /rivers`: the points with their latest fresh outlook, the medians of the next 10 days, the credit line.
- `GET /rivers/{id}`: one point with the 30 days (min, quartiles, median, max, share over each threshold) and the
  member count.
- `GET /spi?scale=3`: the cells of the latest complete month, with rain and normal.
- System administrator: `POST /rivers`, `PATCH /rivers/{id}` (`enabled`), `GET`/`PUT /key/{ewds|open_meteo}`,
  `POST /key/{source}/test`; each
  change is audited.

Migration `0127_forecast_sources` (after `0126_incident_sites`): `weather.river_point` (14 seeded),
`weather.river_forecast`, `weather.rain_month`, `weather.spi`, `weather.source_key`.

## 6. Offline and simulation

The server fetches once a day (GloFAS) and once a month (SPI) and stores what it reads; the screens and the flood
advisory read the database only. Without internet the last stored forecast stays usable for 2 days and the SPI of the
last month stays; past that the flood advisory falls back to the rain alone. With the simulated weather
(`WEATHER_PROVIDER=sim`) both sources are simulated, each figure carries [SIM] and the tab shows the amber band.

## 7. Credit

Every GloFAS figure carries: «المصدر: Global Flood Awareness System (GloFAS)، خدمة Copernicus لإدارة الطوارئ، المفوضية
الأوروبية / ECMWF. التوقّع تقدير لا قياس، ولا يغني عن محطات الموارد المائية.» (CC BY 4.0 through Open-Meteo).

## 8. Screens

![The tab: river points, highest level first](os23-page.png)
![The window of one point: hydrograph and share of members over each threshold](os23-window.png)
![The SPI tab](os23-spi.png)
![The two optional layers of the interactive map](os23-map-panel.png)
![The map with the river points and the SPI cells](os23-map.png)
![The administrator's card: the Open-Meteo and Copernicus keys and the points](os23-admin.png)

By hand: `python -m app.modules.forecast.sources_cli status | refresh [--all] | test`.

## 9. Tests

`services/api/tests/test_forecast_sources.py` (SPI, Gumbel, levels, combined flood level, drought raise, settings,
simulator; the loop and the screens on the database; the administrator's buttons and the encrypted key; hiding the
idea), `apps/dashboard/src/pages/ForecastSources.test.tsx`, `apps/dashboard/e2e/phase-os23.spec.ts` (screens above,
axe WCAG 2.2 AA, hidden idea).
