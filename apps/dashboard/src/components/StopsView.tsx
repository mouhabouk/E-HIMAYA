// covers: stops outside the stations (Yamen 2026-11-30, additions/gasoil-app/review-ar.md, mockup 42-gasoil/05): the
// stops of the tracked vehicles far from any unit or excluded site, set against the interventions recorded for them.
// A stop during a mission of the vehicle is «recorded»; the others are to verify, and the room reviews them (an
// intervention recorded afterwards, or not an intervention and why), after which they are closed. Nothing here is ever
// counted as an intervention: the accounting reads only what is recorded. The tab, its buttons and the excluded sites
// are keys of the catalogue («tracking.stops*»); every table exports as CSV, Excel and PDF.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { ArchiveButton } from "./Archive";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { MonthColumns } from "./MonthColumns";
import { InlineDialog } from "./Phase9Bits";
import { Stepper } from "./Stepper";
import { Kpi, matches, MutationError, PeriodFields, SearchField, vehicleName } from "./FleetUpkeep";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import { daysBefore, isoDay } from "../lib/fleetUpkeep";
import { useFormat, useGouvernorats } from "../lib/hooks";
import {
  SITE_KINDS,
  STOP_COLOUR,
  STOP_REASONS,
  STOP_STATE_TONE,
  STOP_STATES,
  stopKeys,
  type SiteKind,
  type Stop,
  type StopClass,
  type StopFilters,
  type StopHotspot,
  type StopReason,
  type StopSettings,
  type StopSite,
  type StopState,
  type StopsPeriod,
} from "../lib/stops";

const ALL = ["tracking"] as const;
const TONE_WORD = { green: "match", amber: "verify", red: "verifyMore" } as const;

function firstOfMonth(day: string): string {
  return `${day.slice(0, 8)}01`;
}

