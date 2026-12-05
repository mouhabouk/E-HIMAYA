/** Types mirroring docs/api/phase-4-contract.md (institutions) and phase-2-contract.md (reports, consents). */

import type { KindFieldValue } from "./kindFields";

export const REPORT_STATUSES = ["received", "in_progress", "intervened", "ongoing", "closed", "rejected"] as const;
export type ReportStatus = (typeof REPORT_STATUSES)[number];

export const CATEGORIES = [
  "sos",
  "fire",
  "flood",
  "traffic_accident",
  "drowning",
  "landslide",
  "chemical_leak",
  "medical",
  "other",
  // Report 16 (ز1): the crisis kind's own category.
  "earthquake",
] as const;
export type Category = (typeof CATEGORIES)[number];

export const TEXT_LANGS = ["ar", "fr", "en"] as const;
export type TextLang = (typeof TEXT_LANGS)[number];

export interface GeoPoint {
  lat: number;
  lon: number;
}

// ---------------------------------------------------------------- institutions (§1)

export const ORG_STATUSES = ["pending_review", "active", "rejected", "suspended"] as const;
export type OrgStatus = (typeof ORG_STATUSES)[number];

export const ORG_KINDS = [
  "health",
  "industrial",
  "energy",
  "tourism",
  "education",
  "social_care",
  "public_admin",
  "culture_sport",
  "commercial",
  "transport",
  "religious",
  "other",
] as const;
export type OrgKind = (typeof ORG_KINDS)[number];

export const ORG_ROLES = ["admin", "editor", "member"] as const;
export type OrgRole = (typeof ORG_ROLES)[number];

export const IDENTIFIER_TYPES = ["mf", "rne"] as const;
export type IdentifierType = (typeof IDENTIFIER_TYPES)[number];

export const FAMILIES = ["high_rise", "industrial", "erp", "workplace"] as const;
export type Family = (typeof FAMILIES)[number];

export const REQUIREMENTS = [
  "safety_file",
  "safety_plan",
  "safety_team",
  "training",
  "hazmat_sds",
  "equipment",
  "evacuation_points",
] as const;
export type Requirement = (typeof REQUIREMENTS)[number];

/** Alert kinds: the two of the contract's example plus the "soon" variants of the same rules (§3, §4). */
export const ALERT_KINDS = [
  "training_expired",
  "training_expiring",
  "maintenance_overdue",
  "maintenance_due_soon",
  // Phase P3a: the current certificate.
  "certificate_expiring",
  "certificate_expired",
  "certificate_needs_update",
  // Phase P3b: a visit to come, reservations' deadlines, the prevention certificate.
  "visit_scheduled",
  "reservation_due_soon",
  "reservation_overdue",
  "prevention_expiring",
  "prevention_expired",
] as const;
export type AlertKind = (typeof ALERT_KINDS)[number];

export interface Classification {
  family: Family;
  category: number | null;
  high_rise: boolean;
  required: string[];
  provisional: boolean;
}

export interface Alert {
  kind: string;
  ref: string | null;
  since: string | null;
}

export interface Person {
  full_name: string;
  phone: string;
  email: string | null;
}

/** Editable card fields (body of POST /orgs and, with `version`, PUT /orgs/{id}). */
export interface OrgCard {
  name: string;
  kind: OrgKind;
  identifier_type: IdentifierType;
  identifier: string;
  activity_sector: string | null;
  activity_type: string | null;
  capacity: number | null;
  floors: number | null;
  height_m: number | null;
  receives_public: boolean;
  address: string;
  location: GeoPoint;
  manager: Person;
  contact_email: string | null;
  contact_phone: string | null;
  /** P2a: answers to the fields of the kind (lib/kindFields.ts); the server drops other kinds' keys. */
  kind_fields?: Record<string, KindFieldValue | null>;
}

export interface Organization extends OrgCard {
  id: string;
  status: OrgStatus;
  version: number;
  gouvernorat_code: number | null;
  delegation_id: number | null;
  classification: Classification;
  completeness: { ok: boolean; missing: string[] };
  alerts: Alert[];
  my_role: OrgRole;
  review: { reason: string | null; at: string | null };
  created_at: string;
  updated_at: string;
  /** P2a: share of the safety requirements met, in percent. */
  readiness?: number;
  kind_review?: boolean;
}

