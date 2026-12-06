import type { ApiClient } from "./api";
import type { MapBackground } from "./mapBackground";
import type {
  ActivityInput,
  AnnualReport,
  OrgActivity,
  Reservation,
  Visit,
  OrgMessage,
  LiveView,
  Certificate,
  CreatedInvitation,
  Equipment,
  EquipmentInput,
  Gouvernorat,
  Hazmat,
  HazmatInput,
  Invitation,
  InvitationPreview,
  MapFeature,
  MapFeatureInput,
  Member,
  MyOrg,
  NewReport,
  DocumentKind,
  DocumentVersion,
  OrgCard,
  OrgDocument,
  OrgReport,
  OrgRole,
  Organization,
  Page,
  PublicCertificate,
  PublicRewardCertificate,
  Report,
  TeamMember,
  TeamMemberInput,
  TextLang,
  BasePlace,
  BedType,
  Capacity,
  CapacityInput,
  GeoPoint,
  Hospital,
  HospitalAccountInput,
  HospitalAccountRequest,
  HospitalCardInput,
  HospitalProposal,
  KindCheck,
  KindMenu,
  MapHospital,
  MyHospitalAccount,
  NominalList,
  NominalListInput,
  Specialty,
  TransportKind,
} from "./types";

const enc = encodeURIComponent;
const orgPath = (id: string) => `/api/v1/orgs/${enc(id)}`;

/** The three safety registers share the same CRUD shape (§3, §4, §5). */
export type RegisterName = "team" | "hazmat" | "equipment" | "features";
export interface RegisterTypes {
  team: { item: TeamMember; input: TeamMemberInput };
  hazmat: { item: Hazmat; input: HazmatInput };
  equipment: { item: Equipment; input: EquipmentInput };
  features: { item: MapFeature; input: MapFeatureInput };
}

