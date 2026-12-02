/** Staff roles (contract section 5, phase 4 §0) and the permissions the dashboard derives from them. */

export const READ_ROLES = ["operator", "ops_manager", "field_commander", "local_committee", "central_committee"] as const;
export const STATUS_CHANGE_ROLES = ["operator", "ops_manager", "field_commander"] as const;
/** Incident grouping actions (link, split, dismiss, merge) use the same write roles as status changes. */
export const INCIDENT_WRITE_ROLES = STATUS_CHANGE_ROLES;
/**
 * AI settings editors, always with national scope (403 national_scope_required otherwise). Phase 9 §2: the central
 * committee or the AI administrator; the system administrator no longer edits them.
 */
export const AI_SETTINGS_ROLES = ["central_committee", "ai_admin"] as const;
/** Institutions (phase 4 §0): the report read roles plus `org_auditor`, restricted to the token's scope. */
export const ORG_READ_ROLES = [...READ_ROLES, "org_auditor"] as const;
/** Registration and certificate reviews are `org_auditor` only. */
export const ORG_REVIEW_ROLES = ["org_auditor"] as const;
// ---------- Phase 5 (contract §0) ----------
/**
 * Units and resources: managed by `ops_manager` (of the unit's gouvernorat; phase 9 §10 removed `sysadmin`), read by
 * the report read roles and `sysadmin` too.
 */
export const LOGISTICS_ROLES = ["ops_manager"] as const;
export const LOGISTICS_READ_ROLES = [...READ_ROLES, "sysadmin"] as const;
/** Closing and evaluating an incident. */
export const CLOSE_ROLES = ["ops_manager", "field_commander"] as const;
export const VOLUNTEER_REVIEW_ROLES = ["ops_manager", "local_committee", "central_committee"] as const;
/** Phase C1-a: who checks the doctors' registrations (the medical coordinator, and the volunteer reviewers). */
export const DOCTOR_REVIEW_ROLES = ["medical_coordinator", ...VOLUNTEER_REVIEW_ROLES] as const;
/**
 * Phase H1: the personnel department keeps the staff's administrative file and absences; the operations rooms read
 * the staff with the kind of their absence and the general strength, and record nothing.
 */
export const PERSONNEL_ROLES = ["personnel_officer"] as const;
export const PERSONNEL_READ_ROLES = ["personnel_officer", "operator", "ops_manager"] as const;
/**
 * OS3 (Yamen 2026-11-11): the maintenance department keeps the vehicle cards, the workshop and the decommissioning;
 * the operations rooms read the fleet and set the operational state only (at the unit, reinforcement, broken).
 */
export const FLEET_ROLES = ["maintenance_officer"] as const;
export const FLEET_STATE_ROLES = ["operator", "ops_manager"] as const;
export const FLEET_READ_ROLES = [...READ_ROLES, "maintenance_officer"] as const;
/** The live coverage of a gouvernorat and its repositioning suggestions. */
export const COVERAGE_ROLES = [...READ_ROLES, "maintenance_officer"] as const;
/**
 * Phase I (Yamen 2026-11-10): the general inspectorate plans the periodic inspections and decides what the rooms read
 * of the rooms' reports; the operations rooms read what is disclosed to them; the system administrator deletes.
 */
export const INSPECTION_ROLES = ["inspector_general"] as const;
export const INSPECTION_RESULT_ROLES = ["operator", "ops_manager"] as const;
export const INSPECTION_ADMIN_ROLES = ["sysadmin"] as const;
export const COMMITTEE_ROLES = ["local_committee", "central_committee"] as const;
/** Committee performance: the committees and the operations manager. */
export const MONITOR_ROLES = [...COMMITTEE_ROLES, "ops_manager"] as const;
/** Notifications register and composer (alerts are drafted by `ops_manager` too). */
export const NOTIFY_ROLES = ["content_editor", "ops_manager", "local_committee", "central_committee"] as const;
export const INFO_ROLES = ["content_editor", "local_committee", "central_committee"] as const;
export const ALERT_PUBLISH_ROLES = INFO_ROLES;
export const TIPS_ROLES = ["content_editor"] as const;
// ---------- Phase 6 (contract §4) ----------
/** Live streams are read with the report read roles; ending one for everyone is for the dispatch roles. */
export const STREAM_STOP_ROLES = ["operator", "ops_manager", "field_commander"] as const;

// ---------- Phase 7 ----------
/** Weather alert suggestions (§1): reviewed by those who draft alerts — editors, the ops manager and committees. */
export const WEATHER_SUGGESTION_ROLES = NOTIFY_ROLES;
/** Spread forecasts are run by the dispatch roles (audited); everyone who reads the incident sees them. */
export const FORECAST_ROLES = INCIDENT_WRITE_ROLES;
/** Softphone (§4): the operators' queue, outbound calls, linking and transfer. */
export const TELEPHONY_ROLES = ["operator", "ops_manager", "field_commander"] as const;
/** Crisis conference rooms: the dispatch roles and both committees. */
export const CONFERENCE_ROLES = [...TELEPHONY_ROLES, ...COMMITTEE_ROLES] as const;

