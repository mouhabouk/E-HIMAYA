import { useCan } from "../lib/features";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Suspense, useId, useMemo, useState, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import {
  IncidentStatusChip,
  PriorityBadge,
  ReportMarkers,
} from "../components/AiBadges";
import { CategoryLabel } from "../components/CategoryIcon";
import { ErrorBox, Loading } from "../components/Feedback";
import {
  CommanderPanel,
  useCommandBoard,
  useCommanderOff,
} from "../components/CommanderPanel";
import {
  CommandLevelTag,
  IncidentCommandPanel,
} from "../components/IncidentCommand";
import { MemoryFromIncidentButton } from "../components/MemoryFromIncident";
import { ResourceRequestsPanel } from "../components/ResourceRequests";
import {
  AssistantPanel,
  ConferencePanel,
  ForecastLegend,
  ForecastPanel,
  RespondersPanel,
  type ForecastState,
} from "../components/IncidentDecision";
import { LazyMapView } from "../components/LazyMap";
import {
  LevelTag,
  OperationsPanel,
  OpsTimelineDetails,
  type AssignPreset,
} from "../components/OperationsPanel";
import type { MapLine, MapMarker, MapPolygon } from "../components/MapView";
import { SimTag } from "../components/StreamBits";
import { StatusChip } from "../components/StatusChip";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { directionOf } from "../i18n";
import { errorMessageKey, isApiError } from "../lib/api";
import type { RouteProfile } from "../lib/decisionTypes";
import type { Assignment } from "../lib/opsTypes";
import type { BBox } from "../lib/filters";
import {
  bilingual,
  boundsOfPositions,
  forecastBounds,
  forecastMapPolygons,
} from "../lib/forecast";
import { p7Keys } from "../lib/phase7Api";
import { useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { canManageIncidents } from "../lib/roles";
import { promoteLink } from "../lib/crisisText";
import { NearHospitals } from "../components/NearHospitals";
import { AddressWarningsPanel } from "../components/AddressWarningsPanel";
import { ReportLifePanel } from "../components/ReportLifePanel";
import { LiaisonPanel } from "../components/LiaisonPanel";
import { CrisisCommandPanel } from "../components/CrisisCommandPanel";
import { FieldMapPanel } from "../components/FieldMapPanel";
import { queryKeys } from "../lib/staffApi";
import {
  TIMELINE_KINDS,
  type IncidentDetail,
  type TimelineEntry,
} from "../lib/types";
import { PageTitle } from "../components/PageTitle";
import { IncidentGallerySection } from "../components/IncidentGallery";

const VIA = ["suggestion", "manual", "new", "auto"] as const;

/** Bounds around the centroid and every member report (at least ~1 km wide). */
export function incidentBounds(incident: IncidentDetail): BBox | null {
  const points = incident.reports.map(
    (r) => [r.location.lon, r.location.lat] as const,
  );
  if (incident.centroid)
    points.push([incident.centroid.lon, incident.centroid.lat]);
  if (points.length === 0) return null;
  const lons = points.map((p) => p[0]);
  const lats = points.map((p) => p[1]);
  const pad = 0.005;
  return [
    Math.min(...lons) - pad,
    Math.min(...lats) - pad,
    Math.max(...lons) + pad,
    Math.max(...lats) + pad,
  ];
}

function TimelineItem({
  entry,
  incident,
}: {
  entry: TimelineEntry;
  incident: IncidentDetail;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const {
    report_id: reportId,
    incident_id: otherId,
    via,
    reports,
  } = entry.payload;
  const tracking =
    typeof reportId === "string"
      ? (incident.reports.find((r) => r.id === reportId)?.tracking_code ?? null)
      : null;
  return (
    <li>
      <strong>
        {(TIMELINE_KINDS as readonly string[]).includes(entry.kind)
          ? t(`incidents.timeline.${entry.kind}`)
          : t("incidents.timeline.other")}
      </strong>
      <time dateTime={entry.at}>{fmt.dateTime(entry.at)}</time>
      {entry.actor && (
        <span className="muted">
          {t("detail.historyBy", { actor: entry.actor })}
        </span>
      )}
      <p className="timeline__note">
        {typeof reportId === "string" && (
          <Link
            to={`/reports/${encodeURIComponent(reportId)}`}
            className={tracking ? "code" : undefined}
            dir="ltr"
          >
            {tracking ?? t("incidents.detail.timelineReport")}
          </Link>
        )}
        {typeof via === "string" &&
          (VIA as readonly string[]).includes(via) && (
            <span className="muted"> {t(`incidents.via.${via}`)}</span>
          )}
        {typeof otherId === "string" && (
          <Link to={`/incidents/${encodeURIComponent(otherId)}`}>
            {t("incidents.detail.timelineIncident")}
          </Link>
        )}
        {typeof reports === "number" && (
          <span className="muted">
            {" "}
            {t("incidents.detail.timelineReports", { count: reports })}
          </span>
        )}
        <OpsTimelineDetails kind={entry.kind} payload={entry.payload} />
        {entry.kind === "command_decision" && (
          <CommandDecisionNote payload={entry.payload} />
        )}
      </p>
    </li>
  );
}

/** AI5a: what the commander decided on a proposal, in the timeline. */
function CommandDecisionNote({
  payload,
}: {
  payload: Record<string, unknown>;
}) {
  const { t } = useTranslation();
  const lang = useLanguage();
  const verdict = typeof payload.verdict === "string" ? payload.verdict : null;
  const title =
    typeof payload.title === "object" ? bilingual(payload.title, lang) : "";
  return (
    <span dir="auto">
      {verdict && (
        <span className="muted">
          {t(`commander.status.${verdict}`, { defaultValue: verdict })}:{" "}
        </span>
      )}
      {title}
    </span>
  );
}

/** Merge another open incident of the user's scope into this one, after an explicit confirmation. */
function MergeForm({ incident }: { incident: IncidentDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const selectId = useId();
  const [other, setOther] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [done, setDone] = useState(false);

  const candidates = useQuery({
    queryKey: queryKeys.mergeCandidates,
    queryFn: ({ signal }) =>
      api.incidents({ status: "open", limit: 200, signal }),
    select: (page) => page.items.filter((i) => i.id !== incident.id),
  });

  const mutation = useMutation({
    mutationFn: (otherId: string) => api.mergeIncident(incident.id, otherId),
    onSuccess: (updated, otherId) => {
      qc.setQueryData(queryKeys.incident(incident.id), updated);
      void qc.invalidateQueries({ queryKey: queryKeys.incident(otherId) });
      void qc.invalidateQueries({ queryKey: queryKeys.incidentsAll });
      void qc.invalidateQueries({ queryKey: queryKeys.mergeCandidates });
      void qc.invalidateQueries({ queryKey: queryKeys.reportsAll });
      setOther("");
      setConfirming(false);
      setDone(true);
    },
    onError: () => setConfirming(false),
  });

  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    if (!other) return;
    if (!confirming) {
      setDone(false);
      setConfirming(true);
      return;
    }
    mutation.mutate(other);
  };

  const list = candidates.data ?? [];
  return (
    <form className="merge-form" onSubmit={submit}>
      <p className="muted">{t("incidents.detail.mergeHelp")}</p>
      {candidates.isPending && <Loading />}
      {candidates.isError && (
        <ErrorBox
          error={candidates.error}
          onRetry={() => void candidates.refetch()}
        />
      )}
      {candidates.isSuccess && list.length === 0 && (
        <p className="muted">{t("incidents.detail.mergeNoCandidate")}</p>
      )}
      {list.length > 0 && (
        <>
          <div className="field">
            <label htmlFor={selectId}>{t("incidents.detail.mergePick")}</label>
            <select
              id={selectId}
              value={other}
              disabled={mutation.isPending}
              onChange={(e) => {
                setOther(e.target.value);
                setConfirming(false);
              }}
            >
              <option value="">{t("incidents.detail.mergeChoose")}</option>
              {list.map((i) => (
                <option key={i.id} value={i.id}>
                  {t("incidents.detail.mergeOption", {
                    category: t(`category.${i.category}`),
                    count: i.report_count,
                    date: fmt.dateTime(i.opened_at),
                  })}
                </option>
              ))}
            </select>
          </div>
          {confirming && (
            <p className="alert alert--warn" role="alert">
              {t("incidents.detail.mergeConfirmText")}
            </p>
          )}
          <div className="actions">
            <button
              type="submit"
              className="btn btn--primary"
              disabled={!other || mutation.isPending}
            >
              {mutation.isPending
                ? t("ai.grouping.working")
                : confirming
                  ? t("incidents.detail.mergeConfirm")
                  : t("incidents.detail.mergeAction")}
            </button>
            {confirming && (
              <button
                type="button"
                className="btn"
                onClick={() => setConfirming(false)}
              >
                {t("common.cancel")}
              </button>
            )}
          </div>
        </>
      )}
      <div aria-live="polite" role="status">
        {done && !mutation.isPending && (
          <p className="alert alert--ok">{t("incidents.detail.merged")}</p>
        )}
      </div>
      {mutation.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(mutation.error))}
        </p>
      )}
    </form>
  );
}