export interface MyOrg {
  id: string;
  name: string;
  kind: OrgKind;
  status: OrgStatus;
  my_role: OrgRole;
  alerts_count: number;
}

// ---------------------------------------------------------------- members (§2)

export interface Member {
  user_id: string;
  display_name: string | null;
  email: string | null;
  role: OrgRole;
  /** The head of the safety team: alerted first when a camera of the institution sees a fire (60 s, then the owner). */
  safety_officer?: boolean;
  joined_at: string;
}

export interface Invitation {
  id: string;
  email: string;
  role: OrgRole;
  expires_at: string;
}

export interface CreatedInvitation extends Invitation {
  token: string;
  accept_url: string;
}

export interface InvitationPreview {
  org_name: string;
  role: OrgRole;
  email: string;
  expires_at: string;
}

// ---------------------------------------------------------------- registers (§3, §4, §5)

export const TEAM_ROLES = ["representative", "member"] as const;
export type TeamRole = (typeof TEAM_ROLES)[number];
export const TRAINING_STATUSES = ["valid", "expiring", "expired", "unknown"] as const;
export type TrainingStatus = (typeof TRAINING_STATUSES)[number];

export interface TeamMemberInput {
  full_name: string;
  team_role: TeamRole;
  position: string | null;
  phone: string | null;
  email: string | null;
  last_training_on: string | null;
  training_valid_months: number;
}

export interface TeamMember extends TeamMemberInput {
  id: string;
  training_status: TrainingStatus;
  training_expires_on: string | null;
}

export const HAZMAT_UNITS = ["kg", "t", "l", "m3"] as const;
export type HazmatUnit = (typeof HAZMAT_UNITS)[number];

export interface HazmatInput {
  name: string;
  un_number: string | null;
  hazard_class: string | null;
  quantity: number;
  unit: HazmatUnit;
  storage_location: string | null;
  sds_document_id: string | null;
}

export interface Hazmat extends HazmatInput {
  id: string;
}

export const EQUIPMENT_KINDS = [
  "extinguisher",
  "fire_hose_reel",
  "sprinkler",
  "smoke_detector",
  "alarm_panel",
  "emergency_lighting",
  "fire_door",
  "other",
] as const;
export type EquipmentKind = (typeof EQUIPMENT_KINDS)[number];
export const MAINTENANCE_STATUSES = ["ok", "due_soon", "overdue", "unknown"] as const;
export type MaintenanceStatus = (typeof MAINTENANCE_STATUSES)[number];

export interface EquipmentInput {
  kind: EquipmentKind;
  count: number;
  location: string | null;
  last_maintenance_on: string | null;
  maintenance_interval_months: number;
}

export interface Equipment extends EquipmentInput {
  id: string;
  maintenance_status: MaintenanceStatus;
  next_maintenance_on: string | null;
}

export const FEATURE_KINDS = ["evacuation_point", "water_point", "alarm"] as const;
export type FeatureKind = (typeof FEATURE_KINDS)[number];

export interface MapFeatureInput {
  kind: FeatureKind;
  label: string;
  location: GeoPoint;
}

export interface MapFeature extends MapFeatureInput {
  id: string;
}

// ---------------------------------------------------------------- documents (§6)

export const DOCUMENT_KINDS = ["safety_file", "safety_plan", "sds", "other"] as const;
export type DocumentKind = (typeof DOCUMENT_KINDS)[number];
export const VERSION_STATUSES = ["uploading", "verifying", "stored", "rejected"] as const;
export type VersionStatus = (typeof VERSION_STATUSES)[number];

export interface DocumentVersion {
  version: number;
  filename: string;
  content_type: string;
  bytes: number | null;
  sha256: string;
  status: VersionStatus;
  uploaded_at: string;
  uploaded_by: string | null;
  note: string | null;
}

export interface OrgDocument {
  id: string;
  kind: DocumentKind;
  title: string;
  current_version: DocumentVersion | null;
  versions_count: number;
}

// ---------------------------------------------------------------- certificates (§7)

export const CERTIFICATE_STATUSES = ["draft", "submitted", "approved", "rejected", "revoked"] as const;
export type CertificateStatus = (typeof CERTIFICATE_STATUSES)[number];

