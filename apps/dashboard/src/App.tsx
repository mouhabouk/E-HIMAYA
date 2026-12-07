import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { i18n } from "i18next";
import {
  lazy,
  Suspense,
  useState,
  type ComponentType,
  type ReactNode,
} from "react";
import { I18nextProvider } from "react-i18next";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router";
import { RequireAuth } from "./auth/RequireAuth";
import { Loading } from "./components/Feedback";
import { Layout } from "./components/Layout";
import { AuthProvider, LendRoles, useAuth } from "./context/auth";
import {
  allowed,
  featureOfPath,
  lentRoles,
  pageOf,
  useMyFeatures,
} from "./lib/features";
import { FiltersProvider } from "./context/filters";
import { LiveProvider } from "./context/live";
import { ServicesProvider, type Services } from "./context/services";
import { SoftphoneProvider } from "./context/softphone";
import { isApiError } from "./lib/api";
import {
  canEditAiSettings,
  canReadModelCards,
  canOpenLearning,
  canEditTips,
  canHandleContact,
  canOpenCoastal,
  canOpenProgrammes,
  canOpenSnacr,
  canOpenAxes,
  canOpenDisasters,
  canEnterReports,
  canOpenCommand,
  canOpenRegister,
  canOpenSchedule,
  canOpenInventory,
  canOpenLayers,
  canManageAccounts,
  canManagePermissions,
  canManageFieldAgents,
  canOpenCrew,
  canOpenBreakGlass,
  canReadPlatformSettings,
  canReadScopedAudit,
  canSeeNationalQueues,
  canManageSchedules,
  canMonitorPerformance,
  canReadAnalytics,
  canReadKnowledge,
  canReadRewards,
  canRunScenarios,
  canSeeRewardActivity,
  canReadOrgs,
  canReviewOrgs,
  canReadResources,
  canManageMedicalCommittee,
  canReadPersonnel,
  canManageInspections,
  canReadInspectionResults,
  canAdministerInspections,
  canReadCoverage,
  canReadFleet,
  canReadTracking,
  canReadUpkeep,
  canOpenVehicleCard,
  canReviewDoctors,
  canReviewWeatherSuggestions,
  canReadFireReadiness,
  canReadForecastSources,
  canUseNotifications,
  hasReadAccess,
  canOpenMap,
  isCommittee,
  landingPath,
  canReadAddressWarnings,
  canReadLiaison,
  canReadPar,
  canReadCallCards,
  canReadRoomGuide,
} from "./lib/roles";
import type { StaffIdentity } from "./auth/identity";
import { AccountsPage } from "./pages/AccountsPage";
import { AiSettingsPage } from "./pages/AiSettingsPage";
import { ModelCardsPage } from "./pages/ModelCardsPage";
import { LearningPage } from "./pages/LearningPage";
import { canReadSystemTrail } from "./lib/systemApi";
import { AuditPage } from "./pages/AuditPage";
import { ChangesPage } from "./pages/ChangesPage";
import { SystemLogsPage } from "./pages/SystemLogsPage";
import { SqlConsolePage } from "./pages/SqlConsolePage";
import { RepoMapPage } from "./pages/RepoMapPage";
import { canUseDevTools } from "./lib/repoMap";
import { canUseSqlConsole } from "./lib/sqlApi";
import { BreakGlassPage } from "./pages/BreakGlassPage";
import { GeoQueuePage } from "./pages/GeoQueuePage";
import { LateReportsPage } from "./pages/LateReportsPage";
import { ResourceRequestsPage } from "./pages/ResourceRequestsPage";
import { CrewPage } from "./pages/CrewPage";
import { FieldAgentsPage } from "./pages/FieldAgentsPage";
import { ReportTemplatesPage } from "./pages/ReportTemplatesPage";
import { SettingsPage } from "./pages/SettingsPage";
import { CallsPage } from "./pages/CallsPage";
import { CallbackPage } from "./pages/CallbackPage";
import { CertificatesPage } from "./pages/CertificatesPage";
import { PreventionPage, VisitPage } from "./pages/PreventionPages";
import { CounterPage } from "./pages/CounterPage";
import { CommitteePage } from "./pages/CommitteePage";
import { DoctorDetailPage } from "./pages/DoctorDetailPage";
import { DoctorsPage } from "./pages/DoctorsPage";
import { PersonnelFilePage, PersonnelPage } from "./pages/PersonnelPage";
import { TrainingPage } from "./pages/TrainingPage";
import { MedicalCommitteePage } from "./pages/MedicalCommitteePage";
import { HomePage } from "./pages/HomePage";
import { IncidentDetailPage } from "./pages/IncidentDetailPage";
import { IncidentsPage } from "./pages/IncidentsPage";
import { MapPage } from "./pages/MapPage";
import { NoAccessPage } from "./pages/NoAccessPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { NotificationEditorPage } from "./pages/NotificationEditorPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { OrgDetailPage } from "./pages/OrgDetailPage";
import { KindOrgsPage } from "./pages/KindOrgsPage";
import { seesKindLists } from "./lib/kindMenu";
import { OrgsPage } from "./pages/OrgsPage";
import { ReportDetailPage } from "./pages/ReportDetailPage";
import { ReportsPage } from "./pages/ReportsPage";
import { ResourcesPage } from "./pages/ResourcesPage";
import { ResourcesTabs } from "./components/ResourcesTabs";
import { AdminBoardPage, CitizensPage, ForecastPage, VisionPage } from "./pages/BoardsPages";
import { SafetyTipsPage } from "./pages/SafetyTipsPage";
import { StreamArchivePage } from "./pages/StreamArchivePage";
import { CamerasPage } from "./pages/CamerasPage";
import { AUDITOR_CHOICES } from "./components/LicenseIssuersCard";
import { StreamDetailPage } from "./pages/StreamDetailPage";
import { StreamsPage } from "./pages/StreamsPage";
import { StreamWallPage } from "./pages/StreamWallPage";
import { VolunteerDetailPage } from "./pages/VolunteerDetailPage";
import { VolunteersPage } from "./pages/VolunteersPage";
import { WeatherSuggestionsPage } from "./pages/WeatherSuggestionsPage";
import { FireReadinessPage } from "./pages/FireReadinessPage";
import { ForecastSourcesPage } from "./pages/ForecastSourcesPage";
import { ForecastSkillPage } from "./pages/ForecastSkillPage";
import { MenuOrderPage } from "./pages/MenuOrderPage";
import { SyncPage } from "./pages/SyncPage";
import { SystemsPage } from "./pages/SystemsPage";
import { canOpenAuditor } from "./lib/auditor";

