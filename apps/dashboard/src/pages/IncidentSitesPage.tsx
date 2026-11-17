/**
 * IL1 (docs/phase-il/design-il.md), two tabs of the analytics area, no page of their own (integration first):
 * - «المواقع الفعلية»: where the interventions really happened (the first vehicle's fix at «وصلت لمكان الحادث»), one
 *   point per place coloured by its kind with its repeat counter, the recurring places, a place's card and its proposal
 *   to the dangerous addresses, PDF and Excel with the coordinates;
 * - «التعداد والمقارنة»: the general count of the interventions in two or three periods, per kind and per gouvernorat,
 *   with each kind's share of its period and the change against the first period.
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Suspense, useId, useMemo, useState, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useSearchParams } from "react-router";
import { ErrorBox, Loading } from "../components/Feedback";
import { LazyMapView } from "../components/LazyMap";
import type { MapPoi } from "../components/MapView";
import { MapLayerLink } from "../components/MapLayerLink";
import { PageTitle } from "../components/PageTitle";
import { Pill } from "../components/Icon";
import { GouvernoratSelect } from "../components/Phase8Bits";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { directionOf } from "../i18n";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import {
  kindName,
  MAX_PERIODS,
  parsePeriods,
  parseSitesFilter,
  PERIOD_PRESETS,
  presetPeriod,
  sitesKeys,
  sitesSearch,
  type Period,
  type SiteKind,
  type SitePlace,
  type SitesFilter,
} from "../lib/incidentSites";
import { LAYER_ICON_PATHS } from "../lib/layers";
import { saveDownload } from "../lib/layersApi";
import { initialBoundsFor } from "../lib/mapStyle";
import { opsKeys } from "../lib/opsApi";
import { canReadAnalytics, canRunScenarios } from "../lib/roles";
import { AnalyticsTabs } from "./AnalyticsPage";

function useKinds(kinds: SiteKind[] | undefined) {
  return useMemo(() => new Map((kinds ?? []).map((k) => [k.key, k])), [kinds]);
}

/** Export buttons: the file is fetched with the caller's token, then saved. */
function ExportButtons({ run, label }: { run: (format: "pdf" | "xlsx") => Promise<void>; label: string }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState<"pdf" | "xlsx" | null>(null);
  const [error, setError] = useState<unknown>(null);
  const go = (format: "pdf" | "xlsx") => {
    setBusy(format);
    setError(null);
    run(format).then(
      () => setBusy(null),
      (e: unknown) => {
        setBusy(null);
        setError(e);
      },
    );
  };
  return (
    <div className="sites-export" role="group" aria-label={label}>
      <button type="button" className="btn btn--small" disabled={busy !== null} onClick={() => go("pdf")}>
        {busy === "pdf" ? t("sites.export.busy") : t("sites.export.pdf")}
      </button>
      <button type="button" className="btn btn--small" disabled={busy !== null} onClick={() => go("xlsx")}>
        {busy === "xlsx" ? t("sites.export.busy") : t("sites.export.xlsx")}
      </button>
      {error !== null && (
        <span className="field__error" role="alert">
          {t(errorMessageKey(error))}
        </span>
      )}
    </div>
  );
}

function KindChips({
  kinds,
  value,
  onChange,
  counts,
}: {
  kinds: SiteKind[];
  value: string[];
  onChange: (v: string[]) => void;
  counts?: Map<string, number>;
}) {
  const { t } = useTranslation();
  const lang = useLanguage();
  const fmt = useFormat();
  return (
    <fieldset className="chips sites-kinds">
      <legend>{t("sites.filters.kinds")}</legend>
      {kinds.map((k) => (
        <label key={k.key} className="chip-toggle">
          <input
            type="checkbox"
            checked={value.includes(k.key)}
            onChange={(e) => onChange(e.target.checked ? [...value, k.key] : value.filter((v) => v !== k.key))}
          />
          <span>
            <span className="chip__dot" style={{ background: k.colour }} aria-hidden="true" />
            {kindName(k, lang)}
            {counts && <span className="muted"> · {fmt.number(counts.get(k.key) ?? 0)}</span>}
          </span>
        </label>
      ))}
    </fieldset>
  );
}