// ---------- Phase 8 ----------
/** Analytics, trends, hotspots and the reports library are read with the report read roles (§1). */
export const ANALYTICS_ROLES = READ_ROLES;
/** Generating a report and running a what-if scenario. */
export const REPORT_CREATE_ROLES = ["ops_manager", "field_commander", ...COMMITTEE_ROLES] as const;
export const SCENARIO_ROLES = REPORT_CREATE_ROLES;
/** Scheduled reports. */
export const SCHEDULE_ROLES = ["ops_manager", ...COMMITTEE_ROLES] as const;
/** National memory and events library (§2): the report read roles and the content editors. */
export const KNOWLEDGE_READ_ROLES = [...READ_ROLES, "content_editor"] as const;
export const MEMORY_AUTHOR_ROLES = ["ops_manager", "field_commander", ...COMMITTEE_ROLES, "content_editor"] as const;
/** Reviewers publish (never their own entry: the API refuses it), request changes and archive. */
export const MEMORY_REVIEW_ROLES = ["ops_manager", ...COMMITTEE_ROLES] as const;
/** Rewards (§3): read by the report read roles; badges, nominations and certificates managed by these. */
export const REWARDS_READ_ROLES = READ_ROLES;
export const REWARDS_MANAGE_ROLES = ["ops_manager", ...COMMITTEE_ROLES] as const;
/** Rules: changed by the central committee only, with national scope (phase 9 §10 removed `sysadmin`). */
export const REWARD_RULE_ROLES = ["central_committee"] as const;

// ---------- Phase 9 (contract §1) ----------
/** The three technical roles added by phase 9; technical roles never grant operational rights. */
export const PHASE9_TECHNICAL_ROLES = ["security_admin", "ai_admin", "regional_account_admin"] as const;
export const TECHNICAL_ROLES = ["sysadmin", ...PHASE9_TECHNICAL_ROLES] as const;
/** Function families of §1.1 (derived from roles, as the API does). */
export const FUNCTION_ROLES = {
  command: ["central_committee", "local_committee", "field_commander", "governor", "minister"],
  operations: ["operator", "ops_manager"],
  technical: TECHNICAL_ROLES,
  support: [
    "content_editor",
    "org_auditor",
    "medical_coordinator",
    "personnel_officer",
    "maintenance_officer",
    "inspector_general",
    // AU1: the auditor reads through the window the administrator grants, never operates.
    "auditor",
  ],
  /** Phase P4a: team leaders use the staff app only, never the dashboard. */
  field: ["team_leader"],
} as const;
export type StaffFunction = keyof typeof FUNCTION_ROLES;
/** `report.claim`, `report.status`, `report.link` (§1.2). */
export const CLAIM_ROLES = FUNCTION_ROLES.operations;
/** `report.refer` and `report.geo_verify`: national room only. */
export const REFER_ROLES = ["operator", "ops_manager", "central_committee"] as const;
/** `report.referral_decide`: the target regional room. */
export const REFERRAL_DECIDE_ROLES = ["operator", "ops_manager", "local_committee"] as const;
/** `incident.participants`: ops_manager and local_committee of the lead room, ops_manager and central_committee nationally. */
export const PARTICIPANT_ROLES = ["ops_manager", "local_committee", "central_committee"] as const;
/** `incident.lead_transfer` and `incident.command_level`: national only. */
export const LEAD_ROLES = ["ops_manager", "central_committee"] as const;
/** `resource_request.create`: every report read role (lead or participating room, or national). */
export const RESOURCE_REQUEST_ROLES = READ_ROLES;
/** `resource_request.decide`: the owning region; the central committee when the incident is at central level. */
export const RESOURCE_DECIDE_ROLES = ["ops_manager", "local_committee", "central_committee"] as const;
/** `breakglass.request`: the report read roles (never technical roles). */
export const BREAKGLASS_REQUEST_ROLES = READ_ROLES;
/** `audit.read_scoped`: regional ops_manager, local_committee and security_admin. */
export const SCOPED_AUDIT_ROLES = ["ops_manager", "local_committee", "security_admin"] as const;
/** Roles a regional account administrator may grant (§6.2). */
export const REGIONAL_GRANTABLE_ROLES = [
  "operator",
  "ops_manager",
  "field_commander",
  "local_committee",
  "content_editor",
  "medical_coordinator",
  "personnel_officer",
  "maintenance_officer",
  "team_leader",
  "governor",
] as const;
/** Added for a national regional account administrator. */
export const NATIONAL_GRANTABLE_ROLES = [
  ...REGIONAL_GRANTABLE_ROLES,
  "central_committee",
  "org_auditor",
  "minister",
  // Phase I: a national account only.
  "inspector_general",
  // AU1: an auditor account; the window itself is granted on the permissions page.
  "auditor",
] as const;

/** Every role the dashboard knows (shown in the header). */
export const STAFF_ROLES = [
  ...ORG_READ_ROLES,
  "content_editor",
  "medical_coordinator",
  "personnel_officer",
  "maintenance_officer",
  "inspector_general",
  ...TECHNICAL_ROLES,
  "team_leader",
  "governor",
  "minister",
  "auditor",
] as const;
export type StaffRole = (typeof STAFF_ROLES)[number];

export function staffRoles(roles: readonly string[]): StaffRole[] {
  return STAFF_ROLES.filter((r) => roles.includes(r));
}

/** Reads reports, incidents, the live map and the KPIs (the five phase 2 read roles). */
export function hasReadAccess(roles: readonly string[]): boolean {
  return READ_ROLES.some((r) => roles.includes(r));
}

export function canReadOrgs(roles: readonly string[]): boolean {
  return ORG_READ_ROLES.some((r) => roles.includes(r));
}

export function canReviewOrgs(roles: readonly string[]): boolean {
  return ORG_REVIEW_ROLES.some((r) => roles.includes(r));
}

