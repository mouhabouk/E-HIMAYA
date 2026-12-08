import type { ContactDetail, ContactInbox } from "../lib/contact";
import type { LayerFeature, MapLayer } from "../lib/layers";
import type { RefItem, RefLists } from "../lib/references";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter, Route, Routes } from "react-router";
import { vi } from "vitest";
import { ApiError, type ApiClient } from "../lib/api";
import { surveyApi } from "../lib/survey";
import { securingsApi } from "../lib/securings";
import { fakeFeaturesApi } from "./featuresFixtures";
import { fakeWindowApi } from "./windowFixtures";
import { fakeDrillApi } from "./drillFixtures";
import { fakeSensorsApi } from "./sensorsFixtures";
import { fakeTowersApi } from "./towersFixtures";
import { fakeChecklistApi } from "./checklistFixtures";
import { fakeModelCardsApi } from "./modelCardsFixtures";
import { fakeLearningApi } from "./learningFixtures";
import { fakeDronesApi } from "./dronesFixtures";
import { fakeInspectionsApi } from "./inspectionsFixtures";
import type { AuthService, AuthUser } from "../auth/authService";
import { identityFromClaims } from "../auth/identity";
import { AuthProvider } from "../context/auth";
import { FiltersProvider } from "../context/filters";
import { LiveProvider } from "../context/live";
import { ServicesProvider, type Services } from "../context/services";
import { SoftphoneProvider } from "../context/softphone";
import { createI18n, type Language } from "../i18n";
import type { StaffApi } from "../lib/staffApi";
import type { ItemKindDef } from "../lib/screens";
import { FakeWebSocket } from "./FakeWebSocket";
import { AI_STATUS_READY, fakeJwt } from "./fixtures";
import { fakeOpsApi } from "./opsFixtures";
import { fakeCoastalApi } from "./coastalFixtures";
import { fakeProgrammesApi } from "./programmeFixtures";
import { fakeCrisisApi } from "./crisisFixtures";
import { fakeBasemapApi } from "./basemapFixtures";
import { fakeInventoryApi } from "./inventoryFixtures";
import { fakeRegisterApi } from "./registerFixtures";
import { fakeScheduleApi } from "./scheduleFixtures";
import { FakeSipEngine, fakePhase7Api } from "./phase7Fixtures";
import { fakePhase8Api } from "./phase8Fixtures";
import { fakePhase9Api } from "./phase9Fixtures";
import { fakePreventionApi } from "./preventionFixtures";
import { FakeStreamSession, fakeStreamsApi } from "./streamFixtures";

export function fakeAuth(claims: Record<string, unknown> | null): AuthService {
  const token = claims ? fakeJwt(claims) : null;
  const user: AuthUser | null =
    token && claims
      ? { accessToken: token, identity: identityFromClaims(claims) }
      : null;
  return {
    getAccessToken: () => token,
    renew: vi.fn(() => Promise.resolve(token)),
    load: vi.fn(() => Promise.resolve(user)),
    signIn: vi.fn(() => Promise.resolve()),
    completeSignIn: vi.fn(() => Promise.resolve("/")),
    signOut: vi.fn(() => Promise.resolve()),
    subscribe: () => () => undefined,
  };
}

export const OPERATOR_CLAIMS = {
  sub: "u-1",
  name: "Sami Operator",
  realm_access: { roles: ["operator", "offline_access"] },
  gouvernorat_code: "61",
};

export const AUDITOR_CLAIMS = {
  sub: "u-9",
  name: "Leila Auditor",
  realm_access: { roles: ["org_auditor"] },
  gouvernorat_code: "61",
};

/** Emergency hub editor (phase B1). */
export function fakeGuideApi() {
  return {
    guide: vi.fn(() =>
      Promise.resolve({ revision: 1, topics: [], icons: [], palette: [] }),
    ),
    createTopic: vi.fn(),
    updateTopic: vi.fn(),
    moveTopic: vi.fn(),
    createItem: vi.fn(),
    updateItem: vi.fn(),
    validateItem: vi.fn(),
    moveItem: vi.fn(),
  };
}

/** Contact us inbox (phase B1): empty unless a test gives requests. */
export function fakeContactApi() {
  return {
    contactInbox: vi.fn(() =>
      Promise.resolve<ContactInbox>({
        items: [],
        truncated: false,
        open_by_kind: {
          access_info: 0,
          hazard: 0,
          question: 0,
          suggestion: 0,
          app_problem: 0,
          partnership: 0,
        },
        overdue: 0,
      }),
    ),
    contactRequest: vi.fn<(id: string) => Promise<ContactDetail>>(),
    contactAct: vi.fn<(id: string, body: unknown) => Promise<ContactDetail>>(),
  };
}

/** Personal safety (phase B2): nothing attached, nothing found, unless a test says so. */
export function fakeSafetyApi() {
  return {
    reportMedical: vi.fn(),
    searchLocationHistory: vi.fn(() =>
      Promise.resolve({ found: false, enabled: false, points: [] }),
    ),
  };
}

/** Doctors (phase C1-a): no registration unless a test gives some. */
export function fakeDoctorsApi() {
  return {
    doctors: vi.fn(() => Promise.resolve({ items: [], next_cursor: null })),
    doctor: vi.fn(),
    reviewDoctor: vi.fn(),
    medicalCommittee: vi.fn(() =>
      Promise.resolve({ members: [], max_members: 7 }),
    ),
    committeeCandidates: vi.fn(() => Promise.resolve([])),
    appointMember: vi.fn(),
    revokeMember: vi.fn(),
  };
}

/** The settings a phase L1a layer has besides those of B1: published, for every audience, nothing to review. */
export const LAYER_L1A = {
  status: "published",
  audiences: ["citizen", "room", "field", "command", "support"],
  scope: [],
  default_on: true,
  sensitive: false,
  fields: { manager: ["room", "field", "command", "support"] },
  actions: { call: true, directions: true },
  geometry: "point",
  quality: { suggested: 0, duplicates: 0, deleted: 0 },
  deleted_at: null,
  delete_reason: null,
  purge_at: null,
} as const satisfies Partial<MapLayer>;

/** The quality columns of a phase L1a place: an official name, a point. */
export const FEATURE_L1A = {
  geometry: "point",
  name_status: "official",
  suggested_name: null,
  name_confidence: null,
  name_source: null,
  source_url: null,
  snapshot_at: null,
  possible_duplicate: false,
  deleted_at: null,
  delete_reason: null,
} as const satisfies Partial<LayerFeature>;