// Phase 8 screens are loaded on demand: they bring the chart (uPlot) and Markdown (markdown-it, DOMPurify) code.
const page = <K extends string>(
  load: () => Promise<Record<K, ComponentType>>,
  name: K,
) => lazy(() => load().then((m) => ({ default: m[name] })));
const AnalyticsPage = page(
  () => import("./pages/AnalyticsPage"),
  "AnalyticsPage",
);
const AuditorPage = page(() => import("./pages/AuditorPage"), "AuditorPage");
const IncidentSitesPage = page(
  () => import("./pages/IncidentSitesPage"),
  "IncidentSitesPage",
);
const IncidentCountPage = page(
  () => import("./pages/IncidentSitesPage"),
  "IncidentCountPage",
);
const ScenariosPage = page(
  () => import("./pages/ScenariosPage"),
  "ScenariosPage",
);
const ScenarioDetailPage = page(
  () => import("./pages/ScenariosPage"),
  "ScenarioDetailPage",
);
const ReportsLibraryPage = page(
  () => import("./pages/ReportsLibraryPage"),
  "ReportsLibraryPage",
);
const ReportSchedulesPage = page(
  () => import("./pages/ReportSchedulesPage"),
  "ReportSchedulesPage",
);
const CommandPage = page(() => import("./pages/CommandPage"), "CommandPage");
const OpsRoomPage = page(() => import("./pages/OpsRoomPage"), "OpsRoomPage");
const AxesPage = page(() => import("./pages/AxesPage"), "AxesPage");
const CallCardsPage = page(() => import("./pages/CallCardsPage"), "CallCardsPage");
const AddressWarningsPage = page(() => import("./pages/AddressWarningsPage"), "AddressWarningsPage");
const LiaisonPage = page(() => import("./pages/LiaisonPage"), "LiaisonPage");
const ParPage = page(() => import("./pages/ParPage"), "ParPage");
const RoomGuidePage = page(() => import("./pages/RoomGuidePage"), "RoomGuidePage");
const RoomReportPage = page(
  () => import("./pages/RoomReportPage"),
  "RoomReportPage",
);
const DisastersPage = page(
  () => import("./pages/DisastersPage"),
  "DisastersPage",
);
const AxisPage = page(() => import("./pages/AxisPage"), "AxisPage");
// Phase L3b: register of plans, decisions and instructions.
const RegisterPage = page(() => import("./pages/RegisterPage"), "RegisterPage");
const RegisterDocumentPage = page(
  () => import("./pages/RegisterDocumentPage"),
  "RegisterDocumentPage",
);
// Phase PL1: intervention plans by hazard, read on the screen.
const PlansPage = page(() => import("./pages/PlansPage"), "PlansPage");
const PlanViewerPage = page(
  () => import("./pages/PlansPage"),
  "PlanViewerPage",
);
// Phase PL2: daily, weekly and monthly programmes of every gouvernorat.
const SchedulePage = lazy(() => import("./pages/SchedulePage").then((m) => ({ default: m.SchedulePage })));
const DispatchesPage = page(
  () => import("./pages/DispatchPages"),
  "DispatchesPage",
);
const DispatchPage = page(
  () => import("./pages/DispatchPages"),
  "DispatchPage",
);
const MemoryListPage = page(
  () => import("./pages/MemoryListPage"),
  "MemoryListPage",
);
const MemoryEntryPage = page(
  () => import("./pages/MemoryEntryPage"),
  "MemoryEntryPage",
);
const EventsLibraryPage = page(
  () => import("./pages/EventsLibraryPage"),
  "EventsLibraryPage",
);
const LibraryItemPage = page(
  () => import("./pages/EventsLibraryPage"),
  "LibraryItemPage",
);
const RewardRulesPage = page(
  () => import("./pages/RewardsPages"),
  "RewardRulesPage",
);
const RewardConfirmationsPage = page(
  () => import("./pages/RewardsPages"),
  "RewardConfirmationsPage",
);
const RewardNominationsPage = page(
  () => import("./pages/RewardsPages"),
  "RewardNominationsPage",
);
const RewardCertificatesPage = page(
  () => import("./pages/RewardsPages"),
  "RewardCertificatesPage",
);
const RewardLeaderboardPage = page(
  () => import("./pages/RewardsPages"),
  "RewardLeaderboardPage",
);
// Phase B1: map data layers (file import, preview map).
const LayersPage = page(() => import("./pages/LayersPage"), "LayersPage");
const SurveyPage = page(() => import("./pages/SurveyPage"), "SurveyPage");
const CoastalPage = page(() => import("./pages/CoastalPage"), "CoastalPage");
// Phase L2: seasonal programmes.
const ProgrammesPage = lazy(() =>
  import("./pages/ProgrammesPage").then((m) => ({ default: m.ProgrammesPage })),
);
const ProgrammeDetailPage = page(
  () => import("./pages/ProgrammeDetailPage"),
  "ProgrammeDetailPage",
);
// OS3: the fleet and its maintenance, the live coverage.
const FleetPage = lazy(() => import("./pages/FleetPage").then((m) => ({ default: m.FleetPage })));
const FleetTrackingCard = lazy(() => import("./pages/FleetPage").then((m) => ({ default: m.FleetTrackingCard })));
// OS17: the television of a centre, paired by a code, outside the agents' sign-in.
const ScreenPage = lazy(() => import("./pages/ScreenPage").then((m) => ({ default: m.ScreenPage })));
const CoveragePage = page(() => import("./pages/CoveragePage"), "CoveragePage");
// Phase I2: the periodic inspections (the inspectorate, the rooms' results, the administrator's bin).
const InspectionsPage = lazy(() => import("./pages/InspectionsPage").then((m) => ({ default: m.InspectionsPage })));
const InspectionRecordPage = page(() => import("./pages/InspectionsPage"), "InspectionRecordPage");
const InspectionResultsPage = lazy(() =>
  import("./pages/InspectionResultsPage").then((m) => ({ default: m.InspectionResultsPage })),
);
const InspectionAdminPage = page(() => import("./pages/InspectionAdminPage"), "InspectionAdminPage");
// Phase R1: resources register of every gouvernorat.
const InventoryPage = page(
  () => import("./pages/InventoryPage"),
  "InventoryPage",
);
const EmergencyGuidePage = page(
  () => import("./pages/EmergencyGuidePage"),
  "EmergencyGuidePage",
);
const ContactInboxPage = page(
  () => import("./pages/ContactInboxPage"),
  "ContactInboxPage",
);
// Phase L4: what the system administrator grants and hides.
const PermissionsPage = page(
  () => import("./pages/PermissionsPage"),
  "PermissionsPage",
);
const WindowPage = page(() => import("./pages/WindowPage"), "WindowPage");
const DrillsPage = page(() => import("./pages/DrillsPage"), "DrillsPage");
// Phase S: the strategies menu and SNACR.
const StrategiesPage = page(
  () => import("./pages/StrategiesPage"),
  "StrategiesPage",
);
const StrategyItemPage = page(
  () => import("./pages/StrategiesPage"),
  "StrategyItemPage",
);
const SnacrPage = page(() => import("./pages/SnacrPage"), "SnacrPage");
// Phase 2: the Office's reference lists.
const ReferencesPage = page(
  () => import("./pages/ReferencesPage"),
  "ReferencesPage",
);
const DrillPage = page(() => import("./pages/DrillPage"), "DrillPage");
// Phase L5b: sensors of the local network.
const SensorsPage = page(() => import("./pages/SensorsPage"), "SensorsPage");
const TowersPage = page(() => import("./pages/TowersPage"), "TowersPage");
const DronesPage = page(() => import("./pages/DronesPage"), "DronesPage");

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Client errors (4xx) are not transient: do not hammer the API with retries.
        retry: (count, error) =>
          !(isApiError(error) && error.status >= 400 && error.status < 500) &&
          count < 2,
      },
    },
  });
}