/** May open the dashboard at all: reports, institutions, logistics, content or a phase 9 technical area. */
export function hasDashboardAccess(roles: readonly string[]): boolean {
  return (
    hasReadAccess(roles) ||
    canReadOrgs(roles) ||
    canReadResources(roles) ||
    canUseNotifications(roles) ||
    canOpenCommand(roles) ||
    // The regional medical coordinator reviews doctors only (2026-11-08: was locked out of the dashboard).
    canReviewDoctors(roles) ||
    // Phase H1: the personnel department sees its own space only.
    canManagePersonnel(roles) ||
    // OS3: the maintenance department, its fleet.
    canManageFleet(roles) ||
    // Phase I: the general inspectorate, its inspections.
    canManageInspections(roles) ||
    // AU1: the auditor opens the dashboard on its window only (the API refuses it until the administrator grants it).
    roles.includes("auditor") ||
    PHASE9_TECHNICAL_ROLES.some((r) => roles.includes(r))
  );
}

/** Phase H1: records the staff, their administrative file and their absences. */
export function canManagePersonnel(roles: readonly string[]): boolean {
  return PERSONNEL_ROLES.some((r) => roles.includes(r));
}

/** OS3: the vehicle cards, the workshop and the decommissioning. */
export function canManageFleet(roles: readonly string[]): boolean {
  return FLEET_ROLES.some((r) => roles.includes(r));
}

/** OS3: reads the fleet (the rooms, the committees, the maintenance department). */
export function canReadFleet(roles: readonly string[]): boolean {
  return FLEET_READ_ROLES.some((r) => roles.includes(r));
}

/** OS3: sets the operational state of a vehicle (at its unit, reinforcement, broken). */
export function canSetVehicleState(roles: readonly string[]): boolean {
  return FLEET_STATE_ROLES.some((r) => roles.includes(r));
}

export function canReadCoverage(roles: readonly string[]): boolean {
  return COVERAGE_ROLES.some((r) => roles.includes(r));
}

/** Phase I: the inspector general's page (planning, accounts, reports, disclosure). */
export function canManageInspections(roles: readonly string[]): boolean {
  return INSPECTION_ROLES.some((r) => roles.includes(r));
}

/**
 * The field layers of the interactive map (Yamen 2026-11-13): the places of the inspections for the inspector general,
 * the vehicles' last positions and the PAR teams for the inspector general, the head of the room and the field
 * commander only. The system administrator reveals or hides each one (features `map.inspections`, `map.vehicles`,
 * `map.par`); the API enforces the same rules.
 */
export const FIELD_LAYER_ROLES = ["inspector_general", "ops_manager", "field_commander"] as const;
export function canSeeInspectionSites(roles: readonly string[]): boolean {
  return canManageInspections(roles);
}
export function canSeeFieldUnits(roles: readonly string[]): boolean {
  return FIELD_LAYER_ROLES.some((r) => roles.includes(r));
}
/** The interactive map: the report readers, and the inspector general for the field layers. */
export function canOpenMap(roles: readonly string[]): boolean {
  return hasReadAccess(roles) || canManageInspections(roles);
}

/** Phase I: what an operations room reads of the inspections of the rooms. */
export function canReadInspectionResults(roles: readonly string[]): boolean {
  return INSPECTION_RESULT_ROLES.some((r) => roles.includes(r));
}

/** Phase I: deleting and restoring inspection reports. */
export function canAdministerInspections(roles: readonly string[]): boolean {
  return INSPECTION_ADMIN_ROLES.some((r) => roles.includes(r));
}

/** Phase H1: reads the staff with the kind of their absence, and the general strength. */
export function canReadPersonnel(roles: readonly string[]): boolean {
  return PERSONNEL_READ_ROLES.some((r) => roles.includes(r));
}

export function canChangeStatus(roles: readonly string[]): boolean {
  return STATUS_CHANGE_ROLES.some((r) => roles.includes(r));
}

export function canManageIncidents(roles: readonly string[]): boolean {
  return INCIDENT_WRITE_ROLES.some((r) => roles.includes(r));
}

/** The API refuses settings changes outside national scope, for both roles (`national_scope_required`). */
export function canEditAiSettings(identity: { roles: readonly string[]; national: boolean }): boolean {
  return identity.national && AI_SETTINGS_ROLES.some((r) => identity.roles.includes(r));
}

/** The model cards (L5, design-l5.md §4.1): the national AI administrator and central committee. */
export function canReadModelCards(identity: { roles: readonly string[]; national: boolean }): boolean {
  return canEditAiSettings(identity);
}

/** The training centre (docs/learning.md): the system and AI administrators launch; the central committee reads. */
export const LEARNING_LAUNCH_ROLES = ["sysadmin", "ai_admin"] as const;

export function canOpenLearning(identity: { roles: readonly string[]; national: boolean }): boolean {
  return identity.national && [...LEARNING_LAUNCH_ROLES, "central_committee"].some((r) => identity.roles.includes(r));
}

export function canLaunchTraining(identity: { roles: readonly string[]; national: boolean }): boolean {
  return identity.national && LEARNING_LAUNCH_ROLES.some((r) => identity.roles.includes(r));
}

/** The operator confirms the reading of a closed or rejected report for the training (API: WRITE_ROLES). */
export function canLabelForLearning(roles: readonly string[]): boolean {
  return canChangeStatus(roles);
}

const any = (allowed: readonly string[], roles: readonly string[]) => allowed.some((r) => roles.includes(r));

export function canReadResources(roles: readonly string[]): boolean {
  return any(LOGISTICS_READ_ROLES, roles);
}

export function canManageResources(roles: readonly string[]): boolean {
  return any(LOGISTICS_ROLES, roles);
}

/** Assign resources, update assignments, call volunteers out, add timeline notes. */
export function canDispatch(roles: readonly string[]): boolean {
  return any(INCIDENT_WRITE_ROLES, roles);
}

export function canCloseIncidents(roles: readonly string[]): boolean {
  return any(CLOSE_ROLES, roles);
}

