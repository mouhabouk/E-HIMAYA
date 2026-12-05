import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { Badge } from "../../components/Badges";
import { Dialog } from "../../components/Dialog";
import { ErrorBox, Loading, Notice } from "../../components/Feedback";
import { ListSearch, matches } from "../../components/ListSearch";
import { MapPanel } from "../../components/LazyMap";
import { useServices } from "../../context/services";
import { useFormat, useLanguage } from "../../lib/hooks";
import { queryKeys } from "../../lib/portalApi";
import {
  HOSPITAL_CATEGORIES,
  type BedType,
  type CapacityInput,
  type ErStatus,
  type GeoPoint,
  type Hospital,
  type HospitalCategory,
  type IncomingCasualty,
  type TransportKind,
} from "../../lib/types";
import { parseNumber } from "../../lib/validators";
import { useOrg } from "./OrgWorkspace";

const ER_TONE = { normal: "ok", saturated: "warn", closed: "danger" } as const;
const ER_STATUSES: ErStatus[] = ["normal", "saturated", "closed"];

function useBedName(): (b: BedType) => string {
  const lang = useLanguage();
  return (b) => (lang === "fr" ? b.name_fr : lang === "en" ? b.name_en : null) || b.name_ar;
}

function ErBadge({ live }: { live: Hospital["live"] }) {
  const { t } = useTranslation();
  if (!live) return null;
  return (
    <>
      <Badge tone={ER_TONE[live.er_status]}>{t(`hospitals.er.${live.er_status}`)}</Badge>
      {live.stale && <Badge tone="warn">{t("hospitals.stale")}</Badge>}
    </>
  );
}

/** The hospitals of a health institution (OS5): picked from the field survey's base, their cards, the map, the
 * nominative list and what was sent to the survey. Other kinds never see this section (the server refuses it). */