/** Screens of one area (reports or institutions) for the roles that can use it; the API checks again. */
export function Gate({
  allow,
  children,
}: {
  allow: (roles: readonly string[]) => boolean;
  children: ReactNode;
}) {
  const { user } = useAuth();
  return (
    <FeatureGate byRole={!!user && allow(user.identity.roles)}>
      {children}
    </FeatureGate>
  );
}

/**
 * The administrator's rules on the page at this path (L4 §8): a hidden page is refused, a granted one opens, and the
 * roles its grants lend show the granted buttons inside it. The API enforces the same rules.
 */
function FeatureGate({
  byRole,
  children,
}: {
  byRole: boolean;
  children: ReactNode;
}) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const access = useMyFeatures();
  const key = featureOfPath(pathname);
  if (!user || !allowed(access, key, byRole))
    return <NoAccessPage reason="noRole" embedded />;
  return (
    <LendRoles roles={key ? lentRoles(access, pageOf(key)) : []}>
      {children}
    </LendRoles>
  );
}

/** A screen whose access depends on the scope (national or regional room) as well as the roles (phase 9). */
export function ScopeGate({
  allow,
  children,
}: {
  allow: (identity: StaffIdentity) => boolean;
  children: ReactNode;
}) {
  const { user } = useAuth();
  return (
    <FeatureGate byRole={!!user && allow(user.identity)}>
      {children}
    </FeatureGate>
  );
}