/** FR-C-02 (incident): summary, map, member reports, timeline and merge. */
export function IncidentDetailPage() {
  const { id = "" } = useParams();
  const { t } = useTranslation();
  const { api, mapStyleUrl } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const lang = useLanguage();
  const gouvernorats = useGouvernorats();
  const canWrite = canManageIncidents(user?.identity.roles ?? []);
  // OS8 and OS20 follow their axes on the permissions page (2026-11-16).
  const awOpen = useCan("address_warnings", true);
  const liaisonOpen = useCan("liaison", true);
  // OS26: the shared intervention field map follows its idea on the permissions page.
  const fieldMapOpen = useCan("field_drawing", true);
  // OS25: the life of the report, its own tab in the administrator's hands (2026-11-19).
  const lifeOpen = useCan("incidents.life", true);
  const crisisOpen = useCan("incidents.instructions", true);
  // Phase 7: spread forecast and vehicle route drawn on the incident map; recommendation → assignment form.
  const [forecast, setForecast] = useState<ForecastState | null>(null);
  const [forecastShown, setForecastShown] = useState(true);
  const [routeRequest, setRouteRequest] = useState<{
    from: { lat: number; lon: number };
    to: { lat: number; lon: number };
    profile: RouteProfile;
  } | null>(null);
  const [assignPreset, setAssignPreset] = useState<AssignPreset | null>(null);
  // Phase F: the team whose point the room is picking on the map.
  const [picking, setPicking] = useState<Assignment | null>(null);
  // The room picks the délégation to take a unit from on this map (Yamen 2026-12-05).
  const [delegationPick, setDelegationPick] = useState<
    ((lat: number, lon: number) => void) | null
  >(null);
  const [targetNote, setTargetNote] = useState("");
  const targetNoteId = useId();
  const qcTarget = useQueryClient();
  const target = useMutation({
    mutationFn: ({ id, lat, lon }: { id: string; lat: number; lon: number }) =>
      api.setAssignmentTarget(id, lat, lon, targetNote.trim() || null),
    onSuccess: () => {
      setPicking(null);
      setTargetNote("");
      void qcTarget.invalidateQueries({ queryKey: queryKeys.incident(id) });
    },
  });
  const route = useQuery({
    queryKey: routeRequest
      ? p7Keys.route(
          `${routeRequest.from.lat},${routeRequest.from.lon}`,
          `${routeRequest.to.lat},${routeRequest.to.lon}`,
          routeRequest.profile,
        )
      : ["route", "none"],
    enabled: routeRequest !== null,
    queryFn: ({ signal }) => {
      if (!routeRequest) throw new Error("no route");
      return api.route(
        routeRequest.from,
        routeRequest.to,
        routeRequest.profile,
        signal,
      );
    },
  });
  const forecastPolygons = useMemo<MapPolygon[]>(
    () =>
      forecast && forecastShown
        ? forecastMapPolygons(forecast.kind, forecast.run)
        : [],
    [forecast, forecastShown],
  );
  const routeLines = useMemo<MapLine[]>(
    () =>
      route.data
        ? [
            {
              id: "route",
              coordinates: route.data.geometry.coordinates,
              colour: "#1d4ed8",
            },
          ]
        : [],
    [route.data],
  );
  const focusBounds = useMemo<BBox | null>(() => {
    if (route.data) return boundsOfPositions(route.data.geometry.coordinates);
    if (forecastPolygons.length > 0) return forecastBounds(forecastPolygons);
    return null;
  }, [route.data, forecastPolygons]);

  const query = useQuery({
    queryKey: queryKeys.incident(id),
    queryFn: ({ signal }) => api.incident(id, signal),
    retry: (count, error) =>
      !(isApiError(error) && [403, 404].includes(error.status)) && count < 2,
  });

  const incident = query.data;
  // AI5a: while the commander's assistant is on, its box also answers questions (one box, not two).
  const board = useCommandBoard(id);
  const commanderOff = useCommanderOff(board);
  const markers = useMemo<MapMarker[]>(
    () =>
      (incident?.reports ?? []).map((r) => ({
        id: r.id,
        lon: r.location.lon,
        lat: r.location.lat,
        status: r.status,
        category: r.category,
        title: `${r.tracking_code} · ${t(`category.${r.category}`)}`,
        subtitle: `${t(`status.${r.status}`)} · ${fmt.dateTime(r.received_at)}`,
      })),
    [incident?.reports, t, fmt],
  );

  if (query.isPending) return <Loading />;
  if (query.isError || !incident)
    return (
      <div className="page">
        <Link to="/incidents">{t("incidents.detail.back")}</Link>
        <ErrorBox error={query.error} onRetry={() => void query.refetch()} />
      </div>
    );

  const bounds = incidentBounds(incident);

  return (
    <article className="page detail" aria-labelledby="incident-title">
      <p>
        <Link to="/incidents">{t("incidents.detail.back")}</Link>
      </p>
      <div className="page__head">
        <PageTitle
          print
          icon="localFireDepartment"
          tone="red"
          id="incident-title"
        >
          {t("incidents.detail.title")} ·{" "}
          <CategoryLabel category={incident.category} />
          {incident.title && (
            <>
              {" · "}
              <span dir="auto">{incident.title}</span>
            </>
          )}
        </PageTitle>
        <IncidentStatusChip status={incident.status} />
        <PriorityBadge score={incident.severity} />
        {incident.op_level && incident.op_level !== "normal" && (
          <LevelTag level={incident.op_level} />
        )}
        <CommandLevelTag level={incident.command_level} />
        {incident.status !== "dissolved" && (
          <MemoryFromIncidentButton incidentId={incident.id} />
        )}
        {/* Phase N (docs/phase-n/design-n.md §4): the room manager promotes an intervention to a disaster. */}
        {incident.status === "open" &&
          (user?.identity.roles ?? []).includes("ops_manager") && (
            <Link
              className="btn btn--small btn--danger"
              to={promoteLink(incident)}
            >
              {t("disasters.promote")}
            </Link>
          )}
      </div>

      {/* OS8: the marks on dangerous addresses around the incident, first in the file. */}
      {awOpen && <AddressWarningsPanel incident={incident} />}

      {/* OS25: the life of the report, at the stage it reached (the call, the units, the bodies informed). */}
      {lifeOpen && <ReportLifePanel incidentId={incident.id} />}

      {/* OS20: the level of the report and the bodies informed by phone. */}
      {liaisonOpen && <LiaisonPanel incident={incident} />}

      {/* Crisis management (Yamen 2026-12-02): the national crisis and the instructions the room writes down. */}
      {crisisOpen && (
        <CrisisCommandPanel
          incident={incident}
          canWrite={(user?.identity.roles ?? []).some(
            (r) => r === "operator" || r === "ops_manager",
          )}
        />
      )}

      <div className="detail__grid">
        <section className="card" aria-labelledby="sec-summary">
          <h2 id="sec-summary">{t("incidents.detail.summary")}</h2>
          <dl className="fields">
            <dt>{t("incidents.columns.category")}</dt>
            <dd>
              <CategoryLabel category={incident.category} />
            </dd>
            <dt>{t("incidents.columns.severity")}</dt>
            <dd>
              <PriorityBadge score={incident.severity} />
            </dd>
            <dt>{t("incidents.columns.gouvernorat")}</dt>
            <dd>
              {gouvernorats.nameOf(incident.gouvernorat_code) ??
                t("common.notAvailable")}
            </dd>
            <dt>{t("incidents.columns.reports")}</dt>
            <dd>{fmt.number(incident.report_count)}</dd>
            <dt>{t("incidents.columns.reporters")}</dt>
            <dd>{fmt.number(incident.reporter_count)}</dd>
            <dt>{t("incidents.detail.openedAt")}</dt>
            <dd>{fmt.dateTime(incident.opened_at)}</dd>
            <dt>{t("incidents.columns.updatedAt")}</dt>
            <dd>{fmt.dateTime(incident.updated_at)}</dd>
            {incident.closed_at && (
              <>
                <dt>{t("incidents.detail.closedAt")}</dt>
                <dd>{fmt.dateTime(incident.closed_at)}</dd>
              </>
            )}
            {incident.merged_into && (
              <>
                <dt>{t("incidents.detail.mergedInto")}</dt>
                <dd>
                  <Link
                    to={`/incidents/${encodeURIComponent(incident.merged_into)}`}
                  >
                    {t("incidents.detail.openMerged")}
                  </Link>
                </dd>
              </>
            )}
            {incident.centroid && (
              <>
                <dt>{t("incidents.detail.centroid")}</dt>
                <dd dir="ltr" className="code">
                  {incident.centroid.lat.toFixed(5)},{" "}
                  {incident.centroid.lon.toFixed(5)}
                </dd>
              </>
            )}
          </dl>
        </section>

        <IncidentGallerySection incidentId={incident.id} />

        <section className="card" aria-labelledby="sec-incident-map">
          <h2 id="sec-incident-map">{t("detail.location")}</h2>
          {picking && (
            <div className="alert alert--info" role="status">
              <p>
                {t("crew.flow.pickHint", {
                  who: picking.resource?.label ?? "",
                })}
              </p>
              <label htmlFor={targetNoteId}>{t("crew.flow.targetNote")}</label>{" "}
              <input
                id={targetNoteId}
                value={targetNote}
                maxLength={500}
                dir="auto"
                onChange={(e) => setTargetNote(e.target.value)}
              />{" "}
              <button
                type="button"
                className="btn btn--small"
                onClick={() => setPicking(null)}
              >
                {t("common.cancel")}
              </button>
              {target.isError && <ErrorBox error={target.error} />}
            </div>
          )}
          {bounds ? (
            <Suspense fallback={<Loading />}>
              <LazyMapView
                className={
                  forecast || routeRequest
                    ? "map map--incident"
                    : "map map--mini"
                }
                polygons={forecastPolygons}
                lines={routeLines}
                focusBounds={focusBounds}
                markers={markers}
                bounds={bounds}
                zoom={15}
                ariaLabel={t("incidents.detail.map")}
                styleUrl={mapStyleUrl}
                dir={directionOf(lang)}
                onMapClick={
                  picking
                    ? (lon, lat) => target.mutate({ id: picking.id, lat, lon })
                    : delegationPick
                      ? (lon, lat) => {
                          delegationPick(lat, lon);
                          setDelegationPick(null);
                        }
                      : undefined
                }
                centroid={
                  incident.centroid
                    ? {
                        ...incident.centroid,
                        label: t("incidents.detail.centroidMarker"),
                      }
                    : null
                }
              />
            </Suspense>
          ) : (
            <p className="muted">{t("common.notAvailable")}</p>
          )}
          {forecast && forecastShown && <ForecastLegend forecast={forecast} />}
          {routeRequest && (
            <div className="route-summary" aria-live="polite">
              <h3>{t("route.title")}</h3>
              {route.isPending && <Loading />}
              {route.isError && (
                <ErrorBox
                  error={route.error}
                  onRetry={() => void route.refetch()}
                />
              )}
              {route.data && (
                <>
                  <p>
                    <span className="route-swatch" aria-hidden="true" />
                    {t("route.summary", {
                      distance: fmt.meters(route.data.distance_m),
                      duration: fmt.duration(route.data.duration_s),
                    })}{" "}
                    · {t(`route.profile.${routeRequest.profile}`)}{" "}
                    {route.data.simulated && <SimTag />}
                  </p>
                  {route.data.engine === "fallback" && (
                    <p className="alert alert--warn">{t("route.fallback")}</p>
                  )}
                  <p className="muted">
                    {t("route.engine", { engine: route.data.engine })} ·{" "}
                    <a
                      href="https://www.openstreetmap.org/copyright"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {t("route.attribution")}
                    </a>
                  </p>
                </>
              )}
              <button
                type="button"
                className="btn btn--small"
                onClick={() => setRouteRequest(null)}
              >
                {t("route.clear")}
              </button>
            </div>
          )}
        </section>
      </div>

      {fieldMapOpen && (
        <FieldMapPanel
          incidentId={incident.id}
          styleUrl={mapStyleUrl}
          dir={directionOf(lang)}
        />
      )}

      <section className="card" aria-labelledby="sec-members">
        <h2 id="sec-members">
          {t("incidents.detail.reports")} ({fmt.number(incident.reports.length)}
          )
        </h2>
        {incident.reports.length === 0 ? (
          <p className="muted">{t("incidents.detail.noReports")}</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <caption className="visually-hidden">
                {t("incidents.detail.reports")}
              </caption>
              <thead>
                <tr>
                  <th scope="col">{t("reports.columns.priority")}</th>
                  <th scope="col">{t("reports.columns.trackingCode")}</th>
                  <th scope="col">{t("reports.columns.category")}</th>
                  <th scope="col">{t("reports.columns.status")}</th>
                  <th scope="col">{t("reports.columns.receivedAt")}</th>
                </tr>
              </thead>
              <tbody>
                {incident.reports.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <PriorityBadge score={r.priority_score} />
                    </td>
                    <td>
                      <Link
                        to={`/reports/${encodeURIComponent(r.id)}`}
                        className="code"
                        dir="ltr"
                      >
                        {r.tracking_code}
                      </Link>
                      <ReportMarkers report={{ ...r, incident_id: null }} />
                    </td>
                    <td>
                      <CategoryLabel category={r.category} />
                    </td>
                    <td>
                      <StatusChip status={r.status} />
                    </td>
                    <td>
                      <time dateTime={r.received_at}>
                        {fmt.dateTime(r.received_at)}
                      </time>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="detail__grid">
        <ForecastPanel
          incident={incident}
          forecast={forecast}
          onForecast={setForecast}
          shown={forecastShown}
          onShown={setForecastShown}
        />
        <CommanderPanel
          incident={incident}
          onAssign={(resourceId, order) =>
            setAssignPreset({ resourceId, order, nonce: Date.now() })
          }
          onRoute={(from, to, profile) =>
            setRouteRequest({ from, to, profile })
          }
        />
      </div>

      <div className="detail__grid">
        <IncidentCommandPanel incident={incident} />
        <ResourceRequestsPanel incident={incident} />
      </div>

      <OperationsPanel
        incident={incident}
        assignPreset={assignPreset}
        onPickTarget={(a) => {
          setPicking(a);
          document
            .getElementById("sec-incident-map")
            ?.scrollIntoView({ behavior: "smooth", block: "center" });
        }}
        onPickDelegation={(apply) => {
          setDelegationPick(() => apply);
          document
            .getElementById("sec-incident-map")
            ?.scrollIntoView({ behavior: "smooth", block: "center" });
        }}
      />

      <div className="detail__grid">
        <RespondersPanel
          incident={incident}
          onRoute={(from, to, profile) =>
            setRouteRequest({ from, to, profile })
          }
        />
        <ConferencePanel incident={incident} />
      </div>

      <NearHospitals
        incident={incident}
        onRoute={(from, to, profile) => setRouteRequest({ from, to, profile })}
      />

      {/* The commander's assistant answers questions in its own box; the classic assistant stays when it is off. */}
      {commanderOff && <AssistantPanel incident={incident} />}

      <div className="detail__grid">
        <section className="card" aria-labelledby="sec-timeline">
          <h2 id="sec-timeline">{t("incidents.detail.timeline")}</h2>
          {incident.timeline.length === 0 ? (
            <p className="muted">{t("detail.noHistory")}</p>
          ) : (
            <ol className="timeline">
              {incident.timeline.map((e, i) => (
                <TimelineItem
                  key={`${e.at}-${i}`}
                  entry={e}
                  incident={incident}
                />
              ))}
            </ol>
          )}
        </section>

        {canWrite && incident.status === "open" && (
          <section className="card" aria-labelledby="sec-merge">
            <h2 id="sec-merge">{t("incidents.detail.merge")}</h2>
            <MergeForm incident={incident} />
          </section>
        )}
      </div>
    </article>
  );
}
