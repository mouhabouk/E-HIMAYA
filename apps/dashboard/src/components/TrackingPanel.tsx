// covers: OS11 package A (Yamen 2026-11-17/19, additions/31-traccar): the tab «أجهزة التتبع» of the fleet and the
// vehicle card opened from the vehicles layer of the interactive map. The system administrator sets the link with the
// Office's Traccar server (pull by default, or push with a secret shown once); the maintenance department links each
// device of its gouvernorat to its vehicle; every directorate sees its own devices, the central room all of them.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { ErrorBox, Loading } from "./Feedback";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { fleetKeys } from "../lib/fleet";
import { useFormat, useGouvernorats } from "../lib/hooks";
import { saveDownload } from "../lib/layersApi";
import {
  km,
  minutes,
  trackingKeys,
  TRANSFER_MODES,
  type PushSecret,
  type TrackingDevice,
  type TrackingLink,
  type TransferMode,
} from "../lib/tracking";

const EXPORTS = ["xlsx", "csv", "pdf"] as const;
type ExportFormat = (typeof EXPORTS)[number];

export function TrackingView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const roles = user?.identity.roles ?? [];
  const national = user?.identity.national ?? false;
  const canLink = useCan("tracking.link", national && roles.includes("sysadmin"));
  const canMatch = useCan("tracking.match", roles.includes("maintenance_officer") || roles.includes("sysadmin"));
  const link = useQuery({ queryKey: trackingKeys.link, queryFn: ({ signal }) => api.trackingLink(signal) });
  const devices = useQuery({ queryKey: trackingKeys.devices, queryFn: ({ signal }) => api.trackingDevices(signal) });
  const shown = (devices.data ?? []).filter((d) => gouvernorat === null || d.gouvernorat_code === gouvernorat);
  return (
    <div className="tracking-view">
      <p className="muted">{t("tracking.intro")}</p>
      {link.isPending && <Loading />}
      {link.isError && <ErrorBox error={link.error} onRetry={() => void link.refetch()} />}
      {link.data && <LinkHealth link={link.data} />}
      {link.data && canLink && <LinkSettings link={link.data} />}
      {canLink && <GroupsSection />}
      <section className="card" aria-labelledby="tracking-devices">
        <div className="card__head">
          <h2 id="tracking-devices">{t("tracking.devices.title", { n: shown.length })}</h2>
          <ExportButtons />
        </div>
        {devices.isPending && <Loading />}
        {devices.isError && <ErrorBox error={devices.error} onRetry={() => void devices.refetch()} />}
        {devices.data && shown.length === 0 && <p className="muted">{t("tracking.devices.empty")}</p>}
        {shown.length > 0 && <DevicesTable items={shown} canMatch={canMatch} gouvernorat={gouvernorat} />}
      </section>
    </div>
  );
}

function ExportButtons() {
  const { t } = useTranslation();
  const { api } = useServices();
  const download = useMutation({
    mutationFn: (fmt: ExportFormat) => api.exportTrackingDevices(fmt),
    onSuccess: saveDownload,
  });
  return (
    <div className="actions" role="group" aria-label={t("tracking.export")}>
      {EXPORTS.map((fmt) => (
        <button key={fmt} type="button" className="btn btn--small btn--ghost" disabled={download.isPending} onClick={() => download.mutate(fmt)}>
          {t(`tracking.format.${fmt}`)}
        </button>
      ))}
      {download.isError && (
        <span className="alert alert--error" role="alert">
          {t(errorMessageKey(download.error))}
        </span>
      )}
    </div>
  );
}