/** Map data layers (phase B1): no layer unless a test gives some. */
export function fakeLayersApi() {
  return {
    layers: vi.fn(() =>
      Promise.resolve({
        items: [],
        deleted: [],
        can_manage: false,
        icons: [],
        palette: ["#C62828", "#2E7D32"],
        limits: { file_bytes: 10 * 1024 * 1024, rows: 50_000 },
      }),
    ),
    createLayer: vi.fn(),
    updateLayer: vi.fn(),
    previewImport: vi.fn(),
    layerImports: vi.fn(() => Promise.resolve([])),
    applyImport: vi.fn(),
    discardImport: vi.fn(),
    undoImport: vi.fn(),
    layerFeatures: vi.fn(() =>
      Promise.resolve({ items: [], truncated: false }),
    ),
    layerPlaces: vi.fn(() => Promise.resolve({ items: [], truncated: false })),
    createFeature: vi.fn(),
    updateFeature: vi.fn(),
    exportLayer: vi.fn(),
    layerTemplate: vi.fn(),
    // Phase L1a.
    deleteLayer: vi.fn(),
    restoreLayer: vi.fn(),
    purgeLayer: vi.fn(),
    layerRevisions: vi.fn(() => Promise.resolve([])),
    restoreRevision: vi.fn(),
    reviewQueue: vi.fn(() =>
      Promise.resolve({ items: [], counts: {}, total: 0 }),
    ),
    review: vi.fn(),
    deletedFeatures: vi.fn(() =>
      Promise.resolve({ items: [], truncated: false }),
    ),
    deleteFeature: vi.fn(),
    restoreFeature: vi.fn(),
    // Phase L1b.
    layerShapes: vi.fn(() =>
      Promise.resolve({
        type: "FeatureCollection" as const,
        features: [],
        truncated: false,
      }),
    ),
    // Phase UI-3b.
    createLayerGroup: vi.fn(),
    updateLayerGroup: vi.fn(),
    deleteLayerGroup: vi.fn(),
    certificateLookup: vi.fn(),
    addStamp: vi.fn(),
    putStampPhoto: vi.fn(),
    stampPhoto: vi.fn(),
  };
}

const refItem = (
  id: string,
  label_ar: string,
  unit: RefItem["unit"] = null,
  code: string | null = null,
): RefItem => ({
  id,
  code,
  label_ar,
  label_fr: null,
  unit,
  sort: 10,
  active: true,
  updated_by_name: null,
  updated_at: "2026-11-01T08:00:00Z",
});

/** A part of the Office's reference lists: the places of the damages and the crops lost. */
export const REFERENCES: RefLists = {
  can_manage: false,
  lists: [
    {
      key: "forest_place",
      name_ar: "أماكن الحرائق الغابية",
      name_fr: "Lieux forestiers",
      name_en: "Forest places",
      items: [refItem("f1", "غابة", null, "1")],
    },
    {
      key: "agri_place",
      name_ar: "أماكن الأضرار الفلاحية",
      name_fr: "Lieux agricoles",
      name_en: "Farm places",
      items: [refItem("a1", "حقل", null, "2")],
    },
    {
      key: "crop_loss",
      name_ar: "الخسائر الفلاحية",
      name_fr: "Pertes agricoles",
      name_en: "Crop losses",
      items: [
        refItem("c1", "قمح", "ha", "1"),
        refItem("c5", "قرط", "bale", "5"),
      ],
    },
  ],
};

/** The built-in axes of what the room writes for the screens (OS17), as the server seeds them. */
export const SCREEN_KINDS: ItemKindDef[] = (
  [
    [
      "central_directive",
      "توجيهات قيادية من القاعة المركزية",
      "ticker",
      "red",
      "crisisAlert",
    ],
    ["alert", "تنبيه", "ticker", "red", "warning"],
    ["handover", "تسليم المناوبة", "ticker", "teal", "schedule"],
    ["leader_instruction", "تعليمات رئيس الفرقة", "ticker", "purple", "groups"],
    [
      "director_instruction",
      "تعليمات المدير الجهوي",
      "ticker",
      "navy",
      "policy",
    ],
    ["news", "خبر", "ticker", "sky", "campaign"],
    ["info", "معلومة", "ticker", "slate", "description"],
    ["pinned", "معطى مهم", "pinned", "amber", "keep"],
  ] as const
).map(([key, ar, place, tone, icon], i) => ({
  key,
  name: { ar },
  place,
  tone,
  icon,
  sort: (i + 1) * 10,
  active: true,
  builtin: true,
  urgent: key === "central_directive",
  gouvernorat_code: null,
  updated_by_name: null,
  version: 1,
}));

