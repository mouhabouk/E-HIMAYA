# تقرير قاعدة البيانات: الجداول والمفاتيح الأجنبية والتقاطعات

يولّده `tools/db_report.py` من الأنظمة كما هي في المتجر (المنظومة الشاملة مثبتة على قاعدة فارغة). لا يُعدَّل باليد.

- الأنظمة المثبتة: **26** (21 نظاما و5 جسور)
- الجداول: **132** جدولا للأنظمة، و20 جداول للنواة الداخلية (`ir_*`)
- المفاتيح الأجنبية: **217**، منها 101 داخل النظام نفسه و116 عابرة نحو نظام آخر
- العابرة نحو النواة: 91، ونحو نظام آخر غير النواة: 25 (كلها مصرّح بها في `depends`)

## مصفوفة التقاطعات (من ← إلى)

| النظام | يشير إلى | عدد المفاتيح | مصرّح به |
|---|---|---|---|
| البلاغات والإنذارات وعمليات النجدة (`reports`) | النواة (`base`) | 5 | نعم |
| إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | النواة (`base`) | 11 | نعم |
| تفقد الأعوان عند الخطر (`par`) | النواة (`base`) | 8 | نعم |
| تفقد الأعوان عند الخطر (`par`) | إدارة الموارد البشرية (`hr`) | 3 | نعم |
| تفقد الأعوان عند الخطر (`par`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 5 | نعم |
| نظم المعلومات الجغرافية ومناطق الخطر (`gis`) | النواة (`base`) | 10 | نعم |
| التنبؤ بالحرائق والفيضانات والكوارث (`forecast`) | النواة (`base`) | 5 | نعم |
| التنبؤ بالحرائق والفيضانات والكوارث (`forecast`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 1 | نعم |
| إدارة الشواطئ والإنقاذ البحري (`coastal`) | النواة (`base`) | 2 | نعم |
| تحليل الصور والفيديو بالذكاء الاصطناعي (`vision`) | النواة (`base`) | 2 | نعم |
| لوحات القيادة والإحصائيات ودعم القرار (`decision`) | النواة (`base`) | 3 | نعم |
| لوحات القيادة والإحصائيات ودعم القرار (`decision`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 1 | نعم |
| الاستراتيجيات (`strategies`) | النواة (`base`) | 2 | نعم |
| إدارة الكوارث والتصرف في الأزمات (`disasters`) | النواة (`base`) | 4 | نعم |
| إدارة الكوارث والتصرف في الأزمات (`disasters`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 1 | نعم |
| الجهات المشاركة والمتداخلة (`partners`) | النواة (`base`) | 5 | نعم |
| الجهات المشاركة والمتداخلة (`partners`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 2 | نعم |
| إدارة الموارد البشرية (`hr`) | النواة (`base`) | 8 | نعم |
| الأسطول والوسائل والصيانة (`fleet`) | النواة (`base`) | 4 | نعم |
| التصرف في التفقدات (`inspections`) | النواة (`base`) | 7 | نعم |
| التحليل والمعرفة (`knowledge`) | النواة (`base`) | 2 | نعم |
| التحليل والمعرفة (`knowledge`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 1 | نعم |
| إدارة المؤسسات (`orgs`) | النواة (`base`) | 5 | نعم |
| المواطنون والمتطوعون والأطباء (`citizens`) | النواة (`base`) | 3 | نعم |
| المواطنون والمتطوعون والأطباء (`citizens`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 1 | نعم |
| إدارة التنبيهات والتواصل (`alerts`) | النواة (`base`) | 4 | نعم |
| اللوحة الأم لمدير النظام (`admin`) | النواة (`base`) | 1 | نعم |
| سائقو الوسائل من قائمة الأعوان (`fleet_hr`) | الأسطول والوسائل والصيانة (`fleet`) | 1 | نعم |
| سائقو الوسائل من قائمة الأعوان (`fleet_hr`) | إدارة الموارد البشرية (`hr`) | 1 | نعم |
| ربط التدخلات بالوسائل المشاركة (`reports_fleet`) | الأسطول والوسائل والصيانة (`fleet`) | 1 | نعم |
| ربط التدخلات بالوسائل المشاركة (`reports_fleet`) | البلاغات والإنذارات وعمليات النجدة (`reports`) | 1 | نعم |
| ربط التدخلات بالأعوان المشاركين (`reports_hr`) | إدارة الموارد البشرية (`hr`) | 1 | نعم |
| ربط التدخلات بالأعوان المشاركين (`reports_hr`) | البلاغات والإنذارات وعمليات النجدة (`reports`) | 1 | نعم |
| تكليف الوسائل بالحوادث (`opscentres_fleet`) | الأسطول والوسائل والصيانة (`fleet`) | 1 | نعم |
| تكليف الوسائل بالحوادث (`opscentres_fleet`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 1 | نعم |
| طاقم التكليف (`opscentres_hr`) | إدارة الموارد البشرية (`hr`) | 1 | نعم |
| طاقم التكليف (`opscentres_hr`) | إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | 1 | نعم |

## كل نظام وجداوله

| النظام | يعتمد على | الجداول |
|---|---|---|
| النواة (`base`) | — | `base_governorate`, `base_delegation`, `base_sector`, `base_unit` |
| البلاغات والإنذارات وعمليات النجدة (`reports`) | base | `reports_report`, `reports_call_card`, `reports_call_card_answer`, `reports_escalation`, `reports_intervention`, `reports_medical` |
| إدارة مراكز العمليات وتوزيع الوحدات (`opscentres`) | base | `opscentres_centre`, `opscentres_level`, `opscentres_incident`, `opscentres_incident_gov`, `opscentres_request`, `opscentres_assignment`, `opscentres_directive`, `opscentres_directive_ack`, `opscentres_shift` |
| تفقد الأعوان عند الخطر (`par`) | base, hr, opscentres | `par_setting`, `par_roll_call`, `par_roll_line`, `par_missing`, `par_sitrep`, `par_closure` |
| نظم المعلومات الجغرافية ومناطق الخطر (`gis`) | base | `gis_hazard_zone`, `gis_place`, `gis_survey_campaign`, `gis_survey_point`, `gis_capture`, `gis_conflict` |
| التنبؤ بالحرائق والفيضانات والكوارث (`forecast`) | base, opscentres | `forecast_station`, `forecast_climate`, `forecast_observation`, `forecast_rule`, `forecast_suggestion`, `forecast_readiness`, `forecast_bulletin`, `forecast_run` |
| إدارة الشواطئ والإنقاذ البحري (`coastal`) | base | `coastal_setting`, `coastal_beach`, `coastal_conditions`, `coastal_alert`, `coastal_rescue` |
| تحليل الصور والفيديو بالذكاء الاصطناعي (`vision`) | base | `vision_camera`, `vision_device_key`, `vision_detection`, `vision_frame` |
| لوحات القيادة والإحصائيات ودعم القرار (`decision`) | base, opscentres, fleet | `decision_rule`, `decision_proposal`, `decision_indicator`, `decision_board` |
| الاستراتيجيات (`strategies`) | base | `strategies_item`, `strategies_programme`, `strategies_point`, `strategies_action`, `strategies_securing`, `strategies_securing_log` |
| إدارة الكوارث والتصرف في الأزمات (`disasters`) | base, opscentres | `disasters_crisis`, `disasters_request`, `disasters_axis_incident`, `disasters_shelter`, `disasters_evacuation`, `disasters_need`, `disasters_directive`, `disasters_sitrep`, `disasters_drill`, `disasters_inject`, `disasters_response` |
| الجهات المشاركة والمتداخلة (`partners`) | base, opscentres | `partners_agency`, `partners_official`, `partners_agreement`, `partners_party`, `partners_call`, `partners_request`, `partners_team`, `partners_exchange` |
| إدارة الموارد البشرية (`hr`) | base | `hr_agent`, `hr_event`, `hr_absence`, `hr_strength`, `hr_skill`, `hr_training` |
| الأسطول والوسائل والصيانة (`fleet`) | base | `fleet_vehicle`, `fleet_maintenance`, `fleet_fuel` |
| التصرف في التفقدات (`inspections`) | base | `inspections_profile`, `inspections_order_note`, `inspections_policy`, `inspections_inspector`, `inspections_mission`, `inspections_mission_site`, `inspections_inspection`, `inspections_answer`, `inspections_recommendation`, `inspections_room_result`, `inspections_site`, `inspections_visit` |
| التحليل والمعرفة (`knowledge`) | base, opscentres | `knowledge_entry`, `knowledge_entry_version`, `knowledge_memory`, `knowledge_article` |
| إدارة المؤسسات (`orgs`) | base | `orgs_org`, `orgs_team`, `orgs_hazmat`, `orgs_equipment`, `orgs_certificate`, `orgs_snapshot`, `orgs_visit`, `orgs_finding`, `orgs_reservation` |
| المواطنون والمتطوعون والأطباء (`citizens`) | base, opscentres | `citizens_volunteer`, `citizens_presence`, `citizens_callout`, `citizens_target`, `citizens_doctor`, `citizens_review` |
| إدارة التنبيهات والتواصل (`alerts`) | base, opscentres | `alerts_message`, `alerts_cap`, `alerts_dispatch`, `alerts_receipt` |
| اللوحة الأم لمدير النظام (`admin`) | base | `admin_notice`, `admin_ack`, `admin_review`, `admin_review_line` |
| إعدادات النظام والحسابات (`settings`) | base | `settings_parameter`, `settings_change` |
| سائقو الوسائل من قائمة الأعوان (`fleet_hr`) | fleet, hr | `fleet_hr_driver` |
| ربط التدخلات بالوسائل المشاركة (`reports_fleet`) | reports, fleet | `reports_fleet_engagement` |
| ربط التدخلات بالأعوان المشاركين (`reports_hr`) | reports, hr | `reports_hr_crew` |
| تكليف الوسائل بالحوادث (`opscentres_fleet`) | opscentres, fleet | `opscentres_fleet_engagement` |
| طاقم التكليف (`opscentres_hr`) | opscentres, hr | `opscentres_hr_crew` |

## كل المفاتيح الأجنبية

| النظام | الجدول.العمود | يشير إلى | عند حذف الأصل |
|---|---|---|---|
| `base` | `base_delegation.governorate_id` | `base_governorate.id` (داخلي) | يصبح فارغا |
| `base` | `base_sector.delegation_id` | `base_delegation.id` (داخلي) | يصبح فارغا |
| `base` | `base_sector.governorate_id` | `base_governorate.id` (داخلي) | يصبح فارغا |
| `base` | `base_unit.governorate_id` | `base_governorate.id` (داخلي) | يصبح فارغا |
| `reports` | `reports_call_card_answer.card_id` | `reports_call_card.id` (داخلي) | يصبح فارغا |
| `reports` | `reports_call_card_answer.report_id` | `reports_report.id` (داخلي) | حذف تبعي |
| `reports` | `reports_escalation.report_id` | `reports_report.id` (داخلي) | حذف تبعي |
| `reports` | `reports_intervention.report_id` | `reports_report.id` (داخلي) | حذف تبعي |
| `reports` | `reports_intervention.unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `reports` | `reports_medical.report_id` | `reports_report.id` (داخلي) | حذف تبعي |
| `reports` | `reports_report.delegation_id` | `base_delegation.id` (base) | يصبح فارغا |
| `reports` | `reports_report.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `reports` | `reports_report.referred_to` | `base_governorate.id` (base) | يصبح فارغا |
| `reports` | `reports_report.sector_id` | `base_sector.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_assignment.incident_id` | `opscentres_incident.id` (داخلي) | حذف تبعي |
| `opscentres` | `opscentres_assignment.request_id` | `opscentres_request.id` (داخلي) | يصبح فارغا |
| `opscentres` | `opscentres_assignment.unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_centre.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_centre.unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_directive.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_directive_ack.directive_id` | `opscentres_directive.id` (داخلي) | حذف تبعي |
| `opscentres` | `opscentres_directive_ack.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_incident.delegation_id` | `base_delegation.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_incident.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_incident.merged_into` | `opscentres_incident.id` (داخلي) | يصبح فارغا |
| `opscentres` | `opscentres_incident.sector_id` | `base_sector.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_incident_gov.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_incident_gov.incident_id` | `opscentres_incident.id` (داخلي) | حذف تبعي |
| `opscentres` | `opscentres_level.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_request.incident_id` | `opscentres_incident.id` (داخلي) | حذف تبعي |
| `opscentres` | `opscentres_request.to_governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `opscentres` | `opscentres_shift.centre_id` | `opscentres_centre.id` (داخلي) | حذف تبعي |
| `par` | `par_closure.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `par` | `par_closure.incident_id` | `opscentres_incident.id` (opscentres) | حذف تبعي |
| `par` | `par_missing.agent_id` | `hr_agent.id` (hr) | حذف تبعي |
| `par` | `par_missing.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `par` | `par_missing.incident_id` | `opscentres_incident.id` (opscentres) | يصبح فارغا |
| `par` | `par_missing.roll_call_id` | `par_roll_call.id` (داخلي) | حذف تبعي |
| `par` | `par_missing.unit_governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `par` | `par_roll_call.assignment_id` | `opscentres_assignment.id` (opscentres) | حذف تبعي |
| `par` | `par_roll_call.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `par` | `par_roll_call.incident_id` | `opscentres_incident.id` (opscentres) | حذف تبعي |
| `par` | `par_roll_call.leader_id` | `hr_agent.id` (hr) | يصبح فارغا |
| `par` | `par_roll_call.unit_governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `par` | `par_roll_line.agent_id` | `hr_agent.id` (hr) | حذف تبعي |
| `par` | `par_roll_line.roll_call_id` | `par_roll_call.id` (داخلي) | حذف تبعي |
| `par` | `par_setting.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `par` | `par_sitrep.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `par` | `par_sitrep.incident_id` | `opscentres_incident.id` (opscentres) | يصبح فارغا |
| `par` | `par_sitrep.roll_call_id` | `par_roll_call.id` (داخلي) | حذف تبعي |
| `par` | `par_sitrep.unit_governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `gis` | `gis_capture.campaign_id` | `gis_survey_campaign.id` (داخلي) | حذف تبعي |
| `gis` | `gis_capture.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `gis` | `gis_capture.point_id` | `gis_survey_point.id` (داخلي) | يصبح فارغا |
| `gis` | `gis_conflict.campaign_id` | `gis_survey_campaign.id` (داخلي) | يصبح فارغا |
| `gis` | `gis_conflict.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `gis` | `gis_conflict.other_point_id` | `gis_survey_point.id` (داخلي) | يصبح فارغا |
| `gis` | `gis_conflict.point_id` | `gis_survey_point.id` (داخلي) | يصبح فارغا |
| `gis` | `gis_hazard_zone.governorate_id` | `base_governorate.id` (base) | حذف تبعي |
| `gis` | `gis_place.delegation_id` | `base_delegation.id` (base) | يصبح فارغا |
| `gis` | `gis_place.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `gis` | `gis_place.sector_id` | `base_sector.id` (base) | يصبح فارغا |
| `gis` | `gis_survey_campaign.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `gis` | `gis_survey_point.campaign_id` | `gis_survey_campaign.id` (داخلي) | حذف تبعي |
| `gis` | `gis_survey_point.delegation_id` | `base_delegation.id` (base) | يصبح فارغا |
| `gis` | `gis_survey_point.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `gis` | `gis_survey_point.sector_id` | `base_sector.id` (base) | يصبح فارغا |
| `forecast` | `forecast_bulletin.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `forecast` | `forecast_climate.station_id` | `forecast_station.id` (داخلي) | حذف تبعي |
| `forecast` | `forecast_observation.station_id` | `forecast_station.id` (داخلي) | حذف تبعي |
| `forecast` | `forecast_readiness.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `forecast` | `forecast_readiness.replaces_id` | `forecast_readiness.id` (داخلي) | يصبح فارغا |
| `forecast` | `forecast_rule.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `forecast` | `forecast_run.incident_id` | `opscentres_incident.id` (opscentres) | حذف تبعي |
| `forecast` | `forecast_run.station_id` | `forecast_station.id` (داخلي) | يصبح فارغا |
| `forecast` | `forecast_station.governorate_id` | `base_governorate.id` (base) | حذف تبعي |
| `forecast` | `forecast_suggestion.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `forecast` | `forecast_suggestion.station_id` | `forecast_station.id` (داخلي) | يصبح فارغا |
| `coastal` | `coastal_alert.beach_id` | `coastal_beach.id` (داخلي) | يصبح فارغا |
| `coastal` | `coastal_alert.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `coastal` | `coastal_beach.governorate_id` | `base_governorate.id` (base) | حذف تبعي |
| `coastal` | `coastal_conditions.beach_id` | `coastal_beach.id` (داخلي) | حذف تبعي |
| `coastal` | `coastal_rescue.beach_id` | `coastal_beach.id` (داخلي) | حذف تبعي |
| `vision` | `vision_camera.governorate_id` | `base_governorate.id` (base) | حذف تبعي |
| `vision` | `vision_detection.camera_id` | `vision_camera.id` (داخلي) | يصبح فارغا |
| `vision` | `vision_detection.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `vision` | `vision_device_key.camera_id` | `vision_camera.id` (داخلي) | يصبح فارغا |
| `vision` | `vision_frame.camera_id` | `vision_camera.id` (داخلي) | حذف تبعي |
| `vision` | `vision_frame.detection_id` | `vision_detection.id` (داخلي) | يصبح فارغا |
| `decision` | `decision_board.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `decision` | `decision_indicator.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `decision` | `decision_proposal.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `decision` | `decision_proposal.incident_id` | `opscentres_incident.id` (opscentres) | يصبح فارغا |
| `strategies` | `strategies_action.programme_id` | `strategies_programme.id` (داخلي) | حذف تبعي |
| `strategies` | `strategies_point.governorate_id` | `base_governorate.id` (base) | حذف تبعي |
| `strategies` | `strategies_point.programme_id` | `strategies_programme.id` (داخلي) | حذف تبعي |
| `strategies` | `strategies_securing.governorate_id` | `base_governorate.id` (base) | حذف تبعي |
| `strategies` | `strategies_securing_log.securing_id` | `strategies_securing.id` (داخلي) | حذف تبعي |
| `disasters` | `disasters_axis_incident.axis_id` | `disasters_crisis.id` (داخلي) | حذف تبعي |
| `disasters` | `disasters_axis_incident.incident_id` | `opscentres_incident.id` (opscentres) | حذف تبعي |
| `disasters` | `disasters_crisis.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `disasters` | `disasters_crisis.parent_id` | `disasters_crisis.id` (داخلي) | يصبح فارغا |
| `disasters` | `disasters_directive.axis_id` | `disasters_crisis.id` (داخلي) | حذف تبعي |
| `disasters` | `disasters_directive.overrides_id` | `disasters_directive.id` (داخلي) | يصبح فارغا |
| `disasters` | `disasters_drill.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `disasters` | `disasters_evacuation.axis_id` | `disasters_crisis.id` (داخلي) | حذف تبعي |
| `disasters` | `disasters_inject.drill_id` | `disasters_drill.id` (داخلي) | حذف تبعي |
| `disasters` | `disasters_inject.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `disasters` | `disasters_need.axis_id` | `disasters_crisis.id` (داخلي) | حذف تبعي |
| `disasters` | `disasters_request.axis_id` | `disasters_crisis.id` (داخلي) | يصبح فارغا |
| `disasters` | `disasters_request.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `disasters` | `disasters_response.inject_id` | `disasters_inject.id` (داخلي) | حذف تبعي |
| `disasters` | `disasters_shelter.axis_id` | `disasters_crisis.id` (داخلي) | حذف تبعي |
| `disasters` | `disasters_sitrep.axis_id` | `disasters_crisis.id` (داخلي) | حذف تبعي |
| `partners` | `partners_agency.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `partners` | `partners_agreement.agency_id` | `partners_agency.id` (داخلي) | حذف تبعي |
| `partners` | `partners_call.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `partners` | `partners_call.party_id` | `partners_party.id` (داخلي) | حذف تبعي |
| `partners` | `partners_exchange.agreement_id` | `partners_agreement.id` (داخلي) | يصبح فارغا |
| `partners` | `partners_exchange.party_id` | `partners_party.id` (داخلي) | يصبح فارغا |
| `partners` | `partners_exchange.request_id` | `partners_request.id` (داخلي) | يصبح فارغا |
| `partners` | `partners_official.agency_id` | `partners_agency.id` (داخلي) | حذف تبعي |
| `partners` | `partners_official.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `partners` | `partners_party.agency_id` | `partners_agency.id` (داخلي) | يصبح فارغا |
| `partners` | `partners_party.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `partners` | `partners_party.incident_id` | `opscentres_incident.id` (opscentres) | حذف تبعي |
| `partners` | `partners_request.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `partners` | `partners_request.incident_id` | `opscentres_incident.id` (opscentres) | يصبح فارغا |
| `partners` | `partners_request.to_agency_id` | `partners_agency.id` (داخلي) | يصبح فارغا |
| `partners` | `partners_team.request_id` | `partners_request.id` (داخلي) | حذف تبعي |
| `hr` | `hr_absence.agent_id` | `hr_agent.id` (داخلي) | حذف تبعي |
| `hr` | `hr_absence.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `hr` | `hr_agent.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `hr` | `hr_agent.unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `hr` | `hr_event.agent_id` | `hr_agent.id` (داخلي) | حذف تبعي |
| `hr` | `hr_event.from_unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `hr` | `hr_event.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `hr` | `hr_event.unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `hr` | `hr_skill.agent_id` | `hr_agent.id` (داخلي) | حذف تبعي |
| `hr` | `hr_strength.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `hr` | `hr_strength.unit_id` | `base_unit.id` (base) | حذف تبعي |
| `hr` | `hr_training.agent_id` | `hr_agent.id` (داخلي) | حذف تبعي |
| `fleet` | `fleet_fuel.vehicle_id` | `fleet_vehicle.id` (داخلي) | حذف تبعي |
| `fleet` | `fleet_maintenance.vehicle_id` | `fleet_vehicle.id` (داخلي) | حذف تبعي |
| `fleet` | `fleet_vehicle.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `fleet` | `fleet_vehicle.host_governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `fleet` | `fleet_vehicle.host_unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `fleet` | `fleet_vehicle.unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `inspections` | `inspections_answer.inspection_id` | `inspections_inspection.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_answer.inspector_id` | `inspections_inspector.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_inspection.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `inspections` | `inspections_inspection.inspector_id` | `inspections_inspector.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_inspection.mission_id` | `inspections_mission.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_inspection.profile_id` | `inspections_profile.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_inspection.site_id` | `inspections_mission_site.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_inspection.unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `inspections` | `inspections_mission.inspector_id` | `inspections_inspector.id` (داخلي) | حذف تبعي |
| `inspections` | `inspections_mission_site.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `inspections` | `inspections_mission_site.inspector_id` | `inspections_inspector.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_mission_site.mission_id` | `inspections_mission.id` (داخلي) | حذف تبعي |
| `inspections` | `inspections_mission_site.unit_id` | `base_unit.id` (base) | يصبح فارغا |
| `inspections` | `inspections_recommendation.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `inspections` | `inspections_recommendation.inspection_id` | `inspections_inspection.id` (داخلي) | حذف تبعي |
| `inspections` | `inspections_recommendation.inspector_id` | `inspections_inspector.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_room_result.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `inspections` | `inspections_room_result.inspection_id` | `inspections_inspection.id` (داخلي) | يصبح فارغا |
| `inspections` | `inspections_site.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `inspections` | `inspections_visit.site_id` | `inspections_site.id` (داخلي) | حذف تبعي |
| `knowledge` | `knowledge_entry.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `knowledge` | `knowledge_entry.incident_id` | `opscentres_incident.id` (opscentres) | يصبح فارغا |
| `knowledge` | `knowledge_entry_version.entry_id` | `knowledge_entry.id` (داخلي) | يصبح فارغا |
| `knowledge` | `knowledge_memory.entry_id` | `knowledge_entry.id` (داخلي) | يصبح فارغا |
| `knowledge` | `knowledge_memory.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `orgs` | `orgs_certificate.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `orgs` | `orgs_certificate.org_id` | `orgs_org.id` (داخلي) | حذف تبعي |
| `orgs` | `orgs_equipment.org_id` | `orgs_org.id` (داخلي) | حذف تبعي |
| `orgs` | `orgs_finding.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `orgs` | `orgs_finding.visit_id` | `orgs_visit.id` (داخلي) | يصبح فارغا |
| `orgs` | `orgs_hazmat.org_id` | `orgs_org.id` (داخلي) | حذف تبعي |
| `orgs` | `orgs_org.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `orgs` | `orgs_reservation.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `orgs` | `orgs_reservation.org_id` | `orgs_org.id` (داخلي) | يصبح فارغا |
| `orgs` | `orgs_reservation.visit_id` | `orgs_visit.id` (داخلي) | حذف تبعي |
| `orgs` | `orgs_snapshot.certificate_id` | `orgs_certificate.id` (داخلي) | يصبح فارغا |
| `orgs` | `orgs_team.org_id` | `orgs_org.id` (داخلي) | حذف تبعي |
| `orgs` | `orgs_visit.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `orgs` | `orgs_visit.org_id` | `orgs_org.id` (داخلي) | حذف تبعي |
| `citizens` | `citizens_callout.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `citizens` | `citizens_callout.incident_id` | `opscentres_incident.id` (opscentres) | حذف تبعي |
| `citizens` | `citizens_doctor.governorate_id` | `base_governorate.id` (base) | حذف تبعي |
| `citizens` | `citizens_presence.volunteer_id` | `citizens_volunteer.id` (داخلي) | يصبح فارغا |
| `citizens` | `citizens_review.doctor_id` | `citizens_doctor.id` (داخلي) | يصبح فارغا |
| `citizens` | `citizens_review.volunteer_id` | `citizens_volunteer.id` (داخلي) | يصبح فارغا |
| `citizens` | `citizens_target.callout_id` | `citizens_callout.id` (داخلي) | يصبح فارغا |
| `citizens` | `citizens_target.volunteer_id` | `citizens_volunteer.id` (داخلي) | يصبح فارغا |
| `citizens` | `citizens_volunteer.governorate_id` | `base_governorate.id` (base) | حذف تبعي |
| `alerts` | `alerts_cap.message_id` | `alerts_message.id` (داخلي) | يصبح فارغا |
| `alerts` | `alerts_dispatch.message_id` | `alerts_message.id` (داخلي) | يصبح فارغا |
| `alerts` | `alerts_message.creator_gov` | `base_governorate.id` (base) | يصبح فارغا |
| `alerts` | `alerts_message.delegation_id` | `base_delegation.id` (base) | يصبح فارغا |
| `alerts` | `alerts_message.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `alerts` | `alerts_receipt.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `alerts` | `alerts_receipt.message_id` | `alerts_message.id` (داخلي) | يصبح فارغا |
| `admin` | `admin_ack.notice_id` | `admin_notice.id` (داخلي) | يصبح فارغا |
| `admin` | `admin_notice.governorate_id` | `base_governorate.id` (base) | يصبح فارغا |
| `admin` | `admin_review_line.review_id` | `admin_review.id` (داخلي) | يصبح فارغا |
| `settings` | `settings_change.parameter_id` | `settings_parameter.id` (داخلي) | يصبح فارغا |
| `fleet_hr` | `fleet_hr_driver.agent_id` | `hr_agent.id` (hr) | حذف تبعي |
| `fleet_hr` | `fleet_hr_driver.vehicle_id` | `fleet_vehicle.id` (fleet) | حذف تبعي |
| `reports_fleet` | `reports_fleet_engagement.intervention_id` | `reports_intervention.id` (reports) | حذف تبعي |
| `reports_fleet` | `reports_fleet_engagement.vehicle_id` | `fleet_vehicle.id` (fleet) | حذف تبعي |
| `reports_hr` | `reports_hr_crew.agent_id` | `hr_agent.id` (hr) | حذف تبعي |
| `reports_hr` | `reports_hr_crew.intervention_id` | `reports_intervention.id` (reports) | حذف تبعي |
| `opscentres_fleet` | `opscentres_fleet_engagement.assignment_id` | `opscentres_assignment.id` (opscentres) | حذف تبعي |
| `opscentres_fleet` | `opscentres_fleet_engagement.vehicle_id` | `fleet_vehicle.id` (fleet) | يصبح فارغا |
| `opscentres_hr` | `opscentres_hr_crew.agent_id` | `hr_agent.id` (hr) | يصبح فارغا |
| `opscentres_hr` | `opscentres_hr_crew.assignment_id` | `opscentres_assignment.id` (opscentres) | حذف تبعي |
