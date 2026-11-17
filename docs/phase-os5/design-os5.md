# OS5: hospital capacity, shelters and the health crisis

Source: idea OS5 of the open-source study (the hospital availability boards of mass-casualty systems: which hospital
can still take patients, and of which kind). Prototyped in isolation (`/mnt/project-files/additions/32-hospital-capacity/`,
[SIM] data). Yamen's decisions:

- 2026-11-17, on the idea: «نفذ الفكرة بجميع أركانها بمراعاة التكامل والتزامن».
- 2026-11-17, on integration: «ضرورة تحقيق التكامل مع بوابة المؤسسات وليس برمجة جديدة». The hospitals live in the
  institutions' web portal shared by every institution, and in the dashboard's «المؤسسات», from which the system
  administrator may pull a kind (the hospitals) out to its own entry of the main menu. Approved on screenshots
  (views 14 and 15 of the prototype): «نعم موافق نفذ».
- Standing rule recalled: «جميع القوائم والعناصر كشفها وحجبها بيد مدير النظام».

## 1. Integration first: no new standalone page

| Place | What |
|---|---|
| Institutions portal, landing and «مؤسساتي» | The drop-down «صبغة المؤسسة» (no crossing between kinds). For a health institution: the section «حساب المستشفى» on «مؤسساتي» (one account for the portal and the app, requested by a person on the nominative list). |
| Institutions portal, an institution of kind health | Tab «المستشفيات»: the hospitals of the institution read from the field-survey layer, their card (beds by type, specialties, ER phone), the live capacity inside an activated axis, proposals (new, location, delete, card) sent to the survey. The nominative list is in the tab «الأعضاء»; the optional hospitals layer is on the institution's map («الخريطة»). |
| Dashboard, «المؤسسات» | Unchanged list of all institutions. The system administrator may set a kind «في القائمة الرئيسية»: it then gets its own entry under the group «المؤسسات» (`/orgs/kind/:kind`), which is the same page filtered on that kind. For the health kind it adds the tabs «الحسابات والقوائم الاسمية» and «مقترحات المسح». |
| Dashboard, permissions page | Panel «أصناف المؤسسات»: the drop-down shown or hidden; per kind, shown in the portal, in the main menu or inside «المؤسسات» only, names in three languages. |
| Dashboard, crisis axis | Tab «الطاقة والإيواء»: activate or stop the live capacity for the axis' gouvernorats; alerts; hospitals with ER status, free beds and update time; casualties taken to each hospital; shelters (and isolation centres in a health crisis). In a health crisis: occupancy by gouvernorat (thresholds 70 % and 85 %), oxygen days, transfer suggestions, 14-day curve, transport requests (accept, refuse, done). |
| Dashboard, interactive map | Optional layer «طاقة المستشفيات» (folder of crises): a cross per hospital, coloured by ER status inside an activated axis, grey otherwise. «المستشفيات القريبة» shows the ER status too. |
| Crews app, transport screen | Inside an activated axis, each hospital shows its ER status and the best one is marked «الأنسب»; the crew decides, and its choice is recorded against the ranking. |

Citizens never see ER status. EDXL export stays stopped.

## 2. Data (migration `0124_hospital_capacity`)

Schema `cap`: `kind_setting` (shown, `in_menu`, sort, names, icon), `kind_menu`, `nominal_list`, `account_request`,
`bed_type`, `specialty`, `hospital` (from the survey layer), `proposal`, `activation`, `status` (the live capacity),
`transport`, `choice`. `crisis.shelter.kind` gains `isolation`. Row level security on every table; all are journaled.

## 3. In the system administrator's hands

Idea `idea.hospital_capacity`: tab `orgs.hospitals` and its buttons `orgs.hospitals_decide`, `orgs.hospitals_lists`,
`orgs.hospitals_proposals`; portal page `portal_hospitals`; axis tab `axes.capacity` with `axes.capacity_activate` and
`axes.capacity_transport`; map layer `map.hospital_capacity`; crews `field_missions.hospital_ranking` and
`field_missions.hospital_choice`. What is hidden is refused by the server and hidden by every surface.

## 4. Scope note

The kinds are the twelve kinds of the institutions register (an enum). The administrator shows, hides, renames,
re-icons, orders them and puts them in the main menu; adding a brand-new kind needs a migration.

## 5. Screens

The screens in `docs/phase-os5/` are those of the isolated prototype, with [SIM] data.
