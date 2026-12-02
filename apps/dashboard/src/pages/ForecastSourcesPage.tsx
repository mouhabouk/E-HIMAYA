import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type ChangeEvent, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, useLocation, useSearchParams } from "react-router";
import { ErrorBox, Loading } from "../components/Feedback";
import { ArchiveButton } from "../components/Archive";
import { PageTitle } from "../components/PageTitle";
import { ReasonField } from "../components/Phase9Bits";
import { RequiredNote } from "../components/PhaseASettings";
import { RiverPill, SpiPill } from "../components/ForecastSourcesBits";
import { SimTag, SimulationBand } from "../components/StreamBits";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import {
  KEY_SOURCES,
  RIVERS_PATH,
  RP_COLOURS,
  SPI_CLASSES,
  SPI_COLOURS,
  SPI_PATH,
  SPI_SCALES,
  sourcesKeys,
  type KeySource,
  type RiverDay,
  type RiverDetail,
  type RiverLevel,
  type RiverPoint,
  type SourcesSettings,
} from "../lib/forecastSources";
import { useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { reasonValid, usePlatformSettings } from "../lib/phase9";
import { p9Keys } from "../lib/phase9Api";
import { canManageForecastSources } from "../lib/roles";
import { WeatherTabs } from "./FireReadinessPage";

const SETTING_KEY = "forecast.sources";

function Credit() {
  const { t } = useTranslation();
  return <p className="sources-credit">{t("forecastSources.credit")}</p>;
}

/** The discharge forecast of 30 days: median, the middle half and all the members, with the thresholds. */
function Hydrograph({ days, thresholds }: { days: RiverDay[]; thresholds: Record<string, number> | null }) {
  const { t } = useTranslation();
  if (days.length < 2) return null;
  const w = 640;
  const h = 260;
  const top = Math.max(...days.map((d) => d.max), ...(thresholds ? Object.values(thresholds) : [0])) * 1.08 || 1;
  const px = (i: number) => 44 + (i / Math.max(1, days.length - 1)) * (w - 54);
  const py = (v: number) => h - 30 - (v / top) * (h - 50);
  const band = (lo: keyof RiverDay, hi: keyof RiverDay) =>
    "M" +
    days.map((d, i) => `${px(i).toFixed(1)},${py(d[hi] as number).toFixed(1)}`).join("L") +
    "L" +
    days
      .map((d, i) => `${px(i).toFixed(1)},${py(d[lo] as number).toFixed(1)}`)
      .reverse()
      .join("L") +
    "Z";
  const median = "M" + days.map((d, i) => `${px(i).toFixed(1)},${py(d.median).toFixed(1)}`).join("L");
  const step = Math.max(50, Math.round(top / 5 / 50) * 50);
  return (
    <figure className="hydro">
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={t("forecastSources.hydro.label")} direction="ltr">
        {Array.from({ length: Math.floor(top / step) + 1 }, (_, k) => k * step).map((v) => (
          <g key={v}>
            <line x1={44} x2={w - 10} y1={py(v)} y2={py(v)} stroke="var(--border)" />
            <text x={38} y={py(v) + 4} textAnchor="end" className="hydro__tick">
              {v}
            </text>
          </g>
        ))}
        {thresholds &&
          Object.entries(thresholds).map(([rp, v]) => (
            <g key={rp}>
              <line
                x1={44}
                x2={w - 10}
                y1={py(v)}
                y2={py(v)}
                stroke={RP_COLOURS[rp]}
                strokeWidth={2}
                strokeDasharray="6 4"
              />
              <text
                x={w - 12}
                y={py(v) - 5}
                direction="rtl"
                textAnchor="start"
                className="hydro__label"
                fill={RP_COLOURS[rp]}
              >
                {t("forecastSources.rp", { rp })} · {v}
              </text>
            </g>
          ))}
        <path d={band("min", "max")} fill="var(--brand)" fillOpacity={0.12} />
        <path d={band("p25", "p75")} fill="var(--brand)" fillOpacity={0.28} />
        <path d={median} fill="none" stroke="var(--brand)" strokeWidth={3} />
        {days.map((d, i) =>
          i % 5 === 0 ? (
            <text key={d.day} x={px(i)} y={h - 10} textAnchor="middle" className="hydro__tick">
              {d.day.slice(8, 10)}/{d.day.slice(5, 7)}
            </text>
          ) : null,
        )}
      </svg>
      <figcaption className="muted">{t("forecastSources.hydro.legend")}</figcaption>
    </figure>
  );
}

/** The window of one river point: the forecast, the day-by-day chances, what the system does with it. */
function RiverWindow({ id }: { id: number }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const fmt = useFormat();
  const headingId = useId();
  const q = useQuery({
    queryKey: sourcesKeys.river(id),
    queryFn: ({ signal }) => api.river(id, signal),
  });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const p: RiverDetail = q.data;
  const o = p.outlook;
  return (
    <section className="card river-window" aria-labelledby={headingId}>
      <div className="river-window__head">
        <h2 id={headingId} dir="auto">
          {p.river[lang] || p.river.ar} · {p.name[lang] || p.name.ar}
        </h2>
        {o && <RiverPill level={o.level} />}
        {o?.simulated && <SimTag />}
        <Link to={RIVERS_PATH} className="btn btn--ghost">
          {t("common.close")}
        </Link>
      </div>
      {!o ? (
        <p className="muted">{t("forecastSources.noForecast")}</p>
      ) : (
        <>
          <p>
            {o.return_period && o.day
              ? t("forecastSources.window.summary", {
                  rp: o.return_period,
                  pct: Math.round(o.probability * 100),
                  day: fmt.date(o.day),
                })
              : t("forecastSources.window.calm")}
          </p>
          <Hydrograph days={p.days} thresholds={p.thresholds} />
          <div className="table-wrap">
            <table className="table table--compact river-prob">
              <caption className="muted">{t("forecastSources.window.prob", { n: p.members ?? 0 })}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("forecastSources.col.day")}</th>
                  {p.days.slice(0, 10).map((d) => (
                    <th scope="col" key={d.day}>
                      {d.day.slice(8, 10)}/{d.day.slice(5, 7)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {["2", "5", "20"].map((rp) => (
                  <tr key={rp}>
                    <th scope="row">{t("forecastSources.over", { rp })}</th>
                    {p.days.slice(0, 10).map((d) => (
                      <td key={d.day} className="code">
                        {Math.round((d.exceed[rp] ?? 0) * 100)}%
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">
            {t("forecastSources.window.thresholds", {
              n: p.thresholds_years ?? "—",
              source: p.thresholds_source ?? "—",
            })}
          </p>
          <p className="muted">{t("forecastSources.window.inSystem")}</p>
          <p className="muted">
            {t("forecastSources.window.issued", {
              day: fmt.date(o.issued_on),
              source: o.source,
            })}
          </p>
        </>
      )}
      <Credit />
    </section>
  );
}

function RiversTable({ items }: { items: RiverPoint[] }) {
  const { t } = useTranslation();
  const lang = useLanguage();
  const fmt = useFormat();
  const { nameOf } = useGouvernorats();
  const rank: Record<RiverLevel, number> = {
    high: 3,
    moderate: 2,
    low: 1,
    minimal: 0,
  };
  const sorted = [...items].sort(
    (a, b) => rank[b.outlook?.level ?? "minimal"] - rank[a.outlook?.level ?? "minimal"] || a.id - b.id,
  );
  return (
    <div className="table-wrap">
      <table className="table table--compact">
        <thead>
          <tr>
            <th scope="col">{t("forecastSources.col.river")}</th>
            <th scope="col">{t("forecastSources.col.gouvernorat")}</th>
            <th scope="col">{t("forecastSources.col.level")}</th>
            <th scope="col">{t("forecastSources.col.first")}</th>
            <th scope="col">{t("forecastSources.col.prob")}</th>
            <th scope="col">{t("forecastSources.col.peak")}</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((p) => (
            <tr key={p.id} className={p.enabled ? undefined : "muted"}>
              <th scope="row">
                <Link to={`${RIVERS_PATH}?point=${p.id}`} dir="auto">
                  {p.river[lang] || p.river.ar} · {p.name[lang] || p.name.ar}
                </Link>
                {!p.enabled && <span className="muted"> · {t("forecastSources.paused")}</span>}
              </th>
              <td>{nameOf(p.gouvernorat_code) ?? "—"}</td>
              <td>{p.outlook ? <RiverPill level={p.outlook.level} /> : <span className="muted">—</span>}</td>
              <td>{p.outlook?.day ? fmt.date(p.outlook.day) : "—"}</td>
              <td className="code">
                {p.outlook?.return_period
                  ? `${Math.round(p.outlook.probability * 100)}% > ${t("forecastSources.rp", { rp: p.outlook.return_period })}`
                  : "—"}
              </td>
              <td className="code">{p.medians.length ? fmt.number(Math.round(Math.max(...p.medians))) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SpiPanel() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const [scale, setScale] = useState(3);
  const q = useQuery({
    queryKey: sourcesKeys.spi(scale),
    queryFn: ({ signal }) => api.spi(scale, signal),
  });
  const data = q.data;
  const driest = [...(data?.cells ?? [])].sort((a, b) => a.value - b.value).slice(0, 15);
  const counts = SPI_CLASSES.map((c) => [c, (data?.cells ?? []).filter((x) => x.spi_class === c).length] as const);
  return (
    <section className="card" aria-label={t("forecastSources.spi.title")}>
      <h2>{t("forecastSources.spi.title")}</h2>
      <p className="muted">{t("forecastSources.spi.intro")}</p>
      <fieldset className="segmented">
        <legend>{t("forecastSources.spi.scale")}</legend>
        {SPI_SCALES.map((s) => (
          <label key={s} className="segmented__item">
            <input type="radio" name="spi-scale" checked={s === scale} onChange={() => setScale(s)} />
            <span>{t("forecastSources.spi.months", { count: s })}</span>
          </label>
        ))}
      </fieldset>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {data &&
        (data.year === null ? (
          <p className="muted">{t("forecastSources.spi.none", { total: data.points_total })}</p>
        ) : (
          <>
            <p>
              {t("forecastSources.spi.month", {
                month: `${String(data.month).padStart(2, "0")}/${data.year}`,
                first: data.first_year,
                last: data.last_year,
                n: fmt.number(data.cells.length),
                total: fmt.number(data.points_total),
              })}
              {data.simulated && <SimTag />}
            </p>
            <ul className="spi-legend">
              {counts.map(([c, n]) => (
                <li key={c}>
                  <span className="spi-legend__swatch" style={{ background: SPI_COLOURS[c] }} aria-hidden="true" />
                  {t(`forecastSources.spi.class.${c}`)} <bdi className="code">{fmt.number(n)}</bdi>
                </li>
              ))}
            </ul>
            <div className="table-wrap">
              <table className="table table--compact">
                <caption className="muted">{t("forecastSources.spi.driest")}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t("forecastSources.col.point")}</th>
                    <th scope="col">SPI</th>
                    <th scope="col">{t("forecastSources.col.rain")}</th>
                    <th scope="col">{t("forecastSources.col.normal")}</th>
                  </tr>
                </thead>
                <tbody>
                  {driest.map((c) => (
                    <tr key={c.point_id}>
                      <th scope="row" className="code">
                        <bdi dir="ltr">
                          {c.lat.toFixed(2)}, {c.lon.toFixed(2)}
                        </bdi>
                      </th>
                      <td>
                        <SpiPill value={c.value} cls={c.spi_class} />
                      </td>
                      <td className="code">{fmt.number(c.rain_mm)}</td>
                      <td className="code">{c.normal_mm === null ? "—" : fmt.number(c.normal_mm)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ))}
      <Link to="/map?layers=spi">{t("forecastSources.onMap")}</Link>
    </section>
  );
}

function asSettings(v: unknown): SourcesSettings | null {
  if (!v || typeof v !== "object") return null;
  const s = v as Partial<SourcesSettings>;
  return typeof s.probability === "number" && Array.isArray(s.spi_scales) ? (s as SourcesSettings) : null;
}

/** The national setting «forecast.sources» (system administrator). */
function SettingsCard() {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const headingId = useId();
  const settings = usePlatformSettings();
  const item = settings.data?.find((s) => s.key === SETTING_KEY);
  const current = asSettings(item?.value);
  const [draft, setDraft] = useState<SourcesSettings | null>(null);
  const [reason, setReason] = useState("");
  const [tried, setTried] = useState(false);
  const save = useMutation({
    mutationFn: (value: SourcesSettings) =>
      api.savePlatformSetting(SETTING_KEY, {
        value,
        version: item?.version ?? 0,
        reason: reason.trim(),
      }),
    onSuccess: () => {
      setDraft(null);
      setReason("");
      setTried(false);
      void qc.invalidateQueries({ queryKey: p9Keys.settings });
      void qc.invalidateQueries({ queryKey: sourcesKeys.all });
    },
  });
  if (!item?.editable || !current) return null;
  const v = draft ?? current;
  const set = (patch: Partial<SourcesSettings>) => setDraft({ ...v, ...patch });
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    setTried(true);
    if (!reasonValid(reason)) return;
    save.mutate(v);
  };
  const num = (label: string, value: number, min: number, max: number, stepN: number, on: (n: number) => void) => (
    <label className="field">
      <span>{label}</span>
      <input
        type="number"
        min={min}
        max={max}
        step={stepN}
        value={value}
        onChange={(e) => on(Number(e.target.value))}
      />
    </label>
  );
  return (
    <section className="card" aria-labelledby={headingId}>
      <h2 id={headingId}>{t("forecastSources.settings.title")}</h2>
      {draft === null ? (
        <button type="button" className="btn" onClick={() => setDraft(current)}>
          {t("forecastSources.settings.open")}
        </button>
      ) : (
        <form className="sources-form" onSubmit={submit}>
          <fieldset>
            <legend>GloFAS</legend>
            <label className="checkbox">
              <input
                type="checkbox"
                checked={v.glofas_enabled}
                onChange={(e) => set({ glofas_enabled: e.target.checked })}
              />
              {t("forecastSources.settings.glofasEnabled")}
            </label>
            <label className="field">
              <span>{t("forecastSources.settings.method")}</span>
              <select
                value={v.glofas_method}
                onChange={(e) =>
                  set({
                    glofas_method: e.target.value as SourcesSettings["glofas_method"],
                  })
                }
              >
                <option value="open_meteo">{t("forecastSources.settings.methodOpenMeteo")}</option>
                <option value="ewds">{t("forecastSources.settings.methodEwds")}</option>
              </select>
            </label>
            {num(t("forecastSources.settings.probability"), Math.round(v.probability * 100), 10, 90, 5, (n) =>
              set({ probability: n / 100 }),
            )}
            {num(t("forecastSources.settings.horizon"), v.horizon_days, 3, 30, 1, (n) => set({ horizon_days: n }))}
            {num(t("forecastSources.settings.distance"), v.river_distance_km, 1, 50, 1, (n) =>
              set({ river_distance_km: n }),
            )}
            <label className="field">
              <span>{t("forecastSources.settings.alertFrom")}</span>
              <select
                value={v.alert_from}
                onChange={(e) =>
                  set({
                    alert_from: e.target.value as SourcesSettings["alert_from"],
                  })
                }
              >
                <option value="moderate">{t("forecastSources.level.moderate")}</option>
                <option value="high">{t("forecastSources.level.high")}</option>
              </select>
            </label>
          </fieldset>
          <fieldset>
            <legend>SPI</legend>
            <label className="checkbox">
              <input type="checkbox" checked={v.spi_enabled} onChange={(e) => set({ spi_enabled: e.target.checked })} />
              {t("forecastSources.settings.spiEnabled")}
            </label>
            <div className="field">
              <span>{t("forecastSources.settings.scales")}</span>
              {SPI_SCALES.map((s) => (
                <label key={s} className="checkbox">
                  <input
                    type="checkbox"
                    checked={v.spi_scales.includes(s)}
                    disabled={s === 3}
                    onChange={(e) =>
                      set({
                        spi_scales: e.target.checked
                          ? [...v.spi_scales, s].sort((a, b) => a - b)
                          : v.spi_scales.filter((x) => x !== s),
                      })
                    }
                  />
                  {t("forecastSources.spi.months", { count: s })}
                </label>
              ))}
            </div>
            {num(t("forecastSources.settings.years"), v.reference_years, 10, 40, 1, (n) => set({ reference_years: n }))}
            {num(t("forecastSources.settings.raiseAt"), v.fire_raise_at, -3, -1, 0.1, (n) => set({ fire_raise_at: n }))}
            {num(t("forecastSources.settings.fromLevel"), v.fire_from_level, 1, 4, 1, (n) =>
              set({ fire_from_level: n }),
            )}
            <label className="checkbox">
              <input type="checkbox" checked={v.flood_note} onChange={(e) => set({ flood_note: e.target.checked })} />
              {t("forecastSources.settings.floodNote")}
            </label>
          </fieldset>
          <ReasonField
            label={t("forecastSources.settings.reason")}
            value={reason}
            onChange={setReason}
            showError={tried}
          />
          {save.isError && <p className="form-error">{t(errorMessageKey(save.error))}</p>}
          <div className="actions">
            <button type="submit" className="btn btn--primary" disabled={save.isPending}>
              {t("forecastSources.save")}
            </button>
            <button type="button" className="btn" onClick={() => setDraft(null)}>
              {t("common.cancel")}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}

/** One access key of an outside source: entered, tested or forgotten by the system administrator, never shown back. */
function KeyForm({ source }: { source: KeySource }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const key = useQuery({
    queryKey: sourcesKeys.key(source),
    queryFn: ({ signal }) => api.sourceKey(source, signal),
  });
  const [token, setToken] = useState("");
  const saveKey = useMutation({
    mutationFn: (v: string) => api.saveSourceKey(source, v),
    onSuccess: () => {
      setToken("");
      void qc.invalidateQueries({ queryKey: sourcesKeys.key(source) });
    },
  });
  const testKey = useMutation({
    mutationFn: () => api.testSourceKey(source),
    onSettled: () => void qc.invalidateQueries({ queryKey: sourcesKeys.key(source) }),
  });
  if (!key.data) return null;
  return (
    <form
      className="sources-key"
      onSubmit={(e) => {
        e.preventDefault();
        saveKey.mutate(token);
      }}
    >
      <label className="field">
        <span>{t(`forecastSources.admin.keys.${source}.label`)}</span>
        <input
          type="password"
          autoComplete="off"
          value={token}
          placeholder={key.data.key_hint ?? t("forecastSources.admin.noKey")}
          onChange={(e) => setToken(e.target.value)}
        />
      </label>
      <p className="muted">{t(`forecastSources.admin.keys.${source}.help`)}</p>
      <div className="actions">
        <button type="submit" className="btn" disabled={saveKey.isPending || !token.trim()}>
          {t("forecastSources.save")}
        </button>
        {key.data.has_key && (
          <>
            <button type="button" className="btn" disabled={testKey.isPending} onClick={() => testKey.mutate()}>
              {t("forecastSources.admin.test")}
            </button>
            <button
              type="button"
              className="btn btn--ghost"
              disabled={saveKey.isPending}
              onClick={() => saveKey.mutate("")}
            >
              {t("forecastSources.admin.forget")}
            </button>
          </>
        )}
      </div>
      {key.data.last_test_at && (
        <p role="status" className={key.data.last_test_ok ? "ok" : "form-error"}>
          {t(key.data.last_test_ok ? "forecastSources.admin.testOk" : "forecastSources.admin.testFail", {
            at: fmt.dateTime(key.data.last_test_at),
            detail: key.data.last_test_detail ?? "",
          })}
        </p>
      )}
    </form>
  );
}

/** The access keys of the outside sources and the list of river points (system administrator). */
/** A new river point: GloFAS is read there from the next fetch (POST /forecast-sources/rivers). */
function AddRiverForm() {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const [v, setV] = useState({ key: "", riverAr: "", riverFr: "", nameAr: "", nameFr: "", lat: "", lon: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof v) => (e: ChangeEvent<HTMLInputElement>) => setV({ ...v, [k]: e.target.value });
  const add = useMutation({
    mutationFn: () =>
      api.addRiver({
        key: v.key.trim(),
        name: { ar: v.nameAr.trim(), fr: v.nameFr.trim(), en: v.nameFr.trim() },
        river: { ar: v.riverAr.trim(), fr: v.riverFr.trim(), en: v.riverFr.trim() },
        lat: Number(v.lat),
        lon: Number(v.lon),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: sourcesKeys.all });
      setV({ key: "", riverAr: "", riverFr: "", nameAr: "", nameFr: "", lat: "", lon: "" });
    },
    onError: (e) => setError(t(errorMessageKey(e))),
  });
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    setError(null);
    const lat = Number(v.lat);
    const lon = Number(v.lon);
    const named = [v.riverAr, v.riverFr, v.nameAr, v.nameFr].every((x) => x.trim().length > 0);
    if (!/^[a-z0-9_]{2,60}$/.test(v.key.trim()) || !named || !(lat >= 30 && lat <= 38) || !(lon >= 7 && lon <= 12)) {
      setError(t("forecastSources.admin.add.invalid"));
      return;
    }
    add.mutate();
  };
  const field = (k: keyof typeof v, label: string, extra: { dir?: string; inputMode?: "decimal" } = {}) => (
    <div className="field">
      <label htmlFor={`${id}-${k}`}>{label}</label>
      <input id={`${id}-${k}`} required value={v[k]} onChange={set(k)} dir={extra.dir ?? "auto"} inputMode={extra.inputMode} />
    </div>
  );
  return (
    <form className="sensor-form" noValidate onSubmit={submit} aria-labelledby={`${id}-title`} data-feature="forecast_sources.add">
      <h3 id={`${id}-title`}>{t("forecastSources.admin.add.title")}</h3>
      <RequiredNote />
      {field("key", t("forecastSources.admin.add.key"), { dir: "ltr" })}
      {field("riverAr", t("forecastSources.admin.add.riverAr"))}
      {field("riverFr", t("forecastSources.admin.add.riverFr"))}
      {field("nameAr", t("forecastSources.admin.add.nameAr"))}
      {field("nameFr", t("forecastSources.admin.add.nameFr"))}
      {field("lat", t("forecastSources.admin.add.lat"), { dir: "ltr", inputMode: "decimal" })}
      {field("lon", t("forecastSources.admin.add.lon"), { dir: "ltr", inputMode: "decimal" })}
      {error && (
        <p className="alert alert--error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn--primary" disabled={add.isPending}>
          {t("forecastSources.admin.add.submit")}
        </button>
      </div>
    </form>
  );
}

function AdminCard({ items }: { items: RiverPoint[] }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const qc = useQueryClient();
  const headingId = useId();
  const keyAllowed = useCan("forecast_sources.key", true);
  const pointsAllowed = useCan("forecast_sources.edit", true);
  const addAllowed = useCan("forecast_sources.add", true);
  const archiveAllowed = useCan("forecast_sources.delete", true);
  const archive = useMutation({
    mutationFn: (id: number) => api.archiveRiver(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: sourcesKeys.all }),
  });
  const toggle = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) => api.setRiverEnabled(id, enabled),
    onSuccess: () => void qc.invalidateQueries({ queryKey: sourcesKeys.all }),
  });
  return (
    <section className="card" aria-labelledby={headingId}>
      <h2 id={headingId}>{t("forecastSources.admin.title")}</h2>
      {keyAllowed && KEY_SOURCES.map((source) => <KeyForm key={source} source={source} />)}
      {(pointsAllowed || archiveAllowed) && <h3>{t("forecastSources.admin.points")}</h3>}
      {archive.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(archive.error))}
        </p>
      )}
      {(pointsAllowed || archiveAllowed) && (
        <ul className="sources-points">
          {items.map((p) => (
            <li key={p.id}>
              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={p.enabled}
                  disabled={toggle.isPending || !pointsAllowed}
                  onChange={(e) => toggle.mutate({ id: p.id, enabled: e.target.checked })}
                />
                <bdi>
                  {p.river[lang] || p.river.ar} · {p.name[lang] || p.name.ar}
                </bdi>
              </label>
              {archiveAllowed && (
                <ArchiveButton
                  feature="forecast_sources.delete"
                  name={p.name[lang] || p.name.ar}
                  pending={archive.isPending}
                  onArchive={() => archive.mutate(p.id)}
                />
              )}
            </li>
          ))}
        </ul>
      )}
      {addAllowed && <AddRiverForm />}
    </section>
  );
}

export function ForecastSourcesPage() {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const location = useLocation();
  const [params] = useSearchParams();
  const point = Number(params.get("point")) || null;
  const onSpi = location.pathname.startsWith(SPI_PATH);
  const spiAllowed = useCan("forecast_sources.spi", true);
  const q = useQuery({
    queryKey: sourcesKeys.rivers,
    queryFn: ({ signal }) => api.rivers(signal),
    refetchInterval: 15 * 60_000,
  });
  const admin = canManageForecastSources(user?.identity.roles ?? []);
  const cls = ({ isActive }: { isActive: boolean }) => `tabs__tab${isActive ? " tabs__tab--active" : ""}`;
  return (
    <div className="page">
      <div className="page__head">
        <PageTitle icon="water" tone="sky">
          {t("forecastSources.title")}
        </PageTitle>
        <Link to={onSpi ? "/map?layers=spi" : "/map?layers=glofas"}>{t("forecastSources.onMap")}</Link>
      </div>
      <WeatherTabs />
      <p className="muted">{t("forecastSources.intro")}</p>
      {q.data?.simulated && <SimulationBand note={t("forecastSources.simBand")} />}
      {spiAllowed && (
        <nav className="tabs tabs--sub" aria-label={t("forecastSources.title")}>
          <NavLink to={RIVERS_PATH} end className={cls}>
            {t("forecastSources.tab.rivers")}
          </NavLink>
          <NavLink to={SPI_PATH} className={cls}>
            {t("forecastSources.tab.spi")}
          </NavLink>
        </nav>
      )}
      {onSpi && spiAllowed ? (
        <SpiPanel />
      ) : (
        <>
          {point !== null && <RiverWindow id={point} />}
          {q.isPending && <Loading />}
          {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
          {q.data && (
            <section className="card" aria-label={t("forecastSources.tab.rivers")}>
              <p className="muted">
                {t("forecastSources.rule", {
                  pct: Math.round(q.data.probability * 100),
                  days: q.data.horizon_days,
                })}
              </p>
              <RiversTable items={q.data.items} />
              <Credit />
            </section>
          )}
        </>
      )}
      <SettingsCard />
      {admin && q.data && <AdminCard items={q.data.items} />}
    </div>
  );
}
