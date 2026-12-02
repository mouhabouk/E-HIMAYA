import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useFormat } from "../lib/hooks";
import { saveDownload } from "../lib/layersApi";
import {
  correctionsOf,
  SOURCE_TONE,
  UNIT_LOG_TONE,
  unitLogCounts,
  unitLogKeys,
  type UnitLogLine,
  type UnitLogSheet,
  type UnitLogState,
  type UnitLogSummary,
} from "../lib/unitLog";
import { ErrorBox, Loading } from "./Feedback";
import { Icon } from "./Icon";
import { Kpi } from "./crisis/CrisisBits";

/**
 * OS12 (docs/phase-os12/design-os12.md): the unit activity log in the room. It opens from the mission (the button
 * «سجل نشاط الوحدة» beside a vehicle) and from the crisis axis (its tab «سجلات نشاط الوحدات»); there is no page of
 * its own. Everything on the sheet comes from where it already is; the room reads, prints and reminds the leader,
 * and never confirms in the leader's place.
 */

function Failure({ error }: { error: unknown }) {
  const { t } = useTranslation();
  if (!error) return null;
  return (
    <p className="alert alert--error" role="alert">
      {t(errorMessageKey(error))}
    </p>
  );
}

export function UnitLogStatePill({ state }: { state: UnitLogState }) {
  const { t } = useTranslation();
  return <span className={`pill tone-${UNIT_LOG_TONE[state]}`}>{t(`unitLog.state.${state}`)}</span>;
}

function Lines({ lines, label }: { lines: readonly UnitLogLine[]; label: string }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const corrections = correctionsOf(lines);
  const shown = lines.filter((l) => !l.corrects);
  if (shown.length === 0 && lines.length === 0) return <p className="ops-empty">{t("unitLog.noLines")}</p>;
  const row = (l: UnitLogLine, sub = false) => (
    <li key={l.key} className={`ulog__line${sub ? " ulog__line--correction" : ""}`}>
      <time dateTime={l.at}>{fmt.time(l.at)}</time>
      <span className={`pill tone-${SOURCE_TONE[l.source]}`}>{t(`unitLog.source.${l.source}`)}</span>
      <span dir="auto" className="ulog__text">
        {sub && <strong>{t("unitLog.correction")}: </strong>}
        {l.text}
        {l.about.length > 0 && <span className="muted"> · {l.about.join("، ")}</span>}
        {l.author && <span className="muted"> · {l.author}</span>}
      </span>
    </li>
  );
  return (
    <ol className="ulog__lines" aria-label={label}>
      {shown.map((l) => [row(l), ...(corrections.get(l.key) ?? []).map((c) => row(c, true))])}
      {/* A correction of a line the sheet no longer shows still appears, never lost. */}
      {lines.filter((l) => l.corrects && !shown.some((s) => s.key === l.corrects)).map((c) => row(c, true))}
    </ol>
  );
}

