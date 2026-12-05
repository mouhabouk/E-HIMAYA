import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, useSearchParams } from "react-router";
import { ErrorBox, Loading } from "../components/Feedback";
import { PageTitle } from "../components/PageTitle";
import { ReasonField } from "../components/Phase9Bits";
import { SimTag, SimulationBand } from "../components/StreamBits";
import { useAuth } from "../context/auth";
import { useLiveEvents } from "../context/live";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import {
  ACTION_KEYS,
  isLevel,
  LEVEL_COLOURS,
  levelOf,
  READINESS_LEVELS,
  readinessKeys,
  type ActionKey,
  type Decision,
  type ReadinessOverview,
  type ReadinessProposal,
  type ReadinessSettings,
  type ReadinessZone,
} from "../lib/fireReadiness";
import { useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { reasonValid, usePlatformSettings } from "../lib/phase9";
import { p9Keys } from "../lib/phase9Api";
import {
  canDecideFireReadiness,
  canReadFireReadiness,
  canReadForecastSources,
  canReviewWeatherSuggestions,
} from "../lib/roles";

export const READINESS_PATH = "/weather/suggestions/readiness";
const SETTING_KEY = "fire.readiness";
const DAYS = [0, 1, 2] as const;

/** The tabs of the weather suggestions page: the suggested alerts and the fire readiness level (OS13). */
export function WeatherTabs() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const roles = user?.identity.roles ?? [];
  const readiness = useCan("fire_readiness", canReadFireReadiness(roles));
  const alerts = useCan("weather", canReviewWeatherSuggestions(roles));
  // OS23: the extra forecasting sources are a third tab.
  const rivers = useCan("forecast_sources", canReadForecastSources(roles));
  // Report 20 (ط3, ط4): the skill of the forecast and of its suggestions.
  const skill = useCan("weather.skill", canReviewWeatherSuggestions(roles) || canReadForecastSources(roles));
  if ([readiness, alerts, rivers, skill].filter(Boolean).length < 2) return null;
  const cls = ({ isActive }: { isActive: boolean }) => `tabs__tab${isActive ? " tabs__tab--active" : ""}`;
  return (
    <nav className="tabs" aria-label={t("fireReadiness.tabs")}>
      {alerts && (
        <NavLink to="/weather/suggestions" end className={cls}>
          {t("nav.weatherSuggestions")}
        </NavLink>
      )}
      {readiness && (
        <NavLink to={READINESS_PATH} className={cls}>
          {t("nav.fireReadiness")}
        </NavLink>
      )}
      {rivers && (
        <NavLink to="/weather/suggestions/rivers" className={cls}>
          {t("nav.forecastSources")}
        </NavLink>
      )}
      {skill && (
        <NavLink to="/weather/suggestions/skill" className={cls}>
          {t("nav.forecastSkill")}
        </NavLink>
      )}
    </nav>
  );
}

/** A level as a coloured pill with its number and name (the colour is never alone). */
export function LevelPill({ level, small }: { level: number | null; small?: boolean }) {
  const { t } = useTranslation();
  if (!isLevel(level)) return <span className="muted">—</span>;
  return (
    <span className={`ready-pill ready-pill--${level}${small ? " ready-pill--small" : ""}`}>
      <span className="ready-pill__dot" style={{ background: LEVEL_COLOURS[level] }} aria-hidden="true" />
      {small ? level : t("fireReadiness.levelN", { n: level, name: t(`fireReadiness.level.${level}`) })}
    </span>
  );
}

