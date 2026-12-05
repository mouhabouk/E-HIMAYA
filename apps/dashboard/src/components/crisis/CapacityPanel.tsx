import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useServices } from "../../context/services";
import { errorMessageKey } from "../../lib/api";
import type { Axis } from "../../lib/crisis";
import { useCan } from "../../lib/features";
import { useFormat } from "../../lib/hooks";
import { hospitalKeys, type AxisCapacity, type Transport } from "../../lib/hospitals";
import { ErrorBox, Loading } from "../Feedback";
import { MapLayerLink } from "../MapLayerLink";

const LEVEL_TONE: Record<string, string> = { ok: "green", warning: "amber", saturated: "red", unknown: "slate" };
const ER_TONE = { normal: "green", saturated: "amber", closed: "red" } as const;
const pct = (n: number | null) => (n === null ? "—" : `${Math.round(n * 100)}%`);

/** Report 16 (ز2): the triage colours of the casualties taken to each hospital. */
const TRIAGE_TONE: Readonly<Record<string, string>> = { red: "red", yellow: "amber", green: "green", black: "slate" };

/**
 * «الطاقة والإيواء» (OS5), a tab of the crisis axis: the live capacity of the hospitals of its gouvernorats once the
 * room activates it, the casualties taken to each hospital, the shelters (and the isolation centres of a health
 * crisis) kept by the Civil Protection, and in a health crisis the occupancy by gouvernorat, the oxygen, the
 * transfer suggestions and the transport requests. Hospitals enter their figures from the institutions' portal.
 */
