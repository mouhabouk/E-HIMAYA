# OS6: consumables and expiry on the vehicles, odometer per mission, general inventory by unit

Source: idea OS6 of the open-source study (what each vehicle carries, against a standard kit per vehicle type, with
the expiry of each lot, as the fleet tools of fire services do). Prototyped in isolation
(`/mnt/project-files/additions/25-consumables/`, proposal and ten screens), approved by Yamen on 2026-11-16 («احترم
مبدأ التكامل وعدم التكرار ونفذ الفكرة واجعل مدير النظام له الصلاحية المطلقة في الكشف والسحب»), then extended the same
night:

- «مع إمكانية تسجيل مستهلكات وحذفها حسب ما هو متوفر من قبل القائد الميداني أو من تسند له صلاحية التصرف في التجهيز»;
- «إمكانية إدراج رقم عداد الوسيلة قبل وبعد التدخل واحتساب المسافة المقطوعة مع إمكانية جرد عام لاحتساب الاستهلاكات بكل
  وحدة وتصدير جدول لاعتماده في المحاسبة التحليلية»;
- «الفكرة ككل بيد مدير النظام» (and, as a standing rule for every idea, written into `CLAUDE.md`).

The version before this work is kept as a git bundle of `main` at `286f4db3`
(`/mnt/project-files/backups/os6-consumables-2026-11-16/`).

## 1. What changes and what stays

- No new standalone page. Everything joins the fleet (OS3): a tab «المستهلكات» (`/fleet/consumables`), a column
  «المحتوى» in the vehicles table with a panel «المحتوى والصلاحية» on each vehicle, an alert on the fleet dashboard;
  the live coverage counts, per family, the ready vehicles short of their kit; the room's dispatch list says «جاهزة
  بنقص في المحتوى» beside such a vehicle; the mission record (room and phone) takes the odometer and the kit items used.
- Nothing stops a vehicle: a shortage is a signal for the room and the store, never a state of the vehicle.
- The lots are kept apart from `inv.stock`: the content of a bag is not equipment, and counting it there would show it
  twice in the register's equipment figures.
- The warning is computed when read (the fleet tab, the panel, the column, the dashboard alert, the coverage): no push
  message is sent.

## 2. Data (migration `0117_consumables`, after `0116_fire_readiness`)