function PresetButtons({ onPick, current }: { onPick: (p: Period) => void; current: Period }) {
  const { t } = useTranslation();
  const name = useId();
  return (
    <fieldset className="segmented">
      <legend>{t("sites.filters.period")}</legend>
      {PERIOD_PRESETS.map((preset) => {
        const p = presetPeriod(preset);
        return (
          <label key={preset} className="segmented__item">
            <input
              type="radio"
              name={name}
              checked={p.from === current.from && p.to === current.to}
              onChange={() => onPick(p)}
            />
            <span>{t(`sites.preset.${preset}`)}</span>
          </label>
        );
      })}
    </fieldset>
  );
}

function PlaceCard({ placeKey, filter, kinds, onClose }: {
  placeKey: string;
  filter: SitesFilter;
  kinds: Map<string, SiteKind>;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const lang = useLanguage();
  const qc = useQueryClient();
  const id = useId();
  const roles = user?.identity.roles ?? [];
  // The planners of the analytics area (the what-if roles) propose a place to the dangerous addresses.
  const canSuggest = useCan("analytics.sites_suggest", canRunScenarios(roles));
  const [address, setAddress] = useState("");
  const [tried, setTried] = useState(false);
  const q = useQuery({
    queryKey: sitesKeys.place(placeKey, filter),
    queryFn: ({ signal }) => api.sitesPlace(placeKey, filter, signal),
  });
  const suggest = useMutation({
    mutationFn: () => api.sitesSuggest(placeKey, address.trim(), filter),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["incident-sites"] });
      setAddress("");
      setTried(false);
    },
  });
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    setTried(true);
    if (address.trim().length < 2) return;
    suggest.mutate();
  };
  const place = q.data;
  const kind = place ? kinds.get(place.kind) : undefined;
  return (
    <section className="card sites-place" aria-labelledby={`${id}-title`}>
      <div className="sites-place__head">
        <h2 id={`${id}-title`}>
          <span className="chip__dot" style={{ background: kind?.colour }} aria-hidden="true" />{" "}
          {kindName(kind, lang) || t("sites.place.title")}
        </h2>
        <button type="button" className="btn btn--small btn--ghost" onClick={onClose}>
          {t("common.close")}
        </button>
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {place && (
        <>
          <dl className="fields">
            <dt>{t("sites.col.count")}</dt>
            <dd>
              {fmt.number(place.count)} {place.recurring && <Pill tone="orange">{t("sites.recurring")}</Pill>}
            </dd>
            <dt>{t("sites.col.coordinates")}</dt>
            <dd>
              <bdi dir="ltr">
                {place.lat.toFixed(5)}, {place.lon.toFixed(5)}
              </bdi>
            </dd>
            <dt>{t("sites.col.first")}</dt>
            <dd>{fmt.dateTime(place.first)}</dd>
            <dt>{t("sites.col.last")}</dt>
            <dd>{fmt.dateTime(place.last)}</dd>
            {place.approximate && (
              <>
                <dt>{t("sites.col.accuracy")}</dt>
                <dd>
                  <Pill tone="amber">{t("sites.approximate")}</Pill> {t("sites.approximateHelp")}
                </dd>
              </>
            )}
          </dl>
          <div className="table-wrap">
            <table className="table table--compact">
              <caption>{t("sites.place.events")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("sites.col.arrival")}</th>
                  <th scope="col">{t("sites.col.intervention")}</th>
                  <th scope="col">{t("sites.col.unit")}</th>
                  <th scope="col">{t("sites.col.vehicle")}</th>
                  <th scope="col">{t("sites.col.accuracy")}</th>
                </tr>
              </thead>
              <tbody>
                {place.events.map((e) => (
                  <tr key={e.incident_id}>
                    <td>{fmt.dateTime(e.at)}</td>
                    <td>
                      <Link to={`/incidents/${encodeURIComponent(e.incident_id)}`}>
                        {e.title || t("sites.place.open")}
                      </Link>
                    </td>
                    <td>{e.unit ?? "—"}</td>
                    <td>{e.vehicle ?? "—"}</td>
                    <td>
                      {e.approximate ? (
                        <Pill tone="amber">{t("sites.approximate")}</Pill>
                      ) : e.accuracy_m !== null ? (
                        fmt.meters(Math.round(e.accuracy_m))
                      ) : (
                        t("sites.gps")
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {place.aw_marker_id && (
            <p className="alert alert--info">
              {t("sites.suggest.marked")} <Link to="/address-warnings">{t("mapLayers.screen.aw")}</Link>
            </p>
          )}
          {place.suggest && !place.aw_marker_id && canSuggest && (
            <form className="sites-suggest" noValidate onSubmit={submit}>
              <p className="muted">{t("sites.suggest.help")}</p>
              <div className={`field${tried && address.trim().length < 2 ? " field--invalid" : ""}`}>
                <label htmlFor={`${id}-address`}>
                  {t("sites.suggest.address")} <span className="required">*</span>
                </label>
                <input
                  id={`${id}-address`}
                  type="text"
                  value={address}
                  maxLength={200}
                  onChange={(e) => setAddress(e.target.value)}
                />
                {tried && address.trim().length < 2 && (
                  <p className="field__error">{t("sites.suggest.addressRequired")}</p>
                )}
              </div>
              <button type="submit" className="btn btn--primary" disabled={suggest.isPending}>
                {t("sites.suggest.submit")}
              </button>
              {suggest.isError && (
                <p className="field__error" role="alert">
                  {t(errorMessageKey(suggest.error))}
                </p>
              )}
              {suggest.isSuccess && (
                <p className="alert alert--success" role="status">
                  {t("sites.suggest.done")}
                </p>
              )}
            </form>
          )}
        </>
      )}
    </section>
  );
}

/** Tab «المواقع الفعلية». */
export function IncidentSitesPage() {
  const { t } = useTranslation();
  const { api, mapStyleUrl } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const lang = useLanguage();
  const navigate = useNavigate();
  const ids = { from: useId(), to: useId(), unit: useId() };
  const [params, setParams] = useSearchParams();
  const national = user?.identity.national ?? false;
  const filter = useMemo(() => parseSitesFilter(params, national), [params, national]);
  const placeKey = params.get("place");
  const canExport = useCan("analytics.sites_export", canReadAnalytics(user?.identity.roles ?? []));
  const update = (patch: Partial<SitesFilter>) => setParams(sitesSearch({ ...filter, ...patch }), { replace: true });
  const openPlace = (key: string | null) => {
    const next = sitesSearch(filter);
    if (key) next.set("place", key);
    setParams(next, { replace: true });
  };

  const board = useQuery({
    queryKey: sitesKeys.board(filter),
    queryFn: ({ signal }) => api.sitesBoard(filter, signal),
    placeholderData: keepPreviousData,
  });
  const units = useQuery({
    queryKey: opsKeys.units,
    queryFn: ({ signal }) => api.units(signal),
    staleTime: 10 * 60_000,
  });
  const unitOptions = useMemo(
    () =>
      (units.data ?? [])
        .filter((u) => filter.gouvernorat === null || u.gouvernorat_code === filter.gouvernorat)
        .map((u) => ({ id: u.id, name: lang === "ar" ? u.name_ar : u.name_fr }))
        .sort((a, b) => a.name.localeCompare(b.name)),
    [units.data, filter.gouvernorat, lang],
  );
  const kinds = useKinds(board.data?.kinds);
  const counts = useMemo(
    () => new Map((board.data?.by_kind ?? []).map((k) => [k.kind, k.interventions])),
    [board.data],
  );
  // The view fits the places read (a gouvernorat's places are not lost in the whole country).
  const focus = useMemo<[number, number, number, number] | null>(() => {
    const places = board.data?.places ?? [];
    if (places.length === 0) return null;
    const lons = places.map((p) => p.lon);
    const lats = places.map((p) => p.lat);
    const pad = 0.01;
    return [Math.min(...lons) - pad, Math.min(...lats) - pad, Math.max(...lons) + pad, Math.max(...lats) + pad];
  }, [board.data]);
  const recurring = useMemo(() => (board.data?.places ?? []).filter((p) => p.recurring), [board.data]);

  const pois = useMemo<MapPoi[]>(
    () =>
      (board.data?.places ?? []).map((p: SitePlace) => {
        const k = kinds.get(p.kind);
        const next = sitesSearch(filter);
        next.set("place", p.key);
        return {
          id: `site-${p.key}`,
          lon: p.lon,
          lat: p.lat,
          kind: "place" as const,
          title: kindName(k, lang),
          subtitle: [
            t("sites.times", { n: fmt.number(p.count) }),
            fmt.date(p.last),
            p.approximate ? t("sites.approximate") : null,
          ]
            .filter(Boolean)
            .join(" · "),
          colour: k?.colour,
          iconPath: LAYER_ICON_PATHS.pin,
          ...(p.count > 1 ? { count: p.count } : {}),
          href: `/analytics/sites?${next.toString()}`,
        };
      }),
    [board.data, kinds, filter, lang, t, fmt],
  );

  return (
    <div className="page">
      <div className="page__head">
        <PageTitle icon="analytics" tone="navy">
          {t("analytics.title")}
        </PageTitle>
        <MapLayerLink layer="sites" />
        {canExport && (
          <ExportButtons
            label={t("sites.export.label")}
            run={async (format) => saveDownload(await api.sitesExport(filter, format, format === "pdf"))}
          />
        )}
      </div>
      <AnalyticsTabs />
      <p className="muted">{t("sites.intro")}</p>
      <form className="filters" aria-label={t("analytics.filters")} onSubmit={(e) => e.preventDefault()}>
        <div className="filters__row">
          <PresetButtons current={filter} onPick={(p) => update(p)} />
          <div className="field">
            <label htmlFor={ids.from}>{t("analytics.from")}</label>
            <input
              id={ids.from}
              type="date"
              value={filter.from}
              max={filter.to}
              onChange={(e) => e.target.value && update({ from: e.target.value })}
            />
          </div>
          <div className="field">
            <label htmlFor={ids.to}>{t("analytics.to")}</label>
            <input
              id={ids.to}
              type="date"
              value={filter.to}
              min={filter.from}
              onChange={(e) => e.target.value && update({ to: e.target.value })}
            />
          </div>
          {national && (
            <GouvernoratSelect
              value={filter.gouvernorat}
              onChange={(g) => update({ gouvernorat: g, unit: null })}
              label={t("analytics.gouvernorat")}
              allLabel={t("analytics.national")}
            />
          )}
          {unitOptions.length > 0 && (
            <div className="field">
              <label htmlFor={ids.unit}>{t("sites.filters.unit")}</label>
              <select id={ids.unit} value={filter.unit ?? ""} onChange={(e) => update({ unit: e.target.value || null })}>
                <option value="">{t("sites.filters.allUnits")}</option>
                {unitOptions.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
              </select>
            </div>
          )}
          <button type="button" className="btn btn--ghost" onClick={() => setParams(new URLSearchParams(), { replace: true })}>
            {t("filters.reset")}
          </button>
        </div>
        {board.data && (
          <KindChips
            kinds={board.data.kinds}
            value={filter.kinds}
            counts={counts}
            onChange={(v) => update({ kinds: v })}
          />
        )}
      </form>
      {board.isPending && <Loading />}
      {board.isError && <ErrorBox error={board.error} onRetry={() => void board.refetch()} />}
      {board.data && (
        <>
          <dl className="kpis">
            {(["interventions", "places", "recurring", "approximate"] as const).map((k) => (
              <div key={k} className="kpi">
                <dt className="kpi__label">{t(`sites.kpi.${k}`)}</dt>
                <dd className="kpi__value">{fmt.number(board.data.totals[k])}</dd>
              </div>
            ))}
          </dl>
          <p className="muted">
            {t("sites.rules", {
              radius: fmt.number(board.data.rules.radius_m),
              accuracy: fmt.number(board.data.rules.accuracy_max_m),
              repeat: fmt.number(board.data.rules.repeat),
            })}
          </p>
          <section aria-label={t("sites.map.label")}>
            <Suspense fallback={<Loading />}>
              <LazyMapView
                className="map map--analytics"
                markers={[]}
                bounds={initialBoundsFor(user?.identity.gouvernoratCode ?? null)}
                ariaLabel={t("sites.map.label")}
                styleUrl={mapStyleUrl}
                dir={directionOf(lang)}
                pois={pois}
                focusBounds={focus}
                poiOpenLabel={t("sites.place.openCard")}
                onOpenPoi={(href) => void navigate(href, { replace: true })}
              />
            </Suspense>
            <ul className="map-legend" aria-label={t("sites.map.legend")}>
              {board.data.kinds.map((k) => (
                <li key={k.key}>
                  <span className="chip__dot" style={{ background: k.colour }} aria-hidden="true" />
                  {kindName(k, lang)}
                </li>
              ))}
            </ul>
          </section>
          {placeKey && <PlaceCard placeKey={placeKey} filter={filter} kinds={kinds} onClose={() => openPlace(null)} />}
          <section aria-labelledby="sites-recurring">
            <h2 id="sites-recurring">{t("sites.recurringTitle", { n: fmt.number(board.data.rules.repeat) })}</h2>
            {recurring.length === 0 ? (
              <p className="muted">{t("sites.noRecurring")}</p>
            ) : (
              <div className="table-wrap">
                <table className="table table--compact">
                  <thead>
                    <tr>
                      <th scope="col">{t("sites.col.kind")}</th>
                      <th scope="col">{t("sites.col.count")}</th>
                      <th scope="col">{t("sites.col.last")}</th>
                      <th scope="col">{t("sites.col.units")}</th>
                      <th scope="col">{t("sites.col.coordinates")}</th>
                      <th scope="col">
                        <span className="visually-hidden">{t("sites.col.actions")}</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {recurring.map((p) => {
                      const k = kinds.get(p.kind);
                      return (
                        <tr key={p.key}>
                          <td>
                            <span className="chip__dot" style={{ background: k?.colour }} aria-hidden="true" />{" "}
                            {kindName(k, lang)}
                            {p.approximate && (
                              <>
                                {" "}
                                <Pill tone="amber">{t("sites.approximate")}</Pill>
                              </>
                            )}
                            {p.suggest && !p.aw_marker_id && (
                              <>
                                {" "}
                                <Pill tone="orange">{t("sites.suggest.pill")}</Pill>
                              </>
                            )}
                            {p.aw_marker_id && (
                              <>
                                {" "}
                                <Pill tone="green">{t("sites.suggest.markedPill")}</Pill>
                              </>
                            )}
                          </td>
                          <td>{fmt.number(p.count)}</td>
                          <td>{fmt.date(p.last)}</td>
                          <td>{p.units.join("، ") || "—"}</td>
                          <td dir="ltr">
                            {p.lat.toFixed(5)}, {p.lon.toFixed(5)}
                          </td>
                          <td>
                            <button type="button" className="btn btn--small" onClick={() => openPlace(p.key)}>
                              {t("sites.place.openCard")}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

function pct(v: number | null, fmt: ReturnType<typeof useFormat>): string {
  return v === null ? "—" : `${fmt.decimal(v)}%`;
}

function change(v: number | null, fmt: ReturnType<typeof useFormat>): string {
  return v === null ? "—" : `${fmt.signed(v)}%`;
}

/** Tab «التعداد والمقارنة». */
export function IncidentCountPage() {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const lang = useLanguage();
  const gouvernorats = useGouvernorats();
  const base = useId();
  const [params, setParams] = useSearchParams();
  const national = user?.identity.national ?? false;
  const periods = useMemo(() => parsePeriods(params), [params]);
  const gouvernorat = national && params.get("gouvernorat") ? Number(params.get("gouvernorat")) : null;
  const kindsSel = useMemo(() => (params.get("kind") ?? "").split(",").filter(Boolean), [params]);
  const canExport = useCan("analytics.compare_export", canReadAnalytics(user?.identity.roles ?? []));
  const write = (next: { periods?: Period[]; gouvernorat?: number | null; kinds?: string[] }) => {
    const p = new URLSearchParams();
    for (const x of next.periods ?? periods) p.append("p", `${x.from}..${x.to}`);
    const g = next.gouvernorat === undefined ? gouvernorat : next.gouvernorat;
    if (g !== null) p.set("gouvernorat", String(g));
    const k = next.kinds ?? kindsSel;
    if (k.length > 0) p.set("kind", k.join(","));
    setParams(p, { replace: true });
  };
  const setPeriod = (i: number, patch: Partial<Period>) =>
    write({ periods: periods.map((p, j) => (j === i ? { ...p, ...patch } : p)) });

  const q = useQuery({
    queryKey: sitesKeys.compare(periods, gouvernorat, kindsSel),
    queryFn: ({ signal }) => api.sitesCompare(periods, gouvernorat, kindsSel, signal),
    placeholderData: keepPreviousData,
  });
  const defs = useKinds(q.data?.kind_defs);
  const label = (p: Period) => `${fmt.date(p.from)} – ${fmt.date(p.to)}`;

  return (
    <div className="page">
      <div className="page__head">
        <PageTitle icon="analytics" tone="navy">
          {t("analytics.title")}
        </PageTitle>
        {canExport && (
          <ExportButtons
            label={t("sites.export.label")}
            run={async (format) =>
              saveDownload(await api.sitesCompareExport(periods, gouvernorat, kindsSel, format))
            }
          />
        )}
      </div>
      <AnalyticsTabs />
      <p className="muted">{t("sites.compare.intro")}</p>
      <form className="filters" aria-label={t("sites.compare.filters")} onSubmit={(e) => e.preventDefault()}>
        {periods.map((p, i) => (
          <fieldset key={i} className="filters__row sites-period">
            <legend>{t("sites.compare.period", { n: i + 1 })}</legend>
            <div className="field">
              <label htmlFor={`${base}-f${i}`}>{t("analytics.from")}</label>
              <input
                id={`${base}-f${i}`}
                type="date"
                value={p.from}
                max={p.to}
                onChange={(e) => e.target.value && setPeriod(i, { from: e.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor={`${base}-t${i}`}>{t("analytics.to")}</label>
              <input
                id={`${base}-t${i}`}
                type="date"
                value={p.to}
                min={p.from}
                onChange={(e) => e.target.value && setPeriod(i, { to: e.target.value })}
              />
            </div>
            {periods.length > 1 && (
              <button
                type="button"
                className="btn btn--small btn--ghost"
                onClick={() => write({ periods: periods.filter((_, j) => j !== i) })}
              >
                {t("sites.compare.remove")}
              </button>
            )}
          </fieldset>
        ))}
        <div className="filters__row">
          {periods.length < MAX_PERIODS && (
            <button
              type="button"
              className="btn btn--small"
              onClick={() => write({ periods: [...periods, presetPeriod("month")] })}
            >
              {t("sites.compare.add")}
            </button>
          )}
          {national && (
            <GouvernoratSelect
              value={gouvernorat}
              onChange={(g) => write({ gouvernorat: g })}
              label={t("analytics.gouvernorat")}
              allLabel={t("analytics.national")}
            />
          )}
        </div>
        {q.data && (
          <KindChips kinds={q.data.kind_defs} value={kindsSel} onChange={(v) => write({ kinds: v })} />
        )}
      </form>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && (
        <>
          <dl className="kpis">
            {q.data.periods.map((p, i) => (
              <div key={i} className="kpi">
                <dt className="kpi__label">
                  {label(p)} · {t("sites.compare.days", { n: fmt.number(p.days) })}
                </dt>
                <dd className="kpi__value">
                  {fmt.number(p.total)}
                  {i > 0 && q.data.total.change_pct[i] !== null && (
                    <span className="muted"> ({change(q.data.total.change_pct[i] ?? null, fmt)})</span>
                  )}
                </dd>
              </div>
            ))}
          </dl>
          <div className="table-wrap">
            <table className="table table--compact sites-compare">
              <caption>{t("sites.compare.byKind")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("sites.col.kind")}</th>
                  {q.data.periods.map((p, i) => (
                    <th key={i} scope="col">
                      {label(p)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {q.data.kinds.map((r) => {
                  const k = defs.get(r.kind);
                  return (
                    <tr key={r.kind}>
                      <th scope="row">
                        <span className="chip__dot" style={{ background: k?.colour }} aria-hidden="true" />{" "}
                        {kindName(k, lang)}
                      </th>
                      {r.counts.map((n, i) => (
                        <td key={i}>
                          <strong>{fmt.number(n)}</strong>{" "}
                          <span className="muted">
                            {pct(r.share_pct[i] ?? null, fmt)}
                            {i > 0 && ` · ${change(r.change_pct[i] ?? null, fmt)}`}
                          </span>
                        </td>
                      ))}
                    </tr>
                  );
                })}
                <tr>
                  <th scope="row">{t("sites.compare.total")}</th>
                  {q.data.total.counts.map((n, i) => (
                    <td key={i}>
                      <strong>{fmt.number(n)}</strong>
                      {i > 0 && <span className="muted"> {change(q.data.total.change_pct[i] ?? null, fmt)}</span>}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
          <p className="muted">{t("sites.compare.legend")}</p>
          <div className="table-wrap">
            <table className="table table--compact sites-compare">
              <caption>{t("sites.compare.byGouvernorat")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("analytics.gouvernorat")}</th>
                  {q.data.periods.map((p, i) => (
                    <th key={i} scope="col">
                      {label(p)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {q.data.gouvernorats.length === 0 && (
                  <tr>
                    <td colSpan={q.data.periods.length + 1}>{t("analytics.noData")}</td>
                  </tr>
                )}
                {q.data.gouvernorats.map((r) => (
                  <tr key={r.gouvernorat_code}>
                    <th scope="row">{gouvernorats.nameOf(r.gouvernorat_code) ?? r.name_ar ?? r.gouvernorat_code}</th>
                    {r.counts.map((n, i) => (
                      <td key={i}>
                        <strong>{fmt.number(n)}</strong>{" "}
                        <span className="muted">
                          {pct(r.share_pct[i] ?? null, fmt)}
                          {i > 0 && ` · ${change(r.change_pct[i] ?? null, fmt)}`}
                        </span>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