export function canReviewVolunteers(roles: readonly string[]): boolean {
  return any(VOLUNTEER_REVIEW_ROLES, roles);
}

/** Doctors' registrations (phase C1-a): the list shows registration numbers, so only those who decide see it. */
/** The medical committee is appointed by a national system administrator (the API answers 403 otherwise). */
export function canManageMedicalCommittee(identity: { roles: readonly string[]; national: boolean }): boolean {
  return identity.national && identity.roles.includes("sysadmin");
}

export function canReviewDoctors(roles: readonly string[]): boolean {
  return any(DOCTOR_REVIEW_ROLES, roles);
}

export function isCommittee(roles: readonly string[]): boolean {
  return any(COMMITTEE_ROLES, roles);
}

export function canMonitorPerformance(roles: readonly string[]): boolean {
  return any(MONITOR_ROLES, roles);
}

/** Levels the user may set (§1): a local committee only `normal`/`crisis` for its own gouvernorat. */
export function settableLevels(identity: { roles: readonly string[] }): readonly ("normal" | "crisis" | "disaster")[] {
  if (identity.roles.includes("central_committee")) return ["normal", "crisis", "disaster"];
  if (identity.roles.includes("local_committee")) return ["normal", "crisis"];
  return [];
}

/** Directives: issued by both committees, acknowledged by the local committee of a target gouvernorat. */
export function canIssueDirectives(roles: readonly string[]): boolean {
  return isCommittee(roles);
}

export function canAcknowledgeDirectives(roles: readonly string[]): boolean {
  return roles.includes("local_committee");
}

export function canUseNotifications(roles: readonly string[]): boolean {
  return any(NOTIFY_ROLES, roles);
}

export function canDraftMessage(roles: readonly string[], kind: "info" | "alert"): boolean {
  return any(kind === "info" ? INFO_ROLES : NOTIFY_ROLES, roles);
}

export function canPublishMessage(roles: readonly string[], kind: "info" | "alert"): boolean {
  return any(kind === "info" ? INFO_ROLES : ALERT_PUBLISH_ROLES, roles);
}

export function canEditTips(roles: readonly string[]): boolean {
  return any(TIPS_ROLES, roles);
}

/** The weather alert thresholds: the national ones by the central committee or an ops manager of the central room,
 * a gouvernorat's own by its room (the API checks the scope). */
export function canEditWeatherRules(roles: readonly string[]): boolean {
  return any(["ops_manager", "local_committee", "central_committee"], roles);
}

/**
 * Map data layers page (phase B1): the system administrator creates layers; content editors import into the layers
 * opened to them (the API decides per layer). Every staff member sees the layers on the live map.
 */
export const LAYERS_PAGE_ROLES = ["sysadmin", "content_editor"] as const;

export function canOpenLayers(roles: readonly string[]): boolean {
  return any(LAYERS_PAGE_ROLES, roles);
}

/**
 * Coastal safety (phase L1b): every reader of the room sees the beaches of their scope; the operations manager and
 * the committees, with national scope, change the risk rules.
 */
export const COASTAL_ROLES = [...READ_ROLES, "content_editor", "sysadmin"] as const;
export const COASTAL_RULE_ROLES = ["ops_manager", "local_committee", "central_committee"] as const;

export function canOpenCoastal(roles: readonly string[]): boolean {
  return any(COASTAL_ROLES, roles);
}

export function canEditCoastalRules(identity: { roles: readonly string[]; national: boolean }): boolean {
  return identity.national && any(COASTAL_RULE_ROLES, identity.roles);
}

/**
 * Seasonal programmes (phase L2): every reader of the room and the system administrator see them; the national
 * system administrator and operations manager prepare, import, approve and cancel them (the API decides per action).
 */
export const PROGRAMME_ROLES = [...READ_ROLES, "sysadmin"] as const;

export function canOpenProgrammes(roles: readonly string[]): boolean {
  return any(PROGRAMME_ROLES, roles);
}

/** Contact us inbox (phase B1): operations manager, both committees and content editors, in their scope. */
export const CONTACT_ROLES = ["ops_manager", "local_committee", "central_committee", "content_editor"] as const;

export function canHandleContact(roles: readonly string[]): boolean {
  return any(CONTACT_ROLES, roles);
}

/**
 * Missing-person search in the 72-hour location history (phase B2): the operations rooms, and only while the national
 * setting turns the feature on. The API checks the report is theirs and audits every search.
 */
export const LOCATION_HISTORY_ROLES = ["operator", "ops_manager"] as const;

export function canSearchLocationHistory(roles: readonly string[]): boolean {
  return any(LOCATION_HISTORY_ROLES, roles);
}

/** Stop a live stream (`POST /api/v1/staff/streams/{id}/stop`). */
export function canStopStreams(roles: readonly string[]): boolean {
  return any(STREAM_STOP_ROLES, roles);
}

export function canReviewWeatherSuggestions(roles: readonly string[]): boolean {
  return any(WEATHER_SUGGESTION_ROLES, roles);
}

/** OS13: the daily fire readiness level, read by the rooms, the committees and the authorities. */
export const FIRE_READINESS_READ_ROLES = [...READ_ROLES, "governor", "minister", "sysadmin"] as const;
/** Accept, edit or refuse a level: the room head and the committees (central: every gouvernorat). */
export const FIRE_READINESS_DECIDE_ROLES = ["ops_manager", "local_committee", "central_committee"] as const;

export function canReadFireReadiness(roles: readonly string[]): boolean {
  return any(FIRE_READINESS_READ_ROLES, roles);
}

