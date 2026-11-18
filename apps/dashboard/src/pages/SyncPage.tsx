import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { ErrorBox, Loading } from "../components/Feedback";
import { PageTitle } from "../components/PageTitle";
import { SettingForm } from "../components/PhaseASettings";
import { Stepper } from "../components/Stepper";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import { useFormat, useLanguage } from "../lib/hooks";
import type { PlatformSetting } from "../lib/phase9Types";
import { settingOf, usePlatformSettings } from "../lib/phase9";
import {
  checkSyncSettings,
  everyS,
  LINK_KINDS,
  LINK_RADIUS_M,
  LINK_STATES,
  SYNC_SETTING,
  SYNC_SURFACES,
  syncKeys,
  syncSettingsOf,
  type LinkedFeature,
  type LinkKind,
  type LinkRow,
  type LinkState,
  type SyncMode,
  type SyncSettings,
  type SyncSurface,
} from "../lib/sync";

type Tab = "settings" | "monitor" | "links";

/** The period of each screen and app, live or polled, and the rules against updating a card twice. */
function SyncSettingsCard({ setting }: { setting: PlatformSetting }) {
  const { t } = useTranslation();
  const id = useId();
  const [value, setValue] = useState<SyncSettings>(() => syncSettingsOf(setting.value));
  const problem = checkSyncSettings(value);
  const editable = setting.editable;
  const setSurface = (s: SyncSurface, patch: Partial<SyncSettings["surfaces"][SyncSurface]>) =>
    setValue((v) => ({
      ...v,
      surfaces: { ...v.surfaces, [s]: { ...v.surfaces[s], ...patch } },
    }));
  return (
    <SettingForm
      setting={setting}
      title={t("sync.settings.title")}
      help={t("sync.settings.help")}
      error={problem ? t(`sync.settings.error.${problem}`) : null}
      toValue={() => value}
    >
      {() => (
        <div data-testid="sync-settings">
          <div className="field field--number sync-default">
            <label htmlFor={`${id}-default`}>{t("sync.settings.default")}</label>
            <Stepper
              id={`${id}-default`}
              dir="ltr"
              min={5}
              max={300}
              step={5}
              value={value.default_s}
              readOnly={!editable}
              label={t("sync.settings.default")}
              onChange={(n) => setValue((v) => ({ ...v, default_s: n }))}
            />
            <span className="muted">{t("sync.settings.seconds")}</span>
          </div>
          <div className="table-wrap">
            <table className="table table--compact">
              <caption>{t("sync.settings.surfaces")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("sync.settings.surface")}</th>
                  <th scope="col">{t("sync.settings.mode")}</th>
                  <th scope="col">{t("sync.settings.every")}</th>
                  <th scope="col">{t("sync.settings.on")}</th>
                </tr>
              </thead>
              <tbody>
                {SYNC_SURFACES.map((s) => {
                  const rule = value.surfaces[s];
                  return (
                    <tr key={s} data-testid={`sync-surface-${s}`}>
                      <th scope="row">
                        {t(`sync.surface.${s}`)}
                        <div className="muted">{t(`sync.surfaceHelp.${s}`)}</div>
                      </th>
                      <td>
                        <select
                          aria-label={t("sync.settings.modeOf", {
                            name: t(`sync.surface.${s}`),
                          })}
                          value={rule.mode}
                          disabled={!editable}
                          onChange={(e) => setSurface(s, { mode: e.target.value as SyncMode })}
                        >
                          <option value="live">{t("sync.mode.live")}</option>
                          <option value="poll">{t("sync.mode.poll")}</option>
                        </select>
                      </td>
                      <td>
                        <Stepper
                          dir="ltr"
                          min={5}
                          max={300}
                          step={5}
                          value={rule.every_s}
                          start={value.default_s}
                          readOnly={!editable}
                          label={t("sync.settings.everyOf", {
                            name: t(`sync.surface.${s}`),
                          })}
                          onChange={(n) => setSurface(s, { every_s: n })}
                          onClear={() => setSurface(s, { every_s: null })}
                        />
                        {rule.every_s === null && (
                          <span className="muted">
                            {" "}
                            {t("sync.settings.usesDefault", {
                              s: value.default_s,
                            })}
                          </span>
                        )}
                      </td>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={t("sync.settings.onOf", {
                            name: t(`sync.surface.${s}`),
                          })}
                          checked={rule.on}
                          disabled={!editable}
                          onChange={(e) => setSurface(s, { on: e.target.checked })}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <fieldset className="sync-rules">
            <legend>{t("sync.settings.rules")}</legend>
            <p className="muted">{t("sync.settings.editors")}</p>
            <label className="check">
              <input
                type="checkbox"
                checked={value.pulse}
                disabled={!editable}
                onChange={(e) => setValue((v) => ({ ...v, pulse: e.target.checked }))}
              />{" "}
              {t("sync.settings.pulse")}
            </label>
            <div className="field field--number">
              <label htmlFor={`${id}-days`}>{t("sync.settings.resurvey")}</label>
              <Stepper
                id={`${id}-days`}
                dir="ltr"
                min={0}
                max={365}
                value={value.resurvey_days}
                readOnly={!editable}
                label={t("sync.settings.resurvey")}
                onChange={(n) => setValue((v) => ({ ...v, resurvey_days: n }))}
              />
              <span className="muted">{t("sync.settings.days")}</span>
            </div>
          </fieldset>
        </div>
      )}
    </SettingForm>
  );
}

/** The screens and phones, their last poll, and the latest changes from the traceability. */
function SyncMonitorPanel() {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const q = useQuery({
    queryKey: syncKeys.monitor,
    queryFn: ({ signal }) => api.syncMonitor(signal),
    refetchInterval: 20_000,
  });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const m = q.data;
  const counts = { ok: 0, late: 0, offline: 0 };
  for (const c of m.clients) counts[c.state] += 1;
  return (
    <div className="sync-monitor" data-testid="sync-monitor">
      <div className="kpis">
        <div className="kpi">
          <span className="kpi__value">{fmt.number(m.today)}</span>
          <span className="kpi__label">{t("sync.monitor.today")}</span>
        </div>
        <div className="kpi">
          <span className="kpi__value">{fmt.number(counts.ok)}</span>
          <span className="kpi__label">{t("sync.state.ok")}</span>
        </div>
        <div className="kpi">
          <span className="kpi__value">{fmt.number(counts.late)}</span>
          <span className="kpi__label">{t("sync.state.late")}</span>
        </div>
        <div className="kpi">
          <span className="kpi__value">{fmt.number(counts.offline)}</span>
          <span className="kpi__label">{t("sync.state.offline")}</span>
        </div>
      </div>
      <div className="table-wrap">
        <table className="table table--compact">
          <caption>{t("sync.monitor.clients")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("sync.settings.surface")}</th>
              <th scope="col">{t("sync.monitor.who")}</th>
              <th scope="col">{t("sync.settings.every")}</th>
              <th scope="col">{t("sync.monitor.lastSeen")}</th>
              <th scope="col">{t("sync.monitor.state")}</th>
            </tr>
          </thead>
          <tbody>
            {m.clients.length === 0 && (
              <tr>
                <td colSpan={5} className="muted">
                  {t("sync.monitor.none")}
                </td>
              </tr>
            )}
            {m.clients.map((c, i) => (
              <tr key={`${c.surface}-${c.label}-${i}`}>
                <td>{t(`sync.surface.${c.surface}`, { defaultValue: c.surface })}</td>
                <td>{[c.name, c.label].filter(Boolean).join(" · ") || "—"}</td>
                <td>{t("sync.monitor.every", { s: fmt.number(c.every_s) })}</td>
                <td>{fmt.dateTime(c.last_seen)}</td>
                <td>
                  <span className={`pill pill--sync-${c.state}`}>{t(`sync.state.${c.state}`)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="table-wrap">
        <table className="table table--compact">
          <caption>{t("sync.monitor.latest")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("sync.monitor.at")}</th>
              <th scope="col">{t("sync.monitor.what")}</th>
              <th scope="col">{t("sync.monitor.layer")}</th>
              <th scope="col">{t("sync.monitor.who")}</th>
              <th scope="col">{t("sync.monitor.fields")}</th>
            </tr>
          </thead>
          <tbody>
            {m.latest.map((i) => (
              <tr key={`${i.source}-${i.seq}`}>
                <td>{fmt.dateTime(i.at)}</td>
                <td>
                  {t(`sync.kind.${i.kind}`, { defaultValue: i.kind })} · {t(`sync.op.${i.op}`)}
                </td>
                <td>{i.layer ?? "—"}</td>
                <td>{i.by ?? t("sync.history.system")}</td>
                <td>{i.fields.join("، ") || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">{t("sync.monitor.source", { s: everyS(m.settings, "staff_app") })}</p>
    </div>
  );
}

/** Step 3 «ربط الأماكن» (Yamen 2026-11-18): each place kept twice is linked to its map feature, the map's one source. */
function SyncLinksPanel() {
  const { t } = useTranslation();
  const fmt = useFormat();
  const lang = useLanguage();
  const { api } = useServices();
  const client = useQueryClient();
  const canDecide = useCan("data_sync.links.decide", true);
  const [kind, setKind] = useState<LinkKind>("shelter");
  const [state, setState] = useState<LinkState>("suggested");
  const q = useQuery({
    queryKey: syncKeys.links(kind, state),
    queryFn: ({ signal }) => api.syncLinks(kind, state, signal),
  });
  const done = () => void client.invalidateQueries({ queryKey: [...syncKeys.all, "links"] });
  const link = useMutation({
    mutationFn: (v: { row: LinkRow; featureId: string | null }) => api.setSyncLink(v.row.kind, v.row.id, v.featureId),
    onSuccess: done,
  });
  const dismiss = useMutation({
    mutationFn: (v: { row: LinkRow; featureId: string }) => api.dismissSyncLink(v.row.kind, v.row.id, v.featureId),
    onSuccess: done,
  });
  const busy = link.isPending || dismiss.isPending;
  const featureText = (f: LinkedFeature, distance: boolean) =>
    [
      f.name,
      f.layer_name[lang] || f.layer_name.ar || f.layer,
      distance ? t("sync.links.distance", { m: fmt.number(Math.round(f.distance_m)) }) : null,
    ]
      .filter(Boolean)
      .join(" · ");
  return (
    <div className="sync-links" data-testid="sync-links">
      <p className="muted">{t("sync.links.help", { m: fmt.number(LINK_RADIUS_M) })}</p>
      <div className="filters">
        <label className="field">
          <span>{t("sync.links.kind")}</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as LinkKind)}>
            {LINK_KINDS.map((k) => (
              <option key={k} value={k}>
                {t(`sync.kind.${k}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>{t("sync.links.state")}</span>
          <select value={state} onChange={(e) => setState(e.target.value as LinkState)}>
            {LINK_STATES.map((k) => (
              <option key={k} value={k}>
                {t(`sync.links.states.${k}`)}
              </option>
            ))}
          </select>
        </label>
      </div>
      {link.isError && <ErrorBox error={link.error} />}
      {dismiss.isError && <ErrorBox error={dismiss.error} />}
      {q.isPending ? (
        <Loading />
      ) : q.isError ? (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      ) : (
        <div className="table-wrap">
          <table className="table table--compact">
            <caption>{t(`sync.links.states.${state}`)}</caption>
            <thead>
              <tr>
                <th scope="col">{t("sync.links.place")}</th>
                <th scope="col">{t("sync.links.feature")}</th>
                {canDecide && <th scope="col" aria-label={t("sync.links.link")} />}
              </tr>
            </thead>
            <tbody>
              {q.data.length === 0 && (
                <tr>
                  <td colSpan={canDecide ? 3 : 2} className="muted">
                    {t("sync.links.none")}
                  </td>
                </tr>
              )}
              {q.data.map((row) => (
                <tr key={row.id} data-testid={`sync-link-${row.id}`}>
                  <td dir="auto">{row.name}</td>
                  <td dir="auto">
                    {row.feature ? (
                      <>
                        <span className="pill pill--sync-ok">{t("sync.links.linkedTo")}</span>{" "}
                        {featureText(row.feature, false)}
                      </>
                    ) : row.suggestion ? (
                      featureText(row.suggestion, true)
                    ) : (
                      <span className="muted">{t("sync.links.noSuggestion")}</span>
                    )}
                  </td>
                  {canDecide && (
                    <td className="actions">
                      {row.feature && (
                        <button
                          type="button"
                          className="btn btn--ghost"
                          disabled={busy}
                          onClick={() => link.mutate({ row, featureId: null })}
                        >
                          {t("sync.links.unlink")}
                        </button>
                      )}
                      {!row.feature && row.suggestion && (
                        <>
                          <button
                            type="button"
                            className="btn btn--primary"
                            disabled={busy}
                            onClick={() => row.suggestion && link.mutate({ row, featureId: row.suggestion.id })}
                          >
                            {t("sync.links.link")}
                          </button>{" "}
                          <button
                            type="button"
                            className="btn btn--ghost"
                            disabled={busy}
                            onClick={() => row.suggestion && dismiss.mutate({ row, featureId: row.suggestion.id })}
                          >
                            {t("sync.links.dismiss")}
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
      )}
    </div>
  );
}

/** «مزامنة البيانات» (Yamen 2026-11-17): settings and monitor, for the national system administrator. */
export function SyncPage() {
  const { t } = useTranslation();
  const settings = usePlatformSettings();
  const [tab, setTab] = useState<Tab>("settings");
  const linksOpen = useCan("data_sync.links", true);
  const tabs: Tab[] = linksOpen ? ["settings", "monitor", "links"] : ["settings", "monitor"];
  const setting = settingOf(settings.data, SYNC_SETTING);
  return (
    <div className="page sync-page">
      <p>
        <Link to="/settings">{t("menuOrder.back")}</Link>
      </p>
      <div className="page__head">
        <PageTitle icon="sync" tone="slate">
          {t("sync.title")}
        </PageTitle>
      </div>
      <p className="muted">{t("sync.intro")}</p>
      <div className="tabs" role="tablist" aria-label={t("sync.title")}>
        {tabs.map((k) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={tab === k}
            className={`tab ${tab === k ? "tab--active" : ""}`}
            onClick={() => setTab(k)}
          >
            {t(`sync.tab.${k}`)}
          </button>
        ))}
      </div>
      {tab === "settings" &&
        (settings.isPending ? (
          <Loading />
        ) : settings.isError ? (
          <ErrorBox error={settings.error} onRetry={() => void settings.refetch()} />
        ) : setting ? (
          <SyncSettingsCard key={`${setting.key}-${setting.version}`} setting={setting} />
        ) : null)}
      {tab === "monitor" && <SyncMonitorPanel />}
      {tab === "links" && linksOpen && <SyncLinksPanel />}
    </div>
  );
}