/** Typed calls for docs/api/phase-4-contract.md (portal side) and the phase 2 calls the portal needs. */
export function portalApi(api: ApiClient) {
  return {
    /** Backlog G3: which environment strip to show (public endpoint, null in production). */
    environment: (signal?: AbortSignal) =>
      api.request<EnvironmentInfo>("/api/v1/app/environment", { signal }),
    /** Phase 5: the windows the system administrator closed, and their message. */
    adminFeatures: (signal?: AbortSignal) =>
      api.request<AdminFeatures>("/api/v1/app/features", {
        query: { surface: "portal" },
        signal,
      }),
    /** Awareness booklets (Yamen 2026-12-06): the printed booklets the caller may open; the server leaves out the hidden. */
    booklets: (signal?: AbortSignal) =>
      api.request<BookletList>("/api/v1/booklets", { signal }),
    /** The satellite background of the maps (Yamen 2026-11-17): the open imagery and the place names. */
    mapBackground: (signal?: AbortSignal) =>
      api.request<MapBackground>("/api/v1/map-background/portal", { signal }),

    // §1 institutions
    /** The data sync feed (SY1): what changed on the reader's institutions and the public map after ``since``. */
    syncChanges: (since: string | null, signal?: AbortSignal) =>
      api.request<SyncChanges>("/api/v1/sync/changes", {
        query: { surface: "portal", since: since ?? undefined },
        signal,
      }),
    myOrgs: (signal?: AbortSignal) =>
      api.request<MyOrg[]>("/api/v1/orgs/mine", { signal }),
    org: (id: string, signal?: AbortSignal) =>
      api.request<Organization>(orgPath(id), { signal }),
    createOrg: (card: OrgCard) =>
      api.request<Organization>("/api/v1/orgs", { method: "POST", body: card }),
    updateOrg: (id: string, card: OrgCard, version: number) =>
      api.request<Organization>(orgPath(id), {
        method: "PUT",
        body: { ...card, version },
      }),
    resubmit: (id: string) =>
      api.request<Organization>(`${orgPath(id)}/resubmit`, { method: "POST" }),

    // The institution's change journal (administrators, Yamen 2026-11-08)
    orgChanges: (
      id: string,
      f: OrgChangeFilters,
      cursor: string | null,
      signal?: AbortSignal,
    ) =>
      api.request<OrgChangePage>(`${orgPath(id)}/changes`, {
        query: {
          table: f.table || undefined,
          op: f.op || undefined,
          from: f.from || undefined,
          to: f.to || undefined,
          cursor: cursor ?? undefined,
          limit: 50,
        },
        signal,
      }),

    // §2 members and invitations
    members: (id: string, signal?: AbortSignal) =>
      api.request<Member[]>(`${orgPath(id)}/members`, { signal }),
    setMemberRole: (id: string, userId: string, role: OrgRole) =>
      api.request<Member>(`${orgPath(id)}/members/${enc(userId)}`, {
        method: "PUT",
        body: { role },
      }),
    setSafetyOfficer: (id: string, userId: string, on: boolean) =>
      api.request<Member>(
        `${orgPath(id)}/members/${enc(userId)}/safety-officer`,
        { method: "PUT", body: { safety_officer: on } },
      ),
    removeMember: (id: string, userId: string) =>
      api.request<undefined>(`${orgPath(id)}/members/${enc(userId)}`, {
        method: "DELETE",
      }),
    invitations: (id: string, signal?: AbortSignal) =>
      api.request<Invitation[]>(`${orgPath(id)}/invitations`, { signal }),
    invite: (id: string, email: string, role: OrgRole) =>
      api.request<CreatedInvitation>(`${orgPath(id)}/invitations`, {
        method: "POST",
        body: { email, role },
      }),
    revokeInvitation: (id: string, invitationId: string) =>
      api.request<undefined>(
        `${orgPath(id)}/invitations/${enc(invitationId)}`,
        { method: "DELETE" },
      ),
    invitation: (token: string, signal?: AbortSignal) =>
      api.request<InvitationPreview>(`/api/v1/invitations/${enc(token)}`, {
        signal,
      }),
    acceptInvitation: (token: string) =>
      api.request<{ org_id: string; role: OrgRole }>(
        `/api/v1/invitations/${enc(token)}/accept`,
        { method: "POST" },
      ),

    // §3–§5 registers
    list: <R extends RegisterName>(
      id: string,
      register: R,
      signal?: AbortSignal,
    ) =>
      api.request<RegisterTypes[R]["item"][]>(`${orgPath(id)}/${register}`, {
        signal,
      }),
    create: <R extends RegisterName>(
      id: string,
      register: R,
      input: RegisterTypes[R]["input"],
    ) =>
      api.request<RegisterTypes[R]["item"]>(`${orgPath(id)}/${register}`, {
        method: "POST",
        body: input,
      }),
    update: <R extends RegisterName>(
      id: string,
      register: R,
      itemId: string,
      input: RegisterTypes[R]["input"],
    ) =>
      api.request<RegisterTypes[R]["item"]>(
        `${orgPath(id)}/${register}/${enc(itemId)}`,
        { method: "PUT", body: input },
      ),
    remove: (id: string, register: RegisterName, itemId: string) =>
      api.request<undefined>(`${orgPath(id)}/${register}/${enc(itemId)}`, {
        method: "DELETE",
      }),

    // §6 documents
    documents: (id: string, signal?: AbortSignal) =>
      api.request<OrgDocument[]>(`${orgPath(id)}/documents`, { signal }),
    createDocument: (id: string, kind: DocumentKind, title: string) =>
      api.request<OrgDocument>(`${orgPath(id)}/documents`, {
        method: "POST",
        body: { kind, title },
      }),
    renameDocument: (id: string, docId: string, title: string) =>
      api.request<OrgDocument>(`${orgPath(id)}/documents/${enc(docId)}`, {
        method: "PUT",
        body: { title },
      }),
    deleteDocument: (id: string, docId: string) =>
      api.request<undefined>(`${orgPath(id)}/documents/${enc(docId)}`, {
        method: "DELETE",
      }),
    versions: (id: string, docId: string, signal?: AbortSignal) =>
      api.request<DocumentVersion[]>(
        `${orgPath(id)}/documents/${enc(docId)}/versions`,
        { signal },
      ),
    downloadUrl: (id: string, docId: string, version: number) =>
      api.request<{ url: string }>(
        `${orgPath(id)}/documents/${enc(docId)}/versions/${version}/download`,
      ),

    // §7 certificates
    certificates: (id: string, signal?: AbortSignal) =>
      api.request<Certificate[]>(`${orgPath(id)}/certificates`, { signal }),
    generateCertificate: (id: string) =>
      api.request<Certificate>(`${orgPath(id)}/certificate`, {
        method: "POST",
      }),
    certificatePdf: (id: string, certId: string) =>
      api.request<{ url: string }>(
        `${orgPath(id)}/certificates/${enc(certId)}/pdf`,
      ),
    submitCertificate: (id: string, certId: string) =>
      api.request<Certificate>(
        `${orgPath(id)}/certificates/${enc(certId)}/submit`,
        { method: "POST" },
      ),
    publicCertificate: (code: string, signal?: AbortSignal) =>
      api.request<PublicCertificate>(
        `/api/v1/public/certificates/${enc(code)}`,
        { signal, anonymous: true },
      ),
    /** Self-audit item 7: a reward certificate (code EHR-…) is checked on the same page. */
    publicRewardCertificate: (code: string, signal?: AbortSignal) =>
      api.request<PublicRewardCertificate>(
        `/api/v1/rewards/certificates/${enc(code)}`,
        { signal, anonymous: true },
      ),

    /** Public live location (phase B2): the token comes from the link's fragment and travels in the body only. */
    liveView: (token: string, signal?: AbortSignal) =>
      api.request<LiveView>("/api/v1/live/view", {
        method: "POST",
        body: { token },
        signal,
        anonymous: true,
      }),

    certificateKey: (signal?: AbortSignal) =>
      api.request<{
        algorithm: string;
        public_key: string | null;
        signed_message: string;
        key_id?: string | null;
      }>("/api/v1/public/certificate-key", { signal, anonymous: true }),

    // §8 reports on behalf of the institution, phase 2 §2 consent
    orgReports: (id: string, cursor?: string | null, signal?: AbortSignal) =>
      api.request<Page<OrgReport>>(`${orgPath(id)}/reports`, {
        query: { limit: 50, cursor },
        signal,
      }),
    createReport: (report: NewReport) =>
      api.request<Report>("/api/v1/reports", { method: "POST", body: report }),
    charter: (signal?: AbortSignal) =>
      api.request<{ version: string }>("/api/v1/charter", { signal }),
    acceptCharter: (version: string, locale: TextLang) =>
      api.request<{ charter_version: string; accepted_at: string }>(
        "/api/v1/consents",
        {
          method: "POST",
          body: { charter_version: version, locale, platform: "web" },
        },
      ),

    // Phase P2b: Office messages with their read acknowledgement, drills and public events
    messages: (id: string, signal?: AbortSignal) =>
      api.request<OrgMessage[]>(`${orgPath(id)}/messages`, { signal }),
    ackMessage: (id: string, messageId: string) =>
      api.request<OrgMessage>(`${orgPath(id)}/messages/${enc(messageId)}/ack`, {
        method: "POST",
      }),
    activities: (id: string, signal?: AbortSignal) =>
      api.request<OrgActivity[]>(`${orgPath(id)}/activities`, { signal }),
    addActivity: (id: string, input: ActivityInput) =>
      api.request<OrgActivity>(`${orgPath(id)}/activities`, {
        method: "POST",
        body: input,
      }),
    updateActivity: (id: string, activityId: string, input: ActivityInput) =>
      api.request<OrgActivity>(`${orgPath(id)}/activities/${enc(activityId)}`, {
        method: "PUT",
        body: input,
      }),
    deleteActivity: (id: string, activityId: string) =>
      api.request<undefined>(`${orgPath(id)}/activities/${enc(activityId)}`, {
        method: "DELETE",
      }),

    // Phase P3b: prevention visits, reservations and the annual report
    visits: (id: string, signal?: AbortSignal) =>
      api.request<Visit[]>(`${orgPath(id)}/prevention/visits`, { signal }),
    requestVisit: (id: string, note: string | null) =>
      api.request<Visit>(`${orgPath(id)}/prevention/visits`, {
        method: "POST",
        body: { note },
      }),
    withdrawVisit: (id: string, visitId: string) =>
      api.request<Visit>(
        `${orgPath(id)}/prevention/visits/${enc(visitId)}/cancel`,
        { method: "POST", body: {} },
      ),
    visitReport: (id: string, visitId: string) =>
      api.request<{ url: string }>(
        `${orgPath(id)}/prevention/visits/${enc(visitId)}/report`,
      ),
    respondReservation: (id: string, reservationId: string, note: string) =>
      api.request<Reservation>(
        `${orgPath(id)}/prevention/reservations/${enc(reservationId)}/response`,
        {
          method: "POST",
          body: { note },
        },
      ),
    annualReport: (id: string, year: number, signal?: AbortSignal) =>
      api.request<AnnualReport>(`${orgPath(id)}/annual-report`, {
        query: { year },
        signal,
      }),

    // geo reference (public)
    gouvernorats: (signal?: AbortSignal) =>
      api.request<Gouvernorat[]>("/api/v1/geo/gouvernorats", {
        query: { lang: "ar" },
        signal,
        anonymous: true,
      }),

    // OS5 (2026-11-17): the kinds' drop-down, the health institutions' accounts and the hospitals' space.
    portalKinds: (signal?: AbortSignal) =>
      api.request<KindMenu>("/api/v1/public/portal-kinds", {
        signal,
        anonymous: true,
      }),
    kindCheck: (kind: string) =>
      api.request<KindCheck>("/api/v1/orgs/kind-check", {
        method: "POST",
        body: { kind },
      }),
    requestHospitalAccount: (input: HospitalAccountInput) =>
      api.request<HospitalAccountRequest>("/api/v1/hospital-accounts", {
        method: "POST",
        body: input,
      }),
    myHospitalAccount: (signal?: AbortSignal) =>
      api.request<MyHospitalAccount>("/api/v1/hospital-accounts/mine", {
        signal,
      }),
    bedTypes: (signal?: AbortSignal) =>
      api.request<BedType[]>("/api/v1/hospitals/bed-types", { signal }),
    specialties: (signal?: AbortSignal) =>
      api.request<Specialty[]>("/api/v1/hospitals/specialties", { signal }),
    hospitalBase: (q: string, signal?: AbortSignal) =>
      api.request<BasePlace[]>("/api/v1/hospitals/base", {
        query: { q: q || undefined },
        signal,
      }),
    hospitalsMap: (signal?: AbortSignal) =>
      api.request<MapHospital[]>("/api/v1/hospitals/map", { signal }),
    hospitals: (orgId: string, signal?: AbortSignal) =>
      api.request<Hospital[]>(`${orgPath(orgId)}/hospitals`, { signal }),
    claimHospital: (orgId: string, featureId: string) =>
      api.request<Hospital>(`${orgPath(orgId)}/hospitals`, {
        method: "POST",
        body: { feature_id: featureId },
      }),
    updateHospital: (orgId: string, id: string, input: HospitalCardInput) =>
      api.request<Hospital>(`${orgPath(orgId)}/hospitals/${enc(id)}`, {
        method: "PUT",
        body: input,
      }),
    archiveHospital: (orgId: string, id: string, reason: string) =>
      api.request<Hospital>(`${orgPath(orgId)}/hospitals/${enc(id)}/archive`, {
        method: "POST",
        body: { reason },
      }),
    reportLocation: (
      orgId: string,
      id: string,
      note: string,
      location: GeoPoint | null,
    ) =>
      api.request<HospitalProposal>(
        `${orgPath(orgId)}/hospitals/${enc(id)}/location-report`,
        {
          method: "POST",
          body: { note, location },
        },
      ),
    proposeHospital: (
      orgId: string,
      name: string,
      location: GeoPoint,
      note: string,
    ) =>
      api.request<HospitalProposal>(`${orgPath(orgId)}/hospital-proposals`, {
        method: "POST",
        body: { name, location, note: note || null },
      }),
    hospitalProposals: (orgId: string, signal?: AbortSignal) =>
      api.request<HospitalProposal[]>(`${orgPath(orgId)}/hospital-proposals`, {
        signal,
      }),
    addSpecialty: (orgId: string, name: string) =>
      api.request<Specialty>(`${orgPath(orgId)}/specialties`, {
        method: "POST",
        body: { name },
      }),
    addBedType: (orgId: string, key: string, nameAr: string) =>
      api.request<BedType>(`${orgPath(orgId)}/bed-types`, {
        method: "POST",
        body: { key, name_ar: nameAr },
      }),
    capacity: (orgId: string, id: string, signal?: AbortSignal) =>
      api.request<Capacity>(`${orgPath(orgId)}/hospitals/${enc(id)}/capacity`, {
        signal,
      }),
    enterCapacity: (orgId: string, id: string, input: CapacityInput) =>
      api.request<Capacity>(`${orgPath(orgId)}/hospitals/${enc(id)}/capacity`, {
        method: "POST",
        body: input,
      }),
    requestTransport: (
      orgId: string,
      id: string,
      kind: TransportKind,
      detail: string,
      patients: number | null,
    ) =>
      api.request<unknown>(`${orgPath(orgId)}/hospitals/${enc(id)}/transport`, {
        method: "POST",
        body: { kind, detail: detail || null, patients },
      }),
    nominalList: (orgId: string, signal?: AbortSignal) =>
      api.request<NominalList | null>(`${orgPath(orgId)}/nominal-list`, {
        signal,
      }),
    sendNominalList: (orgId: string, input: NominalListInput) =>
      api.request<NominalList>(`${orgPath(orgId)}/nominal-list`, {
        method: "POST",
        body: input,
      }),
  };
}