export function HospitalsTab() {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const client = useQueryClient();
  const list = useQuery({ queryKey: queryKeys.hospitals(org.id), queryFn: ({ signal }) => api.hospitals(org.id, signal) });
  const [picking, setPicking] = useState(false);
  const [proposing, setProposing] = useState(false);
  const [q, setQ] = useState("");

  if (org.kind !== "health") {
    return (
      <Notice tone="info">
        <p>{t("hospitals.notHealth")}</p>
      </Notice>
    );
  }
  if (list.isPending) return <Loading />;
  if (list.isError) return <ErrorBox error={list.error} onRetry={() => void list.refetch()} />;
  const refresh = () => void client.invalidateQueries({ queryKey: queryKeys.hospitals(org.id) });
  const rows = list.data.filter((h) => matches(q, h.name, t(`hospitals.category.${h.category}`)));

  return (
    <div className="stack">
      <section className="card" aria-labelledby="hosp-title">
        <div className="section-head">
          <h2 id="hosp-title">{t("hospitals.title")}</h2>
          <div className="actions">
            <button type="button" className="btn btn--primary" data-feature="portal_hospitals.add" onClick={() => setPicking(true)}>
              {t("hospitals.pick")}
            </button>
            <button type="button" className="btn" onClick={() => setProposing(true)}>
              {t("hospitals.propose")}
            </button>
          </div>
        </div>
        <p className="muted">{t("hospitals.help")}</p>
        <ListSearch feature="portal_hospitals.search" value={q} onChange={setQ} />
        {list.data.length === 0 ? (
          <p>{t("hospitals.empty")}</p>
        ) : rows.length === 0 ? (
          <p className="empty">{t("common.noMatch")}</p>
        ) : (
          <ul className="hospital-list">
            {rows.map((h) => (
              <li key={h.id} className="hospital-item">
                <div className="hospital-item__main">
                  <h3>
                    <Link to={encodeURIComponent(h.id)}>{h.name}</Link>
                  </h3>
                  <p className="muted">
                    {t(`hospitals.category.${h.category}`)} · {t("hospitals.complete", { n: h.complete })}
                    {h.simulated && <span className="sim-badge">SIM</span>}
                  </p>
                </div>
                <div className="org-item__badges">
                  {h.archived ? <Badge tone="neutral">{t("hospitals.archived")}</Badge> : <ErBadge live={h.live} />}
                  {h.activation_id && !h.live && <Badge tone="warn">{t("hospitals.awaitingEntry")}</Badge>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
      <ProposalsSection />
      {picking && <PickDialog onClose={() => setPicking(false)} onDone={refresh} />}
      {proposing && <ProposeDialog onClose={() => setProposing(false)} />}
    </div>
  );
}

function PickDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const [q, setQ] = useState("");
  const base = useQuery({ queryKey: queryKeys.hospitalBase(q), queryFn: ({ signal }) => api.hospitalBase(q, signal) });
  const claim = useMutation({
    mutationFn: (featureId: string) => api.claimHospital(org.id, featureId),
    onSuccess: () => {
      onDone();
      onClose();
    },
  });
  return (
    <Dialog title={t("hospitals.pickTitle")} onClose={onClose}>
      <p className="muted">{t("hospitals.pickHelp")}</p>
      <div className="field field--search">
        <label htmlFor="base-q">{t("hospitals.search")}</label>
        <input id="base-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      {base.isPending ? (
        <Loading />
      ) : base.isError ? (
        <ErrorBox error={base.error} />
      ) : (
        <ul className="plain-list base-list">
          {base.data.map((b) => (
            <li key={b.feature_id} className="row-item">
              <div>
                <strong>{b.name}</strong>
                <p className="muted">
                  {b.layer}
                  {b.simulated && <span className="sim-badge">SIM</span>}
                </p>
              </div>
              {b.claimed ? (
                <Badge tone="neutral">{t("hospitals.claimed")}</Badge>
              ) : (
                <button type="button" className="btn" data-feature="portal_hospitals.add" disabled={claim.isPending} onClick={() => claim.mutate(b.feature_id)}>
                  {t("hospitals.choose")}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {claim.isError && <ErrorBox error={claim.error} />}
    </Dialog>
  );
}

function ProposeDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const client = useQueryClient();
  const [name, setName] = useState("");
  const [note, setNote] = useState("");
  const [point, setPoint] = useState<GeoPoint>(org.location);
  const send = useMutation({
    mutationFn: () => api.proposeHospital(org.id, name.trim(), point, note.trim()),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: queryKeys.hospitalProposals(org.id) });
      onClose();
    },
  });
  function submit(e: SubmitEvent) {
    e.preventDefault();
    send.mutate();
  }
  return (
    <Dialog title={t("hospitals.proposeTitle")} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <p className="muted">{t("hospitals.proposeHelp")}</p>
        <div className="field">
          <label htmlFor="pr-name">{t("hospitals.name")} *</label>
          <input id="pr-name" required minLength={3} value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <MapPanel
          center={point}
          zoom={13}
          ariaLabel={t("hospitals.proposeMap")}
          markers={[{ id: "new", lat: point.lat, lon: point.lon, kind: "point", label: name || t("hospitals.name") }]}
          onMapClick={setPoint}
          className="map map--small"
        />
        <div className="field">
          <label htmlFor="pr-note">{t("hospitals.note")}</label>
          <input id="pr-note" value={note} onChange={(e) => setNote(e.target.value)} />
        </div>
        {send.isError && <ErrorBox error={send.error} />}
        <div className="actions actions--end">
          <button type="button" className="btn" onClick={onClose}>
            {t("common.cancel")}
          </button>
          <button type="submit" className="btn btn--primary" disabled={send.isPending}>
            {t("hospitals.sendToSurvey")}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

/** The nominative list sent by the general manager (OS5); shown in «الأعضاء» of a health institution. */
export function NominalListSection() {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const fmt = useFormat();
  const client = useQueryClient();
  const current = useQuery({ queryKey: queryKeys.nominalList(org.id), queryFn: ({ signal }) => api.nominalList(org.id, signal) });
  const [director, setDirector] = useState("");
  const [lines, setLines] = useState("");
  const [error, setError] = useState<string | null>(null);
  const send = useMutation({
    mutationFn: () =>
      api.sendNominalList(org.id, {
        director_name: director.trim(),
        sent_on: new Date().toISOString().slice(0, 10),
        entries: lines
          .split("\n")
          .map((l) => l.split(/[;؛,،]/).map((x) => x.trim()))
          .filter((p) => p.length >= 3 && p[0])
          .map(([name = "", title = "", phone = ""]) => ({ name, title, phone })),
      }),
    onSuccess: () => {
      setLines("");
      void client.invalidateQueries({ queryKey: queryKeys.nominalList(org.id) });
    },
  });
  function submit(e: SubmitEvent) {
    e.preventDefault();
    if (!director.trim() || !lines.trim()) return setError("validation.required");
    setError(null);
    send.mutate();
  }
  return (
    <section className="card" aria-labelledby="nom-title">
      <h2 id="nom-title">{t("hospitals.nominal.title")}</h2>
      <p className="muted">{t("hospitals.nominal.help")}</p>
      {current.data && (
        <>
          <p>
            {t("hospitals.nominal.sent", { director: current.data.director_name, date: fmt.date(current.data.sent_on) })}
          </p>
          <div className="table-wrap">
            <table className="table table--compact">
              <thead>
                <tr>
                  <th>{t("hospitals.nominal.name")}</th>
                  <th>{t("hospitals.nominal.jobTitle")}</th>
                  <th>{t("hospitals.nominal.phone")}</th>
                  <th>{t("hospitals.nominal.account")}</th>
                </tr>
              </thead>
              <tbody>
                {current.data.entries.map((e) => (
                  <tr key={`${e.name}-${e.phone}`}>
                    <td>{e.name}</td>
                    <td>{e.title}</td>
                    <td dir="ltr">{e.phone}</td>
                    <td>{t(`hospitals.nominal.state.${e.account}`)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <form className="form" onSubmit={submit}>
        <div className="field">
          <label htmlFor="nom-dir">{t("hospitals.nominal.director")} *</label>
          <input id="nom-dir" value={director} onChange={(e) => setDirector(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="nom-lines">{t("hospitals.nominal.lines")} *</label>
          <textarea id="nom-lines" rows={4} value={lines} onChange={(e) => setLines(e.target.value)} placeholder={t("hospitals.nominal.example")} />
        </div>
        {error && (
          <p className="field__error" role="alert">
            {t(error)}
          </p>
        )}
        {send.isError && <ErrorBox error={send.error} />}
        <div className="actions actions--end">
          <button type="submit" className="btn btn--primary" disabled={send.isPending}>
            {t("hospitals.nominal.send")}
          </button>
        </div>
      </form>
    </section>
  );
}

function ProposalsSection() {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const fmt = useFormat();
  const list = useQuery({
    queryKey: queryKeys.hospitalProposals(org.id),
    queryFn: ({ signal }) => api.hospitalProposals(org.id, signal),
  });
  if (!list.data || list.data.length === 0) return null;
  return (
    <section className="card" aria-labelledby="prop-title">
      <h2 id="prop-title">{t("hospitals.proposals")}</h2>
      <ul className="plain-list">
        {list.data.map((p) => (
          <li key={p.id} className="row-item">
            <div>
              <strong>{t(`hospitals.proposalKind.${p.kind}`)}</strong> · {p.hospital_name ?? p.name}
              <p className="muted">
                {fmt.dateTime(p.created_at)} {p.note && `· ${p.note}`}
              </p>
            </div>
            <Badge tone="info">{t("hospitals.awaitingSurvey")}</Badge>
          </li>
        ))}
      </ul>
    </section>
  );
}

// ---------------------------------------------------------------- one hospital: card and live capacity

export function HospitalPage() {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { hospitalId = "" } = useParams();
  const { api } = useServices();
  const capacity = useQuery({
    queryKey: queryKeys.capacity(org.id, hospitalId),
    queryFn: ({ signal }) => api.capacity(org.id, hospitalId, signal),
  });
  const beds = useQuery({ queryKey: queryKeys.bedTypes, queryFn: ({ signal }) => api.bedTypes(signal) });
  if (capacity.isPending || beds.isPending) return <Loading />;
  if (capacity.isError) return <ErrorBox error={capacity.error} onRetry={() => void capacity.refetch()} />;
  if (beds.isError) return <ErrorBox error={beds.error} />;
  const h = capacity.data.hospital;
  return (
    <div className="stack">
      <p className="muted breadcrumb">
        <Link to="..">{t("hospitals.title")}</Link>
      </p>
      <section className="card">
        <div className="section-head">
          <h2>{h.name}</h2>
          <div className="org-item__badges">
            <ErBadge live={h.live} />
            {h.simulated && <span className="sim-badge">SIM</span>}
          </div>
        </div>
        <p className="muted">{t("hospitals.locationLocked")}</p>
      </section>
      <CapacitySection data={capacity.data} beds={beds.data} />
      <CardEditor hospital={h} beds={beds.data} />
      <LocationSection hospital={h} />
    </div>
  );
}

function CapacitySection({ data, beds }: { data: import("../../lib/types").Capacity; beds: BedType[] }) {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const fmt = useFormat();
  const bedName = useBedName();
  const client = useQueryClient();
  const h = data.hospital;
  const types = beds.filter((b) => (h.beds_total[b.key] ?? 0) > 0);
  const [status, setStatus] = useState<ErStatus>(h.live?.er_status ?? "normal");
  const [free, setFree] = useState<Record<string, string>>(() =>
    Object.fromEntries(types.map((b) => [b.key, String(h.live?.beds_free[b.key] ?? "")])),
  );
  const [note, setNote] = useState("");
  const [extra, setExtra] = useState<Record<string, string>>({});
  const [transport, setTransport] = useState<TransportKind | null>(null);
  const send = useMutation({
    mutationFn: (input: CapacityInput) => api.enterCapacity(org.id, h.id, input),
    onSuccess: (out) => {
      client.setQueryData(queryKeys.capacity(org.id, h.id), out);
      void client.invalidateQueries({ queryKey: queryKeys.hospitals(org.id) });
      setNote("");
    },
  });
  if (!data.open) {
    return (
      <section className="card" aria-labelledby="cap-title">
        <h2 id="cap-title">{t("hospitals.capacity.title")}</h2>
        <Notice tone="info">
          <p>{t("hospitals.capacity.closed")}</p>
        </Notice>
      </section>
    );
  }
  function submit(e: SubmitEvent) {
    e.preventDefault();
    const beds_free: Record<string, number> = {};
    for (const [k, v] of Object.entries(free)) {
      const n = parseNumber(v);
      if (n !== null && Number.isFinite(n)) beds_free[k] = Math.max(0, Math.round(n));
    }
    const num = (k: string) => {
      const n = parseNumber(extra[k] ?? "");
      return n === null || !Number.isFinite(n) ? undefined : Math.max(0, Math.round(n));
    };
    send.mutate({
      er_status: status,
      beds_free,
      note: note.trim() || undefined,
      ...(data.health
        ? {
            oxygen_stock_l: num("oxygen_stock_l"),
            oxygen_daily_l: num("oxygen_daily_l"),
            admissions: num("admissions"),
            discharges: num("discharges"),
            transfers: num("transfers"),
            staff_absent: num("staff_absent"),
          }
        : {}),
    });
  }
  return (
    <section className="card capacity" aria-labelledby="cap-title">
      <div className="section-head">
        <h2 id="cap-title">{t(data.health ? "hospitals.capacity.titleHealth" : "hospitals.capacity.title")}</h2>
        <Badge tone="danger">{t("hospitals.capacity.axis", { number: data.axis_number ?? "", name: data.axis_name ?? "" })}</Badge>
      </div>
      {data.next_entry_at && (
        <p className="muted">{t("hospitals.capacity.next", { at: fmt.dateTime(data.next_entry_at) })}</p>
      )}
      <IncomingList rows={data.incoming ?? []} />
      <form className="form" onSubmit={submit}>
        <fieldset className="chips">
          <legend>{t("hospitals.capacity.er")}</legend>
          {ER_STATUSES.map((s) => (
            <label key={s} className={`chip-toggle er-${s}`}>
              <input type="radio" name="er" checked={status === s} onChange={() => setStatus(s)} />
              <span>{t(`hospitals.er.${s}`)}</span>
            </label>
          ))}
        </fieldset>
        <div className="form-grid beds-grid">
          {types.map((b) => (
            <div className="field" key={b.key}>
              <label htmlFor={`free-${b.key}`}>
                {bedName(b)} <span className="muted">/ {fmt.number(h.beds_total[b.key])}</span>
              </label>
              <input
                id={`free-${b.key}`}
                inputMode="numeric"
                dir="ltr"
                value={free[b.key] ?? ""}
                onChange={(e) => setFree({ ...free, [b.key]: e.target.value })}
              />
            </div>
          ))}
        </div>
        {data.health && (
          <div className="form-grid">
            {(["oxygen_stock_l", "oxygen_daily_l", "admissions", "discharges", "transfers", "staff_absent"] as const).map((k) => (
              <div className="field" key={k}>
                <label htmlFor={`hx-${k}`}>{t(`hospitals.capacity.health.${k}`)}</label>
                <input
                  id={`hx-${k}`}
                  inputMode="numeric"
                  dir="ltr"
                  value={extra[k] ?? ""}
                  onChange={(e) => setExtra({ ...extra, [k]: e.target.value })}
                />
              </div>
            ))}
          </div>
        )}
        <div className="field">
          <label htmlFor="cap-note">{t("hospitals.capacity.note")}</label>
          <input id="cap-note" maxLength={280} value={note} onChange={(e) => setNote(e.target.value)} />
        </div>
        {send.isError && <ErrorBox error={send.error} />}
        <div className="actions actions--end">
          {data.health && (
            <button type="button" className="btn" onClick={() => setTransport("patient_transfer")}>
              {t("hospitals.transport.ask")}
            </button>
          )}
          <button type="submit" className="btn btn--primary" disabled={send.isPending}>
            {t("hospitals.capacity.send")}
          </button>
        </div>
      </form>
      {data.history.length > 0 && (
        <div className="table-wrap">
          <table className="table table--compact">
            <caption className="visually-hidden">{t("hospitals.capacity.history")}</caption>
            <thead>
              <tr>
                <th>{t("hospitals.capacity.at")}</th>
                <th>{t("hospitals.capacity.er")}</th>
                <th>{t("hospitals.capacity.freeBeds")}</th>
                {data.health && <th>{t("hospitals.capacity.oxygenDays")}</th>}
                <th>{t("hospitals.capacity.by")}</th>
              </tr>
            </thead>
            <tbody>
              {data.history.map((row) => (
                <tr key={row.at}>
                  <td>{fmt.dateTime(row.at)}</td>
                  <td>{t(`hospitals.er.${row.er_status}`)}</td>
                  <td>
                    {Object.entries(row.beds_free)
                      .map(([k, n]) => `${bedName(beds.find((b) => b.key === k) ?? { key: k, name_ar: k, name_fr: null, name_en: null, family: "added", sort: 0 })} ${n}`)
                      .join(" · ")}
                  </td>
                  {data.health && <td>{row.oxygen_days ?? "—"}</td>}
                  <td>{row.by_name ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {transport && <TransportDialog hospital={h} onClose={() => setTransport(null)} />}
    </section>
  );
}

/** Report 16 (ز2): the casualties the crews recorded as taken to this hospital, so it prepares before they arrive. */
function IncomingList({ rows }: { rows: IncomingCasualty[] }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  return (
    <section className="incoming" aria-labelledby="cap-incoming">
      <h3 id="cap-incoming">
        {t("hospitals.capacity.incoming.title")} <Badge tone={rows.length ? "danger" : "neutral"}>{fmt.number(rows.length)}</Badge>
      </h3>
      <p className="muted">{t("hospitals.capacity.incoming.hint")}</p>
      {rows.length === 0 ? (
        <p className="muted">{t("hospitals.capacity.incoming.empty")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table table--compact">
            <caption className="visually-hidden">{t("hospitals.capacity.incoming.title")}</caption>
            <thead>
              <tr>
                <th>{t("hospitals.capacity.incoming.at")}</th>
                <th>{t("hospitals.capacity.incoming.triage")}</th>
                <th>{t("hospitals.capacity.incoming.age")}</th>
                <th>{t("hospitals.capacity.incoming.sex")}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={`${r.at}-${i}`}>
                  <td>{fmt.dateTime(r.at)}</td>
                  <td>{t(`hospitals.capacity.incoming.triageName.${r.triage}`)}</td>
                  <td>{t(`hospitals.capacity.incoming.ageName.${r.age_band}`, r.age_band)}</td>
                  <td>{t(`hospitals.capacity.incoming.sexName.${r.sex}`)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function TransportDialog({ hospital, onClose }: { hospital: Hospital; onClose: () => void }) {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const [kind, setKind] = useState<TransportKind>("patient_transfer");
  const [detail, setDetail] = useState("");
  const [patients, setPatients] = useState("");
  const send = useMutation({
    mutationFn: () => api.requestTransport(org.id, hospital.id, kind, detail.trim(), parseNumber(patients)),
    onSuccess: onClose,
  });
  return (
    <Dialog title={t("hospitals.transport.title")} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          send.mutate();
        }}
      >
        <div className="field">
          <label htmlFor="tr-kind">{t("hospitals.transport.kind")}</label>
          <select id="tr-kind" value={kind} onChange={(e) => setKind(e.target.value as TransportKind)}>
            {(["patient_transfer", "oxygen_escort", "disinfection", "other"] as const).map((k) => (
              <option key={k} value={k}>
                {t(`hospitals.transport.kinds.${k}`)}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="tr-pat">{t("hospitals.transport.patients")}</label>
          <input id="tr-pat" inputMode="numeric" dir="ltr" value={patients} onChange={(e) => setPatients(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="tr-detail">{t("hospitals.transport.detail")}</label>
          <input id="tr-detail" value={detail} onChange={(e) => setDetail(e.target.value)} />
        </div>
        {send.isError && <ErrorBox error={send.error} />}
        <div className="actions actions--end">
          <button type="button" className="btn" onClick={onClose}>
            {t("common.cancel")}
          </button>
          <button type="submit" className="btn btn--primary" disabled={send.isPending}>
            {t("hospitals.transport.send")}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function CardEditor({ hospital, beds }: { hospital: Hospital; beds: BedType[] }) {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const bedName = useBedName();
  const client = useQueryClient();
  const specialties = useQuery({ queryKey: queryKeys.specialties, queryFn: ({ signal }) => api.specialties(signal) });
  const [category, setCategory] = useState<HospitalCategory>(hospital.category);
  const [reception, setReception] = useState(hospital.reception_phone ?? "");
  const [er, setEr] = useState(hospital.er_phone ?? "");
  const [totals, setTotals] = useState<Record<string, string>>(() =>
    Object.fromEntries(Object.entries(hospital.beds_total).map(([k, v]) => [k, String(v)])),
  );
  const [shown, setShown] = useState<string[]>(() => {
    const base = beds.filter((b) => b.family === "base").map((b) => b.key);
    return [...new Set([...base, ...Object.keys(hospital.beds_total)])];
  });
  const [chosen, setChosen] = useState<string[]>(hospital.specialties.map((s) => s.id));
  const [newSpecialty, setNewSpecialty] = useState("");
  const [newBed, setNewBed] = useState("");
  const [entrance, setEntrance] = useState({
    lat: hospital.er_entrance ? String(hospital.er_entrance.lat) : "",
    lon: hospital.er_entrance ? String(hospital.er_entrance.lon) : "",
  });
  const invalidate = () => {
    void client.invalidateQueries({ queryKey: queryKeys.capacity(org.id, hospital.id) });
    void client.invalidateQueries({ queryKey: queryKeys.hospitals(org.id) });
  };
  const save = useMutation({
    mutationFn: () => {
      const beds_total: Record<string, number> = {};
      for (const k of shown) {
        const n = parseNumber(totals[k] ?? "");
        if (n !== null && Number.isFinite(n) && n > 0) beds_total[k] = Math.round(n);
      }
      const a = parseNumber(entrance.lat);
      const b = parseNumber(entrance.lon);
      return api.updateHospital(org.id, hospital.id, {
        version: hospital.version,
        category,
        reception_phone: reception.trim() || null,
        er_phone: er.trim() || null,
        beds_total,
        specialties: chosen,
        er_entrance: a !== null && b !== null && Number.isFinite(a) && Number.isFinite(b) ? { lat: a, lon: b } : null,
      });
    },
    onSuccess: invalidate,
  });
  const addSpecialty = useMutation({
    mutationFn: () => api.addSpecialty(org.id, newSpecialty.trim()),
    onSuccess: (s) => {
      setChosen((c) => [...new Set([...c, s.id])]);
      setNewSpecialty("");
      void client.invalidateQueries({ queryKey: queryKeys.specialties });
    },
  });
  const addBed = useMutation({
    mutationFn: () => {
      const key = `added_${Date.now().toString(36)}`;
      return api.addBedType(org.id, key, newBed.trim());
    },
    onSuccess: (b) => {
      setShown((s) => [...s, b.key]);
      setNewBed("");
      void client.invalidateQueries({ queryKey: queryKeys.bedTypes });
    },
  });
  const known = new Map(beds.map((b) => [b.key, b]));
  const hidden = beds.filter((b) => !shown.includes(b.key));
  return (
    <section className="card" aria-labelledby="card-title">
      <h2 id="card-title">{t("hospitals.card.title")}</h2>
      <p className="muted">{t("hospitals.card.help")}</p>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <div className="form-grid">
          <div className="field">
            <label htmlFor="hc-cat">{t("hospitals.card.category")}</label>
            <select id="hc-cat" value={category} onChange={(e) => setCategory(e.target.value as HospitalCategory)}>
              {HOSPITAL_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {t(`hospitals.category.${c}`)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="hc-rec">{t("hospitals.card.reception")}</label>
            <input id="hc-rec" dir="ltr" inputMode="tel" value={reception} onChange={(e) => setReception(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="hc-er">{t("hospitals.erPhone")}</label>
            <input id="hc-er" dir="ltr" inputMode="tel" value={er} onChange={(e) => setEr(e.target.value)} />
          </div>
        </div>
        <h3>{t("hospitals.card.beds")}</h3>
        <div className="form-grid beds-grid">
          {shown.map((k) => {
            const b = known.get(k);
            return (
              <div className="field bed-field" key={k}>
                <label htmlFor={`tot-${k}`}>{b ? bedName(b) : k}</label>
                <div className="inline-input">
                  <input
                    id={`tot-${k}`}
                    inputMode="numeric"
                    dir="ltr"
                    value={totals[k] ?? ""}
                    onChange={(e) => setTotals({ ...totals, [k]: e.target.value })}
                  />
                  <button
                    type="button"
                    className="btn btn--ghost"
                    aria-label={t("hospitals.card.removeBed", { name: b ? bedName(b) : k })}
                    onClick={() => setShown(shown.filter((x) => x !== k))}
                  >
                    ×
                  </button>
                </div>
              </div>
            );
          })}
        </div>
        <div className="inline-form">
          {hidden.length > 0 && (
            <select aria-label={t("hospitals.card.addBed")} value="" onChange={(e) => e.target.value && setShown([...shown, e.target.value])}>
              <option value="">{t("hospitals.card.addBed")}</option>
              {hidden.map((b) => (
                <option key={b.key} value={b.key}>
                  {bedName(b)}
                </option>
              ))}
            </select>
          )}
          <input aria-label={t("hospitals.card.newBed")} placeholder={t("hospitals.card.newBed")} value={newBed} onChange={(e) => setNewBed(e.target.value)} />
          <button type="button" className="btn" disabled={newBed.trim().length < 2 || addBed.isPending} onClick={() => addBed.mutate()}>
            {t("hospitals.card.addBedButton")}
          </button>
        </div>
        <h3>{t("hospitals.card.specialties")}</h3>
        <fieldset className="chips">
          <legend className="visually-hidden">{t("hospitals.card.specialties")}</legend>
          {(specialties.data ?? []).map((s) => (
            <label key={s.id} className="chip-toggle">
              <input
                type="checkbox"
                checked={chosen.includes(s.id)}
                onChange={(e) => setChosen(e.target.checked ? [...chosen, s.id] : chosen.filter((x) => x !== s.id))}
              />
              <span>{s.name}</span>
            </label>
          ))}
        </fieldset>
        <div className="inline-form">
          <input
            aria-label={t("hospitals.card.newSpecialty")}
            placeholder={t("hospitals.card.newSpecialty")}
            value={newSpecialty}
            onChange={(e) => setNewSpecialty(e.target.value)}
          />
          <button
            type="button"
            className="btn"
            disabled={newSpecialty.trim().length < 2 || addSpecialty.isPending}
            onClick={() => addSpecialty.mutate()}
          >
            {t("hospitals.card.addSpecialty")}
          </button>
        </div>
        <h3>{t("hospitals.card.entrance")}</h3>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="hc-elat">{t("location.lat")}</label>
            <input id="hc-elat" dir="ltr" inputMode="decimal" value={entrance.lat} onChange={(e) => setEntrance({ ...entrance, lat: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="hc-elon">{t("location.lon")}</label>
            <input id="hc-elon" dir="ltr" inputMode="decimal" value={entrance.lon} onChange={(e) => setEntrance({ ...entrance, lon: e.target.value })} />
          </div>
        </div>
        {(save.isError || addBed.isError || addSpecialty.isError) && <ErrorBox error={save.error ?? addBed.error ?? addSpecialty.error} />}
        {save.isSuccess && (
          <Notice tone="ok">
            <p>{t("hospitals.card.saved")}</p>
          </Notice>
        )}
        <div className="actions actions--end">
          <button type="submit" className="btn btn--primary" data-feature="portal_hospitals.edit" disabled={save.isPending}>
            {t("common.save")}
          </button>
        </div>
      </form>
    </section>
  );
}

function LocationSection({ hospital }: { hospital: Hospital }) {
  const { t } = useTranslation();
  const { org } = useOrg();
  const { api } = useServices();
  const client = useQueryClient();
  const [note, setNote] = useState("");
  const [reason, setReason] = useState("");
  const report = useMutation({
    mutationFn: () => api.reportLocation(org.id, hospital.id, note.trim(), null),
    onSuccess: () => {
      setNote("");
      void client.invalidateQueries({ queryKey: queryKeys.hospitalProposals(org.id) });
    },
  });
  const archive = useMutation({
    mutationFn: () => api.archiveHospital(org.id, hospital.id, reason.trim()),
    onSuccess: () => void client.invalidateQueries({ queryKey: queryKeys.hospitals(org.id) }),
  });
  return (
    <section className="card" aria-labelledby="loc-title">
      <h2 id="loc-title">{t("hospitals.location.title")}</h2>
      <MapPanel
        center={{ lat: hospital.lat, lon: hospital.lon }}
        zoom={15}
        ariaLabel={hospital.name}
        markers={[
          { id: hospital.id, lat: hospital.lat, lon: hospital.lon, kind: "hospital", label: hospital.name },
          ...(hospital.er_entrance
            ? [{ id: "er", lat: hospital.er_entrance.lat, lon: hospital.er_entrance.lon, kind: "point" as const, label: t("hospitals.card.entrance") }]
            : []),
        ]}
        className="map map--small"
      />
      <div className="inline-form">
        <input aria-label={t("hospitals.location.wrong")} placeholder={t("hospitals.location.wrong")} value={note} onChange={(e) => setNote(e.target.value)} />
        <button type="button" className="btn" disabled={note.trim().length < 3 || report.isPending} onClick={() => report.mutate()}>
          {t("hospitals.location.send")}
        </button>
      </div>
      {report.isSuccess && <p className="muted">{t("hospitals.awaitingSurvey")}</p>}
      {org.my_role === "admin" && !hospital.archived && (
        <div className="inline-form danger-zone" data-feature="portal_hospitals.delete">
          <input aria-label={t("hospitals.archive.reason")} placeholder={t("hospitals.archive.reason")} value={reason} onChange={(e) => setReason(e.target.value)} />
          <button type="button" className="btn btn--danger" disabled={reason.trim().length < 3 || archive.isPending} onClick={() => archive.mutate()}>
            {t("hospitals.archive.button")}
          </button>
        </div>
      )}
      {(report.isError || archive.isError) && <ErrorBox error={report.error ?? archive.error} />}
    </section>
  );
}