/** OS23: the extra forecasting sources (GloFAS, SPI), read like the fire readiness level; managed by the sysadmin. */
export const FORECAST_SOURCES_READ_ROLES = [
  ...FIRE_READINESS_READ_ROLES,
  ...FIRE_READINESS_DECIDE_ROLES,
] as const;

export function canReadForecastSources(roles: readonly string[]): boolean {
  return any(FORECAST_SOURCES_READ_ROLES, roles);
}

export function canManageForecastSources(roles: readonly string[]): boolean {
  return roles.includes("sysadmin");
}

export function canDecideFireReadiness(roles: readonly string[]): boolean {
  return any(FIRE_READINESS_DECIDE_ROLES, roles);
}

export function canRunForecast(roles: readonly string[]): boolean {
  return any(FORECAST_ROLES, roles);
}

/** Answer queue calls, dial out, link and transfer calls. */
export function canUseTelephony(roles: readonly string[]): boolean {
  return any(TELEPHONY_ROLES, roles);
}

/** Start or join an incident's crisis conference (also loads the softphone). */
export function canJoinConference(roles: readonly string[]): boolean {
  return any(CONFERENCE_ROLES, roles);
}

/** The softphone is loaded for anyone who may call or join a conference. */
export function hasSoftphone(roles: readonly string[]): boolean {
  return canUseTelephony(roles) || canJoinConference(roles);
}

/** Pages a user lands on when the KPIs are not theirs: the first area their roles open. */
export function landingPath(roles: readonly string[]): string {
  if (hasReadAccess(roles)) return "/";
  if (canOpenCommand(roles)) return "/command";
  if (roles.includes("regional_account_admin")) return "/accounts";
  if (roles.includes("security_admin")) return "/break-glass";
  if (roles.includes("ai_admin")) return "/settings/ai";
  if (roles.includes("medical_coordinator")) return "/doctors";
  if (canManagePersonnel(roles)) return "/personnel";
  if (canManageFleet(roles)) return "/fleet";
  if (canManageInspections(roles)) return "/inspections";
  if (canReadOrgs(roles)) return "/orgs";
  if (canUseNotifications(roles)) return "/notifications";
  if (canEditTips(roles)) return "/safety-tips";
  if (canReadResources(roles)) return "/resources";
  // AU1: an auditor account opens on its window.
  if (roles.includes("auditor")) return "/auditor";
  return "/";
}

export function canReadAnalytics(roles: readonly string[]): boolean {
  return any(ANALYTICS_ROLES, roles);
}

export function canCreateReports(roles: readonly string[]): boolean {
  return any(REPORT_CREATE_ROLES, roles);
}

export function canRunScenarios(roles: readonly string[]): boolean {
  return any(SCENARIO_ROLES, roles);
}

export function canManageSchedules(roles: readonly string[]): boolean {
  return any(SCHEDULE_ROLES, roles);
}

export function canReadKnowledge(roles: readonly string[]): boolean {
  return any(KNOWLEDGE_READ_ROLES, roles);
}

export function canAuthorMemory(roles: readonly string[]): boolean {
  return any(MEMORY_AUTHOR_ROLES, roles);
}

export function canReviewMemory(roles: readonly string[]): boolean {
  return any(MEMORY_REVIEW_ROLES, roles);
}

/** The rewards area: the read roles, and system administrators for the rules and settings. */
export function canReadRewards(roles: readonly string[]): boolean {
  return any(REWARDS_READ_ROLES, roles) || roles.includes("sysadmin");
}

/** Badges, nominations, certificates and the leaderboard (gouvernorat scope applied by the API). */
export function canSeeRewardActivity(roles: readonly string[]): boolean {
  return any(REWARDS_READ_ROLES, roles);
}

export function canManageRewards(roles: readonly string[]): boolean {
  return any(REWARDS_MANAGE_ROLES, roles);
}

export function canEditRewardRules(identity: { roles: readonly string[]; national: boolean }): boolean {
  return identity.national && any(REWARD_RULE_ROLES, identity.roles);
}

// ---------- Phase 9 (contract §1.2 action matrix; the UI only hides what the API refuses) ----------

interface Who {
  roles: readonly string[];
  national: boolean;
  gouvernoratCode: number | null;
}

/** Functions of §1.1 derived from the roles (a token may carry roles of two families). */
export function functionsOf(roles: readonly string[]): StaffFunction[] {
  return (Object.keys(FUNCTION_ROLES) as StaffFunction[]).filter((f) => any(FUNCTION_ROLES[f], roles));
}

/** The caller's room: `central` for national scope, `g:<code>` otherwise (null without scope). */
export function roomOf(who: Pick<Who, "national" | "gouvernoratCode">): string | null {
  if (who.national) return "central";
  return who.gouvernoratCode === null ? null : `g:${who.gouvernoratCode}`;
}

/** Gouvernorat code of a `g:<code>` room (null for `central` or no room). */
export function roomGouvernorat(room: string | null | undefined): number | null {
  if (!room?.startsWith("g:")) return null;
  const n = Number.parseInt(room.slice(2), 10);
  return Number.isInteger(n) ? n : null;
}

/**
 * National settings page (§2): the API lets every staff member read it and `editable` decides the form; the menu
 * shows it to the operations and command roles and to the technical roles (not to institution or content roles).
 */
export function canReadPlatformSettings(roles: readonly string[]): boolean {
  return hasReadAccess(roles) || TECHNICAL_ROLES.some((r) => roles.includes(r));
}

/** Claim, release and status changes come from the operations function (§1.2). */
export function canClaimReports(roles: readonly string[]): boolean {
  return any(CLAIM_ROLES, roles);
}