export interface Certificate {
  id: string;
  code: string;
  /** Phase P3b: the safety self-assessment, or the prevention certificate issued after a visit. */
  kind?: "safety" | "prevention";
  status: CertificateStatus;
  superseded: boolean;
  created_at: string;
  submitted_at: string | null;
  reviewed_at: string | null;
  review_reason: string | null;
  valid_until: string | null;
  fingerprint: string;
  pdf_sha256: string | null;
  verify_url: string;
  /** Phase P3a, on the current approved certificate only (null otherwise): substantive changes since approval. */
  needs_update?: boolean | null;
  changes?: CertificateChange[];
  stamps?: CertificateStamp[];
}

/** The sections compared with the approved certificate (docs/phase-p3/design-certificates.md §3.4). */
export const CHANGE_SECTIONS = [
  "identity",
  "building",
  "classification",
  "hazmat",
  "documents",
  "safety_team",
  "evacuation",
] as const;
export type ChangeSection = (typeof CHANGE_SECTIONS)[number];

export interface CertificateChange {
  section: ChangeSection;
  field: string;
  certified: unknown;
  current: unknown;
}

/** A stamp put by hand on the paper certificate at a regional administration (phase P3a §3.2). */
export interface CertificateStamp {
  id: string;
  place: string;
  gouvernorat_code: number | null;
  stamped_on: string;
  note: string | null;
  stamped_by_name: string | null;
  recorded_at: string;
  has_photo: boolean;
  changes: CertificateChange[];
}

/** A live location link (phase B2), public: no name or account, only the points kept for the share. */
export interface LivePoint {
  lat: number;
  lon: number;
  accuracy_m: number | null;
  at: string;
}

export interface LiveView {
  active: boolean;
  points: LivePoint[];
  battery: number | null;
  updated_at: string | null;
  expires_at: string;
  stopped_at: string | null;
}

/** A reward certificate's public view (self-audit item 7: the same verification page reads both kinds). */
export interface PublicRewardCertificate {
  code: string;
  valid: boolean;
  initials: string;
  distinction: string;
  distinction_label: Record<string, string>;
  date: string;
}

export interface PublicCertificate {
  code: string;
  status: CertificateStatus;
  valid: boolean;
  superseded: boolean;
  org_name: string;
  org_kind: OrgKind;
  gouvernorat_code: number | null;
  classification: { family: Family; category: number | null };
  issued_at: string | null;
  valid_until: string | null;
  fingerprint: string;
  pdf_sha256: string | null;
  signature_valid: boolean | null;
  /** Phase 10 §4.1: the signing key, and the revocation by an auditor (its reason is never public). */
  key_id?: string | null;
  revoked?: boolean;
  revoked_at?: string | null;
  /** Phase P3a: where and when the paper certificate was stamped (never by whom). */
  stamps?: { place: string; stamped_on: string }[];
  /** Phase P3b: a prevention certificate, granted with reservations or not (their text is not public). */
  kind?: "safety" | "prevention";
  with_reservations?: boolean;
}

// ---------------------------------------------------------------- prevention visits (phase P3b)

export const VISIT_STATUSES = ["requested", "scheduled", "inspected", "decided", "cancelled"] as const;
export type VisitStatus = (typeof VISIT_STATUSES)[number];
export type VisitDecision = "approved" | "approved_with_reservations" | "refused";
export type InspectionResult = "conform" | "nonconform" | "not_checked";
export type ReservationState = "open" | "responded" | "overdue" | "lifted";

export interface InspectionItem {
  key: string;
  section: string;
  declared: unknown;
  result: InspectionResult;
  observed: string | null;
  note: string | null;
}

export interface ComparisonReport {
  items: InspectionItem[];
  conform: number;
  nonconform: number;
  not_checked: number;
  missing: string[];
  changes: CertificateChange[];
  suggested: "approved" | "approved_with_reservations";
}

export interface Reservation {
  id: string;
  visit_id: string;
  item_key: string | null;
  text: string;
  due_on: string;
  state: ReservationState;
  response_note: string | null;
  responded_by_name: string | null;
  responded_at: string | null;
  lifted_by_name: string | null;
  lift_note: string | null;
  lifted_at: string | null;
}

