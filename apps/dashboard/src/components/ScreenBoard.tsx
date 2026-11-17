// covers: OS17 (docs/phase-os17/design-os17.md, Yamen 2026-11-17): what the large screen of a centre shows, read only,
// from the board the server builds out of the platform's own data. The same component draws the television
// (pages/ScreenPage.tsx) and the room's preview in the fleet's tab «شاشات العرض»: one drawing, never two.
import { lazy, Suspense, useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import { BASEMAP_MODES, type BasemapMode, type BasemapView } from "../lib/basemap";
import { CATEGORY_TILE } from "../lib/categoryIcons";
import { STATE_TONE, VEHICLE_STATES, type VehicleState } from "../lib/inventory";
import type { BBox } from "../lib/filters";
import {
  minutesSince,
  named,
  TICKER_THEMES,
  tickerDirection,
  tickerDuration,
  type Board,
  type BoardDispatch,
  type BoardIncident,
  type BoardVehicle,
  type ScreenLang,
} from "../lib/screens";
import { Icon, IconTile, iconOr, toneOr, type IconName, type Tone } from "./Icon";
import type { MapPoi } from "./MapView";

const LazyMap = lazy(() => import("./MapView").then((m) => ({ default: m.MapView })));

const SHOWN_STATES = VEHICLE_STATES.filter((s) => s !== "retired");
const VEHICLE_ICON: Record<string, IconName> = {
  ambulance: "medicalServices",
  fire_engine: "localFireDepartment",
  water_tanker: "water",
  rescue_vehicle: "healthAndSafety",
  command_vehicle: "map",
  boat: "water",
};
// The map returns to the centre after a minute without a touch (Yamen 2026-11-17).
const RECENTRE_MS = 60_000;

function tile(category: string): readonly [IconName, Tone] {
  return (CATEGORY_TILE as Partial<Record<string, readonly [IconName, Tone]>>)[category] ?? (["warning", "red"] as const);
}

function useClock(fixed?: Date): Date {
  const [now, setNow] = useState(() => fixed ?? new Date());
  useEffect(() => {
    if (fixed) return;
    const t = window.setInterval(() => setNow(new Date()), 15_000);
    return () => window.clearInterval(t);
  }, [fixed]);
  return fixed ?? now;
}

function Header({ board, now, lang }: { board: Board; now: Date; lang: ScreenLang }) {
  const { t } = useTranslation();
  const locale = lang === "ar" ? "ar-TN-u-nu-latn" : lang === "fr" ? "fr-TN" : "en-GB";
  const time = new Intl.DateTimeFormat(locale, { hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "Africa/Tunis" }).format(now);
  const date = new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Africa/Tunis" }).format(now);
  const national = board.screen.content === "national";
  const title = board.centre ? named(board.centre.name, lang) : national ? t("screens.board.centralRoom") : named(board.gouvernorat.name, lang);
  const w = board.weather;
  return (
    <header className="sb-head">
      <img src="/brand/logo.png" alt="" width="64" height="64" />
      <div className="sb-head__title">
        <h1>{title}</h1>
        <span>
          {board.centre
            ? t("screens.board.ofGouvernorat", { name: named(board.gouvernorat.name, lang) })
            : t(national ? "screens.board.nationalScreen" : "screens.board.gouvernoratScreen")}
        </span>
      </div>
      <span className="sb-spacer" />
      {w && (
        <div className="sb-weather" aria-label={t("screens.board.weather")}>
          <Icon name="partlyCloudyDay" size={44} />
          <div>
            <b className="sb-num">{w.temperature_c !== null ? `${Math.round(w.temperature_c)}°` : "—"}</b>
            {w.simulated && <span className="sim-badge">[SIM]</span>}
          </div>
          <div className="sb-weather__more">
            <span>
              {t("screens.board.wind", { speed: Math.round(w.wind_speed_kmh ?? 0) })}
              {w.relative_humidity_pct !== null && ` · ${t("screens.board.humidity", { pct: w.relative_humidity_pct })}`}
            </span>
            <span className="sb-weather__pills">
              {w.fire_danger && (
                <span className={`pill tone-${w.fire_danger.class === "low" ? "green" : w.fire_danger.class === "moderate" ? "amber" : "red"}`}>
                  {t("screens.board.fireDanger", { level: t(`weather.fireDanger.${w.fire_danger.class}`) })}
                </span>
              )}
              {w.readiness_level !== null && (
                <span className="pill tone-purple">{t("screens.board.readiness", { level: w.readiness_level })}</span>
              )}
            </span>
          </div>
        </div>
      )}
      <div className="sb-clock">
        <b className="sb-num" dir="ltr">{time}</b>
        <span>{date}</span>
      </div>
    </header>
  );
}

function stepText(t: (k: string) => string, step: BoardVehicle["step"]): string {
  if (!step) return "";
  if (step === "ordered") return t("ops.assignment.status.ordered");
  return t(`crew.stage.${step}`);
}

function VehicleCard({ v, now, lang }: { v: BoardVehicle; now: Date; lang: ScreenLang }) {
  const { t } = useTranslation();
  const tone = STATE_TONE[v.state] as Tone;
  const mins = minutesSince(v.since, now);
  const kind = v.category_name ? (v.category_name[lang] ?? v.category_name.ar) : t(`resources.kind.${v.kind}`, v.kind);
  return (
    <div className={`sb-veh sb-veh--${tone}`}>
      <IconTile name={VEHICLE_ICON[v.kind] ?? "localShipping"} tone={tone} />
      <div className="sb-veh__body">
        <div className="sb-veh__top">
          <b>{v.label}</b>
          <span className={`pill tone-${tone}`}>{t(`inventory.state.${v.state}`)}</span>
        </div>
        <div className="sb-veh__kind">{kind}</div>
        {v.step && (
          <div className="sb-veh__step">
            {stepText(t, v.step)}
            {mins !== null && <> · <b className="sb-num">{t("screens.board.minutes", { n: mins })}</b></>}
          </div>
        )}
        {!v.step && v.host && <div className="sb-veh__step">{t("screens.board.reinforcementAt", { name: named(v.host, lang) })}</div>}
        {!v.step && v.guest && v.unit && <div className="sb-veh__step">{t("screens.board.guestFrom", { name: named(v.unit, lang) })}</div>}
        {v.out_reason && <div className="sb-veh__step">{v.out_reason}</div>}
        <div className="sb-veh__crew">
          {v.crew ? (
            <>
              <Icon name="groups" size={18} /> {v.leader ? `${v.leader} · ` : ""}
              {t("screens.board.crew", { n: v.crew })}
            </>
          ) : (
            t("screens.board.noCrew")
          )}
        </div>
      </div>
    </div>
  );
}

function StateCounts({ board }: { board: Board }) {
  const { t } = useTranslation();
  return (
    <span className="sb-counts">
      {SHOWN_STATES.map((s) => (
        <span key={s} className={`sb-count tone-${STATE_TONE[s]}`}>
          <b className="sb-num">{board.states[s] ?? 0}</b> {t(`inventory.state.${s}`)}
        </span>
      ))}
    </span>
  );
}

/** The central room's screen: one row per gouvernorat, its vehicles by state and its open interventions. */
function Regions({ board, lang }: { board: Board; lang: ScreenLang }) {
  const { t } = useTranslation();
  const totals: Partial<Record<VehicleState, number>> = {};
  for (const r of board.regions) for (const s of SHOWN_STATES) totals[s] = (totals[s] ?? 0) + (r.states[s] ?? 0);
  return (
    <section className="sb-panel sb-panel--vehicles" aria-label={t("screens.board.regions")}>
      <h2>
        <Icon name="map" size={28} /> {t("screens.board.regions")} <StateCounts board={{ ...board, states: totals }} />
      </h2>
      <table className="sb-units sb-units--regions">
        <thead>
          <tr>
            <th scope="col">
              <span className="visually-hidden">{t("screens.board.regions")}</span>
            </th>
            {SHOWN_STATES.map((s) => (
              <th key={s} scope="col">
                {t(`inventory.state.${s}`)}
              </th>
            ))}
            <th scope="col">{t("screens.board.incidents")}</th>
          </tr>
        </thead>
        <tbody>
          {board.regions.map((r) => (
            <tr key={r.code}>
              <th scope="row">{named(r.name, lang)}</th>
              {SHOWN_STATES.map((s) => (
                <td key={s}>{r.states[s] ? <span className={`pill tone-${STATE_TONE[s]}`}>{r.states[s]}</span> : null}</td>
              ))}
              <td>{r.incidents > 0 && <span className="pill tone-red">{r.incidents}</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** The central room's directives: a band across the board, so a room cannot miss them (Yamen 2026-11-17). */
function Directives({ board }: { board: Board }) {
  if (board.directives.length === 0) return null;
  return (
    <section className="sb-directive" role="alert">
      {board.directives.map((d) => (
        <p key={d.id}>
          <span className="sb-directive__label">
            <Icon name={iconOr(d.icon, "crisisAlert")} size={30} /> {d.label}
          </span>
          <b>{d.text}</b>
        </p>
      ))}
    </section>
  );
}

function Vehicles({ board, now, lang }: { board: Board; now: Date; lang: ScreenLang }) {
  const { t } = useTranslation();
  const order = (v: BoardVehicle) => SHOWN_STATES.indexOf(v.state as Exclude<VehicleState, "retired">);
  const sorted = [...board.vehicles].sort((a, b) => order(a) - order(b) || a.label.localeCompare(b.label));
  if (board.screen.content === "national") return <Regions board={board} lang={lang} />;
  if (board.screen.content === "gouvernorat") {
    // A gouvernorat's screen: one row per centre with its counts, the vehicles would not fit.
    const rows = new Map<string, { name: string; counts: Partial<Record<VehicleState, number>> }>();
    for (const v of board.vehicles) {
      const key = v.unit ? named(v.unit, lang) : "—";
      const row = rows.get(key) ?? { name: key, counts: {} };
      row.counts[v.state] = (row.counts[v.state] ?? 0) + 1;
      rows.set(key, row);
    }
    return (
      <section className="sb-panel sb-panel--vehicles" aria-label={t("screens.board.vehicles")}>
        <h2>
          <Icon name="localShipping" size={28} /> {t("screens.board.vehicles")} <StateCounts board={board} />
        </h2>
        <table className="sb-units">
          <tbody>
            {[...rows.values()].map((r) => (
              <tr key={r.name}>
                <th scope="row">{r.name}</th>
                {SHOWN_STATES.map((s) => (
                  <td key={s}>
                    {r.counts[s] ? <span className={`pill tone-${STATE_TONE[s]}`}>{r.counts[s]} {t(`inventory.state.${s}`)}</span> : null}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    );
  }
  return (
    <section className="sb-panel sb-panel--vehicles" aria-label={t("screens.board.vehicles")}>
      <h2>
        <Icon name="localShipping" size={28} /> {t("screens.board.vehicles")} <StateCounts board={board} />
      </h2>
      {sorted.length === 0 ? (
        <p className="sb-empty">{t("screens.board.noVehicles")}</p>
      ) : (
        <div className="sb-vgrid">
          {sorted.map((v) => (
            <VehicleCard key={v.id} v={v} now={now} lang={lang} />
          ))}
        </div>
      )}
    </section>
  );
}

function IncidentCard({ i, now, lang }: { i: BoardIncident; now: Date; lang: ScreenLang }) {
  const { t } = useTranslation();
  const [icon, tone] = tile(i.category);
  const mins = minutesSince(i.opened_at, now);
  const opened = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "Africa/Tunis" }).format(new Date(i.opened_at));
  return (
    <div className="sb-inc">
      <div className="sb-inc__head">
        <IconTile name={icon} tone={tone} />
        <div>
          <b>{t(`category.${i.category}`, i.category)}</b>
          {i.delegation && (
            <div className="sb-muted">
              <Icon name="map" size={16} /> {named(i.delegation, lang)}
            </div>
          )}
        </div>
        <span className="sb-spacer" />
        <div className="sb-inc__time">
          <b className="sb-num">{t("screens.board.minutes", { n: mins ?? 0 })}</b>
          <span>{t("screens.board.since", { time: opened })}</span>
        </div>
      </div>
      <div className="sb-inc__vehicles">
        {i.vehicles.map((v) => (
          <span key={v.label} className="pill tone-sky">
            <Icon name="localShipping" size={16} /> {v.label} · {stepText(t, v.step)}
          </span>
        ))}
        {i.severity !== null && i.severity >= 4 && <span className="pill tone-red">{t("screens.board.highPriority")}</span>}
      </div>
    </div>
  );
}

function Duty({ board }: { board: Board }) {
  const { t } = useTranslation();
  const a = board.duty.availability;
  const tones: Record<string, Tone> = { on_duty: "green", mission: "sky", rest: "slate", leave: "amber", sick: "red", training: "purple" };
  return (
    <section className="sb-panel" aria-label={t("screens.board.duty")}>
      <h2>
        <Icon name="groups" size={28} /> {t("screens.board.duty")}
      </h2>
      <div className="sb-duty__big">
        <b className="sb-num">{board.duty.teams}</b> {t("screens.board.teams")}
        <span className="sb-muted"> · {t("screens.board.crewTotal", { n: board.duty.crew })}</span>
      </div>
      <ul className="sb-avail">
        {Object.entries(a).map(([k, n]) => (
          <li key={k}>
            <span className={`sb-dot tone-${tones[k] ?? "slate"}`} />
            {t(`inventory.availability.${k}`)}
            <b className="sb-num">{n}</b>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Programme({ board }: { board: Board }) {
  const { t } = useTranslation();
  if (!board.screen.settings.programme) return null;
  return (
    <section className="sb-panel" aria-label={t("screens.board.programme")}>
      <h2>
        <Icon name="calendarMonth" size={28} /> {t("screens.board.programme")}
      </h2>
      {board.programme.length === 0 ? (
        <p className="sb-empty">{t("screens.board.noProgramme")}</p>
      ) : (
        <ul className="sb-prog">
          {board.programme.map((p) => (
            <li key={p.id}>
              <b className="sb-num" dir="ltr">{p.starts_at ?? "—"}</b>
              <span>
                {p.title}
                {p.place && <span className="sb-muted"> · {p.place}</span>}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Pinned({ board }: { board: Board }) {
  const { t } = useTranslation();
  if (board.pinned.length === 0) return null;
  return (
    <section className="sb-panel sb-panel--pinned" aria-label={t("screens.board.pinned")}>
      <h2>
        <Icon name="keep" size={28} /> {t("screens.board.pinned")}
      </h2>
      <ul>
        {board.pinned.map((p) => (
          <li key={p.id}>
            {p.label && p.kind !== "pinned" && (
              <span className={`pill tone-${toneOr(p.tone ?? "amber", "amber")}`}>
                <Icon name={iconOr(p.icon ?? "keep", "keep")} size={18} /> {p.label}
              </span>
            )}{" "}
            {p.text}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** The news bar: lines of the screen's language; the start of a line comes in first (from the left in Arabic). */
export function Ticker({ board, lang }: { board: Board; lang: ScreenLang }) {
  const { t } = useTranslation();
  const settings = board.screen.settings;
  const theme = (TICKER_THEMES as Partial<typeof TICKER_THEMES>)[settings.ticker_theme] ?? TICKER_THEMES.navy;
  const lines = board.ticker;
  const chars = lines.reduce((n, l) => n + l.text.length + 12, 0);
  const style = {
    "--sb-ticker-fg": theme.text,
    "--sb-ticker-bg": theme.background,
    "--sb-ticker-duration": `${tickerDuration(chars, settings.ticker_speed)}s`,
  } as CSSProperties;
  if (lines.length === 0) return null;
  const content = lines.map((l) => {
    return (
      <span key={l.id} className={`sb-line${l.urgent ? " sb-line--urgent" : ""}`}>
        <span className={`sb-line__kind pill tone-${toneOr(l.tone, "sky")}`}>
          <Icon name={iconOr(l.icon, "description")} size={22} /> {l.label}
        </span>
        {l.text}
      </span>
    );
  });
  return (
    <footer className={`sb-ticker sb-ticker--${tickerDirection(lang)} sb-ticker--${settings.ticker_size}`} style={style} aria-label={t("screens.board.ticker")}>
      <div className="sb-ticker__track" dir={lang === "ar" ? "rtl" : "ltr"}>
        <div className="sb-ticker__run">{content}</div>
        <div className="sb-ticker__run" aria-hidden="true">
          {content}
        </div>
      </div>
    </footer>
  );
}

function boundsOf(board: Board): BBox {
  const pts: [number, number][] = [];
  if (board.centre?.lat != null && board.centre.lon != null) pts.push([board.centre.lon, board.centre.lat]);
  for (const v of board.vehicles) if (v.position) pts.push([v.position.lon, v.position.lat]);
  for (const i of board.incidents) if (i.position) pts.push([i.position.lon, i.position.lat]);
  if (board.screen.content === "gouvernorat") for (const u of board.units) pts.push([u.lon, u.lat]);
  if (pts.length === 0) return [7.5, 30.2, 11.6, 37.6];
  const lons = pts.map((p) => p[0]);
  const lats = pts.map((p) => p[1]);
  const pad = 0.04;
  return [Math.min(...lons) - pad, Math.min(...lats) - pad, Math.max(...lons) + pad, Math.max(...lats) + pad];
}

function MapPage({ board, lang, styleUrl }: { board: Board; lang: ScreenLang; styleUrl: string | null }) {
  const { t } = useTranslation();
  // Satellite when the television is online (Yamen 2026-11-17), from the sources the board carries: the screen has
  // no sign-in to ask the staff API. The shared map control of the platform replaces this switch once it lands.
  const [mode, setMode] = useState<BasemapMode>("map");
  const view: BasemapView | null = board.basemap ? { mode, satellite: board.basemap.satellite, labels: board.basemap.labels } : null;
  const [online, setOnline] = useState(() => (typeof navigator === "undefined" ? true : navigator.onLine));
  const bounds = useMemo(() => boundsOf(board), [board]);
  const [focus, setFocus] = useState<BBox | null>(null);
  const timer = useRef<number | null>(null);
  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
    };
  }, []);
  const touched = () => {
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setFocus([...bounds] as BBox), RECENTRE_MS);
  };
  useEffect(() => () => {
    if (timer.current) window.clearTimeout(timer.current);
  }, []);
  const pois: MapPoi[] = [
    ...board.units.map((u) => ({
      id: `u-${u.id}`,
      lon: u.lon,
      lat: u.lat,
      kind: "unit" as const,
      title: named(u.name, lang),
      colour: u.ours ? "#3E4657" : "#8A93A6",
    })),
    ...board.vehicles.flatMap((v): MapPoi[] =>
      v.position
        ? [
            {
              id: `v-${v.id}`,
              lon: v.position.lon,
              lat: v.position.lat,
              kind: v.state === "assigned" ? "resource_busy" : "resource",
              title: v.label,
              subtitle: v.step ? stepText(t, v.step) : t(`inventory.state.${v.state}`),
            },
          ]
        : [],
    ),
    ...board.incidents.flatMap((i): MapPoi[] =>
      i.position
        ? [
            {
              id: `i-${i.id}`,
              lon: i.position.lon,
              lat: i.position.lat,
              kind: "place",
              title: t(`category.${i.category}`, i.category),
              subtitle: named(i.delegation, lang),
              colour: "#D7141A",
            },
          ]
        : [],
    ),
  ];
  return (
    <div className="sb-map">
      <section className="sb-panel sb-map__canvas" onPointerDown={touched} onWheel={touched} aria-label={t("screens.board.map")}>
        <Suspense fallback={null}>
          <LazyMap
            markers={[]}
            pois={pois}
            bounds={bounds}
            focusBounds={focus}
            styleUrl={styleUrl}
            ariaLabel={t("screens.board.map")}
            dir={lang === "ar" ? "rtl" : "ltr"}
            interactive
            basemap={online ? view : null}
            className="sb-map__map"
          />
        </Suspense>
        {online && board.basemap && (
          <div className="sb-map__basemap basemap-switch">
            <fieldset className="segmented" aria-label={t("basemap.label")}>
              {BASEMAP_MODES.map((m) => (
                <label key={m} className="segmented__item">
                  <input type="radio" name={`sb-basemap-${board.screen.id}`} checked={mode === m} onChange={() => setMode(m)} />
                  <span>{t(`basemap.mode.${m}`)}</span>
                </label>
              ))}
            </fieldset>
          </div>
        )}
        <div className="sb-map__hint">
          <Icon name="map" size={18} /> {t("screens.board.mapHint")}
        </div>
      </section>
      <section className="sb-panel sb-map__legend" aria-label={t("screens.board.legend")}>
        <h2>
          <Icon name="layers" size={28} /> {t("screens.board.legend")}
        </h2>
        <ul>
          <li><span className="sb-key sb-key--busy" /> {t("screens.board.keyBusy")}</li>
          <li><span className="sb-key sb-key--ready" /> {t("screens.board.keyReady")}</li>
          <li><span className="sb-key sb-key--incident" /> {t("screens.board.keyIncident")}</li>
          <li><span className="sb-key sb-key--unit" /> {t("screens.board.keyUnit")}</li>
        </ul>
        <p className="sb-muted">{t("screens.board.legendNote")}</p>
      </section>
    </div>
  );
}

export function DispatchBanner({ d, lang, now }: { d: BoardDispatch; lang: ScreenLang; now: Date }) {
  const { t } = useTranslation();
  const [icon, tone] = tile(d.category);
  const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "Africa/Tunis" }).format(now);
  return (
    <section className="sb-out" role="alert" aria-live="assertive">
      <div className="sb-out__head">
        <Icon name="campaign" size={84} />
        <div>
          <b>{t("screens.out.title")}</b>
          <span>{t("screens.out.sub")}</span>
        </div>
        <span className="sb-spacer" />
        <b className="sb-num" dir="ltr">{time}</b>
      </div>
      <div className="sb-out__body">
        <div className="sb-out__vehicles">
          {d.vehicles.map((v) => (
            <span key={v} className="sb-out__vehicle">
              <IconTile name="localShipping" tone="green" size="lg" />
              <b>{v}</b>
            </span>
          ))}
        </div>
        <div className="sb-out__what">
          <IconTile name={icon} tone={tone} size="lg" />
          <div>
            <b>{t(`category.${d.category}`, d.category)}</b>
            {d.delegation && <span>{named(d.delegation, lang)}</span>}
          </div>
        </div>
      </div>
      <p className="sb-out__foot">{t("screens.out.foot")}</p>
    </section>
  );
}

export function ScreenBoard({
  board,
  page,
  styleUrl,
  night,
  dispatch,
  fixedNow,
  preview = false,
}: {
  board: Board;
  page: "board" | "map";
  styleUrl: string | null;
  night: boolean;
  dispatch?: BoardDispatch | null;
  fixedNow?: Date;
  preview?: boolean;
}) {
  const { t } = useTranslation();
  const now = useClock(fixedNow);
  const lang = board.screen.settings.lang;
  const pages = board.screen.settings.pages;
  return (
    <div
      className={`sb ${night ? "sb--night" : ""} ${preview ? "sb--preview" : ""}`}
      dir={lang === "ar" ? "rtl" : "ltr"}
      lang={lang}
    >
      <Header board={board} now={now} lang={lang} />
      {!dispatch && <Directives board={board} />}
      {dispatch ? (
        <DispatchBanner d={dispatch} lang={lang} now={now} />
      ) : page === "map" ? (
        <MapPage board={board} lang={lang} styleUrl={styleUrl} />
      ) : (
        <div className="sb-grid">
          <Vehicles board={board} now={now} lang={lang} />
          <section className="sb-panel" aria-label={t("screens.board.incidents")}>
            <h2>
              <Icon name="crisisAlert" size={28} /> {t("screens.board.incidents")}
              <span className="pill tone-red">{board.incidents.length}</span>
            </h2>
            {board.incidents.length === 0 ? (
              <p className="sb-empty">{t("screens.board.noIncidents")}</p>
            ) : (
              board.incidents.map((i) => <IncidentCard key={i.id} i={i} now={now} lang={lang} />)
            )}
          </section>
          <div className="sb-side">
            <Pinned board={board} />
            {board.screen.content !== "national" && <Duty board={board} />}
            {board.screen.content !== "national" && <Programme board={board} />}
          </div>
        </div>
      )}
      <Ticker board={board} lang={lang} />
      {pages.length > 1 && !dispatch && (
        <div className="sb-dots" aria-hidden="true">
          {pages.map((p) => (
            <i key={p} className={p === page ? "on" : ""} />
          ))}
        </div>
      )}
    </div>
  );
}