/** The KPIs need a report read role; other staff start on the first area their roles open. */
function Home() {
  const { user } = useAuth();
  if (user && !hasReadAccess(user.identity.roles)) {
    const path = landingPath(user.identity.roles);
    if (path !== "/") return <Navigate to={path} replace />;
  }
  return <HomePage />;
}

const reports = (page: ReactNode) => <Gate allow={hasReadAccess}>{page}</Gate>;
const orgs = (page: ReactNode) => <Gate allow={canReadOrgs}>{page}</Gate>;
const resources = (page: ReactNode) => (
  <Gate allow={(roles) => canReadResources(roles) || canOpenInventory(roles)}>
    <ResourcesTabs tab="resources">{page}</ResourcesTabs>
  </Gate>
);
const notifications = (page: ReactNode) => (
  <Gate allow={canUseNotifications}>{page}</Gate>
);
const tips = (page: ReactNode) => <Gate allow={canEditTips}>{page}</Gate>;
const weather = (page: ReactNode) => (
  <Gate allow={canReviewWeatherSuggestions}>{page}</Gate>
);
/** A lazily loaded screen behind its role gate. */
const gated = (allow: (roles: readonly string[]) => boolean, el: ReactNode) => (
  <Gate allow={allow}>
    <Suspense fallback={<Loading />}>{el}</Suspense>
  </Gate>
);
const scoped = (
  allow: (identity: StaffIdentity) => boolean,
  page: ReactNode,
) => <ScopeGate allow={allow}>{page}</ScopeGate>;
const committee = (page: ReactNode) => (
  <Gate allow={(roles) => isCommittee(roles) || canMonitorPerformance(roles)}>
    {page}
  </Gate>
);

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/callback" element={<CallbackPage />} />
      <Route
        path="/screen"
        element={
          <Suspense fallback={<Loading />}>
            <ScreenPage />
          </Suspense>
        }
      />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<Home />} />
        <Route path="reports" element={reports(<ReportsPage />)} />
        <Route
          path="reports/late"
          element={scoped(canSeeNationalQueues, <LateReportsPage />)}
        />
        <Route
          path="reports/geo-queue"
          element={scoped(canSeeNationalQueues, <GeoQueuePage />)}
        />
        <Route
          path="reports/new"
          element={gated(canEnterReports, <RoomReportPage />)}
        />
        <Route
          path="call-cards"
          element={gated(canReadCallCards, <CallCardsPage />)}
        />
        <Route
          path="address-warnings"
          element={gated(canReadAddressWarnings, <AddressWarningsPage />)}
        />
        <Route
          path="liaison"
          element={gated(canReadLiaison, <LiaisonPage />)}
        />
        <Route path="par" element={gated(canReadPar, <ParPage />)} />
        <Route
          path="room-guide"
          element={gated(canReadRoomGuide, <RoomGuidePage />)}
        />
        <Route path="reports/:id" element={reports(<ReportDetailPage />)} />
        <Route path="incidents" element={reports(<IncidentsPage />)} />
        <Route path="incidents/:id" element={reports(<IncidentDetailPage />)} />
        <Route path="map" element={<Gate allow={canOpenMap}><MapPage /></Gate>} />
        <Route path="map/room" element={reports(<OpsRoomPage />)} />
        <Route path="streams" element={reports(<StreamsPage />)} />
        <Route path="streams/wall" element={reports(<StreamWallPage />)} />
        <Route
          path="streams/archive"
          element={reports(<StreamArchivePage />)}
        />
        {/* Early-warning cameras (Yamen 2026-11-14): the prevention service and the roles named issuers decide here too. */}
        <Route
          path="streams/cameras"
          element={
            <Gate allow={(roles) => canReadOrgs(roles) || AUDITOR_CHOICES.some((r) => roles.includes(r))}>
              <CamerasPage />
            </Gate>
          }
        />
        <Route path="streams/:id" element={reports(<StreamDetailPage />)} />
        <Route
          path="settings"
          element={
            <Gate allow={canReadPlatformSettings}>
              <SettingsPage />
            </Gate>
          }
        />
        <Route
          path="settings/ai"
          element={scoped(
            (id) => hasReadAccess(id.roles) || canEditAiSettings(id),
            <AiSettingsPage />,
          )}
        />
        <Route path="settings/systems" element={scoped(canManagePermissions, <SystemsPage />)} />
        <Route path="vision" element={reports(<VisionPage />)} />
        <Route path="forecast" element={reports(<ForecastPage />)} />
        <Route path="citizens" element={reports(<CitizensPage />)} />
        <Route
          path="admin"
          element={scoped((id) => id.national && id.roles.includes("sysadmin"), <AdminBoardPage />)}
        />
        <Route
          path="settings/sync"
          element={scoped((id) => id.national && id.roles.includes("sysadmin"), <SyncPage />)}
        />
        <Route
          path="settings/menu"
          element={
            <Gate allow={canReadPlatformSettings}>
              <MenuOrderPage />
            </Gate>
          }
        />
        <Route
          path="settings/ai/models"
          element={scoped(canReadModelCards, <ModelCardsPage />)}
        />
        <Route
          path="settings/ai/learning"
          element={scoped(canOpenLearning, <LearningPage />)}
        />
        <Route
          path="resource-requests"
          element={reports(<ResourceRequestsPage />)}
        />
        <Route
          path="crew"
          element={
            <Gate allow={canOpenCrew}>
              <CrewPage />
            </Gate>
          }
        />
        <Route
          path="crew/agents"
          element={
            <Gate allow={canManageFieldAgents}>
              <FieldAgentsPage />
            </Gate>
          }
        />
        <Route
          path="report-templates"
          element={reports(<ReportTemplatesPage />)}
        />
        <Route
          path="accounts"
          element={scoped(canManageAccounts, <AccountsPage />)}
        />
        <Route
          path="audit"
          element={scoped(canReadScopedAudit, <AuditPage />)}
        />
        <Route
          path="system-logs"
          element={scoped(canReadSystemTrail, <SystemLogsPage />)}
        />
        {/* The catalogue page «grafana» (what each dashboard shows): its tab of the system logs page. */}
        <Route
          path="system-logs/grafana"
          element={<Navigate to="/system-logs?tab=grafana" replace />}
        />
        <Route
          path="changes"
          element={scoped(canReadSystemTrail, <ChangesPage />)}
        />
        <Route path="auditor" element={gated(canOpenAuditor, <AuditorPage />)} />
        <Route
          path="sql"
          element={scoped(canUseSqlConsole, <SqlConsolePage />)}
        />
        <Route
          path="dev/map"
          element={scoped(canUseDevTools, <RepoMapPage />)}
        />
        <Route
          path="break-glass"
          element={scoped(canOpenBreakGlass, <BreakGlassPage />)}
        />
        <Route
          path="permissions"
          element={scoped(
            canManagePermissions,
            <Suspense fallback={<Loading />}>
              <PermissionsPage />
            </Suspense>,
          )}
        />
        {/* Opened in full by the rooms, through a delegation by others: the page and the API decide (L4 §5). */}
        <Route
          path="window"
          element={scoped(
            () => true,
            <Suspense fallback={<Loading />}>
              <WindowPage />
            </Suspense>,
          )}
        />
        {/* Dormant (L5a): no role opens the dry run; only the administrator's grant does (design-l5.md §2.1). */}
        <Route
          path="drills"
          element={scoped(
            () => false,
            <Suspense fallback={<Loading />}>
              <DrillsPage />
            </Suspense>,
          )}
        />
        <Route
          path="drills/:id"
          element={scoped(
            () => false,
            <Suspense fallback={<Loading />}>
              <DrillPage />
            </Suspense>,
          )}
        />
        <Route path="calls" element={reports(<CallsPage />)} />
        <Route path="sensors" element={reports(<SensorsPage />)} />
        <Route path="towers" element={reports(<TowersPage />)} />
        <Route path="drones" element={reports(<DronesPage />)} />
        <Route
          path="weather/suggestions"
          element={weather(<WeatherSuggestionsPage />)}
        />
        {/* OS13: the daily fire readiness level, a tab of the weather suggestions; the administrator hides it. */}
        <Route
          path="weather/suggestions/readiness"
          element={
            <Gate allow={canReadFireReadiness}>
              <FireReadinessPage />
            </Gate>
          }
        />
        {/* OS23: the extra forecasting sources (GloFAS, SPI), a tab of the weather suggestions. */}
        <Route
          path="weather/suggestions/rivers"
          element={
            <Gate allow={canReadForecastSources}>
              <ForecastSourcesPage />
            </Gate>
          }
        />
        {/* Report 20 (ط3, ط4): the skill of the forecast, a tab of the weather suggestions. */}
        <Route
          path="weather/suggestions/skill"
          element={
            <Gate allow={(r) => canReviewWeatherSuggestions(r) || canReadForecastSources(r)}>
              <ForecastSkillPage />
            </Gate>
          }
        />
        <Route
          path="weather/suggestions/rivers/spi"
          element={
            <Gate allow={canReadForecastSources}>
              <ForecastSourcesPage />
            </Gate>
          }
        />
        <Route path="orgs" element={orgs(<OrgsPage />)} />
        <Route
          path="orgs/certificates"
          element={
            <Gate allow={canReviewOrgs}>
              <CertificatesPage />
            </Gate>
          }
        />
        <Route
          path="orgs/certificates/counter"
          element={orgs(<CounterPage />)}
        />
        <Route
          path="orgs/prevention"
          element={
            <Gate allow={canReviewOrgs}>
              <PreventionPage />
            </Gate>
          }
        />
        <Route
          path="orgs/prevention/:id"
          element={
            <Gate allow={canReviewOrgs}>
              <VisitPage />
            </Gate>
          }
        />
        <Route
          path="orgs/kind/:kind"
          element={
            <Gate allow={seesKindLists}>
              <KindOrgsPage />
            </Gate>
          }
        />
        <Route path="orgs/:id" element={orgs(<OrgDetailPage />)} />
        <Route path="resources" element={resources(<ResourcesPage />)} />
        <Route path="volunteers" element={reports(<VolunteersPage />)} />
        <Route
          path="volunteers/:id"
          element={reports(<VolunteerDetailPage />)}
        />
        <Route path="personnel" element={gated(canReadPersonnel, <PersonnelPage tab="agents" />)} />
        <Route path="personnel/absences" element={gated(canReadPersonnel, <PersonnelPage tab="absences" />)} />
        <Route path="personnel/strength" element={gated(canReadPersonnel, <PersonnelPage tab="strength" />)} />
        <Route path="personnel/agents/:id" element={gated(canReadPersonnel, <PersonnelFilePage />)} />
        <Route path="personnel/training" element={gated(canReadPersonnel, <TrainingPage tab="library" />)} />
        {(["bank", "media", "campaigns", "board", "results", "suggestions", "slots", "sync"] as const).map((tab) => (
          <Route
            key={tab}
            path={`personnel/training/${tab}`}
            element={gated(canReadPersonnel, <TrainingPage tab={tab} />)}
          />
        ))}
        <Route path="inspections" element={gated(canManageInspections, <InspectionsPage tab="overview" />)} />
        <Route path="inspections/missions" element={gated(canManageInspections, <InspectionsPage tab="missions" />)} />
        <Route path="inspections/records" element={gated(canManageInspections, <InspectionsPage tab="records" />)} />
        <Route path="inspections/records/:id" element={gated(canManageInspections, <InspectionRecordPage />)} />
        <Route path="inspections/accounts" element={gated(canManageInspections, <InspectionsPage tab="accounts" />)} />
        <Route path="inspections/settings" element={gated(canManageInspections, <InspectionsPage tab="settings" />)} />
        <Route path="inspection-results" element={gated(canReadInspectionResults, <InspectionResultsPage tab="results" />)} />
        <Route
          path="inspection-results/upcoming"
          element={gated(canReadInspectionResults, <InspectionResultsPage tab="upcoming" />)}
        />
        <Route path="inspection-results/live" element={gated(canReadInspectionResults, <InspectionResultsPage tab="live" />)} />
        <Route path="inspection-admin" element={gated(canAdministerInspections, <InspectionAdminPage />)} />
        <Route
          path="doctors"
          element={gated(canReviewDoctors, <DoctorsPage />)}
        />
        <Route
          path="doctors/:id"
          element={gated(canReviewDoctors, <DoctorDetailPage />)}
        />
        <Route
          path="medical-committee"
          element={scoped(canManageMedicalCommittee, <MedicalCommitteePage />)}
        />
        <Route
          path="notifications"
          element={notifications(<NotificationsPage />)}
        />
        <Route
          path="notifications/new"
          element={notifications(<NotificationEditorPage />)}
        />
        <Route
          path="notifications/:id"
          element={notifications(<NotificationEditorPage />)}
        />
        <Route path="safety-tips" element={tips(<SafetyTipsPage />)} />
        <Route path="layers" element={gated(canOpenLayers, <LayersPage />)} />
        <Route path="survey" element={gated(canOpenLayers, <SurveyPage />)} />
        <Route
          path="references"
          element={gated(hasReadAccess, <ReferencesPage />)}
        />
        <Route
          path="coastal"
          element={gated(canOpenCoastal, <CoastalPage />)}
        />
        <Route
          path="programmes"
          element={gated(canOpenProgrammes, <ProgrammesPage />)}
        />
        <Route
          path="strategies"
          element={gated(() => true, <StrategiesPage />)}
        />
        <Route
          path="strategies/:key"
          element={gated(() => true, <StrategyItemPage />)}
        />
        <Route path="snacr" element={gated(canOpenSnacr, <SnacrPage />)} />
        <Route
          path="programmes/securings"
          element={gated(canOpenProgrammes, <ProgrammesPage view="securings" />)}
        />
        <Route
          path="programmes/securings/closed"
          element={gated(canOpenProgrammes, <ProgrammesPage view="closed" />)}
        />
        <Route
          path="programmes/:id"
          element={gated(canOpenProgrammes, <ProgrammeDetailPage />)}
        />
        <Route
          path="inventory"
          element={gated(canOpenInventory, <ResourcesTabs tab="inventory"><InventoryPage /></ResourcesTabs>)}
        />
        <Route path="fleet" element={gated(canReadFleet, <FleetPage view="dashboard" />)} />
        <Route path="fleet/vehicles" element={gated(canReadFleet, <FleetPage view="vehicles" />)} />
        <Route path="fleet/maintenance" element={gated(canReadFleet, <FleetPage view="maintenance" />)} />
        <Route path="fleet/archive" element={gated(canReadFleet, <FleetPage view="archive" />)} />
        <Route path="fleet/log" element={gated(canReadFleet, <FleetPage view="log" />)} />
        <Route path="fleet/report" element={gated(canReadFleet, <FleetPage view="report" />)} />
        <Route path="fleet/consumables" element={gated(canReadFleet, <FleetPage view="consumables" />)} />
        <Route path="fleet/screens" element={gated(canReadFleet, <FleetPage view="screens" />)} />
        <Route path="fleet/tracking" element={gated(canReadTracking, <FleetPage view="tracking" />)} />
        <Route path="fleet/tracking/vehicles/:vehicleId" element={gated(canOpenVehicleCard, <FleetTrackingCard />)} />
        <Route path="fleet/tracking/odometer" element={gated(canReadUpkeep, <FleetPage view="odometer" />)} />
        <Route path="fleet/tracking/oil" element={gated(canReadUpkeep, <FleetPage view="oil" />)} />
        <Route path="fleet/tracking/vouchers" element={gated(canReadUpkeep, <FleetPage view="vouchers" />)} />
        <Route path="fleet/tracking/fuel" element={gated(canReadUpkeep, <FleetPage view="fuel" />)} />
        <Route path="fleet/tracking/month" element={gated(canReadUpkeep, <FleetPage view="month" />)} />
        <Route path="fleet/tracking/cards" element={gated(canReadUpkeep, <FleetPage view="cards" />)} />
        <Route path="fleet/tracking/consumption" element={gated(canReadUpkeep, <FleetPage view="consumption" />)} />
        <Route path="fleet/tracking/costs" element={gated(canReadUpkeep, <FleetPage view="costs" />)} />
        <Route path="fleet/tracking/stops" element={gated(canReadUpkeep, <FleetPage view="stops" />)} />
        <Route path="coverage" element={gated(canReadCoverage, <CoveragePage />)} />
        <Route
          path="disasters"
          element={gated(canOpenDisasters, <DisastersPage />)}
        />
        <Route path="axes" element={gated(canOpenAxes, <AxesPage />)} />
        <Route path="axes/:id" element={gated(canOpenAxes, <AxisPage />)} />
        <Route
          path="register"
          element={gated(canOpenRegister, <RegisterPage />)}
        />
        <Route
          path="register/dispatches"
          element={gated(canOpenRegister, <DispatchesPage />)}
        />
        <Route
          path="register/dispatches/:id"
          element={gated(canOpenRegister, <DispatchPage />)}
        />
        <Route
          path="register/:id"
          element={gated(canOpenRegister, <RegisterDocumentPage />)}
        />
        <Route path="plans" element={gated(canOpenRegister, <PlansPage />)} />
        <Route
          path="plans/:id"
          element={gated(canOpenRegister, <PlanViewerPage />)}
        />
        <Route
          path="schedule"
          element={gated(canOpenSchedule, <SchedulePage />)}
        />
        <Route
          path="schedule/exchange"
          element={gated(canOpenSchedule, <SchedulePage view="exchange" />)}
        />
        <Route
          path="command"
          element={gated(canOpenCommand, <CommandPage />)}
        />
        <Route
          path="emergency-guide"
          element={gated(canEditTips, <EmergencyGuidePage />)}
        />
        <Route
          path="contact"
          element={gated(canHandleContact, <ContactInboxPage />)}
        />
        <Route path="committee" element={committee(<CommitteePage />)} />
        <Route
          path="analytics"
          element={gated(canReadAnalytics, <AnalyticsPage />)}
        />
        <Route
          path="analytics/sites"
          element={gated(canReadAnalytics, <IncidentSitesPage />)}
        />
        <Route
          path="analytics/compare"
          element={gated(canReadAnalytics, <IncidentCountPage />)}
        />
        <Route
          path="analytics/scenarios"
          element={gated(canRunScenarios, <ScenariosPage />)}
        />
        <Route
          path="analytics/scenarios/:id"
          element={gated(canRunScenarios, <ScenarioDetailPage />)}
        />
        <Route
          path="reports-library"
          element={gated(canReadAnalytics, <ReportsLibraryPage />)}
        />
        <Route
          path="reports-library/schedules"
          element={gated(canManageSchedules, <ReportSchedulesPage />)}
        />
        <Route
          path="memory"
          element={gated(canReadKnowledge, <MemoryListPage />)}
        />
        <Route
          path="memory/new"
          element={gated(canReadKnowledge, <MemoryEntryPage />)}
        />
        <Route
          path="memory/:id"
          element={gated(canReadKnowledge, <MemoryEntryPage />)}
        />
        <Route
          path="library"
          element={gated(canReadKnowledge, <EventsLibraryPage />)}
        />
        <Route
          path="library/items/:kind/:id"
          element={gated(canReadKnowledge, <LibraryItemPage />)}
        />
        <Route
          path="rewards"
          element={gated(canReadRewards, <RewardRulesPage />)}
        />
        <Route
          path="rewards/confirmations"
          element={gated(canSeeRewardActivity, <RewardConfirmationsPage />)}
        />
        <Route
          path="rewards/nominations"
          element={gated(canSeeRewardActivity, <RewardNominationsPage />)}
        />
        <Route
          path="rewards/certificates"
          element={gated(canSeeRewardActivity, <RewardCertificatesPage />)}
        />
        <Route
          path="rewards/leaderboard"
          element={gated(canSeeRewardActivity, <RewardLeaderboardPage />)}
        />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export function App({ services, i18n }: { services: Services; i18n: i18n }) {
  const [queryClient] = useState(createQueryClient);
  return (
    <I18nextProvider i18n={i18n}>
      <ServicesProvider services={services}>
        <QueryClientProvider client={queryClient}>
          <AuthProvider>
            <LiveProvider>
              <SoftphoneProvider>
                <FiltersProvider>
                  <BrowserRouter>
                    <AppRoutes />
                  </BrowserRouter>
                </FiltersProvider>
              </SoftphoneProvider>
            </LiveProvider>
          </AuthProvider>
        </QueryClientProvider>
      </ServicesProvider>
    </I18nextProvider>
  );
}