export interface Visit {
  id: string;
  org_id: string;
  origin: "request" | "scheduled";
  status: VisitStatus;
  request_note: string | null;
  requested_by_name: string | null;
  requested_at: string | null;
  scheduled_on: string | null;
  inspector_name: string | null;
  inspected_on: string | null;
  attendees: string | null;
  comparison: ComparisonReport | null;
  decision: VisitDecision | null;
  decision_reason: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  certificate: Certificate | null;
  reservations: Reservation[];
  has_report: boolean;
  cancel_reason: string | null;
  cancelled_at: string | null;
  created_at: string;
}

export interface AnnualReport {
  year: number;
  org_id: string;
  org_name: string;
  generated_on: string;
  drills: OrgActivity[];
  events: OrgActivity[];
  participants: number;
  maintenance: number;
  training: { valid: number; expiring: number; expired: number; unknown: number };
  visits: Visit[];
  reservations: { opened: number; lifted: number; open: number; overdue: number };
  certificates: Certificate[];
  stamps: number;
  reports: number;
}

// ---------------------------------------------------------------- reports (§8, phase 2 §3)

export interface OrgReport {
  id: string;
  tracking_code: string;
  category: Category;
  status: ReportStatus;
  text: string | null;
  received_at: string;
  updated_at: string;
  reporter_display_name: string | null;
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

export interface NewReport {
  client_uuid: string;
  category: Category;
  text: string | null;
  lang: TextLang;
  location: GeoPoint & { accuracy_m?: number | null };
  created_at: string;
  organization_id: string;
}

export interface Report {
  id: string;
  tracking_code: string;
  client_uuid: string;
  category: Category;
  status: ReportStatus;
  received_at: string;
  organization: { id: string; name: string } | null;
}

export interface Gouvernorat {
  code: number;
  name_ar: string;
  name_fr: string;
}

export function isOneOf<T extends string>(list: readonly T[], v: unknown): v is T {
  return typeof v === "string" && (list as readonly string[]).includes(v);
}

// ---------- Phase P2b: Office messages, drills and events ----------

/** An Office message addressed to the institution, with its read acknowledgement. */
export interface OrgMessage {
  id: string;
  /** Report 18 (م3): a geographic alert whose area holds the institution, beside the Office messages. */
  kind?: "info" | "alert";
  severity?: "extreme" | "high" | "medium" | "low" | null;
  hazard?: string | null;
  instruction?: Partial<Record<TextLang, string>>;
  topic: string | null;
  title: Partial<Record<TextLang, string>>;
  body: Partial<Record<TextLang, string>>;
  published_at: string;
  ack_required: boolean;
  acked_at: string | null;
  acked_by: string | null;
}

export const ACTIVITY_KINDS = ["drill", "event"] as const;
export type ActivityKind = (typeof ACTIVITY_KINDS)[number];

export interface ActivityInput {
  kind: ActivityKind;
  title: string;
  starts_on: string;
  ends_on: string | null;
  participants: number | null;
  notes: string | null;
}

/** A drill held or a public event declared by the institution. */
export interface OrgActivity extends ActivityInput {
  id: string;
  created_by: string | null;
  created_at: string;
}

// ---------------------------------------------------------------- OS5: kinds, health accounts, hospitals

export interface KindItem {
  kind: OrgKind;
  shown: boolean;
  sort: number;
  label_ar: string | null;
  label_fr: string | null;
  label_en: string | null;
  icon: string | null;
  orgs: number;
}

export interface KindMenu {
  shown: boolean;
  kinds: KindItem[];
}

export interface KindCheck {
  allowed: boolean;
  kinds: OrgKind[];
  reason: "ok" | "kind_crossing" | "kind_hidden" | "no_institution";
}

export interface HospitalAccountRequest {
  id: string;
  full_name: string;
  phone: string | null;
  title: string;
  org_id: string | null;
  org_name: string | null;
  source: "app" | "portal";
  status: "pending" | "active" | "refused" | "suspended";
  role: OrgRole | null;
  can_card: boolean;
  can_capacity: boolean;
  can_delete: boolean;
  reason: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface HospitalAccountInput {
  full_name: string;
  phone: string;
  title: string;
  org_name?: string;
  org_id?: string;
  source: "portal";
}

export interface MyHospitalAccount {
  kinds: OrgKind[];
  requests: HospitalAccountRequest[];
}

export interface BedType {
  key: string;
  name_ar: string;
  name_fr: string | null;
  name_en: string | null;
  family: "base" | "epidemic" | "added";
  sort: number;
}

export interface Specialty {
  id: string;
  name: string;
  hospitals: number;
}

export interface BasePlace {
  feature_id: string;
  name: string;
  layer: string;
  lat: number;
  lon: number;
  gouvernorat_code: number | null;
  phone: string | null;
  claimed: boolean;
  simulated: boolean;
}

export type ErStatus = "normal" | "saturated" | "closed";

export interface LiveStatus {
  er_status: ErStatus;
  beds_free: Record<string, number>;
  note: string | null;
  at: string;
  by_name: string | null;
  stale: boolean;
  oxygen_stock_l: number | null;
  oxygen_daily_l: number | null;
  oxygen_days: number | null;
  admissions: number | null;
  discharges: number | null;
  transfers: number | null;
  staff_absent: number | null;
  occupancy: number | null;
}

export const HOSPITAL_CATEGORIES = ["university", "regional", "district", "local", "private", "military", "other"] as const;
export type HospitalCategory = (typeof HOSPITAL_CATEGORIES)[number];

export interface Hospital {
  id: string;
  feature_id: string;
  org_id: string;
  name: string;
  category: HospitalCategory;
  gouvernorat_code: number | null;
  lat: number;
  lon: number;
  reception_phone: string | null;
  er_phone: string | null;
  beds_total: Record<string, number>;
  specialties: { id: string; name: string }[];
  er_entrance: GeoPoint | null;
  version: number;
  archived: boolean;
  archive_reason: string | null;
  updated_by_name: string | null;
  updated_at: string;
  complete: number;
  simulated: boolean;
  activation_id: string | null;
  health: boolean;
  live: LiveStatus | null;
  open_proposals: number;
}

export interface HospitalCardInput {
  version: number;
  category: HospitalCategory;
  reception_phone: string | null;
  er_phone: string | null;
  beds_total: Record<string, number>;
  specialties: string[];
  er_entrance: GeoPoint | null;
}

export interface CapacityInput {
  er_status: ErStatus;
  beds_free: Record<string, number>;
  note?: string;
  oxygen_stock_l?: number;
  oxygen_daily_l?: number;
  admissions?: number;
  discharges?: number;
  transfers?: number;
  staff_absent?: number;
}

export interface IncomingCasualty {
  triage: "red" | "yellow" | "green" | "black";
  age_band: string;
  sex: "female" | "male" | "unknown";
  at: string;
}

export interface Capacity {
  hospital: Hospital;
  open: boolean;
  health: boolean;
  axis_id: string | null;
  axis_number: string | null;
  axis_name: string | null;
  history: LiveStatus[];
  next_entry_at: string | null;
  /** Report 16 (ز2): the casualties the crews recorded as taken here in the last hours, without names. */
  incoming?: IncomingCasualty[];
}

export interface HospitalProposal {
  id: string;
  kind: "new" | "location" | "delete" | "card";
  hospital_id: string | null;
  hospital_name: string | null;
  name: string | null;
  lat: number | null;
  lon: number | null;
  note: string | null;
  status: "open" | "accepted" | "refused";
  created_at: string;
}

export interface MapHospital {
  id: string;
  feature_id: string;
  name: string;
  lat: number;
  lon: number;
  gouvernorat_code: number | null;
  category: HospitalCategory;
  er_phone: string | null;
  beds_total: Record<string, number>;
  complete: number;
  er_status: ErStatus | null;
  beds_free: Record<string, number>;
  stale: boolean;
  at: string | null;
  in_axis: boolean;
  simulated: boolean;
}

export interface NominalEntry {
  name: string;
  title: string;
  phone: string | null;
  account: "active" | "pending" | "none" | "suspended";
}

export interface NominalList {
  id: string;
  director_name: string;
  sent_on: string;
  source: "portal" | "dashboard";
  created_at: string;
  entries: NominalEntry[];
}

export interface NominalListInput {
  director_name: string;
  sent_on: string;
  entries: { name: string; title: string; phone: string }[];
}

export type TransportKind = "patient_transfer" | "oxygen_escort" | "disinfection" | "other";