| Table / column | What |
|---|---|
| `inv.kit_item` | The national list of items: name (ar/fr/en), unit, whether it expires, the mission record field it answers to (`foam_l`, `powder_kg`, `oxygen_l` …) and how many record units one item holds. 16 items, [SIM]. |
| `inv.kit_standard` | The standard kit of a vehicle type: minimum, full quantity, essential. [SIM] for the ambulance, the fire engine, the water tanker, the rescue vehicle and the hazmat vehicle. |
| `inv.kit_lot` | A lot on a vehicle: quantity, batch, expiry date. An expired lot no longer counts. |
| `inv.kit_event` | Every movement: `consumed` (a mission), `restocked`, `withdrawn`, `corrected`, `checked` (the leader's check), `warned`. Signed quantity, and the gap no lot covered. |
| `inv.restock_request` | One open request per vehicle under its minimum: what brings each item back to full; closed when every item is back over its minimum. |
| `ops.assignment.kit_used` | The kit items a mission used beyond the record's fields (dressings, gloves …). |
| `ops.assignment.odo_start_km`, `odo_end_km` | The vehicle's odometer before and after the mission; the end is never below the start. |
| `ops.shift.kit_check`, `kit_note`, `kit_checked_at` | The leader's check at the start of the shift. |

Row level security: lots, events and requests follow the vehicle's gouvernorat; items and standards are national.
Threshold `fleet.kit_warn_days` (30 days, 1 to 180) in the national settings.

## 3. Rules (`inventory/kit.py`, pure functions)

- An item is `short` when its usable quantity is under the minimum, `expiring` when a usable lot ends within the
  warning window or an expired lot is still on board, else `ok`. A vehicle is `essential_short` if an essential item is
  short, `short` if any is, else `complete`.
- The mission record (foam in litres, powder in kg, oxygen in litres …) becomes kit units rounded up (an opened
  jerrycan is used), plus `kit_used`. It is taken from the usable lot that expires first. What no lot covers is a gap,
  never a negative stock.
- A corrected record takes or gives back by difference, never twice (`kit_service.sync_mission`).
- Under the minimum, the restock request asks for what brings each short item back to full.

## 4. Who does what

| Action | Who (by role) | Feature (permissions page) |
|---|---|---|
| Read the tab, the column, the panel, the coverage counts | The fleet's readers (maintenance, rooms, management) in their gouvernorat; national accounts all | page `consumables` |
| Record, restock, correct, delete a lot | Maintenance department (the store) | button `consumables.manage` |
| Edit the standard kit of a type | National system administrator and operations manager | button `consumables.standard` |
| The general inventory by unit and its Excel export | The fleet's readers | tab `consumables.accounting` |
| The odometer in the room's mission record | Whoever corrects the record | button `consumables.odometer` |
| The kit on the phone at the start of the shift | The team leader on shift | page `field_kit` |
| Confirm the kit (as shown / different with a note) | The team leader | button `field_kit.check` |
| Record and delete lots as found on board | The team leader, or anyone the administrator grants it | button `field_kit.manage` |
| The odometer on the phone | The team leader | button `field_kit.odometer` |

The whole idea is the system administrator's: hiding the page `consumables` hides every part, the phone's kit and
odometer included (the server adds `field_kit` to the phone's hidden features), and the server refuses each route
(`403 feature_hidden`). Each tab or button can also be hidden on its own, or granted to a role, a gouvernorat or an
account.

## 5. Surfaces

- Dashboard, fleet: tab «المستهلكات» (KPIs, open restock requests, lots expiring within the window, usage by incident
  type for a month, the general inventory by unit with its Excel export, the standard kit of each type with its
  editor); column «المحتوى» and panel «المحتوى والصلاحية» (each item against its standard, its lots with batch and
  expiry, add / correct / delete with a reason, the movements, the open request); alert on the fleet dashboard.
- Dashboard, live coverage: «منها بنقص في المحتوى · نقص أساسي» per family.
- Dashboard, incident: the dispatch list names a ready vehicle short of its kit; the mission record takes the odometer
  before and after and shows the distance.
- Phone (field app): a card «المحتوى والصلاحية» on the shift's home with the check (as shown / different); the kit
  screen with the lots, add, correct and delete; the kit state under the vehicle chosen before the shift; in the
  mission record, the odometer before and after with the distance, and the kit items the record does not already count.

## 6. General inventory for analytical accounting

`GET /api/v1/staff/consumables/accounting?gouvernorat&month` and `…/accounting.xlsx`. For the month (Tunisia time), by
unit: its vehicles with missions, the missions, the distance travelled (sum of `odo_end_km − odo_start_km`), the
missions without both readings, what the mission records used (water, foam, powder, CO₂, extinguishers, oxygen, fuel,
sandbags, absorbent), the kit items taken (with the part no lot covered) and those restocked. The workbook (right to
left, numbers as numbers) has three sheets: «حسب الوحدة», «حسب المهمة» (date, incident type, vehicle, unit, odometer
before and after, distance, crew, record, kit items, mission id) and «المحتوى حسب الوحدة».

## 7. API

Staff, `/api/v1/staff/consumables`: `GET /items`, `PUT /standard/{category_key}`, `GET /vehicles`, `GET
/vehicles/{id}`, `POST /vehicles/{id}/lots`, `PATCH /lots/{lot_id}`, `DELETE /lots/{lot_id}`, `GET /overview`, `GET
/accounting`, `GET /accounting.xlsx`. Field app, `/api/v1/crew/kit`: `GET` (`resource_id` before the shift), `POST
/check`, `POST /lots`, `PATCH /lots/{lot_id}`, `DELETE /lots/{lot_id}`. The mission record (`PUT
/api/v1/staff/assignments/{id}/record` and the phone's `record` write) takes `kit_used`, `odo_start_km`, `odo_end_km`
and returns `distance_km`.

## 8. Simulation

The list of items and the standard kits are [SIM] (amber badge in the tab) until the Office sends its own; the system
administrator or the operations manager edits them from the tab.