/**
 * Whether the claim button is offered for a report: regional room of the report or a candidate room of a critical
 * geo-pending report; the central room only when the report is late, geo-pending or under central command.
 */
export function mayClaim(
  who: Who,
  report: {
    gouvernorat_code: number | null;
    geo_state?: string;
    geo_candidates?: number[];
    sla_band?: string | null;
    category?: string;
    late?: boolean;
    escalation_state?: string;
  },
  incidentCommandLevel?: string | null,
): boolean {
  if (!canClaimReports(who.roles)) return false;
  const pending = report.geo_state === "pending" || report.geo_state === "contradictory";
  if (who.national) {
    const late = Boolean(report.late) || (report.escalation_state !== undefined && report.escalation_state !== "none");
    return late || pending || incidentCommandLevel === "central";
  }
  if (who.gouvernoratCode === null) return false;
  if (report.gouvernorat_code === who.gouvernoratCode) return true;
  const critical = report.sla_band === "critical" || report.category === "sos";
  return pending && critical && (report.geo_candidates ?? []).includes(who.gouvernoratCode);
}

/** Release a claim: the operations manager of the claiming room, or national operations staff (§4.3). */
export function mayReleaseClaim(who: Who, claimedRoom: string | null | undefined): boolean {
  if (!claimedRoom) return false;
  if (who.national) return canClaimReports(who.roles);
  return who.roles.includes("ops_manager") && roomOf(who) === claimedRoom;
}

/** Late list and geo-verification queue: national read roles (§4.4, §4.5). */
export function canSeeNationalQueues(who: Pick<Who, "roles" | "national">): boolean {
  return who.national && hasReadAccess(who.roles);
}

/** Refer a late report to a region, or verify the location of a pending one: national room only. */
export function canReferReports(who: Pick<Who, "roles" | "national">): boolean {
  return who.national && any(REFER_ROLES, who.roles);
}

export function canGeoVerify(who: Pick<Who, "roles" | "national">): boolean {
  return canReferReports(who);
}

/** Accept or refuse a referral: the target regional room. */
export function mayDecideReferral(who: Who, report: { escalation_state?: string; referred_to?: number | null }): boolean {
  return (
    !who.national &&
    report.escalation_state === "referred" &&
    report.referred_to !== null &&
    report.referred_to !== undefined &&
    report.referred_to === who.gouvernoratCode &&
    any(REFERRAL_DECIDE_ROLES, who.roles)
  );
}

/** Add or remove participating gouvernorats: the lead room (ops_manager, local_committee) or national. */
export function mayManageParticipants(who: Who, leadCode: number | null | undefined): boolean {
  if (who.national) return who.roles.includes("ops_manager") || who.roles.includes("central_committee");
  return (
    (who.roles.includes("ops_manager") || who.roles.includes("local_committee")) &&
    leadCode !== null &&
    leadCode !== undefined &&
    leadCode === who.gouvernoratCode
  );
}

/** Transfer the lead or set the command level: national ops_manager or central_committee. */
export function canDirectIncidents(who: Pick<Who, "roles" | "national">): boolean {
  return who.national && any(LEAD_ROLES, who.roles);
}

/** Request resources from another gouvernorat: lead or participating room, or national. */
export function mayRequestResources(
  who: Who,
  incident: { gouvernorat_code: number | null; lead_gouvernorat_code?: number | null; participating_gouvernorats?: number[] },
): boolean {
  if (who.national) return any(RESOURCE_REQUEST_ROLES, who.roles);
  if (!any(["operator", "ops_manager", "field_commander", "local_committee"], who.roles)) return false;
  const lead = incident.lead_gouvernorat_code ?? incident.gouvernorat_code;
  return who.gouvernoratCode !== null && (lead === who.gouvernoratCode || (incident.participating_gouvernorats ?? []).includes(who.gouvernoratCode));
}

/** Approve or refuse a request: the owning region; nationally the central committee for central-level incidents. */
export function mayDecideResourceRequest(
  who: Who,
  request: { to_gouvernorat_code: number; status: string; incident_command_level?: string | null },
  incidentCommandLevel?: string | null,
): boolean {
  if (request.status !== "pending") return false;
  if (who.national) {
    const level = incidentCommandLevel ?? request.incident_command_level ?? null;
    return who.roles.includes("central_committee") && level === "central";
  }
  return (
    (who.roles.includes("ops_manager") || who.roles.includes("local_committee")) &&
    who.gouvernoratCode === request.to_gouvernorat_code
  );
}

/** Cancel a request: the requesting room. */
export function mayCancelResourceRequest(who: Who, request: { from_room: string; status: string }): boolean {
  return request.status === "pending" && roomOf(who) === request.from_room && any(RESOURCE_REQUEST_ROLES, who.roles);
}

export function canRequestBreakGlass(roles: readonly string[]): boolean {
  return any(BREAKGLASS_REQUEST_ROLES, roles);
}

/** Review break-glass grants and read the raw audit: national security administrators. */
export function canReviewBreakGlass(who: Pick<Who, "roles" | "national">): boolean {
  return who.national && who.roles.includes("security_admin");
}

/** The break-glass page: reviewers, and requesters for their own grants. */
export function canOpenBreakGlass(who: Pick<Who, "roles" | "national">): boolean {
  return canReviewBreakGlass(who) || canRequestBreakGlass(who.roles);
}

/** Scoped, redacted audit view of the caller's gouvernorat (§7.3): regional rooms only. */
export function canReadScopedAudit(who: Pick<Who, "roles" | "national">): boolean {
  return !who.national && any(SCOPED_AUDIT_ROLES, who.roles);
}