function LinkHealth({ link }: { link: TrackingLink }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const state = !link.enabled ? "off" : link.down_since ? "down" : link.last_ok_at ? "ok" : "waiting";
  const tone = { off: "slate", down: "red", ok: "green", waiting: "amber" }[state];
  return (
    <section className="card" aria-labelledby="tracking-health">
      <div className="card__head">
        <h2 id="tracking-health">{t("tracking.health.title")}</h2>
        <span className={`pill tone-${tone}`}>{t(`tracking.health.${state}`)}</span>
      </div>
      <div className="kpis">
        <div className="kpi card">
          <span className="kpi__value">{t(`tracking.mode.${link.mode}`)}</span>
          <span className="kpi__label">{t("tracking.health.mode")}</span>
        </div>
        <div className="kpi card">
          <span className="kpi__value">{fmt.number(link.linked)}</span>
          <span className="kpi__label">{t("tracking.health.linked", { total: fmt.number(link.devices) })}</span>
        </div>
        <div className="kpi card">
          <span className="kpi__value">{fmt.number(link.unmatched)}</span>
          <span className="kpi__label">{t("tracking.health.unmatched")}</span>
        </div>
        <div className="kpi card">
          <span className="kpi__value">{link.last_fix_at ? fmt.dateTime(link.last_fix_at) : "—"}</span>
          <span className="kpi__label">{t("tracking.health.lastFix")}</span>
        </div>
      </div>
      {link.down_since && (
        <p className="alert alert--error" role="alert">
          {t("tracking.health.downSince", { time: fmt.dateTime(link.down_since), error: t(`tracking.error.${link.last_error ?? "unreachable"}`, { defaultValue: link.last_error ?? "" }) })}
        </p>
      )}
      {link.server_version && <p className="muted">{t("tracking.health.version", { version: link.server_version })}</p>}
    </section>
  );
}

function LinkSettings({ link }: { link: TrackingLink }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const [url, setUrl] = useState(link.base_url ?? "");
  const [token, setToken] = useState("");
  const [mode, setMode] = useState<TransferMode>(link.mode);
  const [poll, setPoll] = useState(String(link.poll_s));
  const [secret, setSecret] = useState<PushSecret | null>(null);
  const refresh = () => void qc.invalidateQueries({ queryKey: trackingKeys.all });
  const save = useMutation({
    mutationFn: (enabled: boolean) =>
      api.saveTrackingLink({ base_url: url.trim(), ...(token ? { token } : {}), mode, poll_s: Number(poll), enabled }),
    onSuccess: () => {
      setToken("");
      refresh();
    },
  });
  const test = useMutation({ mutationFn: () => api.testTrackingLink(token ? { base_url: url.trim(), token } : {}) });
  const sync = useMutation({ mutationFn: () => api.syncTrackingDevices(), onSuccess: refresh });
  const newSecret = useMutation({
    mutationFn: () => api.newPushSecret(),
    onSuccess: (s) => {
      setSecret(s);
      refresh();
    },
  });
  const error = save.error ?? sync.error ?? newSecret.error;
  return (
    <section className="card" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{t("tracking.settings.title")}</h2>
      <p className="muted">{t("tracking.settings.intro")}</p>
      <div className="form-grid">
        <div className="field">
          <label htmlFor={`${id}-url`}>{t("tracking.settings.url")}</label>
          <input id={`${id}-url`} dir="ltr" type="url" placeholder="https://" value={url} onChange={(e) => setUrl(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={`${id}-token`}>{t("tracking.settings.token")}</label>
          <input
            id={`${id}-token`}
            dir="ltr"
            type="password"
            autoComplete="off"
            placeholder={link.token_set ? t("tracking.settings.tokenKept") : ""}
            value={token}
            onChange={(e) => setToken(e.target.value)}
          />
        </div>
        <fieldset className="segmented">
          <legend>{t("tracking.settings.mode")}</legend>
          {TRANSFER_MODES.map((m) => (
            <label key={m} className="segmented__item">
              <input type="radio" name={`${id}-mode`} checked={mode === m} onChange={() => setMode(m)} />
              <span>{t(`tracking.mode.${m}`)}</span>
            </label>
          ))}
        </fieldset>
        {mode === "pull" && (
          <div className="field">
            <label htmlFor={`${id}-poll`}>{t("tracking.settings.poll")}</label>
            <input id={`${id}-poll`} type="number" dir="ltr" min={15} max={600} value={poll} onChange={(e) => setPoll(e.target.value)} />
          </div>
        )}
      </div>
      <p className="muted">{t(`tracking.mode.help.${mode}`)}</p>
      {mode === "push" && (
        <div className="tracking-push">
          <p className="muted">{t(link.push_secret_set ? "tracking.push.set" : "tracking.push.missing")}</p>
          <button type="button" className="btn btn--small" disabled={newSecret.isPending} onClick={() => newSecret.mutate()}>
            {t(link.push_secret_set ? "tracking.push.renew" : "tracking.push.create")}
          </button>
          {secret && (
            <div className="alert" role="status">
              <p>{t("tracking.push.once")}</p>
              <pre dir="ltr" className="tracking-push__xml">{`<entry key='forward.enable'>true</entry>\n<entry key='forward.url'>${secret.forward_url}</entry>\n<entry key='forward.json'>true</entry>\n<entry key='forward.header'>${secret.header}</entry>`}</pre>
            </div>
          )}
        </div>
      )}
      {test.data && (
        <p className={`alert ${test.data.ok ? "" : "alert--error"}`} role="status">
          {test.data.ok
            ? t("tracking.test.ok", { version: test.data.version ?? "—", devices: test.data.devices ?? 0, groups: test.data.groups ?? 0 })
            : t(`tracking.error.${test.data.error ?? "unreachable"}`, { defaultValue: test.data.error ?? "" })}
        </p>
      )}
      {error && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(error))}
        </p>
      )}
      <div className="actions">
        <button type="button" className="btn btn--ghost" disabled={test.isPending} onClick={() => test.mutate()}>
          {t("tracking.settings.test")}
        </button>
        <button type="button" className="btn btn--primary" disabled={save.isPending} onClick={() => save.mutate(true)}>
          {t("tracking.settings.saveOn")}
        </button>
        {link.enabled && (
          <button type="button" className="btn btn--ghost" disabled={save.isPending} onClick={() => save.mutate(false)}>
            {t("tracking.settings.turnOff")}
          </button>
        )}
        <button type="button" className="btn btn--ghost" disabled={sync.isPending || !link.token_set} onClick={() => sync.mutate()}>
          {t("tracking.settings.sync")}
        </button>
      </div>
    </section>
  );
}