export function fakeApi(overrides: Partial<StaffApi> = {}): StaffApi {
  return {
    // Choosing the délégation of a unit to assign (2026-12-05).
    delegationsOf: vi.fn(() => Promise.resolve([])),
    locate: vi.fn(() => Promise.resolve({ delegation: null })),
    // The shaded words of a citizen's text (2026-12-05).
    revealWord: vi.fn(() =>
      Promise.resolve({ word: "", kind: "hide" as const }),
    ),
    clearText: vi.fn(() =>
      Promise.resolve({ text: null, text_ar: null, transcripts: [] }),
    ),
    // Self-audit items 6 and 8 (2026-12-05): the one register of lessons and the one queue of account requests.
    lessons: vi.fn(() => Promise.resolve([])),
    exportLessons: vi.fn(() =>
      Promise.resolve({
        blob: new Blob(["x"]),
        filename: "lessons-register.csv",
      }),
    ),
    depositLessons: vi.fn(() =>
      Promise.resolve({ memory_id: "m1", deposited: 0 }),
    ),
    accountRequests: vi.fn(() => Promise.resolve({ items: [], counts: [] })),
    exportAccountRequests: vi.fn(() =>
      Promise.resolve({
        blob: new Blob(["x"]),
        filename: "account-requests.csv",
      }),
    ),
    // Phase P5b: ratings of the mobile app (settings page).
    appFeedback: vi.fn(() =>
      Promise.resolve({
        days: 90,
        count: 0,
        average: null,
        by_stars: {},
        by_build: [],
        remarks: [],
      }),
    ),
    kpis: vi.fn(),
    // The field layers of the interactive map (Yamen 2026-11-13): nothing placed.
    fieldInspectionSites: vi.fn(() =>
      Promise.resolve({ items: [], unplaced: 0 }),
    ),
    fieldVehicles: vi.fn(() => Promise.resolve({ items: [], unplaced: 0 })),
    fieldParTeams: vi.fn(() => Promise.resolve({ items: [] })),
    // OS26: the shared intervention field map, empty by default.
    fieldDrawingMap: vi.fn((id: string) =>
      Promise.resolve({
        incident: {
          id,
          title: null,
          category: "fire",
          status: "open",
          gouvernorat_code: null,
          centroid: null,
          closed_at: null,
          frozen: false,
        },
        symbols: [],
        drawings: [],
        alerts: [],
        warnings: [],
        vehicles: null,
        teams: null,
        can_draw: false,
        can_propose: false,
        at: "2026-11-19T08:00:00Z",
      }),
    ),
    fieldDrawingHistory: vi.fn(() => Promise.resolve([])),
    fieldDrawingLayer: vi.fn(() => Promise.resolve({ items: [], symbols: [] })),
    addFieldDrawing: vi.fn(),
    editFieldDrawing: vi.fn(),
    deleteFieldDrawing: vi.fn(),
    proposeFieldWarning: vi.fn(),
    exportFieldDrawings: vi.fn(),
    // OS11: the Traccar link off, no devices.
    trackingLink: vi.fn(() =>
      Promise.resolve({
        base_url: null,
        token_set: false,
        enabled: false,
        mode: "pull" as const,
        push_secret_set: false,
        last_push_at: null,
        poll_s: 30,
        silence_s: 120,
        divergence_m: 500,
        down_after_s: 300,
        stale_days: 7,
        server_version: null,
        last_ok_at: null,
        last_error: null,
        last_error_at: null,
        last_fix_at: null,
        down_since: null,
        devices_synced_at: null,
        updated_by_name: null,
        updated_at: "2026-11-19T00:00:00Z",
        devices: 0,
        linked: 0,
        unmatched: 0,
      }),
    ),
    saveTrackingLink: vi.fn(),
    testTrackingLink: vi.fn(),
    newPushSecret: vi.fn(),
    syncTrackingDevices: vi.fn(),
    trackingDevices: vi.fn(() => Promise.resolve([])),
    patchTrackingDevice: vi.fn(),
    trackingGroups: vi.fn(() => Promise.resolve([])),
    patchTrackingGroup: vi.fn(),
    exportTrackingDevices: vi.fn(),
    vehicleCard: vi.fn(),
    // OS11 package B: no vehicle, no voucher, the default settings.
    odometerBoard: vi.fn(() => Promise.resolve([])),
    exportOdometer: vi.fn(),
    odometerFixes: vi.fn(() => Promise.resolve([])),
    exportOdometerFixes: vi.fn(),
    fixOdometer: vi.fn(),
    oilBoard: vi.fn(() => Promise.resolve([])),
    exportOil: vi.fn(),
    oilSummary: vi.fn(() => Promise.resolve([])),
    exportOilSummary: vi.fn(),
    oilHistory: vi.fn(() => Promise.resolve([])),
    recordOil: vi.fn(),
    editOil: vi.fn(),
    deleteOil: vi.fn(),
    vouchers: vi.fn(() => Promise.resolve([])),
    exportVouchers: vi.fn(),
    issueVoucher: vi.fn(),
    refuel: vi.fn(),
    cancelVoucher: vi.fn(),
    voucherPdf: vi.fn(),
    fuelBoard: vi.fn(() =>
      Promise.resolve({
        rows: [],
        anomalies: [],
        litres: 0,
        cost: 0,
        price: 2.205,
        fuels: [],
      }),
    ),
    // Stops outside the stations: no stop, no site, the default thresholds.
    stops: vi.fn(() => Promise.resolve([])),
    exportStops: vi.fn(),
    stopSummary: vi.fn(() =>
      Promise.resolve({
        rows: [],
        tracked: 0,
        vehicles: 0,
        stops: 0,
        hours: 0,
        open: 0,
        interventions: 0,
        ratio: null,
        median_minutes: null,
        sites: 0,
      }),
    ),
    exportStopSummary: vi.fn(),
    stopMonthly: vi.fn(() =>
      Promise.resolve({ months: [], rows: [], totals: [] }),
    ),
    exportStopMonthly: vi.fn(),
    stopHotspots: vi.fn(() => Promise.resolve([])),
    exportStopHotspots: vi.fn(),
    stopCandidates: vi.fn(() => Promise.resolve([])),
    reviewStop: vi.fn(),
    scanStops: vi.fn(),
    stopSettings: vi.fn(() =>
      Promise.resolve({
        stop_min_minutes: 5,
        stop_radius_m: 150,
        stop_site_m: 500,
        stop_long_hours: 4,
        stop_alert_minutes: 15,
        stops_scanned_on: null,
        updated_by_name: null,
      }),
    ),
    saveStopSettings: vi.fn(),
    stopSites: vi.fn(() => Promise.resolve([])),
    exportStopSites: vi.fn(),
    addStopSite: vi.fn(),
    editStopSite: vi.fn(),
    archiveStopSite: vi.fn(),
    stopLayer: vi.fn(() => Promise.resolve({ stops: [], sites: [] })),
    exportFuel: vi.fn(),
    costBoard: vi.fn(() =>
      Promise.resolve({
        start: "2026-10-21",
        end: "2026-11-19",
        cmp_start: "2026-09-21",
        cmp_end: "2026-10-20",
        rows: [],
        totals: {
          fuel: 0,
          oil: 0,
          maintenance: 0,
          parts: 0,
          total: 0,
          previous: 0,
          km: 0,
          per_km: null,
          interventions: 0,
          missions: 0,
          repairs: 0,
        },
      }),
    ),
    exportCosts: vi.fn(),
    fuelMonth: vi.fn(),
    exportFuelMonth: vi.fn(),
    fuelConsumption: vi.fn(),
    exportFuelConsumption: vi.fn(),
    saveFuelBudget: vi.fn(),
    fuelReport: vi.fn(),
    saveFuelTank: vi.fn(),
    decideFuel: vi.fn(),
    closeFuelMonth: vi.fn(),
    fuelCards: vi.fn(),
    cardsOverview: vi.fn(),
    exportCardsOverview: vi.fn(),
    setCardNumber: vi.fn(),
    exportFuelCards: vi.fn(),
    cardMoves: vi.fn(),
    exportCardMoves: vi.fn(),
    loadMainCard: vi.fn(),
    topupCard: vi.fn(),
    cancelCardMove: vi.fn(),
    kitPrices: vi.fn(),
    saveKitPrices: vi.fn(),
    kitPricesExport: vi.fn(),
    fleetSettings: vi.fn(),
    saveFleetSettings: vi.fn(),
    // The four boards of the menu of 20 systems (2026-11-13).
    visionOverview: vi.fn(() =>
      Promise.resolve({
        hours: 24,
        counts: { fire: 0, smoke: 0, person: 0 },
        confirmed: 0,
        danger: { high: 0, medium: 0, low: 0 },
        watching: 0,
        alert_confidence: 0.6,
        items: [],
      }),
    ),
    forecastOverview: vi.fn(() =>
      Promise.resolve({
        hours: 48,
        from: "2026-11-13T00:00:00Z",
        simulated: false,
        gouvernorats: [],
        runs: [],
      }),
    ),
    citizensOverview: vi.fn(() =>
      Promise.resolve({ days: 90, national: {}, gouvernorats: [] }),
    ),
    adminBoardOverview: vi.fn(),
    // OS3: the fleet, the live coverage and the access profiles.
    fleetVehicles: vi.fn(() =>
      Promise.resolve({
        items: [],
        can_edit: false,
        can_set_state: false,
        can_maintain: false,
      }),
    ),
    // OS17: the large screens of the centres.
    screens: vi.fn(() => Promise.resolve([])),
    pairScreen: vi.fn(),
    updateScreen: vi.fn(),
    revokeScreen: vi.fn(() => Promise.resolve(undefined)),
    screenPreview: vi.fn(),
    screenItems: vi.fn(() => Promise.resolve([])),
    addScreenItem: vi.fn(),
    withdrawScreenItem: vi.fn(() => Promise.resolve(undefined)),
    removeScreenKind: vi.fn(() => Promise.resolve(undefined)),
    hideScreenKind: vi.fn(() => Promise.resolve(undefined)),
    showScreenKind: vi.fn(() => Promise.resolve(undefined)),
    updateScreenItem: vi.fn(),
    screenKinds: vi.fn(() => Promise.resolve(SCREEN_KINDS)),
    addScreenKind: vi.fn(),
    updateScreenKind: vi.fn(),
    setVehicleState: vi.fn(),
    startMaintenance: vi.fn(),
    endMaintenance: vi.fn(),
    retireVehicle: vi.fn(),
    vehicleEvents: vi.fn(() => Promise.resolve({ items: [] })),
    coverage: vi.fn(),
    // OS3 follow-ups: the orders to the crews, the cost of a stay, the monthly report.
    repositionOrders: vi.fn(() =>
      Promise.resolve({ items: [], ack_minutes: 2 }),
    ),
    setEventCost: vi.fn(),
    fleetReport: vi.fn(),
    featureProfiles: vi.fn(() => Promise.resolve([])),
    saveFeatureProfile: vi.fn(),
    deleteFeatureProfile: vi.fn(),
    assignFeatureProfile: vi.fn(),
    profileAssignments: vi.fn(() => Promise.resolve([])),
    revokeProfileAssignment: vi.fn(),
    // Phase H1: personnel management.
    personnelUnits: vi.fn(() => Promise.resolve([])),
    personnelAgents: vi.fn(() =>
      Promise.resolve({ on: "2026-11-08", items: [], can_edit: false }),
    ),
    createPersonnelAgent: vi.fn(),
    updatePersonnelAgent: vi.fn(),
    agentFile: vi.fn(),
    addPersonnelEvent: vi.fn(),
    cancelPersonnelEvent: vi.fn(),
    // OS16 continuous training (each test gives what it reads).
    trainingMeta: vi.fn(),
    trainingSettings: vi.fn(),
    trainingTopics: vi.fn(),
    createTrainingTopic: vi.fn(),
    updateTrainingTopic: vi.fn(),
    trainingTopicVisibility: vi.fn(),
    deleteTrainingTopic: vi.fn(),
    trainingLessons: vi.fn(),
    trainingLesson: vi.fn(),
    createTrainingLesson: vi.fn(),
    updateTrainingLesson: vi.fn(),
    setTrainingLessonQuestions: vi.fn(),
    publishTrainingLesson: vi.fn(),
    discardTrainingLessonUpdate: vi.fn(),
    archiveTrainingLesson: vi.fn(),
    trainingLessonVisibility: vi.fn(),
    draftTrainingQuestions: vi.fn(),
    trainingQuestions: vi.fn(),
    createTrainingQuestion: vi.fn(),
    updateTrainingQuestion: vi.fn(),
    publishTrainingQuestion: vi.fn(),
    discardTrainingQuestionUpdate: vi.fn(),
    reviewTrainingQuestion: vi.fn(),
    trainingQuestionVisibility: vi.fn(),
    importTrainingQuestions: vi.fn(),
    trainingMedia: vi.fn(),
    updateTrainingMedia: vi.fn(),
    trainingMediaVisibility: vi.fn(),
    trainingMediaUrl: vi.fn(),
    trainingSync: vi.fn(),
    trainingCampaigns: vi.fn(),
    trainingCampaign: vi.fn(),
    launchTrainingCampaign: vi.fn(),
    closeTrainingCampaign: vi.fn(),
    trainingBoard: vi.fn(),
    trainingSheet: vi.fn(),
    trainingSheetExport: vi.fn(),
    trainingSuggestions: vi.fn(),
    decideTrainingSuggestion: vi.fn(),
    trainingSlots: vi.fn(),
    createTrainingSlot: vi.fn(),
    cancelTrainingSlot: vi.fn(),
    agentTraining: vi.fn(),
    assignTraining: vi.fn(),
    cancelTrainingAssignment: vi.fn(),
    absences: vi.fn(() =>
      Promise.resolve({
        start: "2026-11-01",
        end: "2026-11-30",
        items: [],
        can_edit: false,
      }),
    ),
    createAbsence: vi.fn(),
    updateAbsence: vi.fn(),
    cancelAbsence: vi.fn(),
    strength: vi.fn(),
    reports: vi.fn(() => Promise.resolve({ items: [], next_cursor: null })),
    report: vi.fn(),
    // Phase N: a report entered by a room.
    enterReport: vi.fn(),
    // Phase S: SNACR and the strategies menu.
    snacr: vi.fn(),
    snacrAnalysis: vi.fn(),
    importSnacr: vi.fn(),
    previewSnacr: vi.fn(),
    simulateSnacr: vi.fn(),
    liveSnacr: vi.fn(),
    deleteSnacrYear: vi.fn(),
    snacrUnmatched: vi.fn(() => Promise.resolve([])),
    snacrAliases: vi.fn(() => Promise.resolve([])),
    addSnacrAlias: vi.fn(),
    specialRisks: vi.fn(() => Promise.resolve([])),
    saveSpecialRisk: vi.fn(),
    deleteSpecialRisk: vi.fn(),
    snacrPlans: vi.fn(() => Promise.resolve([])),
    snacrPlan: vi.fn(),
    createSnacrPlan: vi.fn(),
    approveSnacrPlan: vi.fn(),
    snacrPlanPdf: vi.fn(),
    snacrStudies: vi.fn(() => Promise.resolve([])),
    snacrStudy: vi.fn(),
    launchSnacrStudy: vi.fn(),
    snacrStudyExport: vi.fn(),
    // Phase 2: the damage tables and the reference lists.
    importSnacrDamages: vi.fn(),
    snacrDamages: vi.fn(() => Promise.resolve([])),
    references: vi.fn(() => Promise.resolve(REFERENCES)),
    addReference: vi.fn(),
    changeReference: vi.fn(),
    referencesExport: vi.fn(),
    strategyItems: vi.fn(() =>
      Promise.resolve({ items: [], can_manage: false }),
    ),
    strategyItem: vi.fn(),
    saveStrategyItem: vi.fn(),
    deleteStrategyItem: vi.fn(),
    changeStatus: vi.fn(),
    incidents: vi.fn(() => Promise.resolve({ items: [], next_cursor: null })),
    incident: vi.fn(),
    linkIncident: vi.fn(),
    detachIncident: vi.fn(),
    dismissSuggestion: vi.fn(),
    mergeIncident: vi.fn(),
    aiSettings: vi.fn(),
    saveAiSettings: vi.fn(),
    aiStatus: vi.fn(() => Promise.resolve(AI_STATUS_READY)),
    environment: vi.fn(() => Promise.resolve({ banner: null })),
    orgs: vi.fn(() => Promise.resolve({ items: [], next_cursor: null })),
    org: vi.fn(),
    orgReports: vi.fn(() => Promise.resolve({ items: [], next_cursor: null })),
    orgDocumentVersions: vi.fn(() => Promise.resolve([])),
    orgDocumentDownload: vi.fn(() =>
      Promise.resolve({ url: "https://s3.example/doc?sig=x" }),
    ),
    certificatePdf: vi.fn(() =>
      Promise.resolve({ url: "https://s3.example/cert.pdf?sig=x" }),
    ),
    orgsMap: vi.fn(() =>
      Promise.resolve({ type: "FeatureCollection" as const, features: [] }),
    ),
    orgEvents: vi.fn(() => Promise.resolve([])),
    reviewOrg: vi.fn(),
    certificates: vi.fn(() =>
      Promise.resolve({ items: [], next_cursor: null }),
    ),
    reviewCertificate: vi.fn(),
    revokeCertificate: vi.fn(),
    // Phase P4a: teams on duty and the leaders' phones.
    shifts: vi.fn(() => Promise.resolve([])),
    crewDevices: vi.fn(() => Promise.resolve([])),
    revokeCrewDevice: vi.fn(),
    markAlertSeen: vi.fn(),
    // Phase F: the staff app's agents and the mission point picked on the map.
    fieldAgents: vi.fn(() => Promise.resolve([])),
    createFieldAgent: vi.fn(),
    updateFieldAgent: vi.fn(),
    renewFieldCode: vi.fn(),
    disableFieldAgent: vi.fn(),
    setAssignmentTarget: vi.fn(),
    reportTemplates: vi.fn(() => Promise.resolve([])),
    createTemplate: vi.fn(),
    editTemplate: vi.fn(),
    approveTemplate: vi.fn(),
    retireTemplate: vi.fn(),
    discardTemplate: vi.fn(),
    ...fakeOpsApi(),
    ...fakeStreamsApi(),
    ...fakePhase7Api(),
    ...fakePhase8Api(),
    ...fakePhase9Api(),
    ...fakePreventionApi(),
    ...fakeLayersApi(),
    ...fakeCoastalApi(),
    // OS1: the CAP 1.2 copies (hidden by default, so nothing asks for them).
    messageCap: vi.fn(() =>
      Promise.resolve({
        enabled: false,
        public: false,
        exportable: false,
        proposed: null,
        items: [],
      }),
    ),
    beachCap: vi.fn(() => Promise.resolve([])),
    capPartners: vi.fn(() => Promise.resolve([])),
    addCapPartner: vi.fn(),
    revokeCapPartner: vi.fn(),
    ...fakeProgrammesApi(),
    ...fakeCrisisApi(),
    ...fakeRegisterApi(),
    ...fakeScheduleApi(),
    ...fakeInventoryApi(),
    ...fakeBasemapApi(),
    ...fakeGuideApi(),
    ...fakeContactApi(),
    ...fakeSafetyApi(),
    ...fakeDoctorsApi(),
    ...fakeFeaturesApi(),
    ...fakeWindowApi(),
    ...fakeDrillApi(),
    ...fakeSensorsApi(),
    ...fakeTowersApi(),
    ...fakeDronesApi(),
    // Phase I2: the periodic inspections.
    ...fakeInspectionsApi(),
    ...fakeChecklistApi(),
    ...fakeModelCardsApi(),
    ...fakeLearningApi(),
    // OS13: no fire readiness proposal, no zone.
    fireReadiness: vi.fn(() =>
      Promise.resolve({
        day: "2026-07-15",
        in_season: true,
        actions: {},
        actions_simulated: true,
        compute_after: "06:30",
        remind_at: "09:00",
        proposals: [],
        climate_points: 0,
        climate_simulated: false,
      }),
    ),
    fireReadinessZones: vi.fn(() =>
      Promise.resolve({
        type: "FeatureCollection" as const,
        day: "2026-07-15",
        features: [],
        simulated: false,
      }),
    ),
    fireReadinessZone: vi.fn(),
    decideFireReadiness: vi.fn(),
    // OS23: no river point, no SPI cell, no Copernicus key.
    rivers: vi.fn(() =>
      Promise.resolve({
        items: [],
        attribution: "",
        simulated: false,
        probability: 0.3,
        horizon_days: 10,
      }),
    ),
    river: vi.fn(),
    setRiverEnabled: vi.fn(),
    addRiver: vi.fn(),
    archiveRiver: vi.fn(),
    weatherRules: vi.fn(() => Promise.resolve([])),
    setWeatherRules: vi.fn(() => Promise.resolve([])),
    spi: vi.fn((scale: number) =>
      Promise.resolve({
        scale,
        year: null,
        month: null,
        step_deg: 0.25,
        first_year: null,
        last_year: null,
        cells: [],
        simulated: false,
        points_total: 0,
      }),
    ),
    sourceKey: vi.fn((_source: string) =>
      Promise.resolve({
        has_key: false,
        key_hint: null,
        last_test_ok: null,
        last_test_at: null,
        last_test_detail: null,
      }),
    ),
    saveSourceKey: vi.fn(),
    testSourceKey: vi.fn(),
    // OS6: no kit standard, no lot on any vehicle.
    kitItems: vi.fn(() =>
      Promise.resolve({
        items: [],
        standards: [],
        warn_days: 30,
        can_edit_standard: false,
      }),
    ),
    saveKitStandard: vi.fn(),
    kitStates: vi.fn(() => Promise.resolve({ items: [] })),
    vehicleKit: vi.fn(),
    addKitLot: vi.fn(),
    correctKitLot: vi.fn(),
    removeKitLot: vi.fn(),
    kitOverview: vi.fn(() =>
      Promise.resolve({
        vehicles: 0,
        complete: 0,
        short: 0,
        essential_short: 0,
        expiring_lots: 0,
        expiring: [],
        requests: [],
        usage: [],
        month: "2026-07",
        warn_days: 30,
        can_manage: false,
      }),
    ),
    kitAccounting: vi.fn(() =>
      Promise.resolve({
        month: "2026-07",
        units: [],
        missions: 0,
        distance_km: 0,
        without_odometer: 0,
        fuel_price: 2.205,
        fuel_l: 0,
        fuel_cost: 0,
        without_fuel: 0,
        incidents: [],
      }),
    ),
    kitAccountingExport: vi.fn(),
    exportTable: vi.fn(() =>
      Promise.resolve({
        blob: new Blob(["x"]),
        filename: "e-himaya-table.csv",
      }),
    ),
    // OS4: no duty, no request; the rules are the [SIM] defaults.
    exchangeOverview: vi.fn(() =>
      Promise.resolve({
        gouvernorat_code: 61,
        rules: {
          approval: "room_chief" as const,
          min_rest_h: 24,
          max_swaps_month: 2,
          notice_h: 12,
          volunteers_fill: false,
          widen_after_min: 30,
          checkin_method: "code_or_place" as const,
          checkin_radius_m: 200,
          late_after_min: 15,
          absent_after_min: 60,
          gouvernorat_code: 61,
          simulated: true,
          updated_by_name: null,
          updated_at: null,
          can_edit: false,
        },
        requests: [],
        duties: [],
        counts: { to_approve: 0, open: 0, waiting: 0, approved_month: 0 },
        can_approve: false,
        can_post: false,
        can_crew: false,
        can_mark: false,
      }),
    ),
    approveExchange: vi.fn(),
    refuseExchange: vi.fn(),
    withdrawOpenShift: vi.fn(),
    postOpenShift: vi.fn(),
    saveCrew: vi.fn(),
    rotateCrews: vi.fn(),
    exchangeAgents: vi.fn(() => Promise.resolve([])),
    saveExchangeRules: vi.fn(),
    markAttendance: vi.fn(),
    exchangeStats: vi.fn(() =>
      Promise.resolve({ gouvernorat_code: 61, month: "2026-07-01", rows: [] }),
    ),
    stationCode: vi.fn(),
    crewLog: vi.fn(),
    anomalies: vi.fn(() => Promise.resolve({ enabled: true, items: [] })),
    boundaries: vi.fn(() =>
      Promise.resolve({ type: "FeatureCollection" as const, features: [] }),
    ),
    delegationCounts: vi.fn(() => Promise.resolve([])),
    places: vi.fn(() => Promise.resolve([])),
    createPlace: vi.fn(
      (body: {
        name: string;
        kind: "critical" | "important" | "other";
        note: string | null;
        lat: number;
        lon: number;
      }) =>
        Promise.resolve({
          id: "place-1",
          ...body,
          gouvernorat_code: 61,
          delegation_id: 6114,
          created_by_name: null,
          created_at: "2026-10-30T00:00:00Z",
          updated_by_name: null,
          updated_at: "2026-10-30T00:00:00Z",
        }),
    ),
    updatePlace: vi.fn(() => Promise.reject(new Error("not used"))),
    deletePlace: vi.fn(() => Promise.resolve(undefined)),
    gouvernorats: vi.fn(() =>
      Promise.resolve([
        {
          code: 11,
          iso_code: "TN-11",
          name: "تونس",
          name_ar: "تونس",
          name_fr: "Tunis",
          delegation_count: 21,
        },
        {
          code: 61,
          iso_code: "TN-61",
          name: "صفاقس",
          name_ar: "صفاقس",
          name_fr: "Sfax",
          delegation_count: 16,
        },
      ]),
    ),
    // Phase H5: system logs and the change journal.
    systemLogs: vi.fn(() => Promise.resolve({ items: [], query: "" })),
    systemLogSummary: vi.fn(() => Promise.resolve({ hours: 24, services: [] })),
    monitoringFrames: vi.fn(() => Promise.resolve({ url: null, boards: [] })),
    changes: vi.fn(() => Promise.resolve({ items: [], next_cursor: null })),
    changeSummary: vi.fn(() =>
      Promise.resolve({
        hours: 24,
        total: 0,
        by_op: [],
        by_schema: [],
        by_actor_kind: [],
        tables: [],
      }),
    ),
    // The SQL window (docs/sql/console.md).
    sqlConnections: vi.fn(() => Promise.resolve([])),
    sqlTestConnection: vi.fn(),
    sqlSchema: vi.fn(() => Promise.resolve([])),
    sqlExamples: vi.fn(() => Promise.resolve([])),
    sqlQuery: vi.fn(),
    sqlExport: vi.fn(),
    sqlHistory: vi.fn(() => Promise.resolve([])),
    sqlEditHistory: vi.fn(),
    sqlDeleteHistory: vi.fn(),
    repoMap: vi.fn(() =>
      Promise.resolve({
        nodes: [],
        edges: [],
        routes: 0,
        generated_at: "2026-11-09T22:00:00Z",
      }),
    ),
    // OS2: guided call-taking cards.
    callCards: vi.fn(() => Promise.resolve({ cards: [] })),
    createCardDraft: vi.fn(),
    updateCardDraft: vi.fn(),
    discardCardDraft: vi.fn(),
    validateCardMedical: vi.fn(),
    approveCard: vi.fn(),
    cardReview: vi.fn(() => Promise.resolve({ items: [], done: 0, total: 0 })),
    setCardReviewers: vi.fn(),
    confirmCard: vi.fn(),
    submitCard: vi.fn(),
    returnCard: vi.fn(),
    cardStats: vi.fn(() =>
      Promise.resolve({
        days: 30,
        since: "2026-10-14T00:00:00Z",
        room: null,
        total: {
          entered: 0,
          with_card: 0,
          median_with_s: null,
          median_without_s: null,
          p90_s: null,
          field_checked: 0,
          field_confirmed: 0,
        },
        national: {
          entered: 0,
          with_card: 0,
          median_with_s: null,
          median_without_s: null,
          p90_s: null,
          field_checked: 0,
          field_confirmed: 0,
        },
        rooms: [],
        cards: [],
      }),
    ),
    reportCallCard: vi.fn(() =>
      Promise.reject(new ApiError(404, "no_call_card")),
    ),
    // OS8: address warnings.
    awCategories: vi.fn(() => Promise.resolve([])),
    awSaveCategory: vi.fn(),
    awMarkers: vi.fn(() =>
      Promise.resolve({
        items: [],
        counts: { active: 0, pending: 0, review_due: 0, personal: 0 },
      }),
    ),
    awCreate: vi.fn(),
    awDecide: vi.fn(),
    awImportOrgs: vi.fn(() => Promise.resolve({ created: 0 })),
    awReveals: vi.fn(() => Promise.resolve([])),
    awReminders: vi.fn(() =>
      Promise.resolve({
        late: [],
        soon: [],
        disputes: 0,
        settings: {
          hour: 8,
          ahead_days: 30,
          manager_days: 7,
          central_days: 30,
        },
      }),
    ),
    awRequestCheck: vi.fn(),
    awIncident: vi.fn((id: string) =>
      Promise.resolve({
        incident_id: id,
        incident_kind: "fire",
        location: null,
        items: [],
        unread: 0,
      }),
    ),
    awAck: vi.fn(),
    awReveal: vi.fn(),
    // OS20: informing the partner bodies by phone.
    liaisonBodies: vi.fn(() => Promise.resolve([])),
    liaisonBody: vi.fn(),
    liaisonCreateBody: vi.fn(),
    liaisonPatchBody: vi.fn(),
    liaisonArchiveBody: vi.fn(),
    liaisonBodyMode: vi.fn(),
    liaisonNameAccountsManager: vi.fn(),
    liaisonWithdrawAccountsManager: vi.fn(),
    liaisonBodyAccounts: vi.fn(() => Promise.resolve([])),
    liaisonRequestBodyAccount: vi.fn(),
    liaisonBodyAccountQueue: vi.fn(() => Promise.resolve([])),
    liaisonExportBodyAccounts: vi.fn(),
    liaisonApproveBodyAccount: vi.fn(),
    liaisonRefuseBodyAccount: vi.fn(),
    liaisonSuspendBodyAccount: vi.fn(),
    liaisonReactivateBodyAccount: vi.fn(),
    liaisonAddOfficial: vi.fn(),
    liaisonArchiveOfficial: vi.fn(),
    liaisonPatchOfficial: vi.fn(),
    liaisonRestoreBody: vi.fn(),
    liaisonRestoreOfficial: vi.fn(),
    liaisonIncident: vi.fn((id: string) =>
      Promise.resolve({
        incident_id: id,
        gouvernorat_code: null,
        level: null,
        parties: [],
        suggestions: [],
      }),
    ),
    liaisonSetLevel: vi.fn(),
    liaisonPicker: vi.fn(() =>
      Promise.resolve({ suggestions: [], used_before: [], history: [] }),
    ),
    liaisonAddParties: vi.fn(),
    liaisonRemoveParty: vi.fn(),
    liaisonAddCall: vi.fn(),
    liaisonFollowUps: vi.fn(() => Promise.resolve([])),
    liaisonFollowUpDone: vi.fn(),
    liaisonCalls: vi.fn(() => Promise.resolve([])),
    liaisonHistory: vi.fn(() => Promise.resolve([])),
    liaisonAgreement: vi.fn(),
    liaisonPutAgreement: vi.fn(),
    liaisonNewKey: vi.fn(),
    liaisonTestLink: vi.fn(),
    liaisonShareOffer: vi.fn(),
    liaisonShare: vi.fn(),
    liaisonShareUpdate: vi.fn(),
    liaisonHandOver: vi.fn(),
    liaisonMessage: vi.fn(),
    liaisonInbox: vi.fn(() => Promise.resolve([])),
    liaisonInboxCreate: vi.fn(),
    liaisonInboxLink: vi.fn(),
    liaisonInboxDecline: vi.fn(),
    liaisonInboxSim: vi.fn(),
    liaisonExchange: vi.fn(() => Promise.resolve([])),
    liaisonExchangeDetail: vi.fn(),
    // OS25: the life of a report.
    incidentLife: vi.fn((id: string) =>
      Promise.resolve({
        incident_id: id,
        status: "open",
        stage: "received",
        closed: false,
        steps: [],
        units: [],
        partners: [],
      }),
    ),
    lifeLines: vi.fn(() => Promise.resolve([])),
    exportLife: vi.fn(),
    // Crisis management (Yamen 2026-12-02): the national crisis of an intervention and the incoming instructions.
    nationalCrisis: vi.fn((incidentId: string) =>
      Promise.resolve({
        active: null,
        history: [],
        committee_gate: false,
        can_activate: false,
        incident_id: incidentId,
      }),
    ),
    activateNationalCrisis: vi.fn(),
    endNationalCrisis: vi.fn(),
    incomingInstructions: vi.fn(() => Promise.resolve([])),
    addInstruction: vi.fn(),
    updateInstruction: vi.fn(),
    archiveInstruction: vi.fn(),
    exportInstructions: vi.fn(),
    directiveRegister: vi.fn(() => Promise.resolve([])),
    exportDirectiveRegister: vi.fn(),
    // OS7: crew accountability in danger zones.
    parIncidents: vi.fn(() => Promise.resolve([])),
    parBoard: vi.fn(),
    parSetting: vi.fn(() =>
      Promise.reject(new ApiError(404, "not_found", "Not Found")),
    ),
    parSaveSetting: vi.fn(),
    parSetNext: vi.fn(),
    parClearNext: vi.fn(),
    parPause: vi.fn(),
    parResume: vi.fn(),
    parCheckAll: vi.fn(),
    parTeam: vi.fn(),
    parMissing: vi.fn(),
    parClose: vi.fn(),
    // OS12: no unit has a sheet yet.
    unitLogs: vi.fn(() => Promise.resolve([])),
    // IL1: the actual incident locations and the general count.
    sitesBoard: vi.fn(() =>
      Promise.resolve({
        from: "2026-10-19",
        to: "2026-11-17",
        rules: {
          radius_m: 50,
          accuracy_max_m: 30,
          repeat: 3,
          repeat_months: 12,
        },
        kinds: [],
        totals: { interventions: 0, places: 0, recurring: 0, approximate: 0 },
        by_kind: [],
        places: [],
      }),
    ),
    sitesPlace: vi.fn(),
    // Data sync: nothing changed, and the periodic poll is off (tests drive the live channel themselves).
    syncChanges: vi.fn(() =>
      Promise.resolve({
        cursor: "0.0",
        items: [],
        rule: {
          surface: "dashboard",
          mode: "live" as const,
          every_s: 20,
          on: false,
          pulse: true,
          resurvey_days: 30,
        },
        reset: true,
      }),
    ),
    syncHistory: vi.fn(() => Promise.resolve([])),
    syncMonitor: vi.fn(() =>
      Promise.reject(new ApiError(403, "forbidden", "Forbidden")),
    ),
    syncLinks: vi.fn(() => Promise.resolve([])),
    setSyncLink: vi.fn(() => Promise.resolve(undefined)),
    dismissSyncLink: vi.fn(() => Promise.resolve(undefined)),
    sitesSuggest: vi.fn(),
    sitesExport: vi.fn(),
    sitesCompare: vi.fn(),
    sitesCompareExport: vi.fn(),
    // AU1: the auditor's window; no note was ever sent to the caller («المراسلات» shows nothing).
    auditSummary: vi.fn(),
    auditChanges: vi.fn(),
    auditExport: vi.fn(),
    auditAccounts: vi.fn(),
    auditAccountHistory: vi.fn(),
    auditPermissions: vi.fn(),
    auditReadiness: vi.fn(),
    auditLog: vi.fn(),
    auditNotes: vi.fn(),
    sendAuditNote: vi.fn(),
    auditorInbox: vi.fn(() => Promise.resolve({ items: [], unopened: 0 })),
    openAuditorNote: vi.fn(),
    unitLog: vi.fn(),
    unitLogPrint: vi.fn(),
    unitLogRemind: vi.fn(),
    axisUnitLogs: vi.fn(() => Promise.resolve([])),
    axisUnitLogsPrint: vi.fn(),
    // OS5: kinds singled out in the menu, health institutions' accounts and capacity (none by default).
    menuKinds: vi.fn(() => Promise.resolve([])),
    orgKinds: vi.fn(() => Promise.resolve({ shown: true, kinds: [] })),
    patchOrgKind: vi.fn(),
    setKindMenu: vi.fn(),
    hospitalAccounts: vi.fn(() => Promise.resolve([])),
    activateAccount: vi.fn(),
    refuseAccount: vi.fn(),
    suspendAccount: vi.fn(),
    healthOrgs: vi.fn(() => Promise.resolve([])),
    nominalList: vi.fn(() => Promise.resolve(null)),
    hospitalProposals: vi.fn(() => Promise.resolve([])),
    decideProposal: vi.fn(),
    hospitalSpecialties: vi.fn(() => Promise.resolve([])),
    mergeSpecialty: vi.fn(),
    axisCapacity: vi.fn(),
    activateCapacity: vi.fn(),
    stopCapacity: vi.fn(),
    decideTransport: vi.fn(),
    hospitalsMap: vi.fn(() => Promise.resolve([])),
    // OS21 securings: every call a mock, none answered.
    ...(Object.fromEntries(
      Object.keys(securingsApi({} as ApiClient)).map((k) => [k, vi.fn()]),
    ) as unknown as ReturnType<typeof securingsApi>),
    // FS1 field survey: every call a mock, none answered.
    survey: Object.fromEntries(
      Object.keys(surveyApi({} as ApiClient)).map((k) => [k, vi.fn()]),
    ) as unknown as StaffApi["survey"],
    ...overrides,
  };
}

