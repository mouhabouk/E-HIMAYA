// covers: OS4 (docs/phase-os4/design-os4.md, Yamen 2026-11-16): the swaps between agents, the open shifts and the
// attendance at the start of a duty, a tab of the programmes (no page of its own): the requests the head of the room
// approves, the named crew of the duties with who confirmed, the rules of the gouvernorat ([SIM]), the station's code
// of the day, the counts by station, and «who was on the vehicle» in the fleet's log. The system administrator reveals
// or withholds every part from the permissions page (feature «schedule_exchange» and its buttons).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { useFormat } from "../lib/hooks";
import {
  CHECKIN_TONE,
  exchangeKeys,
  POSTS,
  STATUS_TONE,
  toDecide,
  type CrewSlot,
  type Duty,
  type ExchangeOverview,
  type ExchangeRequest,
  type ExchangeRules,
  type ExchangeRulesOut,
  type Post,
  type SlotBody,
} from "../lib/shiftExchange";
import { ErrorBox, Loading } from "./Feedback";
import { IconTile } from "./Icon";
import { InlineDialog, ReasonField } from "./Phase9Bits";
import { SimTag } from "./StreamBits";

const REASON = { min: 3, max: 500 };

function useInvalidate() {
  const qc = useQueryClient();
  return () => void qc.invalidateQueries({ queryKey: exchangeKeys.all });
}

function Who({ name, matricule }: { name: string; matricule?: string }) {
  return (
    <span dir="auto">
      {name}
      {matricule && <span className="muted"> · {matricule}</span>}
    </span>
  );
}

function Reasons({ reasons }: { reasons: string[] }) {
  const { t } = useTranslation();
  if (reasons.length === 0)
    return <span className="pill tone-green">{t("exchange.eligible")}</span>;
  return (
    <span className="exchange-reasons">
      {reasons.map((r) => (
        <span key={r} className="pill tone-red">
          {t(`exchange.reason.${r}`, { defaultValue: r })}
        </span>
      ))}
    </span>
  );
}

function Hours({ start, end }: { start: string; end: string }) {
  const fmt = useFormat();
  return (
    <span className="exchange-hours">
      {fmt.dateTime(start)} → {fmt.time(end)}
    </span>
  );
}

// ---------------------------------------------------------------- the tab