/** Accounts page: regional account administrators, and national security administrators for technical roles. */
export function canManageAccounts(who: Pick<Who, "roles" | "national">): boolean {
  return who.roles.includes("regional_account_admin") || (who.national && who.roles.includes("security_admin"));
}

/** Phase P4a: team leaders' phones (list and remote wipe), as the API's `crew-devices` endpoints. */
export const CREW_DEVICE_ROLES = ["regional_account_admin", "security_admin"] as const;
export function canManageCrewDevices(roles: readonly string[]): boolean {
  return any(CREW_DEVICE_ROLES, roles);
}

/** Phase F: the room chief and the regional account administrator add the staff app's agents and their codes. */
export const FIELD_AGENT_MANAGERS = ["ops_manager", "regional_account_admin"] as const;

/** Review point 25: the ops manager registers fixed cameras, those of institutions included (API REGISTER_ROLES). */
export function canRegisterCameras(roles: readonly string[]): boolean {
  return roles.includes("ops_manager");
}
export function canManageFieldAgents(roles: readonly string[]): boolean {
  return any(FIELD_AGENT_MANAGERS, roles);
}

/** Teams on duty page: the report read roles see the shifts, the device administrators the phones too. */
export function canOpenCrew(roles: readonly string[]): boolean {
  return hasReadAccess(roles) || canManageCrewDevices(roles);
}

/** Roles the caller may grant in the accounts page (§6.2); the API refuses others with `role_not_grantable`. */
export function grantableRoles(who: Pick<Who, "roles" | "national">): string[] {
  const out = new Set<string>();
  if (who.roles.includes("regional_account_admin")) {
    for (const r of who.national ? NATIONAL_GRANTABLE_ROLES : REGIONAL_GRANTABLE_ROLES) out.add(r);
  }
  if (who.national && who.roles.includes("security_admin")) for (const r of TECHNICAL_ROLES) out.add(r);
  return STAFF_ROLES.filter((r) => out.has(r));
}

/** Phase P4b: marking a team's backup or danger alert as seen (the room and central command). */
export function canMarkCrewAlerts(roles: readonly string[]): boolean {
  return canDispatch(roles) || roles.includes("central_committee");
}

/** Phase P4b: detailed-report templates are edited and approved by the Office (central command or a national manager). */
export function canEditReportTemplates(identity: { roles: readonly string[]; national: boolean }): boolean {
  return identity.roles.includes("central_committee") || (identity.national && identity.roles.includes("ops_manager"));
}

/**
 * Disaster and crisis axes (phase L3, docs/phase-l/design-l3.md §3). The operations rooms work the axes; the governor
 * and the minister see only the declared axes (never the reports and interventions lists) on the command screen,
 * which the rooms open too. The API decides each action (commander, regional manager, issuer).
 */
export const AXIS_ROLES = ["operator", "ops_manager"] as const;
export const COMMAND_ROLES = ["governor", "minister", "ops_manager"] as const;

/** Address warnings (OS8): every room reads the register and the warnings of its incidents. */
export function canReadAddressWarnings(roles: readonly string[]): boolean {
  return any(READ_ROLES, roles);
}

/** Informing the partner bodies by phone (OS20): every room reads the contact system and the reports' history. */
export function canReadLiaison(roles: readonly string[]): boolean {
  return any(READ_ROLES, roles);
}

/** Crew accountability in danger zones (PAR, OS7, optional module): the rooms and the operations commander. */
export function canReadPar(roles: readonly string[]): boolean {
  return any(READ_ROLES, roles);
}

/** Guided call-taking cards (OS2): the rooms read them, the Office writes, validates and approves them. */
export const CALL_CARD_READ_ROLES = ["operator", "ops_manager", "content_editor", "medical_coordinator"] as const;

export function canReadCallCards(roles: readonly string[]): boolean {
  return any(CALL_CARD_READ_ROLES, roles);
}

/** What the signed-in person may do on a card: every action needs the national scope (the API checks it again). */
export function callCardRights(identity: { roles: readonly string[]; gouvernoratCode: number | null }) {
  const national = identity.gouvernoratCode === null;
  const roles = identity.roles;
  return {
    edit: national && any(["content_editor", "ops_manager"], roles),
    validate: national && any(["medical_coordinator", "content_editor"], roles),
    approve: national && roles.includes("ops_manager"),
  };
}

/** The room agent's guide (OS2): every staff member of the operations rooms, and the Office who writes the cards. */
export function canReadRoomGuide(roles: readonly string[]): boolean {
  return any(CALL_CARD_READ_ROLES, roles);
}

/** The rooms write down the reports that come by telephone, radio or in person (phase N, API: RoomAgent). */
export function canEnterReports(roles: readonly string[]): boolean {
  return roles.includes("operator") || roles.includes("ops_manager");
}

/** The disaster view (phase N): the rooms, the governor and the minister, and both committees. */
export const DISASTER_ROLES = ["operator", "ops_manager", "governor", "minister", ...COMMITTEE_ROLES] as const;

export function canOpenDisasters(roles: readonly string[]): boolean {
  return any(DISASTER_ROLES, roles);
}

export function canOpenAxes(roles: readonly string[]): boolean {
  return any(AXIS_ROLES, roles);
}

export function canOpenCommand(roles: readonly string[]): boolean {
  return any(COMMAND_ROLES, roles);
}

/** Issues recommendations and decisions: a governor (their gouvernorat) or the minister. */
export function isIssuer(roles: readonly string[]): boolean {
  return roles.includes("governor") || roles.includes("minister");
}

/**
 * Register of plans, decisions and instructions (phase L3b, docs/phase-l/design-l3b.md §3). Every staff member who works
 * with the documents reads them (the API applies the scope and the access level); the national and regional managers
 * and committees record them, the governor and the minister through their signed decisions only.
 */
