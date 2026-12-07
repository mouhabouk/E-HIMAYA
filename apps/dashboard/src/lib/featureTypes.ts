/** Types of the administrator's permissions API (L4, docs/phase-l/design-l4.md §8). */

/** «idea» (2026-11-16): an axis of the system (services/api/app/modules/features/ideas.py). */
export type FeatureKind = "page" | "tab" | "button" | "system" | "idea" | "column" | "card" | "item";
/** The finer elements of a page (2026-11-17): a table column, a dashboard card, a list item. */
export const FINE_KINDS: readonly FeatureKind[] = ["column", "card", "item"];
/** «suspend» (2026-11-13): a whole system closed for a while, with a message shown in its place. */
export type Effect = "grant" | "hide" | "suspend";
/** «centre», «team», «list» (2026-11-17): a group of agents; the target is the group's id. */
export type TargetKind = "user" | "role" | "everyone" | "centre" | "team" | "list";
export type AudienceKind = "centre" | "team" | "list";

export interface Feature {
  key: string;
  kind: FeatureKind;
  names: { ar: string; fr: string; en: string };
  parent: string | null;
  group: string | null;
  nav: string | null;
  flags: string[];
  roles: string[];
  act_as: string | null;
  grantable: boolean;
  routes: string[];
  /** A finer element: the field it shows or the item's value, the list of an item. */
  value?: string | null;
  list_key?: string | null;
  within?: string | null;
}

export interface MyFeatures {
  granted: string[];
  hidden: string[];
  /** Absent from an older API answer. */
  lent?: Record<string, string>;
  /** Phase 5: the system administrator's message for the dashboard. */
  announcement?: Announcement | null;
  /** The systems suspended for the caller, with the administrator's message (absent from an older API answer). */
  suspended?: Record<string, SystemMessage>;
  /** Minutes without activity before the dashboard signs the member out (absent from an older API answer). */
  idle_minutes?: number;
}

export interface SystemMessage {
  ar: string;
  fr: string;
  en: string;
}

/** The system administrator's message (phase 5), shown at once. */
export interface Announcement {
  tone: "info" | "warn";
  ar: string;
  fr: string;
  en: string;
}

export interface FeatureRule {
  id: string;
  feature_key: string;
  effect: Effect;
  target_kind: TargetKind;
  target: string;
  target_name: string | null;
  gouvernorat_code: number | null;
  reason: string;
  starts_at: string | null;
  ends_at: string | null;
  created_by_name: string | null;
  created_at: string;
  revoked_at: string | null;
  revoked_by_name: string | null;
  revoke_reason: string | null;
  message?: SystemMessage | null;
  state: "active" | "scheduled" | "ended" | "revoked";
}

export interface FeatureRuleIn {
  feature_key: string;
  effect: Effect;
  target_kind: TargetKind;
  target: string;
  target_name?: string | null;
  gouvernorat_code?: number | null;
  reason: string;
  starts_at?: string | null;
  ends_at?: string | null;
  /** A «suspend» rule's message to the users of the system. */
  message?: SystemMessage | null;
}

/** One of the 20 systems of the menu, its pages and the rules set on it as a whole (2026-11-13). */
export interface FeatureSystem {
  key: string;
  number: number;
  block: string;
  names: { ar: string; fr: string; en: string };
  pages: { key: string; kind: "page" | "tab"; names: { ar: string; fr: string; en: string }; nav: string | null; flags: string[] }[];
  planned: string[];
  rules: FeatureRule[];
}

export interface SystemGrantIn {
  mode: "read" | "write";
  target_kind: "user" | "role";
  target: string;
  target_name?: string | null;
  gouvernorat_code?: number | null;
  reason: string;
  starts_at?: string | null;
  ends_at?: string | null;
}

export interface SystemGrantOut {
  id: string;
  features: string[];
  skipped?: { feature_key: string; reason: string }[];
}

export interface PreviewRow {
  key: string;
  default: boolean;
  hidden: boolean;
  granted: boolean;
  refused: string | null;
  open: boolean;
}

type Names = { ar: string; fr: string; en: string };

/** An axis of the system (2026-11-16): what it holds and stops, and its state for the administrator. */
export interface Idea {
  key: string;
  /** ``idea.<key>``: the feature key of its rules. */
  feature_key: string;
  names: Names;
  group: string;
  codes: string[];
  parts: { key: string; kind: "page" | "tab" | "button"; group: string | null; names: Names }[];
  loops: string[];
  layers: string[];
  also: Names[];
  state: "shown" | "hidden" | "off";
  rule_ids: string[];
}

export interface Ideas {
  ideas: Idea[];
  core_codes: { key: string; reason: string }[];
  core_pages: { key: string; reason: string }[];
  core_loops: { key: string; reason: string }[];
}

/** A group of agents a rule reaches (2026-11-17). */
export interface AudienceMember {
  subject: string;
  name: string | null;
}

export interface Audience {
  id: string;
  kind: AudienceKind;
  name: string;
  description: string | null;
  gouvernorat_code: number | null;
  unit_id: string | null;
  unit_name: string | null;
  team_label: string | null;
  members: AudienceMember[];
  /** The field agents a team takes in by its shift label. */
  roster_count: number;
  rules: number;
  archived: boolean;
  created_by_name: string | null;
  updated_at: string;
}

export interface AudienceIn {
  kind: AudienceKind;
  name: string;
  description?: string | null;
  gouvernorat_code?: number | null;
  unit_id?: string | null;
  team_label?: string | null;
  members: AudienceMember[];
  archived?: boolean;
}

export type WhyCause = "safety" | "admin_keeps" | "stopped" | "rule" | "dormant" | "default" | "not_held" | "ceiling";

/** Why an element shows or not: the deciding rule, its step of the ladder and where it sits. */
export interface Why {
  key: string;
  visible: boolean;
  cause: WhyCause;
  on: string | null;
  rule_id: string | null;
  level: string | null;
  effect: string | null;
  conflict: boolean;
}

export interface WhoRow {
  kind: "role" | "centre" | "team" | "list" | "user";
  target: string;
  name: string | null;
  gouvernorat_code: number | null;
  count: number | null;
  why: Why;
}

export interface WhoOut {
  key: string;
  rows: WhoRow[];
}

export interface SeesRow extends Why {
  by_role: boolean;
  differs: boolean;
}