/** The tab «التبادل والشواغر والحضور» of the programmes. */
export function ExchangeView({
  gouvernorat,
  on,
}: {
  gouvernorat: number;
  on: string;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const q = useQuery({
    queryKey: exchangeKeys.overview(gouvernorat, on, 7),
    queryFn: ({ signal }) =>
      api.exchangeOverview({ gouvernorat, on, days: 7 }, signal),
    refetchInterval: 60_000,
  });
  if (q.isPending) return <Loading />;
  if (q.isError)
    return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const o = q.data;
  const decide = o.requests.filter(toDecide);
  const live = o.requests.filter(
    (r) => !toDecide(r) && (r.status === "asked" || r.status === "open"),
  );
  const done = o.requests.filter(
    (r) => !toDecide(r) && r.status !== "asked" && r.status !== "open",
  );
  const kpis: [string, number, "navy" | "green" | "amber" | "orange"][] = [
    ["to_approve", o.counts.to_approve ?? 0, "orange"],
    ["open", o.counts.open ?? 0, "amber"],
    ["waiting", o.counts.waiting ?? 0, "navy"],
    ["approved_month", o.counts.approved_month ?? 0, "green"],
  ];
  return (
    <div className="exchange-view">
      <p className="muted">
        {t("exchange.intro")}{" "}
        {o.rules.simulated && <SimTag label={t("exchange.simRules")} />}
      </p>
      <dl className="kpis">
        {kpis.map(([k, n, tone]) => (
          <div key={k} className="kpi kpi--with-icon card">
            <IconTile name="calendarMonth" tone={tone} soft />
            <dt className="kpi__label">{t(`exchange.kpi.${k}`)}</dt>
            <dd className="kpi__value">{fmt.number(n)}</dd>
          </div>
        ))}
      </dl>

      <section className="card" aria-labelledby="exchange-decide">
        <h2 id="exchange-decide">{t("exchange.decide.title")}</h2>
        {decide.length === 0 ? (
          <p className="muted">{t("exchange.decide.empty")}</p>
        ) : (
          <ul className="exchange-list">
            {decide.map((r) => (
              <RequestCard key={r.id} r={r} o={o} />
            ))}
          </ul>
        )}
        {live.length > 0 && (
          <>
            <h3>{t("exchange.live.title")}</h3>
            <ul className="exchange-list">
              {live.map((r) => (
                <RequestCard key={r.id} r={r} o={o} />
              ))}
            </ul>
          </>
        )}
      </section>

      <section className="card" aria-labelledby="exchange-crew">
        <h2 id="exchange-crew">{t("exchange.crew.title")}</h2>
        <p className="muted">{t("exchange.crew.intro")}</p>
        {o.duties.length === 0 ? (
          <p className="muted">{t("exchange.crew.empty")}</p>
        ) : (
          o.duties.map((d) => <DutyCard key={d.item_id} d={d} o={o} />)
        )}
      </section>

      {done.length > 0 && (
        <section className="card" aria-labelledby="exchange-done">
          <h2 id="exchange-done">{t("exchange.done.title")}</h2>
          <ul className="exchange-list">
            {done.map((r) => (
              <RequestCard key={r.id} r={r} o={o} />
            ))}
          </ul>
        </section>
      )}

      <RulesSection rules={o.rules} />
      <StatsSection gouvernorat={gouvernorat} on={on} />
    </div>
  );
}

// ---------------------------------------------------------------- a request

function RequestCard({ r, o }: { r: ExchangeRequest; o: ExchangeOverview }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const invalidate = useInvalidate();
  const [refusing, setRefusing] = useState(false);
  const [other, setOther] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [tried, setTried] = useState(false);
  const approve = useMutation({
    mutationFn: (body: { agent_id?: string | null; reason?: string }) =>
      api.approveExchange(r.id, body),
    onSuccess: () => {
      setOther(null);
      invalidate();
    },
  });
  const refuse = useMutation({
    mutationFn: () => api.refuseExchange(r.id, reason.trim()),
    onSuccess: () => {
      setRefusing(false);
      invalidate();
    },
  });
  const withdraw = useMutation({
    mutationFn: () => api.withdrawOpenShift(r.id),
    onSuccess: invalidate,
  });
  const error = approve.error ?? refuse.error ?? withdraw.error;
  const decidable = toDecide(r) && o.can_approve;
  const reasonOk = reason.trim().length >= REASON.min;
  return (
    <li className="exchange-card" data-testid={`exchange-${r.id}`}>
      <div className="exchange-card__head">
        <span className={`pill tone-${r.kind === "swap" ? "navy" : "orange"}`}>
          {t(`exchange.kind.${r.kind}`)}
        </span>
        <strong>{t(`exchange.post.${r.post}`)}</strong>
        {r.resource_label && <span dir="ltr">{r.resource_label}</span>}
        {r.unit_name && <span className="muted">{r.unit_name}</span>}
        <Hours start={r.starts_at} end={r.ends_at} />
        <span className={`pill tone-${STATUS_TONE[r.status]}`}>
          {t(`exchange.status.${r.status}`)}
        </span>
      </div>
      {r.kind === "swap" ? (
        <p className="exchange-card__who">
          {r.from_agent && (
            <Who name={r.from_agent.name} matricule={r.from_agent.matricule} />
          )}
          <span aria-hidden="true"> ⟵ </span>
          {r.to_agent ? (
            <Who name={r.to_agent.name} matricule={r.to_agent.matricule} />
          ) : (
            <em>{t("exchange.anyAgent")}</em>
          )}
          {r.to_agent && r.status !== "approved" && (
            <>
              {" "}
              <Reasons reasons={r.reasons} />
            </>
          )}
        </p>
      ) : (
        <div className="exchange-card__who">
          {r.from_agent && (
            <p className="muted">
              {t("exchange.openFor")} <Who name={r.from_agent.name} />
            </p>
          )}
          {r.signups.length === 0 && r.status === "open" && (
            <p className="muted">{t("exchange.noSignup")}</p>
          )}
          {r.signups.length > 0 && (
            <ol className="exchange-signups">
              {r.signups.map((s) => (
                <li key={s.agent.id}>
                  <Who name={s.agent.name} matricule={s.agent.matricule} />{" "}
                  <span className="muted">{fmt.time(s.signed_at)}</span>{" "}
                  {s.proposed && (
                    <span className="pill tone-green">
                      {t("exchange.proposed")}
                    </span>
                  )}
                  {!s.proposed && <Reasons reasons={s.reasons} />}
                  {decidable && !s.proposed && s.reasons.length === 0 && (
                    <button
                      type="button"
                      className="btn btn--small btn--ghost"
                      onClick={() => setOther(s.agent.id)}
                    >
                      {t("exchange.chooseOther")}
                    </button>
                  )}
                </li>
              ))}
            </ol>
          )}
          {r.widened_at && (
            <p className="muted">
              {t("exchange.widened", { at: fmt.time(r.widened_at) })}
            </p>
          )}
        </div>
      )}
      {r.reason && (
        <p className="muted" dir="auto">
          {t("exchange.reasonGiven")}: {r.reason}
        </p>
      )}
      {r.decided_at && (
        <p className="muted" dir="auto">
          {t("exchange.decidedBy", {
            name: r.decided_by_name ?? "—",
            at: fmt.dateTime(r.decided_at),
          })}
          {r.decision_reason && ` · ${r.decision_reason}`}
        </p>
      )}
      <div className="exchange-card__actions">
        {decidable && (
          <button
            type="button"
            className="btn btn--primary btn--small"
            disabled={
              approve.isPending || (r.kind === "swap" && r.reasons.length > 0)
            }
            onClick={() => approve.mutate({})}
          >
            {t(
              r.kind === "swap"
                ? "exchange.approve"
                : "exchange.approveProposed",
            )}
          </button>
        )}
        {o.can_approve &&
          r.kind === "swap" &&
          (r.status === "asked" || r.status === "accepted") && (
            <button
              type="button"
              className="btn btn--small"
              onClick={() => setRefusing(true)}
            >
              {t("exchange.refuse")}
            </button>
          )}
        {o.can_post && r.kind === "open" && r.status === "open" && (
          <button data-feature="schedule_exchange.delete"
            type="button"
            className="btn btn--small"
            disabled={withdraw.isPending}
            onClick={() => withdraw.mutate()}
          >
            {t("exchange.withdraw")}
          </button>
        )}
      </div>
      {refusing && (
        <InlineDialog
          title={t("exchange.refuse")}
          onClose={() => setRefusing(false)}
        >
          <ReasonField
            label={t("exchange.refuseReason")}
            value={reason}
            onChange={setReason}
            range={REASON}
            showError={tried}
          />
          <button
            type="button"
            className="btn btn--danger"
            disabled={refuse.isPending}
            onClick={() => {
              setTried(true);
              if (reasonOk) refuse.mutate();
            }}
          >
            {t("exchange.refuse")}
          </button>
        </InlineDialog>
      )}
      {other && (
        <InlineDialog
          title={t("exchange.chooseOther")}
          onClose={() => setOther(null)}
        >
          <ReasonField
            label={t("exchange.otherReason")}
            value={reason}
            onChange={setReason}
            range={REASON}
            showError={tried}
          />
          <button
            type="button"
            className="btn btn--primary"
            disabled={approve.isPending}
            onClick={() => {
              setTried(true);
              if (reasonOk)
                approve.mutate({ agent_id: other, reason: reason.trim() });
            }}
          >
            {t("exchange.approve")}
          </button>
        </InlineDialog>
      )}
      {error && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(error))}
        </p>
      )}
    </li>
  );
}