function GroupsSection() {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const gouvernorats = useGouvernorats();
  const groups = useQuery({ queryKey: trackingKeys.groups, queryFn: ({ signal }) => api.trackingGroups(signal) });
  const set = useMutation({
    mutationFn: (v: { id: number; code: number | null }) => api.patchTrackingGroup(v.id, v.code),
    onSuccess: () => void qc.invalidateQueries({ queryKey: trackingKeys.all }),
  });
  if (!groups.data || groups.data.length === 0) return null;
  return (
    <section className="card" aria-labelledby="tracking-groups">
      <h2 id="tracking-groups">{t("tracking.groups.title")}</h2>
      <p className="muted">{t("tracking.groups.intro")}</p>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">{t("tracking.groups.name")}</th>
              <th scope="col">{t("tracking.groups.gouvernorat")}</th>
              <th scope="col">{t("tracking.groups.devices")}</th>
            </tr>
          </thead>
          <tbody>
            {groups.data.map((g) => (
              <tr key={g.traccar_id}>
                <th scope="row" dir="auto">
                  {g.name}
                </th>
                <td>
                  <select
                    aria-label={t("tracking.groups.gouvernoratOf", { name: g.name })}
                    value={g.gouvernorat_code ?? ""}
                    onChange={(e) => set.mutate({ id: g.traccar_id, code: e.target.value ? Number(e.target.value) : null })}
                  >
                    <option value="">{t("tracking.groups.central")}</option>
                    {gouvernorats.list.map((x) => (
                      <option key={x.code} value={x.code}>
                        {gouvernorats.nameOf(x.code)}
                      </option>
                    ))}
                  </select>{" "}
                  {g.set_by === "auto" && <span className="pill tone-slate">{t("tracking.groups.auto")}</span>}
                </td>
                <td className="num">{g.devices}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function DevicesTable({ items, canMatch, gouvernorat }: { items: TrackingDevice[]; canMatch: boolean; gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const vehicles = useQuery({
    queryKey: fleetKeys.vehicles(gouvernorat),
    queryFn: ({ signal }) => api.fleetVehicles(gouvernorat, signal),
    enabled: canMatch,
  });
  const taken = new Set(items.map((d) => d.resource_id).filter(Boolean));
  const patch = useMutation({
    mutationFn: (v: { id: number; body: { resource_id?: string; ignored?: boolean; unlink?: boolean } }) =>
      api.patchTrackingDevice(v.id, v.body),
    onSuccess: () => void qc.invalidateQueries({ queryKey: trackingKeys.all }),
  });
  return (
    <>
      {patch.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(patch.error))}
        </p>
      )}
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">{t("tracking.devices.name")}</th>
              <th scope="col">{t("tracking.devices.group")}</th>
              <th scope="col">{t("tracking.devices.vehicle")}</th>
              <th scope="col">{t("tracking.devices.lastFix")}</th>
              {canMatch && <th scope="col">{t("tracking.devices.action")}</th>}
            </tr>
          </thead>
          <tbody>
            {items.map((d) => (
              <tr key={d.traccar_id}>
                <th scope="row" dir="auto">
                  {d.name}
                  <span className="muted inventory-sub" dir="ltr">
                    {d.model ?? ""}
                  </span>
                </th>
                <td dir="auto">{d.group_name ?? "—"}</td>
                <td>
                  {d.resource_id ? (
                    <>
                      <Link to={`/fleet/tracking/vehicles/${encodeURIComponent(d.resource_id)}`}>
                        {d.resource_code ?? d.resource_label}
                      </Link>{" "}
                      <span className="muted inventory-sub">{d.unit_name}</span>{" "}
                      <span className="pill tone-slate">{t(`tracking.devices.by.${d.matched_by ?? "admin"}`)}</span>
                    </>
                  ) : (
                    <span className={`pill tone-${d.ignored ? "slate" : "amber"}`}>{t(d.ignored ? "tracking.devices.ignored" : "tracking.devices.unmatched")}</span>
                  )}
                </td>
                <td>
                  {d.fix_at ?? d.last_update ? fmt.dateTime((d.fix_at ?? d.last_update) as string) : "—"}{" "}
                  {d.stale && <span className="pill tone-red">{t("tracking.devices.stale")}</span>}
                </td>
                {canMatch && (
                  <td>
                    {d.resource_id ? (
                      <button type="button" className="btn btn--small btn--ghost" onClick={() => patch.mutate({ id: d.traccar_id, body: { unlink: true } })}>
                        {t("tracking.devices.unlink")}
                      </button>
                    ) : (
                      <>
                        <select
                          aria-label={t("tracking.devices.pick", { name: d.name })}
                          value=""
                          onChange={(e) => e.target.value && patch.mutate({ id: d.traccar_id, body: { resource_id: e.target.value } })}
                        >
                          <option value="">{t("tracking.devices.pickPlaceholder")}</option>
                          {(vehicles.data?.items ?? [])
                            .filter((v) => v.state !== "retired" && !taken.has(v.id))
                            .map((v) => (
                              <option key={v.id} value={v.id}>
                                {v.code ? `${v.code} · ${v.label}` : v.label}
                              </option>
                            ))}
                        </select>{" "}
                        <button
                          type="button"
                          className="btn btn--small btn--ghost"
                          onClick={() => patch.mutate({ id: d.traccar_id, body: { ignored: !d.ignored } })}
                        >
                          {t(d.ignored ? "tracking.devices.restore" : "tracking.devices.ignore")}
                        </button>
                      </>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** The vehicle card opened from the vehicles layer: basic information first, then the tracker's readings and, on a
 * mission, the road to the incident and from the incident to the nearest hospitals. */
export function VehicleCardView({ id }: { id: string }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const q = useQuery({ queryKey: trackingKeys.card(id), queryFn: ({ signal }) => api.vehicleCard(id, signal), refetchInterval: 30_000 });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const c = q.data;
  const tr = c.tracker;
  const m = c.mission;
  return (
    <div className="tracking-card">
      <section className="card" aria-labelledby="vehicle-card">
        <div className="card__head">
          <h2 id="vehicle-card" dir="auto">
            {c.code ? `${c.code} · ` : ""}
            {c.label}
          </h2>
          <span className={`pill tone-${c.location_source === "tracker" ? "navy" : c.location_source === "phone" ? "teal" : "slate"}`}>
            {t(`tracking.source.${c.location_source ?? "none"}`)}
          </span>
        </div>
        <dl className="tracking-card__facts">
          <dt>{t("tracking.card.kind")}</dt>
          <dd>{t(`resources.kind.${c.kind}`, { defaultValue: c.kind })}</dd>
          <dt>{t("tracking.card.unit")}</dt>
          <dd>{c.unit_name}</dd>
          <dt>{t("tracking.card.status")}</dt>
          <dd>{t(`resources.status.${c.status}`, { defaultValue: c.status })}</dd>
          <dt>{t("tracking.card.plate")}</dt>
          <dd>{c.plate ?? "—"}</dd>
          <dt>{t("tracking.card.odometer")}</dt>
          <dd dir="ltr">{c.odometer_km != null ? `${fmt.number(c.odometer_km)} km` : "—"}</dd>
          <dt>{t("tracking.card.positioning")}</dt>
          <dd>{t(`fleet.positioning.${c.positioning}`)}</dd>
          <dt>{t("tracking.card.at")}</dt>
          <dd>{c.location_at ? fmt.dateTime(c.location_at) : "—"}</dd>
        </dl>
      </section>
      {tr && (
        <section className="card" aria-labelledby="vehicle-tracker">
          <h2 id="vehicle-tracker">{t("tracking.card.tracker")}</h2>
          {tr.silent && <p className="alert alert--error">{t("tracking.card.silent")}</p>}
          {tr.stale && <p className="alert">{t("tracking.card.stale")}</p>}
          <dl className="tracking-card__facts">
            <dt>{t("tracking.card.speed")}</dt>
            <dd dir="ltr">{`${fmt.number(tr.kmh)} km/h`}</dd>
            <dt>{t("tracking.card.engine")}</dt>
            <dd>{tr.ignition == null ? "—" : t(tr.ignition ? "tracking.card.on" : "tracking.card.off")}</dd>
            <dt>{t("tracking.card.trackerOdometer")}</dt>
            <dd dir="ltr">
              {tr.odometer_km != null ? `${fmt.number(tr.odometer_km)} km` : "—"} {tr.odometer_source ? `(${t(`tracking.odometer.${tr.odometer_source}`)})` : ""}
            </dd>
            <dt>{t("tracking.card.voltage")}</dt>
            <dd dir="ltr">{tr.power_v != null ? `${fmt.number(tr.power_v)} V` : "—"}</dd>
            <dt>{t("tracking.card.satellites")}</dt>
            <dd dir="ltr">{tr.sat ?? "—"}</dd>
            <dt>{t("tracking.card.fixAt")}</dt>
            <dd>{fmt.dateTime(tr.at)}</dd>
          </dl>
          {c.divergence_m != null && <p className="alert">{t("tracking.card.divergence", { m: fmt.number(c.divergence_m) })}</p>}
        </section>
      )}
      {m && (
        <section className="card" aria-labelledby="vehicle-mission">
          <div className="card__head">
            <h2 id="vehicle-mission">{t("tracking.card.mission")}</h2>
            <Link to={`/incidents/${encodeURIComponent(m.incident_id)}`}>{t("tracking.card.openIncident")}</Link>
          </div>
          <dl className="tracking-card__facts">
            <dt>{t("tracking.card.toIncident")}</dt>
            <dd>
              {m.to_incident
                ? t("tracking.card.road", { km: fmt.number(km(m.to_incident.road_m)), min: fmt.number(minutes(m.to_incident.road_s)) })
                : t(`tracking.card.status_${m.status}`, { defaultValue: "—" })}
            </dd>
            {m.hospitals.slice(0, 3).map((h) => (
              <div key={h.name} className="tracking-card__row">
                <dt dir="auto">{t("tracking.card.toHospital", { name: h.name })}</dt>
                <dd>{t("tracking.card.road", { km: fmt.number(km(h.road_m)), min: fmt.number(minutes(h.road_s)) })}</dd>
              </div>
            ))}
            {m.total_s != null && (
              <>
                <dt>{t("tracking.card.total")}</dt>
                <dd>{t("tracking.card.minutes", { min: fmt.number(minutes(m.total_s)) })}</dd>
              </>
            )}
            <dt>{t("tracking.card.missionOdometer")}</dt>
            <dd dir="ltr">
              {m.odo_start_km != null ? fmt.number(m.odo_start_km) : "—"} → {m.odo_end_km != null ? fmt.number(m.odo_end_km) : "—"}
            </dd>
          </dl>
        </section>
      )}
    </div>
  );
}