export const REGISTER_READERS = [
  "operator",
  "ops_manager",
  "field_commander",
  "local_committee",
  "central_committee",
  "content_editor",
  "sysadmin",
  "governor",
  "minister",
] as const;

export function canOpenRegister(roles: readonly string[]): boolean {
  return any(REGISTER_READERS, roles);
}

/**
 * Resources register (phase R1, docs/phase-r/design-resources.md §2.5): the rooms, committees and the system
 * administrator open the lists; the governor and the minister see the counts only.
 */
export const INVENTORY_LIST_ROLES = [...READ_ROLES, "sysadmin"] as const;
export const INVENTORY_ROLES = [...INVENTORY_LIST_ROLES, "governor", "minister"] as const;

export function canOpenInventory(roles: readonly string[]): boolean {
  return any(INVENTORY_ROLES, roles);
}

export function canListInventory(roles: readonly string[]): boolean {
  return any(INVENTORY_LIST_ROLES, roles);
}

/**
 * Daily, weekly and monthly programmes (phase PL2, docs/phase-pl/design-plans.md §3.6): the rooms and committees read
 * the programmes; the governor and the minister see the progress only (the activities name the people in charge).
 */
export const WORK_PROGRAMME_ROLES = [...READ_ROLES, "governor", "minister"] as const;

export function canOpenSchedule(roles: readonly string[]): boolean {
  return any(WORK_PROGRAMME_ROLES, roles);
}

/** The permissions page (L4 §8): the system administrator with a national scope grants and hides every feature. */
export function canManagePermissions(who: Pick<Who, "roles" | "national">): boolean {
  return who.national && who.roles.includes("sysadmin");
}

/**
 * The decision window opened in full (L4 §3.5): the central room (a national operator or ops manager) and the ops
 * manager of a gouvernorat. The minister, governors and committees open it through a delegation only (§5).
 */
export function canOpenWindowFull(who: Pick<Who, "roles" | "national">): boolean {
  if (who.national) return who.roles.includes("operator") || who.roles.includes("ops_manager");
  return who.roles.includes("ops_manager");
}

// ---------- Phase L5b: sensors of the local network ----------
/** Rooms see their gouvernorat's sensors (the central room all); the operations manager registers them. */
export function canOpenSensors(roles: readonly string[]): boolean {
  return hasReadAccess(roles);
}

export function canManageSensors(roles: readonly string[]): boolean {
  return roles.includes("ops_manager");
}

/** The watch towers follow the same rule: every room reads its own, the operations manager registers them. */
export const canOpenTowers = canOpenSensors;
export const canManageTowers = canManageSensors;

/** Drones too (read only, design-l5 §3.3): every room sees its own; the operations manager registers them and draws
 * the zones; an agent of the room acknowledges an alert. */
export const canOpenDrones = canOpenSensors;
export const canManageDrones = canManageSensors;
export function canAcknowledgeDroneAlerts(roles: readonly string[]): boolean {
  return ["operator", "ops_manager", "field_commander"].some((r) => roles.includes(r));
}

// ---------- Phase S: SNACR, the risk analysis and coverage plan (docs/phase-s/design-s.md) ----------
/** Who reads the analysis: the operations manager, both committees, the governor and the minister, in their scope. */
export const SNACR_ROLES = ["ops_manager", ...COMMITTEE_ROLES, "governor", "minister"] as const;
/** Who drafts and approves a plan: the committees, the governor and the minister. */
export const SNACR_PLANNERS = [...COMMITTEE_ROLES, "governor", "minister"] as const;

export function canOpenSnacr(roles: readonly string[]): boolean {
  return any(SNACR_ROLES, roles);
}

export function canPlanSnacr(roles: readonly string[]): boolean {
  return any(SNACR_PLANNERS, roles);
}

/** OS17: the large screens of the centres: the room reads them, sets them and writes their lines; a manager pairs. */
export const SCREEN_READ_ROLES = ["operator", "ops_manager", "field_commander", "sysadmin"] as const;
export const SCREEN_MANAGE_ROLES = ["ops_manager", "field_commander", "sysadmin"] as const;

/** OS11: the Traccar devices tab of the fleet (the link's health, the devices of the gouvernorat). */
export const TRACKING_READ_ROLES = ["sysadmin", "maintenance_officer", "ops_manager", "inspector_general"] as const;
export function canReadTracking(roles: readonly string[]): boolean {
  return TRACKING_READ_ROLES.some((r) => roles.includes(r));
}
/** OS11 package B: the odometer, the oil, the fuel vouchers and the costs (each directorate its own vehicles). */
export const UPKEEP_READ_ROLES = ["sysadmin", "maintenance_officer", "ops_manager", "operator", "inspector_general"] as const;
export function canReadUpkeep(roles: readonly string[]): boolean {
  return UPKEEP_READ_ROLES.some((r) => roles.includes(r));
}
/** OS11: the vehicle card opened from the vehicles layer (the roles of the layer, and the rooms and maintenance). */
export const VEHICLE_CARD_ROLES = ["inspector_general", "ops_manager", "field_commander", "operator", "maintenance_officer"] as const;
export function canOpenVehicleCard(roles: readonly string[]): boolean {
  return VEHICLE_CARD_ROLES.some((r) => roles.includes(r));
}

export function canReadScreens(roles: readonly string[]): boolean {
  return SCREEN_READ_ROLES.some((r) => roles.includes(r));
}

export function canManageScreens(roles: readonly string[]): boolean {
  return SCREEN_MANAGE_ROLES.some((r) => roles.includes(r));
}