export function CapacityPanel({ axis }: { axis: Axis }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const canActivate = useCan("axes.capacity_activate", true);
  const canTransport = useCan("axes.capacity_transport", true);
  const q = useQuery({
    queryKey: hospitalKeys.axisCapacity(axis.id),
    queryFn: ({ signal }) => api.axisCapacity(axis.id, signal),
    refetchInterval: 60_000,
  });
  const set = (out: AxisCapacity) => {
    qc.setQueryData(hospitalKeys.axisCapacity(axis.id), out);
    void qc.invalidateQueries({ queryKey: hospitalKeys.map });
  };
  const activate = useMutation({ mutationFn: () => api.activateCapacity(axis.id, []), onSuccess: set });
  const stop = useMutation({ mutationFn: () => api.stopCapacity(axis.id), onSuccess: set });
  const transport = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "accepted" | "done" | "refused" }) => api.decideTransport(axis.id, id, status),
    onSuccess: () => void qc.invalidateQueries({ queryKey: hospitalKeys.axisCapacity(axis.id) }),
  });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const d = q.data;
  const live = d.activation !== null && d.activation.stopped_at === null;
  const manage = d.can_manage && canActivate && axis.status === "open";
  const error = activate.error ?? stop.error ?? transport.error;
  return (
    <div className="capacity-tab">
      <div className={`capacity-head ${live ? "capacity-head--on" : ""}`}>
        <div>
          <strong>{t(live ? "capacity.live" : "capacity.off")}</strong>
          <p className="muted">
            {live && d.activation
              ? t("capacity.since", { at: fmt.dateTime(d.activation.activated_at), by: d.activation.activated_by_name ?? "—", n: d.activation.gouvernorats.length })
              : t(d.health ? "capacity.offHealth" : "capacity.offHelp")}
          </p>
        </div>
        <div className="actions">
          <MapLayerLink layer="hospital-capacity" />
          {manage && !live && (
            <button type="button" className="btn btn--primary" disabled={activate.isPending} onClick={() => activate.mutate()}>
              {t("capacity.activate")}
            </button>
          )}
          {manage && live && (
            <button type="button" className="btn" disabled={stop.isPending} onClick={() => stop.mutate()}>
              {t("capacity.stop")}
            </button>
          )}
        </div>
      </div>
      {error && (
        <p role="alert" className="alert alert--error">
          {t(errorMessageKey(error))}
        </p>
      )}

      {d.alerts.length > 0 && (
        <ul className="capacity-alerts" aria-label={t("capacity.alerts")}>
          {d.alerts.map((a) => (
            <li key={`${a.hospital_id}-${a.kind}`} className={`pill tone-${a.kind === "closed" || a.kind === "oxygen" ? "red" : "amber"}`}>
              {t(`capacity.alert.${a.kind}`, { hospital: a.hospital })}
            </li>
          ))}
        </ul>
      )}

      {d.health && d.gouvernorats.length > 0 && (
        <section className="card" aria-labelledby="cap-gouv">
          <h3 id="cap-gouv">{t("capacity.byGouvernorat")}</h3>
          <div className="table-wrap">
            <table className="table table--compact">
              <thead>
                <tr>
                  <th scope="col">{t("capacity.gouvernorat")}</th>
                  <th scope="col" className="num">{t("capacity.reported")}</th>
                  <th scope="col">{t("capacity.occupancy")}</th>
                  <th scope="col" className="num">{t("capacity.saturated")}</th>
                  <th scope="col" className="num">{t("capacity.oxygenLow")}</th>
                </tr>
              </thead>
              <tbody>
                {d.gouvernorats.map((g) => (
                  <tr key={g.code}>
                    <th scope="row">{g.name}</th>
                    <td className="num">
                      {fmt.number(g.reported)} / {fmt.number(g.hospitals)}
                    </td>
                    <td>
                      <span className={`pill tone-${LEVEL_TONE[g.level] ?? "slate"}`}>{pct(g.occupancy)}</span>
                    </td>
                    <td className="num">{fmt.number(g.saturated + g.closed)}</td>
                    <td className="num">{fmt.number(g.oxygen_low)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {d.suggestions.length > 0 && (
            <>
              <h4>{t("capacity.suggestions")}</h4>
              <ul className="plain-list">
                {d.suggestions.map((s) => (
                  <li key={`${s.source}-${s.target}`}>
                    {t("capacity.suggestion", { from: s.source_name, to: s.target_name, a: pct(s.source_occupancy), b: pct(s.target_occupancy) })}
                  </li>
                ))}
              </ul>
            </>
          )}
          {d.days.length > 0 && (
            <>
              <h4>{t("capacity.days")}</h4>
              <ol className="capacity-days" aria-label={t("capacity.days")}>
                {d.days.map((p) => (
                  <li key={p.day} title={`${fmt.date(p.day)} · ${pct(p.occupancy)}`}>
                    <span style={{ blockSize: `${Math.round((p.occupancy ?? 0) * 100)}%` }} />
                    <span className="visually-hidden">
                      {fmt.date(p.day)} {pct(p.occupancy)}
                    </span>
                  </li>
                ))}
              </ol>
            </>
          )}
        </section>
      )}

      <section className="card" aria-labelledby="cap-hosp">
        <h3 id="cap-hosp">{t("capacity.hospitals", { n: d.hospitals.length })}</h3>
        {d.hospitals.length === 0 ? (
          <p className="muted">{t("capacity.noHospitals")}</p>
        ) : (
          <div className="table-wrap">
            <table className="table table--compact">
              <thead>
                <tr>
                  <th scope="col">{t("capacity.hospital")}</th>
                  <th scope="col">{t("capacity.er")}</th>
                  <th scope="col">{t("capacity.freeBeds")}</th>
                  {d.health && <th scope="col">{t("capacity.oxygenDays")}</th>}
                  <th scope="col">{t("capacity.updated")}</th>
                </tr>
              </thead>
              <tbody>
                {d.hospitals.map((h) => (
                  <tr key={h.id}>
                    <th scope="row" dir="auto">
                      {h.name}
                      {h.simulated && " [SIM]"}
                    </th>
                    <td>
                      {h.live ? (
                        <span className={`pill tone-${ER_TONE[h.live.er_status]}`}>{t(`hospitals.er.${h.live.er_status}`)}</span>
                      ) : (
                        <span className="pill tone-slate">{t("hospitals.noLive")}</span>
                      )}
                    </td>
                    <td>
                      {h.live
                        ? Object.entries(h.live.beds_free)
                            .map(([k, n]) => `${t(`capacity.bed.${k}`, { defaultValue: k })} ${fmt.number(n)}`)
                            .join(" · ")
                        : "—"}
                    </td>
                    {d.health && <td>{h.live?.oxygen_days ?? "—"}</td>}
                    <td>
                      {h.live ? fmt.dateTime(h.live.at) : "—"}
                      {h.live?.stale && <span className="pill tone-amber">{t("hospitals.stale")}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="capacity-grid">
        <section className="card" aria-labelledby="cap-cas">
          <h3 id="cap-cas">{t("capacity.casualties")}</h3>
          {d.casualties.length === 0 ? (
            <p className="muted">{t("capacity.noCasualties")}</p>
          ) : (
            <ul className="plain-list">
              {d.casualties.map((c) => (
                <li key={c.feature_id}>
                  <span dir="auto">{c.hospital}</span> · <strong>{fmt.number(c.count)}</strong>
                  {Object.entries(c.by_triage ?? {}).map(([k, n]) => (
                    <span key={k} className={`pill tone-${TRIAGE_TONE[k] ?? "slate"}`}>
                      {t(`crew.triageName.${k}`, k)} {fmt.number(n)}
                    </span>
                  ))}
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="card" aria-labelledby="cap-shel">
          <h3 id="cap-shel">{t(d.health ? "capacity.sheltersHealth" : "capacity.shelters")}</h3>
          <p className="muted">{t("capacity.sheltersHelp")}</p>
          <ul className="plain-list">
            {d.shelters.map((s) => (
              <li key={s.id}>
                <span dir="auto">{s.name}</span>{" "}
                {s.kind === "isolation" && <span className="pill tone-purple">{t("crisis.shelterKind.isolation")}</span>}{" "}
                <bdi dir="ltr">
                  {fmt.number(s.occupants)} / {fmt.number(s.capacity)}
                </bdi>
              </li>
            ))}
          </ul>
        </section>
      </div>

      {d.health && (
        <section className="card" aria-labelledby="cap-tr">
          <h3 id="cap-tr">{t("capacity.transports")}</h3>
          {d.transports.length === 0 ? (
            <p className="muted">{t("capacity.noTransports")}</p>
          ) : (
            <ul className="plain-list">
              {d.transports.map((tr) => (
                <TransportRow key={tr.id} tr={tr} can={canTransport && d.can_manage} busy={transport.isPending} onDecide={(status) => transport.mutate({ id: tr.id, status })} />
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}

function TransportRow({
  tr,
  can,
  busy,
  onDecide,
}: {
  tr: Transport;
  can: boolean;
  busy: boolean;
  onDecide: (s: "accepted" | "done" | "refused") => void;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  return (
    <li className="inline-form">
      <span>
        <strong>{t(`capacity.transportKind.${tr.kind}`, { defaultValue: tr.kind })}</strong> · <span dir="auto">{tr.hospital_name}</span>
        {tr.patients !== null && ` · ${t("capacity.patients", { n: tr.patients })}`}
        {tr.detail && ` · ${tr.detail}`}
        <span className="muted"> · {fmt.dateTime(tr.created_at)}</span>
      </span>
      <span className="pill tone-slate">{t(`capacity.transportStatus.${tr.status}`)}</span>
      {can && tr.status === "open" && (
        <>
          <button type="button" className="btn btn--small btn--primary" disabled={busy} onClick={() => onDecide("accepted")}>
            {t("capacity.accept")}
          </button>
          <button type="button" className="btn btn--small" disabled={busy} onClick={() => onDecide("refused")}>
            {t("capacity.refuse")}
          </button>
        </>
      )}
      {can && tr.status === "accepted" && (
        <button type="button" className="btn btn--small" disabled={busy} onClick={() => onDecide("done")}>
          {t("capacity.done")}
        </button>
      )}
    </li>
  );
}