export function renderApp(
  ui: ReactNode,
  options: {
    api?: StaffApi;
    auth?: AuthService;
    lang?: Language;
    path?: string;
    route?: string;
    createStreamSession?: Services["createStreamSession"];
    sipEngine?: FakeSipEngine;
  } = {},
) {
  const i18n = createI18n(options.lang ?? "ar");
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const api = options.api ?? fakeApi();
  const auth = options.auth ?? fakeAuth(OPERATOR_CLAIMS);
  const sipEngine = options.sipEngine ?? new FakeSipEngine();
  const utils = render(
    <I18nextProvider i18n={i18n}>
      <ServicesProvider
        services={{
          api,
          auth,
          liveUrl: "ws://test/api/v1/staff/live",
          createSocket: (url) => new FakeWebSocket(url),
          mapStyleUrl: null,
          createStreamSession:
            options.createStreamSession ?? ((o) => new FakeStreamSession(o)),
          createSipEngine: () => Promise.resolve(sipEngine),
        }}
      >
        <QueryClientProvider client={queryClient}>
          <AuthProvider>
            <LiveProvider>
              <SoftphoneProvider>
                <FiltersProvider>
                  <MemoryRouter initialEntries={[options.path ?? "/"]}>
                    <Routes>
                      <Route path={options.route ?? "*"} element={ui} />
                    </Routes>
                  </MemoryRouter>
                </FiltersProvider>
              </SoftphoneProvider>
            </LiveProvider>
          </AuthProvider>
        </QueryClientProvider>
      </ServicesProvider>
    </I18nextProvider>,
  );
  return { ...utils, api, auth, i18n, queryClient, sipEngine };
}