function ZoneRows({ zones, lang }: { zones: ReadinessZone[]; lang: "ar" | "fr" | "en" }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const sorted = [...zones].sort((a, b) => (levelOf(b) ?? 0) - (levelOf(a) ?? 0) || b.forest_km2 - a.forest_km2);
  return (
    <div className="table-wrap">
      <table className="table table--compact">
        <thead>
          <tr>
            <th scope="col">{t("fireReadiness.col.zone")}</th>
            <th scope="col">{t("fireReadiness.col.forest")}</th>
            <th scope="col">{t("fireReadiness.day.0")}</th>
            <th scope="col">FWI</th>
            <th scope="col">{t("fireReadiness.col.rank")}</th>
            <th scope="col">{t("fireReadiness.day.1")}</th>
            <th scope="col">{t("fireReadiness.day.2")}</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((z) => (
            <tr key={z.delegation_id}>
              <th scope="row">
                <Link to={`${READINESS_PATH}?zone=${z.delegation_id}`} dir="auto">
                  {z.name[lang] || z.name.ar}
                </Link>
              </th>
              <td>{fmt.number(z.forest_km2)}</td>
              <td>
                <LevelPill level={levelOf(z)} />
                {z.decided !== null && z.decided !== z.levels[0] && (
                  <span className="muted"> {t("fireReadiness.computedWas", { n: z.levels[0] ?? "—" })}</span>
                )}
              </td>
              <td className="code">{z.fwi[0] ?? "—"}</td>
              <td>
                {z.why[0] === "effis"
                  ? t("fireReadiness.why.effis")
                  : z.rank[0] !== null
                    ? t("fireReadiness.rank", { n: z.rank[0] })
                    : "—"}
                {z.why[0] === "low_cap" && <span className="muted"> · {t("fireReadiness.why.low_cap")}</span>}
                {z.drought?.[0] && typeof z.spi3 === "number" && (
                  <span className="ready-drought"> · {t("fireReadiness.why.drought", { spi: z.spi3.toFixed(1) })}</span>
                )}
              </td>
              <td>
                <LevelPill level={z.levels[1] ?? null} small />
              </td>
              <td>
                <LevelPill level={z.levels[2] ?? null} small />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DecideForm({ proposal, onDone }: { proposal: ReadinessProposal; onDone: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const qc = useQueryClient();
  const [mode, setMode] = useState<Decision | null>(null);
  const [reason, setReason] = useState("");
  const [levels, setLevels] = useState<Record<string, number>>({});
  const [tried, setTried] = useState(false);
  const decide = useMutation({
    mutationFn: (decision: Decision) =>
      api.decideFireReadiness(proposal.id, {
        decision,
        ...(decision === "accept" ? {} : { reason: reason.trim() }),
        ...(decision === "edit" ? { levels } : {}),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: readinessKeys.all });
      onDone();
    },
  });
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    setTried(true);
    if (!mode || !reasonValid(reason)) return;
    if (mode === "edit" && Object.keys(levels).length === 0) return;
    decide.mutate(mode);
  };
  return (
    <div className="ready-decide">
      <p className="muted">{t("fireReadiness.humanDecides")}</p>
      {mode === null ? (
        <div className="actions">
          <button data-feature="fire_readiness.decide" type="button" className="btn btn--primary" disabled={decide.isPending} onClick={() => decide.mutate("accept")}>
            {decide.isPending ? t("ops.working") : t("fireReadiness.accept")}
          </button>
          <button data-feature="fire_readiness.decide" type="button" className="btn" onClick={() => setMode("edit")}>
            {t("fireReadiness.edit")}
          </button>
          <button data-feature="fire_readiness.decide" type="button" className="btn" onClick={() => setMode("refuse")}>
            {t("fireReadiness.refuse")}
          </button>
        </div>
      ) : (
        <form onSubmit={submit} className="ready-decide__form">
          {mode === "edit" && (
            <fieldset>
              <legend>{t("fireReadiness.editLegend")}</legend>
              {proposal.zones.map((z) => (
                <label key={z.delegation_id} className="ready-edit-row">
                  <span dir="auto">{z.name[lang] || z.name.ar}</span>
                  <select
                    value={levels[String(z.delegation_id)] ?? ""}
                    onChange={(e) => {
                      const v = e.target.value;
                      const key = String(z.delegation_id);
                      setLevels((prev) => {
                        const rest = Object.fromEntries(Object.entries(prev).filter(([k]) => k !== key));
                        return v === "" ? rest : { ...rest, [key]: Number(v) };
                      });
                    }}
                  >
                    <option value="">{t("fireReadiness.keep", { n: z.levels[0] ?? "—" })}</option>
                    {READINESS_LEVELS.map((n) => (
                      <option key={n} value={n}>
                        {t("fireReadiness.levelN", { n, name: t(`fireReadiness.level.${n}`) })}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
              {tried && Object.keys(levels).length === 0 && (
                <p className="field__error" role="alert">
                  {t("fireReadiness.editNeedsLevel")}
                </p>
              )}
            </fieldset>
          )}
          <ReasonField label={t(`fireReadiness.reason.${mode}`)} value={reason} onChange={setReason} showError={tried} />
          <div className="actions">
            <button type="submit" className="btn btn--primary" disabled={decide.isPending}>
              {decide.isPending ? t("ops.working") : t(`fireReadiness.confirm.${mode}`)}
            </button>
            <button type="button" className="btn" onClick={() => setMode(null)}>
              {t("common.cancel")}
            </button>
          </div>
        </form>
      )}
      {decide.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(decide.error))}
        </p>
      )}
    </div>
  );
}

function ProposalCard({ proposal }: { proposal: ReadinessProposal }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const lang = useLanguage();
  const gouvernorats = useGouvernorats();
  const headingId = useId();
  const [done, setDone] = useState<string | null>(null);
  const today = Math.max(...proposal.zones.map((z) => levelOf(z) ?? 0), 0) || proposal.levels[0] || null;
  return (
    <article className={`card ready-card ready-card--${today ?? 1}`} aria-labelledby={headingId}>
      <header className="ready-card__head">
        <h2 id={headingId}>{gouvernorats.nameOf(proposal.gouvernorat_code) ?? proposal.gouvernorat_code}</h2>
        <LevelPill level={today} />
        <span className={`tag ready-status ready-status--${proposal.status}`}>{t(`fireReadiness.status.${proposal.status}`)}</span>
        {proposal.simulated && <SimTag label={t("fireReadiness.simTag")} />}
      </header>
      <p className="ready-days">
        {DAYS.map((d) => (
          <span key={d}>
            {t(`fireReadiness.day.${d}`)} <LevelPill level={proposal.levels[d] ?? null} small />
          </span>
        ))}
        <span className="muted">{t("fireReadiness.computedAt", { at: fmt.dateTime(proposal.computed_at) })}</span>
      </p>
      {proposal.axis_suggested && (
        <p className="alert alert--warning">
          {t("fireReadiness.axisSuggested")} <Link to="/axes">{t("fireReadiness.openAxes")}</Link>
        </p>
      )}
      <ZoneRows zones={proposal.zones} lang={lang} />
      {proposal.status !== "pending" && (
        <p className="ready-decided">
          {t("fireReadiness.decidedBy", {
            status: t(`fireReadiness.status.${proposal.status}`),
            name: proposal.decided_by_name ?? "—",
            at: proposal.decided_at ? fmt.dateTime(proposal.decided_at) : "—",
          })}
          {proposal.reason && (
            <>
              {" · "}
              <span dir="auto">{proposal.reason}</span>
            </>
          )}
          {proposal.schedule_items > 0 && (
            <>
              {" · "}
              <Link to="/schedule">{t("fireReadiness.scheduleItems", { n: proposal.schedule_items })}</Link>
            </>
          )}
        </p>
      )}
      {done && (
        <p className="alert alert--success" role="status">
          {done}
        </p>
      )}
      {proposal.can_decide && proposal.status === "pending" && (
        <DecideForm proposal={proposal} onDone={() => setDone(t("fireReadiness.saved"))} />
      )}
      {proposal.earlier.length > 0 && (
        <details className="ready-earlier">
          <summary>{t("fireReadiness.earlier", { n: proposal.earlier.length })}</summary>
          <ul>
            {proposal.earlier.map((e) => (
              <li key={e.id}>
                {fmt.dateTime(e.computed_at)} · {e.levels.join(" / ")} · {t(`fireReadiness.status.${e.status}`)}
                {e.decided_by_name && ` · ${e.decided_by_name}`}
                {e.reason && (
                  <>
                    {" · "}
                    <span dir="auto">{e.reason}</span>
                  </>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
    </article>
  );
}

function ActionTableCard({ data }: { data: ReadinessOverview }) {
  const { t } = useTranslation();
  const lang = useLanguage();
  const headingId = useId();
  return (
    <section className="card" aria-labelledby={headingId}>
      <h2 id={headingId}>
        {t("fireReadiness.actions.title")} {data.actions_simulated && <SimTag label={t("fireReadiness.actions.sim")} />}
      </h2>
      <p className="muted">{t(data.actions_simulated ? "fireReadiness.actions.simNote" : "fireReadiness.actions.office")}</p>
      <div className="table-wrap">
        <table className="table table--compact ready-actions">
          <thead>
            <tr>
              <th scope="col">{t("fireReadiness.col.level")}</th>
              {ACTION_KEYS.map((k) => (
                <th key={k} scope="col">
                  {t(`fireReadiness.action.${k}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {READINESS_LEVELS.map((n) => (
              <tr key={n}>
                <th scope="row">
                  <LevelPill level={n} />
                </th>
                {ACTION_KEYS.map((k) => (
                  <td key={k} dir="auto">
                    {data.actions[String(n)]?.[k][lang] ?? "—"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function asSettings(v: unknown): ReadinessSettings | null {
  if (!v || typeof v !== "object") return null;
  const s = v as Partial<ReadinessSettings>;
  return typeof s.season_start_month === "number" && s.actions ? (s as ReadinessSettings) : null;
}

/** The national setting «fire.readiness» (sysadmin, central committee): season, hours, the action table. */
function SettingsCard() {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const qc = useQueryClient();
  const headingId = useId();
  const settings = usePlatformSettings();
  const item = settings.data?.find((s) => s.key === SETTING_KEY);
  const current = asSettings(item?.value);
  const [draft, setDraft] = useState<ReadinessSettings | null>(null);
  const [reason, setReason] = useState("");
  const [tried, setTried] = useState(false);
  const save = useMutation({
    mutationFn: (value: ReadinessSettings) =>
      api.savePlatformSetting(SETTING_KEY, { value, version: item?.version ?? 0, reason: reason.trim() }),
    onSuccess: () => {
      setDraft(null);
      setReason("");
      setTried(false);
      void qc.invalidateQueries({ queryKey: p9Keys.settings });
      void qc.invalidateQueries({ queryKey: readinessKeys.all });
    },
  });
  if (!item?.editable || !current) return null;
  const value = draft ?? current;
  const set = (patch: Partial<ReadinessSettings>) => setDraft({ ...value, ...patch });
  const setCell = (level: number, key: ActionKey, text: string) => {
    const row = value.actions[String(level)];
    if (!row) return;
    set({ actions: { ...value.actions, [String(level)]: { ...row, [key]: { ...row[key], [lang]: text } } } });
  };
  const months = Array.from({ length: 12 }, (_, i) => i + 1);
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    setTried(true);
    if (!reasonValid(reason)) return;
    save.mutate(value);
  };
  return (
    <section className="card" aria-labelledby={headingId}>
      <h2 id={headingId}>{t("fireReadiness.settings.title")}</h2>
      {draft === null ? (
        <button type="button" className="btn" onClick={() => setDraft(current)}>
          {t("fireReadiness.settings.open")}
        </button>
      ) : (
        <form onSubmit={submit} className="ready-settings">
          <div className="ready-settings__row">
            <label>
              {t("fireReadiness.settings.from")}
              <select value={value.season_start_month} onChange={(e) => set({ season_start_month: Number(e.target.value) })}>
                {months.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("fireReadiness.settings.to")}
              <select value={value.season_end_month} onChange={(e) => set({ season_end_month: Number(e.target.value) })}>
                {months.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("fireReadiness.settings.computeAfter")}
              <input type="time" value={value.compute_after} onChange={(e) => set({ compute_after: e.target.value })} />
            </label>
            <label>
              {t("fireReadiness.settings.remindAt")}
              <input type="time" value={value.remind_at} onChange={(e) => set({ remind_at: e.target.value })} />
            </label>
          </div>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={!value.actions_simulated}
              onChange={(e) => set({ actions_simulated: !e.target.checked })}
            />
            {t("fireReadiness.settings.office")}
          </label>
          <p className="muted">{t("fireReadiness.settings.cellsHelp")}</p>
          <div className="table-wrap">
            <table className="table table--compact ready-actions">
              <thead>
                <tr>
                  <th scope="col">{t("fireReadiness.col.level")}</th>
                  {ACTION_KEYS.map((k) => (
                    <th key={k} scope="col">
                      {t(`fireReadiness.action.${k}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {READINESS_LEVELS.map((n) => (
                  <tr key={n}>
                    <th scope="row">{n}</th>
                    {ACTION_KEYS.map((k) => (
                      <td key={k}>
                        <input
                          aria-label={`${t("fireReadiness.levelN", { n, name: t(`fireReadiness.level.${n}`) })} · ${t(`fireReadiness.action.${k}`)}`}
                          dir="auto"
                          maxLength={200}
                          value={value.actions[String(n)]?.[k][lang] ?? ""}
                          onChange={(e) => setCell(n, k, e.target.value)}
                        />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ReasonField label={t("fireReadiness.settings.reason")} value={reason} onChange={setReason} showError={tried} />
          <div className="actions">
            <button type="submit" className="btn btn--primary" disabled={save.isPending}>
              {save.isPending ? t("ops.working") : t("fireReadiness.settings.save")}
            </button>
            <button type="button" className="btn" onClick={() => setDraft(null)}>
              {t("common.cancel")}
            </button>
          </div>
          {save.isError && (
            <p className="alert alert--error" role="alert">
              {t(errorMessageKey(save.error))}
            </p>
          )}
        </form>
      )}
    </section>
  );
}

function ZoneCard({ id }: { id: number }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const lang = useLanguage();
  const headingId = useId();
  const q = useQuery({ queryKey: readinessKeys.zone(id), queryFn: ({ signal }) => api.fireReadinessZone(id, signal) });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const d = q.data;
  const z = d.zone;
  return (
    <section className="card ready-zone" aria-labelledby={headingId}>
      <h2 id={headingId} dir="auto">
        {z ? z.name[lang] || z.name.ar : id} <LevelPill level={z?.levels[0] ?? null} />
      </h2>
      <p className="muted">
        {t("fireReadiness.zone.forest", { km2: fmt.number(d.forest_km2), n: d.forest_areas })}{" "}
        <Link to={`/map?layers=readiness`}>{t("fireReadiness.onMap")}</Link>
      </p>
      {z?.percentiles && (
        <p>
          {t("fireReadiness.zone.percentiles", {
            p50: z.percentiles["50"],
            p75: z.percentiles["75"],
            p90: z.percentiles["90"],
            p97: z.percentiles["97"],
          })}{" "}
          {z.history_simulated && <SimTag label={t("fireReadiness.historySim")} />}
        </p>
      )}
      {d.history.length > 0 && (
        <ol className="ready-history" aria-label={t("fireReadiness.zone.history")}>
          {d.history.map((h) => (
            <li key={h.day} title={`${fmt.date(h.day)} · FWI ${h.fwi ?? "—"}`}>
              <span className="muted">{fmt.date(h.day)}</span> <LevelPill level={h.decided ?? h.level} small />
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

/**
 * OS13: the daily fire readiness level of the forest zones. A proposal per gouvernorat (today, tomorrow, the day
 * after); the room head accepts, edits or refuses it, and the accepted level's activities join the day's programme.
 */
export function FireReadinessPage() {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const qc = useQueryClient();
  const [params] = useSearchParams();
  const zone = Number(params.get("zone")) || null;
  const q = useQuery({
    queryKey: readinessKeys.overview,
    queryFn: ({ signal }) => api.fireReadiness(signal),
    refetchInterval: 5 * 60_000,
  });
  useLiveEvents((event) => {
    if (event.type === "fire_readiness.proposal") void qc.invalidateQueries({ queryKey: readinessKeys.all });
  });
  const decider = canDecideFireReadiness(user?.identity.roles ?? []);
  const data = q.data;
  const simulated = !!data && (data.climate_simulated || data.proposals.some((p) => p.simulated));
  return (
    <div className="page">
      <div className="page__head">
        <PageTitle icon="localFireDepartment" tone="red">
          {t("fireReadiness.title")}
        </PageTitle>
        <Link to="/map?layers=readiness">{t("fireReadiness.onMap")}</Link>
      </div>
      <WeatherTabs />
      <p className="muted">{t("fireReadiness.intro")}</p>
      {simulated && <SimulationBand note={t("fireReadiness.simBand")} />}
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {data && (
        <>
          <p className="ready-season">
            {data.in_season ? t("fireReadiness.inSeason") : t("fireReadiness.offSeason")} ·{" "}
            {t("fireReadiness.hours", { compute: data.compute_after, remind: data.remind_at })}
          </p>
          {zone !== null && <ZoneCard id={zone} />}
          {data.proposals.length === 0 ? (
            <p className="muted">{t("fireReadiness.none", { at: data.compute_after })}</p>
          ) : (
            <div className="ready-list">
              {data.proposals.map((p) => (
                <ProposalCard key={p.id} proposal={p} />
              ))}
            </div>
          )}
          {decider && data.proposals.length > 0 && !data.proposals.some((p) => p.can_decide) && (
            <p className="muted">{t("fireReadiness.notYours")}</p>
          )}
          <ActionTableCard data={data} />
          <SettingsCard />
          <p className="muted ready-source">
            {data.climate_points > 0
              ? t(data.climate_simulated ? "fireReadiness.climateSim" : "fireReadiness.climate", {
                  n: fmt.number(data.climate_points),
                })
              : t("fireReadiness.noClimate")}
          </p>
        </>
      )}
    </div>
  );
}