export function StopsView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const { user } = useAuth();
  const roles = user?.identity.roles ?? [];
  const national = user?.identity.national ?? false;
  const [params] = useSearchParams();
  const vehicle = params.get("vehicle");
  const today = isoDay();
  const [period, setPeriod] = useState({ start: firstOfMonth(today) === today ? daysBefore(today, 29) : firstOfMonth(today), end: today });
  const [search, setSearch] = useState("");
  const [state, setState] = useState<StopState | null>(vehicle ? null : "open");
  const [klass, setKlass] = useState<StopClass | null>(null);
  const [minMinutes, setMinMinutes] = useState<number | null>(null);
  const [reviewing, setReviewing] = useState<Stop | null>(null);
  const stateId = useId();
  const klassId = useId();
  const minId = useId();
  const p: StopsPeriod = { ...period, gouvernorat };
  const f: StopFilters = { klass, min_minutes: minMinutes };
  const summary = useQuery({ queryKey: stopKeys.summary(p), queryFn: ({ signal }) => api.stopSummary(p, signal) });
  const list = useQuery({ queryKey: stopKeys.list(p, state, f), queryFn: ({ signal }) => api.stops(p, state, signal, f) });
  const canReview = useCan("tracking.stops_review", ["sysadmin", "ops_manager", "operator", "maintenance_officer"].some((r) => roles.includes(r)));
  const canSettings = useCan("tracking.stops_settings", national && ["sysadmin", "maintenance_officer"].some((r) => roles.includes(r)));
  const rows = (summary.data?.rows ?? []).filter((r) => matches(r, search) && (!vehicle || r.id === vehicle));
  const stops = (list.data ?? []).filter((s) => matches(s, search) && (!vehicle || s.resource_id === vehicle));
  return (
    <div className="upkeep-view stops-view">
      <p className="muted">{t("stops.intro")}</p>
      <p className="alert alert--info">{t("stops.notCounted")}</p>
      <div className="filters__row">
        <PeriodFields period={period} onChange={setPeriod} />
        <SearchField value={search} onChange={setSearch} />
      </div>
      {vehicle && (
        <p>
          <Link className="btn btn--small btn--ghost" to="/fleet/tracking/stops">
            {t("stops.allVehicles")}
          </Link>
        </p>
      )}
      {summary.isPending && <Loading />}
      {summary.isError && <ErrorBox error={summary.error} onRetry={() => void summary.refetch()} />}
      {summary.data && (
        <>
          <div className="kpis">
            <Kpi value={fmt.number(summary.data.stops)} label={t("stops.kpi.stops")} />
            <Kpi value={fmt.decimal(summary.data.hours)} label={t("stops.kpi.hours")} />
            <Kpi value={fmt.number(summary.data.interventions)} label={t("stops.kpi.interventions")} />
            <Kpi value={fmt.number(summary.data.open)} label={t("stops.kpi.open")} tone={summary.data.open ? "amber" : "green"} />
            <Kpi value={t("stops.kpi.trackedOf", { n: summary.data.tracked, of: summary.data.vehicles })} label={t("stops.kpi.tracked")} />
            <Kpi value={summary.data.median_minutes !== null ? t("stops.kpi.minutes", { n: summary.data.median_minutes }) : "—"} label={t("stops.kpi.median")} />
            <Kpi value={fmt.number(summary.data.sites)} label={t("stops.kpi.sites")} />
          </div>
          <section className="card" aria-labelledby="stops-summary">
            <div className="card__head">
              <h2 id="stops-summary">{t("stops.summaryTitle", { n: rows.length })}</h2>
              <ExportButtons label={t("upkeep.export")} file={(format) => api.exportStopSummary(p, format)} />
            </div>
            <p className="muted">{t("stops.summaryHelp")}</p>
            {rows.length === 0 && <p className="muted">{t("stops.noTracked")}</p>}
            {rows.length > 0 && (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("upkeep.vehicle")}</th>
                      <th scope="col">{t("stops.col.stops")}</th>
                      <th scope="col">{t("stops.col.hours")}</th>
                      <th scope="col">{t("stops.col.open")}</th>
                      <th scope="col">{t("stops.col.recorded")}</th>
                      <th scope="col">{t("stops.col.interventions")}</th>
                      <th scope="col">{t("stops.col.ratio")}</th>
                      <th scope="col">{t("upkeep.state")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.id}>
                        <th scope="row" dir="auto">
                          <Link to={`/fleet/tracking/stops?vehicle=${encodeURIComponent(r.id)}`}>{vehicleName(r)}</Link>
                          <span className="muted inventory-sub">{r.unit_name}</span>
                        </th>
                        <td>{fmt.number(r.stops)}</td>
                        <td>{fmt.decimal(r.hours)}</td>
                        <td>{fmt.number(r.open)}</td>
                        <td>{fmt.number(r.recorded)}</td>
                        <td>{fmt.number(r.interventions)}</td>
                        <td>{r.ratio !== null ? fmt.decimal(r.ratio) : "—"}</td>
                        <td>
                          <span className={`pill tone-${r.tone}`}>{t(`stops.tone.${TONE_WORD[r.tone]}`)}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr>
                      <th scope="row">{t("stops.kpi.trackedOf", { n: summary.data.tracked, of: summary.data.vehicles })}</th>
                      <td>{fmt.number(summary.data.stops)}</td>
                      <td>{fmt.decimal(summary.data.hours)}</td>
                      <td>{fmt.number(summary.data.open)}</td>
                      <td />
                      <td>{fmt.number(summary.data.interventions)}</td>
                      <td>{summary.data.ratio !== null ? fmt.decimal(summary.data.ratio) : "—"}</td>
                      <td />
                    </tr>
                  </tfoot>
                </table>
              </div>
            )}
          </section>
        </>
      )}
      <MonthlyCard gouvernorat={gouvernorat} vehicle={vehicle} search={search} />
      <section className="card" aria-labelledby="stops-list">
        <div className="card__head">
          <h2 id="stops-list">{t("stops.listTitle", { n: stops.length })}</h2>
          <ExportButtons label={t("upkeep.export")} file={(format) => api.exportStops(p, state, format, f)} />
        </div>
        <div className="filters__row">
          <div className="field">
            <label htmlFor={stateId}>{t("upkeep.state")}</label>
            <select id={stateId} value={state ?? ""} onChange={(e) => setState((e.target.value || null) as StopState | null)}>
              <option value="">{t("stops.allStates")}</option>
              {STOP_STATES.map((s) => (
                <option key={s} value={s}>
                  {t(`stops.state.${s}`)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={klassId}>{t("stops.col.klass")}</label>
            <select id={klassId} value={klass ?? ""} onChange={(e) => setKlass((e.target.value || null) as StopClass | null)}>
              <option value="">{t("stops.allClasses")}</option>
              {(["probable", "long"] as const).map((k) => (
                <option key={k} value={k}>
                  {t(`stops.klass.${k}`)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={minId}>{t("stops.minMinutes")}</label>
            <Stepper id={minId} value={minMinutes} onChange={setMinMinutes} onClear={() => setMinMinutes(null)} min={0} max={1440} step={5} unit={t("stops.minUnit")} />
          </div>
          <p className="muted stops-legend">
            <span className="stops-dot" style={{ background: STOP_COLOUR.probable }} aria-hidden="true" /> {t("stops.klass.probable")}{" "}
            <span className="stops-dot" style={{ background: STOP_COLOUR.long }} aria-hidden="true" /> {t("stops.klass.long")}{" "}
            <Link to="/map?layers=stops">{t("stops.onMap")}</Link>
          </p>
        </div>
        {list.isPending && <Loading />}
        {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
        {list.data && stops.length === 0 && <p className="muted">{t("stops.empty")}</p>}
        {stops.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("upkeep.vehicle")}</th>
                  <th scope="col">{t("stops.col.when")}</th>
                  <th scope="col">{t("stops.col.minutes")}</th>
                  <th scope="col">{t("stops.col.klass")}</th>
                  <th scope="col">{t("stops.col.place")}</th>
                  <th scope="col">{t("upkeep.state")}</th>
                  <th scope="col">{t("stops.col.what")}</th>
                  {canReview && <th scope="col">{t("upkeep.actions")}</th>}
                </tr>
              </thead>
              <tbody>
                {stops.map((s) => (
                  <tr key={s.id}>
                    <th scope="row" dir="auto">
                      {vehicleName(s)}
                      <span className="muted inventory-sub">{s.unit_name}</span>
                    </th>
                    <td>
                      {fmt.dateTime(s.started_at)} → {fmt.time(s.ended_at)}
                    </td>
                    <td>{fmt.number(s.minutes)}</td>
                    <td>
                      <span className={`pill tone-${s.klass === "probable" ? "orange" : "violet"}`}>{t(`stops.klass.${s.klass}`)}</span>
                    </td>
                    <td>
                      <a className="stops-place" dir="ltr" href={`https://www.google.com/maps?q=${s.lat},${s.lon}`} target="_blank" rel="noreferrer">
                        {s.lat.toFixed(4)}, {s.lon.toFixed(4)}
                      </a>
                      {s.site_m !== null && <span className="muted inventory-sub">{t("stops.siteFar", { km: fmt.decimal(s.site_m / 1000) })}</span>}
                    </td>
                    <td>
                      <span className={`pill tone-${STOP_STATE_TONE[s.state]}`}>{t(`stops.state.${s.state}`)}</span>
                    </td>
                    <td>
                      {s.incident_id && (
                        <Link to={`/incidents/${s.incident_id}`}>
                          {t(`category.${s.incident_category ?? ""}`, { defaultValue: s.incident_category ?? "" })}
                          {s.incident_opened_at ? ` · ${fmt.time(s.incident_opened_at)}` : ""}
                        </Link>
                      )}
                      {!s.incident_id && s.nearby_incident_id && (
                        <Link to={`/incidents/${s.nearby_incident_id}`} className="muted">
                          {t("stops.nearbyLink")}
                        </Link>
                      )}
                      {s.reason && <span>{t(`stops.reason.${s.reason}`)}</span>}
                      {s.note && <span className="muted inventory-sub" dir="auto">{s.note}</span>}
                      {s.reviewed_at && <span className="muted inventory-sub">{t("stops.reviewedBy", { name: s.reviewed_by_name ?? "—", at: fmt.dateTime(s.reviewed_at) })}</span>}
                      {!s.incident_id && !s.nearby_incident_id && !s.reason && "—"}
                    </td>
                    {canReview && (
                      <td>
                        {s.state === "open" && (
                          <button type="button" className="btn btn--small btn--primary" data-feature="tracking.stops_review" onClick={() => setReviewing(s)}>
                            {t("stops.review")}
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {reviewing && <ReviewDialog stop={reviewing} onClose={() => setReviewing(null)} />}
      <HotspotsCard period={p} />
      <SitesCard gouvernorat={gouvernorat} />
      {canSettings && <SettingsCard gouvernorat={gouvernorat} />}
    </div>
  );
}

function ReviewDialog({ stop, onClose }: { stop: Stop; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const noteId = useId();
  const reasonId = useId();
  const [outcome, setOutcome] = useState<"intervention" | "not_intervention">(stop.nearby_incident_id ? "intervention" : "not_intervention");
  const [incident, setIncident] = useState<string | null>(stop.nearby_incident_id);
  const [reason, setReason] = useState<StopReason | null>(null);
  const [note, setNote] = useState("");
  const offered = useQuery({ queryKey: stopKeys.candidates(stop.id), queryFn: ({ signal }) => api.stopCandidates(stop.id, signal) });
  const save = useMutation({
    mutationFn: () =>
      api.reviewStop(stop.id, {
        outcome,
        incident_id: outcome === "intervention" ? incident : null,
        reason: outcome === "not_intervention" ? reason : null,
        note: note.trim() || null,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      void qc.invalidateQueries({ queryKey: ["window"] });
      onClose();
    },
  });
  const ready = outcome === "intervention" ? incident !== null : reason !== null;
  return (
    <InlineDialog title={t("stops.reviewTitle", { vehicle: vehicleName(stop), at: fmt.dateTime(stop.started_at), minutes: stop.minutes })} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <p className="muted">{t("stops.reviewHelp")}</p>
        <fieldset className="field">
          <legend>
            {t("stops.outcome")} <span className="required">*</span>
          </legend>
          <label className="radio">
            <input type="radio" name="outcome" checked={outcome === "intervention"} onChange={() => setOutcome("intervention")} /> {t("stops.outcomeIntervention")}
          </label>
          <label className="radio">
            <input type="radio" name="outcome" checked={outcome === "not_intervention"} onChange={() => setOutcome("not_intervention")} /> {t("stops.outcomeNot")}
          </label>
        </fieldset>
        {outcome === "intervention" && (
          <fieldset className="field">
            <legend>
              {t("stops.whichIntervention")} <span className="required">*</span>
            </legend>
            {offered.isPending && <Loading />}
            {offered.data && offered.data.length === 0 && <p className="muted">{t("stops.noCandidate")}</p>}
            {offered.data?.map((c) => (
              <label key={c.id} className="radio">
                <input type="radio" name="incident" checked={incident === c.id} onChange={() => setIncident(c.id)} />{" "}
                {t(`category.${c.category}`, { defaultValue: c.category })} · {fmt.dateTime(c.opened_at)} · {t("stops.metres", { m: fmt.number(c.distance_m) })}
              </label>
            ))}
          </fieldset>
        )}
        {outcome === "not_intervention" && (
          <div className="field">
            <label htmlFor={reasonId}>
              {t("upkeep.reason")} <span className="required">*</span>
            </label>
            <select id={reasonId} required value={reason ?? ""} onChange={(e) => setReason((e.target.value || null) as StopReason | null)}>
              <option value="">{t("stops.pickReason")}</option>
              {STOP_REASONS.map((r) => (
                <option key={r} value={r}>
                  {t(`stops.reason.${r}`)}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="field">
          <label htmlFor={noteId}>{t("upkeep.note")}</label>
          <textarea id={noteId} value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} />
        </div>
        <p className="muted">{t("stops.closedAfter")}</p>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" disabled={!ready || save.isPending}>
          {t("upkeep.save")}
        </button>
      </form>
    </InlineDialog>
  );
}

function SitesCard({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const gouvernorats = useGouvernorats();
  const q = useQuery({ queryKey: stopKeys.sites(gouvernorat), queryFn: ({ signal }) => api.stopSites(gouvernorat, signal) });
  const [editing, setEditing] = useState<StopSite | "new" | null>(null);
  const archive = useMutation({
    mutationFn: (id: string) => api.archiveStopSite(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ALL }),
  });
  return (
    <section className="card" aria-labelledby="stops-sites">
      <div className="card__head">
        <h2 id="stops-sites">{t("stops.sites.title", { n: q.data?.length ?? 0 })}</h2>
        <div className="card__actions">
          <ExportButtons label={t("upkeep.export")} file={(format) => api.exportStopSites(gouvernorat, format)} />
          <button type="button" className="btn btn--primary btn--small" data-feature="tracking.stop_sites_add" onClick={() => setEditing("new")}>
            {t("stops.sites.add")}
          </button>
        </div>
      </div>
      <p className="muted">{t("stops.sites.help")}</p>
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && q.data.length === 0 && <p className="muted">{t("stops.sites.empty")}</p>}
      {q.data && q.data.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("stops.sites.name")}</th>
                <th scope="col">{t("stops.sites.kind")}</th>
                <th scope="col">{t("filters.gouvernorat")}</th>
                <th scope="col">{t("stops.sites.radius")}</th>
                <th scope="col">{t("upkeep.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {q.data.map((s) => (
                <tr key={s.id}>
                  <th scope="row" dir="auto">
                    {s.name}
                    {s.note && <span className="muted inventory-sub">{s.note}</span>}
                  </th>
                  <td>{t(`stops.siteKind.${s.kind}`)}</td>
                  <td>{gouvernorats.nameOf(s.gouvernorat_code)}</td>
                  <td>{s.radius_m !== null ? t("stops.metres", { m: s.radius_m }) : t("stops.sites.defaultRadius")}</td>
                  <td className="row-actions">
                    <button type="button" className="btn btn--small btn--ghost" data-feature="tracking.stop_sites_edit" onClick={() => setEditing(s)}>
                      {t("upkeep.edit")}
                    </button>
                    <ArchiveButton feature="tracking.stop_sites_archive" name={s.name} pending={archive.isPending} onArchive={() => archive.mutate(s.id)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && <SiteDialog site={editing === "new" ? null : editing} gouvernorat={gouvernorat} onClose={() => setEditing(null)} />}
    </section>
  );
}

/** The kind of site a detected place most likely is, from the reason most given for its stops. */
const REASON_KIND: Partial<Record<StopReason, SiteKind>> = { refuel: "fuel_station", workshop: "workshop", admin: "admin", meal: "lodging" };

function SiteDialog({ site, gouvernorat, preset, onClose }: { site: StopSite | null; gouvernorat: number | null; preset?: StopHotspot; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const qc = useQueryClient();
  const gouvernorats = useGouvernorats();
  const national = user?.identity.national ?? false;
  const nameId = useId();
  const kindId = useId();
  const latId = useId();
  const lonId = useId();
  const radiusId = useId();
  const govId = useId();
  const noteId = useId();
  const [name, setName] = useState(site?.name ?? "");
  const [kind, setKind] = useState<SiteKind>(site?.kind ?? (preset?.reason ? (REASON_KIND[preset.reason] ?? "workshop") : "workshop"));
  const [lat, setLat] = useState(site ? String(site.lat) : preset ? String(preset.lat) : "");
  const [lon, setLon] = useState(site ? String(site.lon) : preset ? String(preset.lon) : "");
  const [radius, setRadius] = useState<number | null>(site?.radius_m ?? preset?.radius_m ?? null);
  const [gov, setGov] = useState<number | null>(site?.gouvernorat_code ?? preset?.gouvernorat_code ?? gouvernorat);
  const [note, setNote] = useState(site?.note ?? "");
  const save = useMutation({
    mutationFn: () => {
      const body = { name: name.trim(), kind, lat: Number(lat), lon: Number(lon), radius_m: radius, note: note.trim() || null };
      return site ? api.editStopSite(site.id, body) : api.addStopSite({ ...body, gouvernorat_code: national ? gov : null });
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  const valid = name.trim().length >= 2 && Number.isFinite(Number(lat)) && Number.isFinite(Number(lon)) && lat !== "" && lon !== "" && (!national || site || gov !== null);
  return (
    <InlineDialog title={t(site ? "stops.sites.editTitle" : "stops.sites.addTitle")} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <div className="field">
          <label htmlFor={nameId}>
            {t("stops.sites.name")} <span className="required">*</span>
          </label>
          <input id={nameId} required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={kindId}>{t("stops.sites.kind")}</label>
          <select id={kindId} value={kind} onChange={(e) => setKind(e.target.value as SiteKind)}>
            {SITE_KINDS.map((k) => (
              <option key={k} value={k}>
                {t(`stops.siteKind.${k}`)}
              </option>
            ))}
          </select>
        </div>
        {national && !site && (
          <div className="field">
            <label htmlFor={govId}>
              {t("filters.gouvernorat")} <span className="required">*</span>
            </label>
            <select id={govId} required value={gov ?? ""} onChange={(e) => setGov(e.target.value ? Number(e.target.value) : null)}>
              <option value="">—</option>
              {gouvernorats.list.map((g) => (
                <option key={g.code} value={g.code}>
                  {gouvernorats.nameOf(g.code)}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="form__grid">
          <div className="field">
            <label htmlFor={latId}>
              {t("stops.sites.lat")} <span className="required">*</span>
            </label>
            <input id={latId} required dir="ltr" inputMode="decimal" value={lat} onChange={(e) => setLat(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor={lonId}>
              {t("stops.sites.lon")} <span className="required">*</span>
            </label>
            <input id={lonId} required dir="ltr" inputMode="decimal" value={lon} onChange={(e) => setLon(e.target.value)} />
          </div>
        </div>
        <div className="field">
          <label htmlFor={radiusId}>{t("stops.sites.radius")}</label>
          <Stepper id={radiusId} value={radius} onChange={setRadius} onClear={() => setRadius(null)} min={20} max={10_000} step={50} unit={t("stops.mUnit")} />
        </div>
        <div className="field">
          <label htmlFor={noteId}>{t("upkeep.note")}</label>
          <textarea id={noteId} value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" disabled={!valid || save.isPending}>
          {t("upkeep.save")}
        </button>
      </form>
    </InlineDialog>
  );
}

/** The year of the monthly view: this one and the two before. */
function years(): number[] {
  const y = Number(isoDay().slice(0, 4));
  return [y, y - 1, y - 2];
}

function MonthlyCard({ gouvernorat, vehicle, search }: { gouvernorat: number | null; vehicle: string | null; search: string }) {
  const { t, i18n } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const yearId = useId();
  const vehicleId = useId();
  const [year, setYear] = useState(years()[0]);
  const [picked, setPicked] = useState<string | null>(vehicle);
  const today = isoDay();
  const end = String(year) === today.slice(0, 4) ? today : `${year}-12-31`;
  const p: StopsPeriod = { start: `${year}-01-01`, end, gouvernorat };
  const q = useQuery({ queryKey: stopKeys.monthly(p), queryFn: ({ signal }) => api.stopMonthly(p, signal) });
  const monthName = new Intl.DateTimeFormat(i18n.language, { month: "short", timeZone: "UTC" });
  const label = (m: string) => monthName.format(new Date(`${m}T00:00:00Z`));
  const choice = picked ?? vehicle;
  const vehicles = new Map<string, string>();
  for (const r of q.data?.rows ?? []) vehicles.set(r.id, `${vehicleName(r)} · ${r.unit_name}`);
  const rows = (q.data?.rows ?? []).filter((r) => (choice ? r.id === choice : matches(r, search)));
  const series = (q.data?.months ?? []).map((m) => {
    const cells = choice ? rows.filter((r) => r.month === m) : (q.data?.totals ?? []).filter((x) => x.month === m);
    return {
      month: m,
      hours: cells.reduce((a, c) => a + c.hours, 0),
      stops: cells.reduce((a, c) => a + c.stops, 0),
      interventions: cells.reduce((a, c) => a + c.interventions, 0),
    };
  });
  const stops = series.reduce((a, x) => a + x.stops, 0);
  const recorded = series.reduce((a, x) => a + x.interventions, 0);
  return (
    <section className="card" aria-labelledby="stops-monthly">
      <div className="card__head">
        <h2 id="stops-monthly">{t("stops.monthly.title")}</h2>
        <ExportButtons label={t("upkeep.export")} file={(format) => api.exportStopMonthly(p, format)} />
      </div>
      <p className="muted">{t("stops.monthly.help")}</p>
      <div className="filters__row">
        <div className="field">
          <label htmlFor={yearId}>{t("stops.monthly.year")}</label>
          <select id={yearId} value={year} onChange={(e) => setYear(Number(e.target.value))}>
            {years().map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={vehicleId}>{t("upkeep.vehicle")}</label>
          <select id={vehicleId} value={choice ?? ""} onChange={(e) => setPicked(e.target.value || null)}>
            <option value="">{t("stops.allVehicles")}</option>
            {[...vehicles].map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </div>
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && (
        <>
          <div className="stops-charts">
            <MonthColumns
              caption={t("stops.monthly.hoursChart")}
              series={[{ key: "hours", label: t("stops.col.hours"), tone: "red" }]}
              groups={series.map((x) => ({ key: x.month, label: label(x.month), values: [x.hours] }))}
              emptyText={t("stops.empty")}
            />
            <MonthColumns
              caption={t("stops.monthly.versusChart")}
              series={[
                { key: "stops", label: t("stops.monthly.gpsStops"), tone: "red" },
                { key: "recorded", label: t("stops.col.interventions"), tone: "sky" },
              ]}
              groups={series.map((x) => ({ key: x.month, label: `${label(x.month)} ${x.stops}/${x.interventions}`, values: [x.stops, x.interventions] }))}
              emptyText={t("stops.empty")}
            />
          </div>
          <p className="muted">
            {t("stops.monthly.overall", { stops: fmt.number(stops), recorded: fmt.number(recorded), ratio: recorded ? fmt.decimal(stops / recorded) : "—" })} {t("stops.monthly.ratioHelp")}
          </p>
          {rows.length === 0 && <p className="muted">{t("stops.empty")}</p>}
          {rows.length > 0 && (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">{t("upkeep.vehicle")}</th>
                    <th scope="col">{t("stops.monthly.month")}</th>
                    <th scope="col">{t("stops.monthly.probable")}</th>
                    <th scope="col">{t("stops.col.hours")}</th>
                    <th scope="col">{t("stops.monthly.avg")}</th>
                    <th scope="col">{t("stops.monthly.long")}</th>
                    <th scope="col">{t("stops.monthly.longHours")}</th>
                    <th scope="col">{t("stops.col.interventions")}</th>
                    <th scope="col">{t("stops.monthly.gap")}</th>
                    <th scope="col">{t("stops.col.ratio")}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={`${r.id}-${r.month}`}>
                      <th scope="row" dir="auto">
                        {vehicleName(r)}
                        <span className="muted inventory-sub">{r.unit_name}</span>
                      </th>
                      <td>{label(r.month)}</td>
                      <td>{fmt.number(r.stops)}</td>
                      <td>{fmt.decimal(r.hours)}</td>
                      <td>{r.avg_minutes !== null ? fmt.number(r.avg_minutes) : "—"}</td>
                      <td>{fmt.number(r.long)}</td>
                      <td>{fmt.decimal(r.long_hours)}</td>
                      <td>{fmt.number(r.interventions)}</td>
                      <td>{fmt.signed(r.gap)}</td>
                      <td>{r.ratio !== null ? fmt.decimal(r.ratio) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

function HotspotsCard({ period }: { period: StopsPeriod }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const gouvernorats = useGouvernorats();
  const q = useQuery({ queryKey: stopKeys.hotspots(period), queryFn: ({ signal }) => api.stopHotspots(period, signal) });
  const [adding, setAdding] = useState<StopHotspot | null>(null);
  return (
    <section className="card" aria-labelledby="stops-hotspots">
      <div className="card__head">
        <h2 id="stops-hotspots">{t("stops.hotspots.title", { n: q.data?.length ?? 0 })}</h2>
        <ExportButtons label={t("upkeep.export")} file={(format) => api.exportStopHotspots(period, format)} />
      </div>
      <p className="muted">{t("stops.hotspots.help")}</p>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && q.data.length === 0 && <p className="muted">{t("stops.hotspots.empty")}</p>}
      {q.data && q.data.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("stops.col.place")}</th>
                <th scope="col">{t("filters.gouvernorat")}</th>
                <th scope="col">{t("stops.col.stops")}</th>
                <th scope="col">{t("stops.col.open")}</th>
                <th scope="col">{t("stops.hotspots.vehicles")}</th>
                <th scope="col">{t("stops.col.hours")}</th>
                <th scope="col">{t("stops.hotspots.reason")}</th>
                <th scope="col">{t("stops.sites.radius")}</th>
                <th scope="col">{t("upkeep.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {q.data.map((h) => (
                <tr key={`${h.lat},${h.lon}`}>
                  <th scope="row">
                    <a className="stops-place" dir="ltr" href={`https://www.google.com/maps?q=${h.lat},${h.lon}`} target="_blank" rel="noreferrer">
                      {h.lat.toFixed(4)}, {h.lon.toFixed(4)}
                    </a>
                    <span className="muted inventory-sub">
                      {fmt.date(h.first_at)} → {fmt.date(h.last_at)}
                    </span>
                  </th>
                  <td>{gouvernorats.nameOf(h.gouvernorat_code)}</td>
                  <td>{fmt.number(h.stops)}</td>
                  <td>{fmt.number(h.open)}</td>
                  <td>{fmt.number(h.vehicles)}</td>
                  <td>{fmt.decimal(h.hours)}</td>
                  <td>{h.reason ? t(`stops.reason.${h.reason}`) : "—"}</td>
                  <td>{t("stops.metres", { m: h.radius_m })}</td>
                  <td>
                    <button type="button" className="btn btn--small btn--primary" data-feature="tracking.stop_sites_add" onClick={() => setAdding(h)}>
                      {t("stops.hotspots.exclude")}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {adding && <SiteDialog site={null} gouvernorat={adding.gouvernorat_code} preset={adding} onClose={() => setAdding(null)} />}
    </section>
  );
}

const SETTING_STEPS: readonly [keyof Omit<StopSettings, "stops_scanned_on" | "updated_by_name">, number, number, number, string][] = [
  ["stop_min_minutes", 1, 120, 1, "minUnit"],
  ["stop_radius_m", 20, 2000, 10, "mUnit"],
  ["stop_site_m", 50, 10_000, 50, "mUnit"],
  ["stop_long_hours", 1, 48, 1, "hUnit"],
  ["stop_alert_minutes", 1, 600, 5, "minUnit"],
];

function SettingsCard({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: stopKeys.settings, queryFn: ({ signal }) => api.stopSettings(signal) });
  const [draft, setDraft] = useState<StopSettings | null>(null);
  const shown = draft ?? q.data ?? null;
  const yesterday = daysBefore(isoDay(), 1);
  const [scan, setScan] = useState({ start: daysBefore(yesterday, 6), end: yesterday });
  const save = useMutation({
    mutationFn: (s: StopSettings) => {
      const { stops_scanned_on: _a, updated_by_name: _b, ...body } = s;
      return api.saveStopSettings(body);
    },
    onSuccess: (s) => {
      qc.setQueryData(stopKeys.settings, s);
      setDraft(null);
    },
  });
  const rescan = useMutation({
    mutationFn: () => api.scanStops({ ...scan, gouvernorat }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ALL }),
  });
  return (
    <section className="card" aria-labelledby="stops-settings">
      <div className="card__head">
        <h2 id="stops-settings">{t("stops.settings.title")}</h2>
        {shown?.updated_by_name && <span className="muted">{t("upkeep.settings.by", { name: shown.updated_by_name })}</span>}
      </div>
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {shown && (
        <form
          className="form"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate(shown);
          }}
        >
          <div className="form__grid">
            {SETTING_STEPS.map(([key, min, max, step, unit]) => (
              <div className="field" key={key}>
                <label htmlFor={`stop-setting-${key}`}>{t(`stops.settings.${key}`)}</label>
                <Stepper id={`stop-setting-${key}`} value={shown[key]} onChange={(v) => setDraft({ ...shown, [key]: v })} min={min} max={max} step={step} unit={t(`stops.${unit}`)} className="stepper--wide" />
              </div>
            ))}
          </div>
          <p className="muted">{shown.stops_scanned_on ? t("stops.settings.scannedOn", { day: fmt.date(shown.stops_scanned_on) }) : t("stops.settings.neverScanned")}</p>
          <MutationError error={save.error} />
          <button type="submit" className="btn btn--primary" data-feature="tracking.stops_settings" disabled={!draft || save.isPending}>
            {t("upkeep.save")}
          </button>
        </form>
      )}
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          rescan.mutate();
        }}
      >
        <h3>{t("stops.settings.rescan")}</h3>
        <p className="muted">{t("stops.settings.rescanHelp")}</p>
        <div className="filters__row">
          <PeriodFields period={scan} onChange={setScan} />
        </div>
        {rescan.data && <p className="alert alert--success">{t("stops.settings.rescanDone", { ...rescan.data })}</p>}
        <MutationError error={rescan.error} />
        <button type="submit" className="btn btn--ghost" data-feature="tracking.stops_settings" disabled={rescan.isPending}>
          {t("stops.settings.rescanGo")}
        </button>
      </form>
    </section>
  );
}
