# OS11: the link with the Office's Traccar server (package A)

Source: idea OS11 (connect the vehicles of the Office to the Traccar server it already runs, so the fleet, the map and
the missions read the real GPS position and odometer). Prototyped in isolation
(`/mnt/project-files/additions/31-traccar/`, proposal `proposal-os11.html` and 22 [SIM] screens), approved by Yamen on
2026-11-19 («موافق، واصل التنفيذ»), built in two packages. The version before this work is kept as a git bundle of
`main` in `/mnt/project-files/backups/traccar-os11-2026-11-19/`.

- **Package A (this change):** the link, the positions, the vehicle card, the permissions.
- **Package B (next):** the odometer board and its correction, oil changes and reminders, fuel vouchers and refuels,
  costs and the accounting sheets.

## 1. What changes and what stays

- No standalone page and no vehicle drawn twice. The link is a tab of the fleet (`/fleet/tracking`, «أجهزة التتبع»).
  The positions feed the existing «المركبات» layer of the interactive map (`map.vehicles`), now with the source of each
  position (tracker or phone). The vehicle card (`/fleet/tracking/vehicles/:id`) opens from that layer.
- A vehicle has a positioning mode: `gps` (a linked tracker), `phone` (the crew's phone, as before) or `none` (kept off
  the map and counted as not placed). Linking a device sets `gps`; unlinking it returns the vehicle to `phone`.
- The crew phone keeps reporting. A tracker position is newer and wins; the gap between the two is shown on the card
  above `divergence_m`.

![Link settings](os11-1-settings.png)

## 2. The link (system administrator)

- One row, `tracking.link`: the HTTPS address of the server (`^https://`, TLS is always verified), a read-only token
  encrypted at rest (never sent back to the browser), the mode, the thresholds and the health fields.
- **Pull (default):** the loop `tracking-traccar` reads `/api/positions` every `poll_s` seconds and the device and group
  lists once a day (or on «مزامنة»).
- **Push:** Traccar forwards each position (`forward.url`, `forward.json=true`, `forward.header`) to
  `POST /api/v1/tracking/traccar/positions` with `Authorization: Bearer <secret>`. The secret is shown once when
  generated, stored as a SHA-256 hash, compared in constant time. The endpoint answers 404 when the link is off, in pull
  mode, or when the axis is stopped; 401 on a wrong secret; 413 above 64 KiB.
- Health: last success, last error, «down since» after `down_after_s` without a position (in push mode, without a
  forwarded position). The test button checks the address and token without saving them.

## 3. Devices and groups (maintenance department)

![Devices](os11-2-devices.png)

- A device is linked automatically when its name or unique id matches a vehicle's internal number (codes compared
  without spaces, dashes or dots, which also stops duplicates such as «51 260» and «51-260» in the inventory). The
  maintenance officer links, relinks, unlinks or ignores a device of their gouvernorat; a vehicle holds one device
  (409 `vehicle_has_device`).
- A Traccar group is matched to a gouvernorat by name; the administrator corrects it.
- The list exports in Excel, CSV and PDF (the export rule).

## 4. What is stored, and what is not

- Kept per reading: time, position, speed, course, motion, ignition, odometer (CAN, device or Traccar), power voltage,
  satellites and HDOP. One latest fix per device (`tracking.fix`); the vehicle's `location`, `location_at` and
  `location_source='tracker'`.
- Never kept: the device's phone number, SIM ICCID or IP, or any attribute outside the list above.
- Row security by gouvernorat on devices and fixes; the central room and the inspector general see all.

## 5. The vehicle card

![Vehicle card](os11-8-card.png)

The card gathers the vehicle (type, plate, unit), its position and source, the tracker's state (age, speed, ignition,
voltage, satellites, silent or stale), the odometer, and its current mission: the road time to the incident and to the
nearest hospitals, and the odometer at the start and end of the mission from the tracker.

![Map layer](os11-3-map.png)

## 6. In the administrator's hands

![Permissions](os11-6-permissions.png)

Page `tracking` (system «الأسطول»): tab `tracking.devices`, button `tracking.link` (national, fixed), button
`tracking.match`, tab `tracking.card`, button `tracking.path`; the background loop `tracking-traccar` (axis
`idea.tracking` in `features/ideas.py`). Stopped for everyone, nothing is read or received and the stored data stays.

## 7. Data and sync

- Migration `0136_tracking`: schema `tracking` (`link`, `grp`, `device`, `fix`) and the columns `location_source` and
  `positioning` of `ops.resource`.
- Devices and groups join the sync feed (kind `tracker`); the fix and the link stay out of the change journal (the
  vehicle position already reaches every surface through `ops.resource`).
- Nothing here has a closed state.

## 8. Asked of the technicians of the Office

Enable AVL 239 (ignition) and confirm io87 (CAN odometer) on the devices, the moving interval, and an allowlist of the
platform's address on the Cloudflare WAF before switching to push.

## 9. Package B: odometer, oil, fuel vouchers and costs (2026-11-19)

Five tabs of the fleet under the page `tracking`, each a key of the catalogue: `/fleet/tracking/odometer`, `/oil`,
`/vouchers`, `/fuel`, `/costs`. Each directorate sees its own vehicles; the central room and the inspector general all.

![Odometer](os11b-1-odometer.png)

- **Odometer.** `tracking.odo_day` keeps one reading a day per vehicle (the tracker's, else the card's once a day); the
  distance of a period is the difference of the readings that bound it.
- **Correction** (`tracking.odo_fix`, append-only: the trigger refuses any change, EH409). The system administrator, or
  an account granted the button (the maintenance role is hidden from it by a seeded rule), gives the right reading, its
  date and a reason. The gap with the tracker's raw reading is added to every later reading (`offset_at`), never to
  one before the reading date; the vehicle carries the badge «مصحّح» on every table and on its card.

![Correction](os11b-8-odo-fix.png)

- **Oil** (`tracking.oil_change`). The plan of a type (fire 10 000 km, ambulance 8 000 km, default 10 000 km) is copied
  on each change; the first change a unit records starts the count. Reminders from 500 km before, then every 100 km;
  overdue for `central_over_days` reaches the central room. The layer «oil» of the interactive map shows the vehicles
  due or overdue, unless the vehicles layer already draws them (their card then shows the oil line).

![Oil](os11b-2-oil.png)

- **Fuel vouchers** (`tracking.voucher`, closed when used or cancelled). Number per gouvernorat and year, printed as a
  PDF. Refused: no voucher (404), used twice (409 `voucher_used`), another vehicle (409 `wrong_vehicle`), over the
  authorised litres (422 `over_authorised`) or the tank (422 `over_tank`), another directorate (404). Late after 7 days.

![Vouchers](os11b-4-vouchers.png)

- **Consumption and costs.** l/100 km against the norm of the type, with the cases to check. The cost of a vehicle is
  the fuel and oil entered here plus the workshop costs of OS3 (`cost_labour + cost_external`, `cost_parts`); mission
  consumables (OS6) stay out. The accounting workbook of OS6 gains the sheets «الوقود» and «تكاليف الوسائل».

![Costs](os11b-7-costs.png)

- **Settings** (`tracking.settings`, `tracking.kind_rule`): national, maintenance department. Norms and tanks [SIM].
- **Sync:** kind `upkeep` (settings, rules, corrections, oil changes, vouchers); `tracking.odo_day` is a measurement
  left out of the journal. Migration `0138_fleet_costs` (after `0137_merge_heads`).
- **Left out:** the photo of the dashboard with a correction (no staff upload path yet; it can come through tus).