export type PortalApi = ReturnType<typeof portalApi>;

/** Environment strip (backlog G3): development, field pilot or exercise; null = production, no strip. */
export interface EnvironmentInfo {
  banner: "development" | "pilot" | "training" | null;
}

/** Phase 5: the portal's windows the system administrator closed (`portal_team`...), and their message. */
export interface AdminFeatures {
  hidden: string[];
  announcement: {
    tone: "info" | "warn";
    ar: string;
    fr: string;
    en: string;
  } | null;
}

/** An awareness booklet (printed PDF, A5): its texts by language, its size and its address under the API. */
export interface Booklet {
  key: string;
  title: Record<string, string>;
  summary: Record<string, string>;
  audience: Record<string, string>;
  pages: number;
  size_bytes: number;
  url: string;
}

export interface BookletList {
  items: Booklet[];
}

/** One change of the sync feed: what and when only; the portal reloads the card through its own endpoint. */
export interface SyncItem {
  kind: string;
  id: string;
}

export interface SyncChanges {
  cursor: string;
  items: SyncItem[];
  rule: { every_s: number; on: boolean };
  reset?: boolean;
}

export const queryKeys = {
  environment: ["environment"] as const,
  adminFeatures: ["admin-features"] as const,
  booklets: ["booklets"] as const,
  mapBackground: ["map-background"] as const,
  myOrgs: ["orgs", "mine"] as const,
  org: (id: string) => ["org", id] as const,
  register: (id: string, register: RegisterName) =>
    ["org", id, register] as const,
  members: (id: string) => ["org", id, "members"] as const,
  changes: (id: string, f: OrgChangeFilters) =>
    ["org", id, "changes", f] as const,
  invitations: (id: string) => ["org", id, "invitations"] as const,
  documents: (id: string) => ["org", id, "documents"] as const,
  versions: (id: string, docId: string) =>
    ["org", id, "documents", docId, "versions"] as const,
  certificates: (id: string) => ["org", id, "certificates"] as const,
  reports: (id: string) => ["org", id, "reports"] as const,
  messages: (id: string) => ["org", id, "messages"] as const,
  activities: (id: string) => ["org", id, "activities"] as const,
  visits: (id: string) => ["org", id, "visits"] as const,
  annual: (id: string, year: number) => ["org", id, "annual", year] as const,
  invitation: (token: string) => ["invitation", token] as const,
  publicCertificate: (code: string) => ["public-certificate", code] as const,
  publicRewardCertificate: (code: string) =>
    ["public-reward-certificate", code] as const,
  certificateKey: ["certificate-key"] as const,
  liveView: (token: string) => ["live-view", token] as const,
  gouvernorats: ["gouvernorats"] as const,
  portalKinds: ["portal-kinds"] as const,
  myHospitalAccount: ["hospital-account", "mine"] as const,
  bedTypes: ["hospital", "bed-types"] as const,
  specialties: ["hospital", "specialties"] as const,
  hospitalBase: (q: string) => ["hospital", "base", q] as const,
  hospitalsMap: ["hospital", "map"] as const,
  hospitals: (id: string) => ["org", id, "hospitals"] as const,
  hospitalProposals: (id: string) => ["org", id, "hospital-proposals"] as const,
  capacity: (id: string, hospitalId: string) =>
    ["org", id, "hospitals", hospitalId, "capacity"] as const,
  nominalList: (id: string) => ["org", id, "nominal-list"] as const,
};

export interface OrgChange {
  id: number;
  at: string;
  op: "I" | "U" | "D";
  table_name: string;
  row_key: Record<string, unknown>;
  columns: string[];
  hidden: string[];
  old_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
  by: "member" | "civil_protection" | "system";
  by_name: string | null;
}

export interface OrgChangePage {
  items: OrgChange[];
  next_cursor: string | null;
}

export interface OrgChangeFilters {
  table: string;
  op: string;
  from: string;
  to: string;
}