function Confirmation({ s }: { s: UnitLogSheet }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  if (!s.confirmation) {
    return (
      <p className="ulog__unsigned">
        {s.state === "review" ? t("unitLog.awaitingLeader") : t("unitLog.missionOpen")}
        {s.reminded_at && <span className="muted"> · {t("unitLog.remindedAt", { at: fmt.dateTime(s.reminded_at) })}</span>}
      </p>
    );
  }
  const c = s.confirmation;
  return (
    <div className="ulog__signed">
      {c.signature && (
        <svg viewBox="0 0 320 110" width="160" height="55" role="img" aria-label={t("unitLog.signature")}>
          <path d={c.signature} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
      <div>
        <p>
          <strong>{t("unitLog.confirmedBy", { name: c.by_name ?? s.leader ?? "—" })}</strong> ·{" "}
          <time dateTime={c.at}>{fmt.dateTime(c.at)}</time>
        </p>
        <p className="muted">
          {t("unitLog.digest")}: <bdi dir="ltr" className="ulog__digest">{c.digest.slice(0, 16)}…</bdi>
        </p>
      </div>
    </div>
  );
}

/** One unit's sheet: who, with what, what happened hour by hour, and who confirmed it. */
export function UnitLogSheetView({
  incidentId,
  unitId,
  canRemind,
  onClose,
}: {
  incidentId: string;
  unitId: string;
  canRemind: boolean;
  onClose?: () => void;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: unitLogKeys.sheet(incidentId, unitId),
    queryFn: ({ signal }) => api.unitLog(incidentId, unitId, signal),
  });
  const print = useMutation({ mutationFn: () => api.unitLogPrint(incidentId, unitId), onSuccess: saveDownload });
  const remind = useMutation({
    mutationFn: () => api.unitLogRemind(incidentId, unitId),
    onSuccess: () => void qc.invalidateQueries({ queryKey: unitLogKeys.all }),
  });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const s = q.data;
  const title = t("unitLog.sheetOf", { unit: s.unit });
  return (
    <article className="ulog" aria-label={title}>
      <header className="ulog__head">
        <div>
          <h3 dir="auto">{title}</h3>
          <p className="muted" dir="auto">
            {s.incident_number} · {s.incident_title}
            {s.place && ` · ${s.place}`}
            {s.axis_name && ` · ${t("unitLog.axis", { name: s.axis_name })}`}
          </p>
          <p>
            {t("unitLog.leader")}: <strong dir="auto">{s.leader ?? "—"}</strong> · {t("unitLog.period")}:{" "}
            <time dateTime={s.since}>{fmt.dateTime(s.since)}</time> –{" "}
            {s.until ? <time dateTime={s.until}>{fmt.dateTime(s.until)}</time> : t("unitLog.ongoing")}
          </p>
        </div>
        <div className="ulog__actions">
          <UnitLogStatePill state={s.state} />
          <button type="button" className="btn btn--small" disabled={print.isPending} onClick={() => print.mutate()}>
            <Icon name="print" size={16} /> {t("unitLog.print")}
          </button>
          {canRemind && s.state === "review" && (
            <button type="button" className="btn btn--small btn--primary" disabled={remind.isPending} onClick={() => remind.mutate()}>
              {t("unitLog.remind")}
            </button>
          )}
          {onClose && (
            <button type="button" className="btn btn--small" onClick={onClose}>
              {t("common.close")}
            </button>
          )}
        </div>
      </header>
      <div role="status" aria-live="polite">
        {remind.isSuccess && <p className="alert alert--ok">{t("unitLog.reminded")}</p>}
      </div>
      <Failure error={remind.error ?? print.error} />

      <div className="ulog__grid">
        <section aria-labelledby={`ulog-people-${unitId}`}>
          <h4 id={`ulog-people-${unitId}`}>{t("unitLog.people", { n: s.people.length })}</h4>
          {s.people.length === 0 ? (
            <p className="ops-empty">{t("unitLog.noPeople")}</p>
          ) : (
            <table className="table table--compact">
              <thead>
                <tr>
                  <th scope="col">{t("unitLog.name")}</th>
                  <th scope="col">{t("unitLog.rank")}</th>
                  <th scope="col">{t("unitLog.function")}</th>
                  <th scope="col">{t("unitLog.vehicle")}</th>
                </tr>
              </thead>
              <tbody>
                {s.people.map((p, n) => (
                  <tr key={`${p.name}-${n}`}>
                    <td dir="auto">{p.name}</td>
                    <td dir="auto">{p.rank ?? "—"}</td>
                    <td dir="auto">{p.function ?? "—"}</td>
                    <td dir="auto">{p.vehicle ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
        <section aria-labelledby={`ulog-vehicles-${unitId}`}>
          <h4 id={`ulog-vehicles-${unitId}`}>{t("unitLog.vehicles", { n: s.vehicles.length })}</h4>
          <ul className="ulog__vehicles">
            {s.vehicles.map((v) => (
              <li key={v.assignment_id}>
                <strong dir="auto">{v.label}</strong> <span className="muted">{v.kind_label}</span>
                <div className="cell-sub">
                  <time dateTime={v.since}>{fmt.time(v.since)}</time> – {v.until ? <time dateTime={v.until}>{fmt.time(v.until)}</time> : t("unitLog.ongoing")}
                  {v.distance_km !== null && ` · ${t("unitLog.km", { n: fmt.number(v.distance_km) })}`}
                </div>
                {v.used.length > 0 && (
                  <div className="cell-sub" dir="auto">
                    {t("unitLog.used")}: {v.used.join("، ")}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section aria-labelledby={`ulog-lines-${unitId}`}>
        <h4 id={`ulog-lines-${unitId}`}>{t("unitLog.log")}</h4>
        <Lines lines={s.lines} label={t("unitLog.log")} />
      </section>

      <section aria-labelledby={`ulog-sign-${unitId}`} className="ulog__sign">
        <h4 id={`ulog-sign-${unitId}`}>{t("unitLog.confirmation")}</h4>
        <Confirmation s={s} />
      </section>

      {s.addenda.length > 0 && (
        <section aria-labelledby={`ulog-addenda-${unitId}`}>
          <h4 id={`ulog-addenda-${unitId}`}>{t("unitLog.addenda")}</h4>
          <Lines lines={s.addenda} label={t("unitLog.addenda")} />
        </section>
      )}
    </article>
  );
}

/** The sheets of a crisis axis, in its tab «سجلات نشاط الوحدات»: who still has to confirm, and one file for all. */
export function AxisUnitLogs({ axisId, canRemind }: { axisId: string; canRemind: boolean }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const [open, setOpen] = useState<UnitLogSummary | null>(null);
  const q = useQuery({
    queryKey: unitLogKeys.axis(axisId),
    queryFn: ({ signal }) => api.axisUnitLogs(axisId, signal),
    refetchInterval: 60_000,
  });
  const print = useMutation({ mutationFn: () => api.axisUnitLogsPrint(axisId), onSuccess: saveDownload });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const items = q.data;
  if (items.length === 0) return <p className="ops-empty">{t("unitLog.axisNone")}</p>;
  const c = unitLogCounts(items);
  const n = (v: number) => fmt.number(v);
  const isOpen = (s: UnitLogSummary) => open?.incident_id === s.incident_id && open.unit_id === s.unit_id;
  return (
    <div className="ulog-axis">
      <div className="kpi-row">
        <Kpi label={t("unitLog.kpi.units")} value={n(c.units)} tone="navy" hint={t("unitLog.kpi.people", { n: n(c.people) })} />
        <Kpi label={t("unitLog.kpi.confirmed")} value={n(c.confirmed)} tone="green" share={c.units ? c.confirmed / c.units : null} />
        <Kpi label={t("unitLog.kpi.review")} value={n(c.review)} tone="amber" hint={t("unitLog.kpi.reviewHint")} />
        <Kpi label={t("unitLog.kpi.draft")} value={n(c.draft)} tone="slate" hint={t("unitLog.kpi.draftHint")} />
      </div>
      <div className="bld__bar">
        <button type="button" className="btn btn--small btn--primary" disabled={print.isPending} onClick={() => print.mutate()}>
          <Icon name="print" size={16} /> {t("unitLog.printAll")}
        </button>
        <span className="muted">{t("unitLog.printAllHint")}</span>
      </div>
      <Failure error={print.error} />
      <table className="table table--compact">
        <caption className="visually-hidden">{t("crisis.command.tab.unit_logs")}</caption>
        <thead>
          <tr>
            <th scope="col">{t("unitLog.incident")}</th>
            <th scope="col">{t("unitLog.unit")}</th>
            <th scope="col">{t("unitLog.leader")}</th>
            <th scope="col">{t("unitLog.vehiclesCol")}</th>
            <th scope="col">{t("unitLog.stateCol")}</th>
            <th scope="col">
              <span className="visually-hidden">{t("ops.assignment.actions")}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((s) => (
            <tr key={`${s.incident_id}-${s.unit_id}`} className={isOpen(s) ? "is-selected" : undefined}>
              <td dir="auto">{s.incident_title}</td>
              <th scope="row" dir="auto">
                {s.unit}
              </th>
              <td dir="auto">{s.leader ?? "—"}</td>
              <td>
                <bdi>{s.vehicles.join("، ")}</bdi>
                <div className="cell-sub">{t("unitLog.counts", { people: n(s.people), lines: n(s.lines) })}</div>
              </td>
              <td>
                <UnitLogStatePill state={s.state} />
              </td>
              <td>
                <button
                  type="button"
                  className="btn btn--small"
                  aria-expanded={isOpen(s)}
                  onClick={() => setOpen(isOpen(s) ? null : s)}
                  aria-label={t("unitLog.openFor", { unit: s.unit })}
                >
                  {t("unitLog.open")}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {open && (
        <UnitLogSheetView incidentId={open.incident_id} unitId={open.unit_id} canRemind={canRemind} onClose={() => setOpen(null)} />
      )}
    </div>
  );
}
