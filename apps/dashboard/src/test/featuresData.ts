import type { Audience, Feature, FeatureRule, Ideas, MyFeatures, PreviewRow, SeesRow, WhoRow } from "../lib/featureTypes";

/**
 * A simulated part of the permissions catalogue and two rules ([SIM], phase L4 §8): the data of the unit tests, the
 * accessibility check and the screenshots. No test runner import here, so Playwright loads it too.
 */
const f = (over: Partial<Feature> & Pick<Feature, "key" | "kind" | "names">): Feature => ({
  parent: null,
  group: null,
  nav: null,
  flags: [],
  roles: ["operator", "ops_manager"],
  act_as: "operator",
  grantable: true,
  routes: [],
  ...over,
});

export const FEATURES: Feature[] = [
  f({ key: "schedule", kind: "page", group: "opscentres", nav: "/schedule", names: { ar: "البرمجة", fr: "Programme", en: "Programme" } }),
  f({
    key: "schedule.progress",
    kind: "tab",
    parent: "schedule",
    names: { ar: "نسبة الإنجاز", fr: "Taux de réalisation", en: "Completion" },
  }),
  f({
    key: "schedule.approve",
    kind: "button",
    parent: "schedule",
    act_as: "ops_manager",
    roles: ["ops_manager"],
    names: { ar: "الاعتماد والإرجاع", fr: "Approuver ou renvoyer", en: "Approve or return" },
    routes: ["POST /schedule/periods/{period_id}/approve"],
  }),
  f({
    key: "schedule.follow",
    kind: "button",
    parent: "schedule",
    names: { ar: "متابعة الأنشطة", fr: "Suivi des activités", en: "Follow activities up" },
  }),
  f({
    key: "incidents",
    kind: "page",
    group: "reports",
    nav: "/incidents",
    flags: ["personal"],
    names: { ar: "الحوادث", fr: "Incidents", en: "Incidents" },
  }),
  f({
    key: "layers",
    kind: "page",
    group: "gis",
    nav: "/layers",
    flags: ["fixed"],
    roles: ["sysadmin"],
    act_as: null,
    grantable: false,
    names: { ar: "الطبقات", fr: "Couches", en: "Layers" },
  }),
  // A finer element (2026-11-17): a column of a table.
  f({
    key: "incidents.col_reporter_phone",
    kind: "column",
    parent: "incidents",
    flags: ["personal"],
    roles: [],
    act_as: null,
    value: "reporter.phone",
    names: { ar: "عمود «هاتف المبلّغ»", fr: "Colonne « téléphone »", en: "Column «phone»" },
  }),
];

/** A named list of agents ([SIM], 2026-11-17). */
export const AUDIENCES: Audience[] = [
  {
    id: "00000000-0000-4000-8000-0000000000a1",
    kind: "list",
    name: "متابعة البلاغات الكاذبة",
    description: null,
    gouvernorat_code: null,
    unit_id: null,
    unit_name: null,
    team_label: null,
    members: [{ subject: "kc-1", name: "كريم م." }],
    roster_count: 0,
    rules: 1,
    archived: false,
    created_by_name: "مدير النظام",
    updated_at: "2026-11-17T10:00:00Z",
  },
];

const why = (key: string, visible: boolean, cause: WhoRow["why"]["cause"], level: string | null = null) => ({
  key,
  visible,
  cause,
  on: key,
  rule_id: null,
  level,
  effect: cause === "rule" ? (visible ? "grant" : "hide") : null,
  conflict: false,
});

export const WHO_ROWS: WhoRow[] = [
  { kind: "role", target: "operator", name: null, gouvernorat_code: null, count: null, why: why("incidents.col_reporter_phone", false, "rule", "role") },
  {
    kind: "list",
    target: "00000000-0000-4000-8000-0000000000a1",
    name: "متابعة البلاغات الكاذبة",
    gouvernorat_code: null,
    count: 1,
    why: why("incidents.col_reporter_phone", true, "rule", "list"),
  },
];

export const SEES: SeesRow[] = [
  { ...why("incidents.col_reporter_phone", true, "rule", "list"), by_role: false, differs: true },
  { ...why("incidents", true, "default"), by_role: true, differs: false },
];

export const FEATURE_RULES: FeatureRule[] = [
  {
    id: "rule-1",
    feature_key: "schedule.approve",
    effect: "grant",
    target_kind: "user",
    target: "sub-nabeul-1",
    target_name: "[SIM] نائب رئيس القاعة بنابل",
    gouvernorat_code: null,
    reason: "[SIM] نيابة رئيس القاعة أثناء عطلته",
    starts_at: "2026-10-26T00:00:00Z",
    ends_at: "2026-11-09T00:00:00Z",
    created_by_name: "[SIM] مدير النظام",
    created_at: "2026-10-25T09:00:00Z",
    revoked_at: null,
    revoked_by_name: null,
    revoke_reason: null,
    state: "active",
  },
  {
    id: "rule-2",
    feature_key: "schedule.progress",
    effect: "hide",
    target_kind: "role",
    target: "field_commander",
    target_name: null,
    gouvernorat_code: 21,
    reason: "[SIM] نسبة الإنجاز لرؤساء القاعات فقط",
    starts_at: null,
    ends_at: null,
    created_by_name: "[SIM] مدير النظام",
    created_at: "2026-10-27T11:00:00Z",
    revoked_at: null,
    revoked_by_name: null,
    revoke_reason: null,
    state: "active",
  },
];

export const NO_FEATURES: MyFeatures = { granted: [], hidden: [], lent: {} };

export const PREVIEW: PreviewRow[] = FEATURES.map((x) => ({
  key: x.key,
  default: x.key !== "layers" && x.key !== "schedule.approve",
  hidden: x.key === "schedule.progress",
  granted: false,
  refused: null,
  open: x.key !== "layers" && x.key !== "schedule.approve" && x.key !== "schedule.progress",
}));

/** Two axes (2026-11-16): the exposure stopped for everyone, the liaison shown. */
export const IDEAS: Ideas = {
  ideas: [
    {
      key: "exposure",
      feature_key: "idea.exposure",
      names: { ar: "السكان والمنشآت المعرّضون", fr: "Population et sites exposés", en: "People and places exposed" },
      group: "os",
      codes: ["OS14"],
      parts: [
        {
          key: "axes.exposure_view",
          kind: "tab",
          group: "disasters",
          names: { ar: "المعرّضون للخطر: التبويب والطبقة", fr: "Exposition", en: "Exposure: tab and layer" },
        },
      ],
      loops: [],
      layers: ["exposure"],
      also: [{ ar: "سطر المعرّضين في نافذة القرار", fr: "Ligne", en: "Line in the decision window" }],
      state: "off",
      rule_ids: ["r-exp"],
    },
    {
      key: "liaison",
      feature_key: "idea.liaison",
      names: { ar: "إبلاغ الجهات ونظام الاتصال", fr: "Liaison", en: "Partner bodies and liaison" },
      group: "os",
      codes: ["OS20"],
      parts: [{ key: "liaison", kind: "page", group: "partners", names: { ar: "نظام الاتصال", fr: "Liaison", en: "Liaison" } }],
      loops: [],
      layers: [],
      also: [],
      state: "shown",
      rule_ids: [],
    },
  ],
  core_codes: [{ key: "Derja", reason: "فلتر الألفاظ المسيئة" }],
  core_pages: [{ key: "permissions", reason: "الصلاحيات" }],
  core_loops: [{ key: "outbox-relay", reason: "ترحيل الأحداث" }],
};