// ---------------------------------------------------------------- a duty and its named crew

function DutyCard({ d, o }: { d: Duty; o: ExchangeOverview }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [code, setCode] = useState(false);
  const attendance = useCan("schedule_exchange.attendance", o.can_mark);
  return (
    <article className="exchange-duty" data-testid={`duty-${d.item_id}`}>
      <header className="exchange-duty__head">
        <h3 dir="auto">{d.title}</h3>
        {d.unit_name && <span className="muted">{d.unit_name}</span>}
        <Hours start={d.starts_at} end={d.ends_at} />
        {d.period_status !== "approved" && (
          <span className="pill tone-slate">{t("exchange.notApproved")}</span>
        )}
        <span className="exchange-duty__tools">
          {o.can_crew && (
            <button data-feature="schedule_exchange.crew"
              type="button"
              className="btn btn--small"
              onClick={() => setEditing(true)}
            >
              {t("exchange.crew.edit")}
            </button>
          )}
          {attendance && d.unit_id && (
            <button
              type="button"
              className="btn btn--small btn--ghost"
              onClick={() => setCode(true)}
            >
              {t("exchange.code.button")}
            </button>
          )}
        </span>
      </header>
      {d.slots.length === 0 ? (
        <p className="muted">{t("exchange.crew.none")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("exchange.crew.post")}</th>
                <th scope="col">{t("exchange.crew.agent")}</th>
                <th scope="col">{t("exchange.crew.vehicle")}</th>
                <th scope="col">{t("exchange.crew.attendance")}</th>
                <th scope="col">
                  <span className="visually-hidden">
                    {t("inventory.actions")}
                  </span>
                </th>
              </tr>
            </thead>
            <tbody>
              {d.slots.map((s) => (
                <SlotRow key={s.id} s={s} d={d} o={o} mark={attendance} />
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && (
        <CrewEditor
          d={d}
          gouvernorat={o.gouvernorat_code}
          onClose={() => setEditing(false)}
        />
      )}
      {code && d.unit_id && (
        <StationCodeDialog
          unit={d.unit_id}
          on={d.on_date}
          onClose={() => setCode(false)}
        />
      )}
    </article>
  );
}

function SlotRow({
  s,
  d,
  o,
  mark,
}: {
  s: CrewSlot;
  d: Duty;
  o: ExchangeOverview;
  mark: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const invalidate = useInvalidate();
  const [posting, setPosting] = useState(false);
  const [reason, setReason] = useState("");
  const post = useMutation({
    mutationFn: () => api.postOpenShift(s.id, reason.trim()),
    onSuccess: () => {
      setPosting(false);
      invalidate();
    },
  });
  const att = useMutation({
    mutationFn: (state: "present" | "absent") =>
      api.markAttendance(s.id, state),
    onSuccess: invalidate,
  });
  const a = s.attendance;
  // Read once when the row is shown; the tab reloads every minute.
  const [now] = useState(() => Date.now());
  const started =
    new Date(d.starts_at).getTime() - 3_600_000 <= now &&
    now < new Date(d.ends_at).getTime();
  return (
    <tr>
      <th scope="row">
        {t(`exchange.post.${s.post}`)}
        {s.skill_name && (
          <span className="muted inventory-sub">{s.skill_name}</span>
        )}
      </th>
      <td>
        {s.agent ? (
          <Who name={s.agent.name} matricule={s.agent.matricule} />
        ) : (
          <em className="muted">{t("exchange.vacant")}</em>
        )}
        {s.changed_kind && s.planned_agent && (
          <span className="muted inventory-sub" dir="auto">
            {t(`exchange.changed.${s.changed_kind}`, {
              name: s.planned_agent.name,
            })}
            {s.changed_at && ` · ${fmt.dateTime(s.changed_at)}`}
          </span>
        )}
        {s.live_request && (
          <span className="pill tone-amber">{t("exchange.requestLive")}</span>
        )}
      </td>
      <td dir="ltr">{s.resource_label ?? "—"}</td>
      <td>
        {a ? (
          <span className={`pill tone-${CHECKIN_TONE[a.state]}`}>
            {t(`exchange.checkin.${a.state}`)}
            {a.checked_at && ` · ${fmt.time(a.checked_at)}`}
          </span>
        ) : (
          <span className="muted">—</span>
        )}
        {a?.method && (
          <span className="muted inventory-sub">
            {t(`exchange.method.${a.method}`)}
            {a.by_name &&
              a.method !== "code" &&
              a.method !== "place" &&
              ` · ${a.by_name}`}
          </span>
        )}
      </td>
      <td className="exchange-actions">
        {o.can_post &&
          d.period_status === "approved" &&
          !s.live_request &&
          new Date(d.starts_at).getTime() > now && (
            <button data-feature="schedule_exchange.add"
              type="button"
              className="btn btn--small"
              onClick={() => setPosting(true)}
            >
              {t("exchange.postOpen")}
            </button>
          )}
        {mark &&
          s.agent &&
          started &&
          a?.state !== "present" &&
          a?.state !== "late_in" && (
            <button
              type="button"
              className="btn btn--small"
              disabled={att.isPending}
              onClick={() => att.mutate("present")}
            >
              {t("exchange.markPresent")}
            </button>
          )}
        {mark && s.agent && started && a?.state !== "absent" && (
          <button
            type="button"
            className="btn btn--small btn--ghost"
            disabled={att.isPending}
            onClick={() => att.mutate("absent")}
          >
            {t("exchange.markAbsent")}
          </button>
        )}
        {posting && (
          <InlineDialog
            title={t("exchange.postOpen")}
            onClose={() => setPosting(false)}
          >
            <ReasonField
              label={t("exchange.openReason")}
              value={reason}
              onChange={setReason}
              range={{ min: 0, max: 500 }}
            />
            <button
              type="button"
              className="btn btn--primary"
              disabled={post.isPending}
              onClick={() => post.mutate()}
            >
              {t("exchange.postOpen")}
            </button>
          </InlineDialog>
        )}
        {(post.error ?? att.error) && (
          <p className="alert alert--error" role="alert">
            {t(errorMessageKey(post.error ?? att.error))}
          </p>
        )}
      </td>
    </tr>
  );
}

function CrewEditor({
  d,
  gouvernorat,
  onClose,
}: {
  d: Duty;
  gouvernorat: number;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const invalidate = useInvalidate();
  const id = useId();
  const [rows, setRows] = useState<SlotBody[]>(() =>
    d.slots.map((s) => ({
      post: s.post,
      skill_key: s.skill_key,
      resource_id: s.resource_id,
      agent_id: s.agent?.id ?? null,
    })),
  );
  const agents = useQuery({
    queryKey: exchangeKeys.agents(gouvernorat, d.unit_id),
    queryFn: ({ signal }) => api.exchangeAgents(gouvernorat, d.unit_id, signal),
  });
  const fleet = useQuery({
    queryKey: ["shift-exchange", "vehicles", gouvernorat],
    queryFn: ({ signal }) => api.fleetVehicles(gouvernorat, signal),
    staleTime: 60_000,
  });
  // The vehicles of the duty's station (based there or stationed there), and those already named.
  const vehicles = Array.from(
    new Map([
      ...(fleet.data?.items ?? [])
        .filter(
          (v) =>
            !d.unit_id ||
            v.unit_id === d.unit_id ||
            v.stationed_unit_id === d.unit_id,
        )
        .map((v) => [v.id, v.label] as [string, string]),
      ...d.slots
        .filter((s) => s.resource_id)
        .map(
          (s) =>
            [s.resource_id as string, s.resource_label ?? ""] as [
              string,
              string,
            ],
        ),
    ]).entries(),
  );
  const save = useMutation({
    mutationFn: () => api.saveCrew(d.item_id, rows),
    onSuccess: () => {
      invalidate();
      onClose();
    },
  });
  const set = (i: number, patch: Partial<SlotBody>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  return (
    <InlineDialog title={t("exchange.crew.edit")} onClose={onClose}>
      {d.period_status === "approved" && (
        <p className="muted">{t("exchange.crew.recorded")}</p>
      )}
      {agents.isPending && <Loading />}
      {rows.map((r, i) => (
        <div key={i} className="exchange-editor__row">
          <div className="field">
            <label htmlFor={`${id}-p${i}`}>{t("exchange.crew.post")}</label>
            <select
              id={`${id}-p${i}`}
              value={r.post}
              onChange={(e) => set(i, { post: e.target.value as Post })}
            >
              {POSTS.map((p) => (
                <option key={p} value={p}>
                  {t(`exchange.post.${p}`)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={`${id}-a${i}`}>{t("exchange.crew.agent")}</label>
            <select
              id={`${id}-a${i}`}
              value={r.agent_id ?? ""}
              onChange={(e) => set(i, { agent_id: e.target.value || null })}
            >
              <option value="">{t("exchange.vacant")}</option>
              {(agents.data ?? []).map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} · {a.matricule}
                </option>
              ))}
            </select>
          </div>
          {vehicles.length > 0 && (
            <div className="field">
              <label htmlFor={`${id}-v${i}`}>
                {t("exchange.crew.vehicle")}
              </label>
              <select
                id={`${id}-v${i}`}
                value={r.resource_id ?? ""}
                onChange={(e) =>
                  set(i, { resource_id: e.target.value || null })
                }
              >
                <option value="">—</option>
                {vehicles.map(([vid, label]) => (
                  <option key={vid} value={vid}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
          )}
          <button
            type="button"
            className="btn btn--ghost btn--small"
            onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))}
          >
            {t("exchange.crew.remove")}
          </button>
        </div>
      ))}
      <div className="exchange-editor__foot">
        <button
          type="button"
          className="btn btn--small"
          onClick={() =>
            setRows((rs) => [...rs, { post: "firefighter", agent_id: null }])
          }
        >
          {t("exchange.crew.add")}
        </button>
        <button data-feature="schedule_exchange.crew"
          type="button"
          className="btn btn--primary"
          disabled={save.isPending}
          onClick={() => save.mutate()}
        >
          {t("exchange.save")}
        </button>
      </div>
      {save.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(save.error))}
        </p>
      )}
    </InlineDialog>
  );
}

/** The station's code of the day and its QR, to print and post at the door of the room. */
function StationCodeDialog({
  unit,
  on,
  onClose,
}: {
  unit: string;
  on: string;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const q = useQuery({
    queryKey: exchangeKeys.code(unit, on),
    queryFn: ({ signal }) => api.stationCode(unit, on, signal),
  });
  return (
    <InlineDialog title={t("exchange.code.title")} onClose={onClose}>
      {q.isPending && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {q.data && (
        <div className="exchange-code print-area">
          <p>
            {q.data.unit_name} · {fmt.date(q.data.on_date)}
          </p>
          <img
            src={q.data.qr_svg}
            alt={t("exchange.code.qr")}
            width={180}
            height={180}
          />
          <p className="exchange-code__value" dir="ltr">
            {q.data.code}
          </p>
          <p className="muted">{t("exchange.code.hint")}</p>
          <button
            type="button"
            className="btn btn--small no-print"
            onClick={() => window.print()}
          >
            {t("exchange.code.print")}
          </button>
        </div>
      )}
    </InlineDialog>
  );
}

// ---------------------------------------------------------------- the rules of the gouvernorat

const NUMBERS: readonly [keyof ExchangeRules, number, number][] = [
  ["min_rest_h", 0, 72],
  ["max_swaps_month", 0, 31],
  ["notice_h", 0, 168],
  ["widen_after_min", 0, 1440],
  ["checkin_radius_m", 50, 2000],
  ["late_after_min", 1, 240],
  ["absent_after_min", 5, 720],
];

function RulesSection({ rules }: { rules: ExchangeRulesOut }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const id = useId();
  const invalidate = useInvalidate();
  const [draft, setDraft] = useState<ExchangeRules>(rules);
  const save = useMutation({
    mutationFn: () => api.saveExchangeRules(rules.gouvernorat_code, draft),
    onSuccess: invalidate,
  });
  const edit = rules.can_edit;
  return (
    <section className="card" aria-labelledby="exchange-rules">
      <h2 id="exchange-rules">
        {t("exchange.rules.title")}{" "}
        {rules.simulated && <SimTag label={t("exchange.simRules")} />}
      </h2>
      <div className="exchange-rules">
        <div className="field">
          <label htmlFor={`${id}-approval`}>
            {t("exchange.rules.approval")}
          </label>
          <select
            id={`${id}-approval`}
            value={draft.approval}
            disabled={!edit}
            onChange={(e) =>
              setDraft({
                ...draft,
                approval: e.target.value as ExchangeRules["approval"],
              })
            }
          >
            <option value="room_chief">{t("exchange.rules.room_chief")}</option>
            <option value="auto">{t("exchange.rules.auto")}</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor={`${id}-method`}>
            {t("exchange.rules.checkin_method")}
          </label>
          <select
            id={`${id}-method`}
            value={draft.checkin_method}
            disabled={!edit}
            onChange={(e) =>
              setDraft({
                ...draft,
                checkin_method: e.target
                  .value as ExchangeRules["checkin_method"],
              })
            }
          >
            {(["code_or_place", "code", "place"] as const).map((m) => (
              <option key={m} value={m}>
                {t(`exchange.rules.method.${m}`)}
              </option>
            ))}
          </select>
        </div>
        {NUMBERS.map(([k, min, max]) => (
          <div key={k} className="field">
            <label htmlFor={`${id}-${k}`}>{t(`exchange.rules.${k}`)}</label>
            <input
              id={`${id}-${k}`}
              type="number"
              dir="ltr"
              min={min}
              max={max}
              disabled={!edit}
              value={draft[k] as number}
              onChange={(e) =>
                setDraft({ ...draft, [k]: Number(e.target.value) })
              }
            />
          </div>
        ))}
        <label className="check">
          <input
            type="checkbox"
            checked={draft.volunteers_fill}
            disabled={!edit}
            onChange={(e) =>
              setDraft({ ...draft, volunteers_fill: e.target.checked })
            }
          />{" "}
          {t("exchange.rules.volunteers_fill")}
        </label>
      </div>
      {rules.updated_at && (
        <p className="muted">
          {t("exchange.rules.updated", {
            name: rules.updated_by_name ?? "—",
            at: fmt.dateTime(rules.updated_at),
          })}
        </p>
      )}
      {edit && (
        <button
          type="button"
          className="btn btn--primary"
          disabled={save.isPending}
          onClick={() => save.mutate()}
        >
          {t("exchange.save")}
        </button>
      )}
      {save.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(save.error))}
        </p>
      )}
    </section>
  );
}

// ---------------------------------------------------------------- counts by station (never a ranking of agents)

function StatsSection({
  gouvernorat,
  on,
}: {
  gouvernorat: number;
  on: string;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const month = `${on.slice(0, 7)}-01`;
  const q = useQuery({
    queryKey: exchangeKeys.stats(gouvernorat, month),
    queryFn: ({ signal }) => api.exchangeStats(gouvernorat, month, signal),
  });
  return (
    <section className="card" aria-labelledby="exchange-stats">
      <h2 id="exchange-stats">{t("exchange.stats.title")}</h2>
      <p className="muted">{t("exchange.stats.intro")}</p>
      {q.isPending && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {q.data && q.data.rows.length === 0 && (
        <p className="muted">{t("exchange.stats.empty")}</p>
      )}
      {q.data && q.data.rows.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("exchange.stats.unit")}</th>
                <th scope="col">{t("exchange.stats.confirmed")}</th>
                <th scope="col">{t("exchange.stats.late")}</th>
                <th scope="col">{t("exchange.stats.swaps")}</th>
                <th scope="col">{t("exchange.stats.open")}</th>
                <th scope="col">{t("exchange.stats.fill")}</th>
              </tr>
            </thead>
            <tbody>
              {q.data.rows.map((r) => (
                <tr key={r.unit_id ?? "none"}>
                  <th scope="row" dir="auto">
                    {r.unit_name ?? "—"}
                  </th>
                  <td className="num">
                    {fmt.number(r.confirmed)} / {fmt.number(r.posts_due)}
                  </td>
                  <td className="num">{fmt.number(r.late)}</td>
                  <td className="num">{fmt.number(r.swaps)}</td>
                  <td className="num">{fmt.number(r.open_shifts)}</td>
                  <td className="num">
                    {r.filled_minutes_avg === null
                      ? "—"
                      : fmt.number(r.filled_minutes_avg)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

// ---------------------------------------------------------------- who was on the vehicle (the fleet's log)

/** «من كان على الوسيلة يوم كذا»: the planned crew and the actual one, the attendance, the shifts of the staff app and
 * the missions of a vehicle on a day. Every look is logged (personal data read on purpose). */
export function CrewLogPanel({
  vehicles,
}: {
  vehicles: { id: string; label: string }[];
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const id = useId();
  const [vehicle, setVehicle] = useState("");
  const [day, setDay] = useState("");
  const [asked, setAsked] = useState<{ on: string; resource: string } | null>(
    null,
  );
  const q = useQuery({
    queryKey: exchangeKeys.log(asked?.on ?? "", asked?.resource ?? null, null),
    queryFn: ({ signal }) =>
      asked
        ? api.crewLog(
            { on: asked.on, resource: asked.resource, agent: null },
            signal,
          )
        : Promise.reject(new Error("idle")),
    enabled: asked !== null,
    staleTime: Infinity,
  });
  return (
    <section
      className="card"
      aria-labelledby={`${id}-title`}
      data-testid="crew-log"
    >
      <h2 id={`${id}-title`}>{t("exchange.log.title")}</h2>
      <p className="muted">{t("exchange.log.intro")}</p>
      <div className="exchange-log__form">
        <div className="field">
          <label htmlFor={`${id}-v`}>{t("exchange.crew.vehicle")}</label>
          <select
            id={`${id}-v`}
            value={vehicle}
            onChange={(e) => setVehicle(e.target.value)}
          >
            <option value="">—</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={`${id}-d`}>{t("exchange.log.day")}</label>
          <input
            id={`${id}-d`}
            type="date"
            value={day}
            onChange={(e) => setDay(e.target.value)}
          />
        </div>
        <button
          type="button"
          className="btn btn--primary"
          disabled={!vehicle || !day}
          onClick={() => setAsked({ on: day, resource: vehicle })}
        >
          {t("exchange.log.show")}
        </button>
      </div>
      {q.isFetching && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {q.data && (
        <div className="exchange-log">
          <p className="muted">{t("exchange.log.logged")}</p>
          {q.data.duties.length === 0 && q.data.shifts.length === 0 && (
            <p className="muted">{t("exchange.log.nothing")}</p>
          )}
          {q.data.duties.map((d) => (
            <div key={d.item_id}>
              <h3 dir="auto">
                {d.title} <Hours start={d.starts_at} end={d.ends_at} />
              </h3>
              <ul>
                {d.slots.map((s) => (
                  <li key={s.id}>
                    <strong>{t(`exchange.post.${s.post}`)}</strong>:{" "}
                    {s.agent ? (
                      <Who name={s.agent.name} matricule={s.agent.matricule} />
                    ) : (
                      "—"
                    )}
                    {s.changed_kind && s.planned_agent && (
                      <span className="muted">
                        {" "}
                        (
                        {t(`exchange.changed.${s.changed_kind}`, {
                          name: s.planned_agent.name,
                        })}
                        )
                      </span>
                    )}
                    {s.attendance && (
                      <span
                        className={`pill tone-${CHECKIN_TONE[s.attendance.state]}`}
                      >
                        {t(`exchange.checkin.${s.attendance.state}`)}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))}
          {q.data.shifts.length > 0 && (
            <>
              <h3>{t("exchange.log.shifts")}</h3>
              <ul>
                {q.data.shifts.map((s) => (
                  <li key={s.started_at}>
                    {fmt.dateTime(s.started_at)} →{" "}
                    {s.ended_at ? fmt.dateTime(s.ended_at) : "…"} ·{" "}
                    {s.leader_name ?? "—"}
                    {s.crew.length > 0 && ` · ${s.crew.join("، ")}`}
                  </li>
                ))}
              </ul>
            </>
          )}
          {q.data.missions.length > 0 && (
            <>
              <h3>{t("exchange.log.missions")}</h3>
              <ul>
                {q.data.missions.map((m) => (
                  <li key={m.assignment_id}>
                    {fmt.time(m.created_at)} ·{" "}
                    {m.reference ?? m.category ?? "—"}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </section>
  );
}
