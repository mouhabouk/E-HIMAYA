import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { oneSheet } from "../lib/exports";
import { useCan } from "../lib/features";
import { useDebounced, useFormat } from "../lib/hooks";
import {
  CHANNEL_TONE,
  DELIVERY_TONE,
  liaisonKeys,
  type Delivery,
  type ExchangeFilter,
  type Inbound,
  type InboundState,
} from "../lib/liaison";
import { canManageIncidents } from "../lib/roles";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { Icon, Pill } from "./Icon";

const STATES: readonly InboundState[] = [
  "new",
  "created",
  "linked",
  "declined",
];
const STATE_TONE: Record<InboundState, "amber" | "green" | "teal" | "slate"> = {
  new: "amber",
  created: "green",
  linked: "teal",
  declined: "slate",
};

/**
 * The inbox of the automatic link (OS20-1): what a body's system offers (an incident, a request for support) waits here
 * and nothing enters without a person: create a report with the body as its source, link it to the open report nearby
 * that the platform suggests (1 km, the last hour), or decline it with a reason. The answer goes back to the body.
 */
export function Inbox() {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const base = useId();
  const canDecide = useCan(
    "liaison.inbox_decide",
    canManageIncidents(user?.identity.roles ?? []),
  );
  const [state, setState] = useState<InboundState | "">("new");
  const [query, setQuery] = useState("");
  const [trying, setTrying] = useState(false);
  const q = useDebounced(query, 250);
  const list = useQuery({
    queryKey: liaisonKeys.inbox(state, q),
    queryFn: ({ signal }) => api.liaisonInbox(state, q, signal),
    refetchInterval: 15_000,
  });
  const rows = list.data ?? [];
  return (
    <>
      <div className="liaison-filters">
        <select
          aria-label={t("liaison.inbox.state")}
          value={state}
          onChange={(e) => setState(e.target.value as InboundState | "")}
        >
          <option value="">{t("liaison.inbox.allStates")}</option>
          {STATES.map((s) => (
            <option key={s} value={s}>
              {t(`liaison.inbox.states.${s}`)}
            </option>
          ))}
        </select>
        <input
          id={`${base}-q`}
          type="search"
          aria-label={t("liaison.inbox.search")}
          placeholder={t("liaison.inbox.search")}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {canDecide && !trying && (
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => setTrying(true)}
          >
            <Icon name="science" size={18} /> {t("liaison.inbox.sim")}
          </button>
        )}
        <ExportButtons
          label={t("liaison.tab.inbox")}
          disabled={rows.length === 0}
          table={() =>
            oneSheet(
              "liaison-inbox",
              t("liaison.tab.inbox"),
              [
                t("liaison.inbox.col.received"),
                t("liaison.inbox.col.body"),
                t("liaison.inbox.col.to"),
                t("liaison.inbox.col.kind"),
                t("liaison.inbox.col.title"),
                t("liaison.inbox.col.state"),
                t("liaison.inbox.col.by"),
                t("liaison.inbox.col.reason"),
              ],
              rows.map((r) => [
                fmt.dateTime(r.received_at),
                r.body_name,
                r.to_body_name ?? t("liaison.inbox.room"),
                t(`liaison.inbox.kind.${r.kind}`),
                `${r.simulated ? "[SIM] " : ""}${r.title}`,
                r.to_body_id
                  ? t(`liaison.inbox.answer.${r.answer_state ?? "pending"}`)
                  : t(`liaison.inbox.states.${r.state}`),
                r.decided_by_name,
                r.decline_reason,
              ]),
            )
          }
        />
      </div>
      <p className="muted">{t("liaison.inbox.rule")}</p>
      {trying && <SimOfferForm onClose={() => setTrying(false)} />}
      {list.isLoading && <Loading />}
      {list.isError && (
        <ErrorBox error={list.error} onRetry={() => void list.refetch()} />
      )}
      {list.data && rows.length === 0 && (
        <p className="muted">{t("liaison.inbox.empty")}</p>
      )}
      <ul className="liaison-inbox">
        {rows.map((r) => (
          <InboundCard key={r.id} item={r} canDecide={canDecide} />
        ))}
      </ul>
    </>
  );
}

function InboundCard({
  item,
  canDecide,
}: {
  item: Inbound;
  canDecide: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const base = useId();
  const [mode, setMode] = useState<"link" | "decline" | null>(null);
  const [incidentId, setIncidentId] = useState(item.nearby_incident_id ?? "");
  const [reason, setReason] = useState("");
  const done = () => {
    setMode(null);
    void qc.invalidateQueries({ queryKey: liaisonKeys.all });
  };
  const create = useMutation({
    mutationFn: () => api.liaisonInboxCreate(item.id, null),
    onSuccess: done,
  });
  const link = useMutation({
    mutationFn: (id: string) => api.liaisonInboxLink(item.id, id),
    onSuccess: done,
  });
  const decline = useMutation({
    mutationFn: () => api.liaisonInboxDecline(item.id, reason.trim()),
    onSuccess: done,
  });
  const open = item.state === "new" && canDecide;
  // «ء-حماية شريك» (0172): a request between two bodies; the asked body answers it, the room follows it and may
  // open a report from it, never decline it in that body's place.
  const between = Boolean(item.to_body_id);
  const error = create.error ?? link.error ?? decline.error;
  return (
    <li className={`card liaison-inbound liaison-inbound--${item.state}`}>
      <header className="liaison-inbound__head">
        <Pill tone={STATE_TONE[item.state]}>
          {t(`liaison.inbox.states.${item.state}`)}
        </Pill>
        <Pill tone={item.kind === "handover" ? "teal" : item.kind === "support" ? "purple" : "red"}>
          {item.kind === "handover"
            ? t(`liaison.handover.what.${item.handover_what ?? "other"}`)
            : t(`liaison.inbox.kind.${item.kind}`)}
        </Pill>
        <strong dir="auto">{item.title}</strong>
        {item.simulated && <span className="tag tag--sim">[SIM]</span>}
      </header>
      <p className="muted">
        <Pill tone={CHANNEL_TONE[item.channel]}>{item.body_name}</Pill>
        {between && (
          <>
            {" → "}
            <Pill tone="navy">{item.to_body_name}</Pill>
          </>
        )}{" "}
        · <span className="mono">{fmt.dateTime(item.received_at)}</span>
        {item.their_ref && (
          <>
            {" · "}
            <span className="mono" dir="ltr">
              {item.their_ref}
            </span>
          </>
        )}
        {item.address && ` · ${item.address}`}
      </p>
      {item.description && <p dir="auto">{item.description}</p>}
      {between && (
        <div className="liaison-inbound__between">
          <p>
            <Pill tone={item.answer_state === "declined" ? "slate" : "teal"}>
              {t(`liaison.inbox.answer.${item.answer_state ?? "pending"}`)}
            </Pill>{" "}
            {item.from_name && `${item.from_name} · `}
            {item.answered_by_name && `${item.answered_by_name} · `}
            {item.answer_means}
            {item.answer_reason && ` · ${item.answer_reason}`}
          </p>
          {(item.messages ?? []).map((m) => (
            <p key={m.id} className="muted" dir="auto">
              {m.by_name ? `${m.by_name}: ` : ""}
              {m.text}
            </p>
          ))}
        </div>
      )}
      {item.state === "new" && item.nearby_incident_id && (
        <p className="liaison-inbound__nearby">
          <Icon name="warning" size={16} />{" "}
          {t("liaison.inbox.nearby", {
            title: item.nearby_title ?? "—",
            m: item.nearby_distance_m ?? 0,
          })}
        </p>
      )}
      {item.state !== "new" && (
        <p className="muted">
          {t("liaison.inbox.decided", {
            name: item.decided_by_name ?? "—",
            date: item.decided_at ? fmt.dateTime(item.decided_at) : "—",
          })}
          {item.decline_reason && ` · ${item.decline_reason}`}{" "}
          {item.incident_id && (
            <Link to={`/incidents/${item.incident_id}`}>
              {t("liaison.inbox.openReport")}
            </Link>
          )}
          {!item.incident_id && item.report_id && (
            <Link to={`/reports/${item.report_id}`}>
              {t("liaison.inbox.openReport")}
            </Link>
          )}
        </p>
      )}
      {open && mode === null && (
        <div className="actions">
          <button
            type="button"
            className="btn btn--small btn--primary"
            disabled={create.isPending}
            onClick={() => create.mutate()}
          >
            {t("liaison.inbox.create")}
          </button>
          <button
            type="button"
            className="btn btn--small"
            onClick={() => setMode("link")}
          >
            {t("liaison.inbox.link")}
          </button>
          {!between && (
            <button
              type="button"
              className="btn btn--small btn--ghost"
              onClick={() => setMode("decline")}
            >
              {t("liaison.inbox.decline")}
            </button>
          )}
        </div>
      )}
      {open && mode === "link" && (
        <form
          className="liaison-inbound__form"
          onSubmit={(e) => {
            e.preventDefault();
            if (incidentId.trim()) link.mutate(incidentId.trim());
          }}
        >
          <label htmlFor={`${base}-incident`}>
            {t("liaison.inbox.incident")}
          </label>
          <input
            id={`${base}-incident`}
            dir="ltr"
            required
            value={incidentId}
            onChange={(e) => setIncidentId(e.target.value)}
          />
          <button
            type="submit"
            className="btn btn--small btn--primary"
            disabled={link.isPending}
          >
            {t("liaison.inbox.link")}
          </button>
          <button
            type="button"
            className="btn btn--small btn--ghost"
            onClick={() => setMode(null)}
          >
            {t("common.cancel")}
          </button>
        </form>
      )}
      {open && mode === "decline" && (
        <form
          className="liaison-inbound__form"
          onSubmit={(e) => {
            e.preventDefault();
            decline.mutate();
          }}
        >
          <label htmlFor={`${base}-reason`}>{t("liaison.inbox.reason")}</label>
          <input
            id={`${base}-reason`}
            required
            minLength={3}
            maxLength={300}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <button
            type="submit"
            className="btn btn--small btn--danger"
            disabled={reason.trim().length < 3 || decline.isPending}
          >
            {t("liaison.inbox.decline")}
          </button>
          <button
            type="button"
            className="btn btn--small btn--ghost"
            onClick={() => setMode(null)}
          >
            {t("common.cancel")}
          </button>
        </form>
      )}
      {error && <ErrorBox error={error} />}
    </li>
  );
}

/** [SIM] An offer from a body on the trial channel, as its system would send it: to try the inbox. */
function SimOfferForm({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const base = useId();
  const bodies = useQuery({
    queryKey: liaisonKeys.bodies({ gouvernorat: null, category: "", q: "" }),
    queryFn: ({ signal }) =>
      api.liaisonBodies({ gouvernorat: null, category: "", q: "" }, signal),
  });
  const trial = (bodies.data ?? []).filter((b) => b.channel === "trial");
  const [bodyId, setBodyId] = useState("");
  const [kind, setKind] = useState<"incident" | "support">("incident");
  const [title, setTitle] = useState("");
  const send = useMutation({
    mutationFn: () =>
      api.liaisonInboxSim({
        body_id: bodyId || trial[0]?.id || "",
        kind,
        title: `[SIM] ${title.trim()}`,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: liaisonKeys.all });
      onClose();
    },
  });
  return (
    <form
      className="card liaison-inbound__form"
      onSubmit={(e) => {
        e.preventDefault();
        send.mutate();
      }}
    >
      <span className="tag tag--sim">[SIM]</span>
      {bodies.data && trial.length === 0 ? (
        <p className="muted">{t("liaison.inbox.noTrial")}</p>
      ) : (
        <>
          <label htmlFor={`${base}-body`}>{t("liaison.inbox.col.body")}</label>
          <select
            id={`${base}-body`}
            value={bodyId}
            onChange={(e) => setBodyId(e.target.value)}
          >
            {trial.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
          <label htmlFor={`${base}-kind`}>{t("liaison.inbox.col.kind")}</label>
          <select
            id={`${base}-kind`}
            value={kind}
            onChange={(e) => setKind(e.target.value as "incident" | "support")}
          >
            <option value="incident">{t("liaison.inbox.kind.incident")}</option>
            <option value="support">{t("liaison.inbox.kind.support")}</option>
          </select>
          <label htmlFor={`${base}-title`}>
            {t("liaison.inbox.col.title")}
          </label>
          <input
            id={`${base}-title`}
            required
            minLength={2}
            maxLength={180}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
          <button
            type="submit"
            className="btn btn--small btn--primary"
            disabled={title.trim().length < 2 || send.isPending}
          >
            {t("liaison.inbox.simSend")}
          </button>
        </>
      )}
      <button
        type="button"
        className="btn btn--small btn--ghost"
        onClick={onClose}
      >
        {t("common.cancel")}
      </button>
      {send.isError && <ErrorBox error={send.error} />}
    </form>
  );
}

// ---------------------------------------------------------------- the exchange log

const DELIVERIES: readonly Delivery[] = [
  "pending",
  "received",
  "accepted",
  "refused",
  "stale",
];

/**
 * Every message sent or received with the bodies' systems, refused ones included (a wrong signature, an unknown key,
 * an old clock): the time, the body, the event, the report, the delivery, the signature and the attempts. Read-only.
 */
export function ExchangeLog() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const base = useId();
  const [filter, setFilter] = useState<ExchangeFilter>({
    direction: "",
    delivery: "",
    days: 1,
  });
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const list = useQuery({
    queryKey: liaisonKeys.exchange(filter),
    queryFn: ({ signal }) => api.liaisonExchange(filter, signal),
    refetchInterval: 15_000,
  });
  const q = query.trim().toLowerCase();
  const rows = useMemo(
    () =>
      (list.data ?? []).filter(
        (r) =>
          !q ||
          [r.body_name, r.event, r.incident_title, r.error, r.by_name].some(
            (v) => v?.toLowerCase().includes(q),
          ),
      ),
    [list.data, q],
  );
  const detail = useQuery({
    queryKey: liaisonKeys.exchangeDetail(open ?? ""),
    queryFn: ({ signal }) => api.liaisonExchangeDetail(open ?? "", signal),
    enabled: open !== null,
  });
  const head = [
    t("liaison.exchange.col.at"),
    t("liaison.exchange.col.direction"),
    t("liaison.exchange.col.body"),
    t("liaison.exchange.col.event"),
    t("liaison.exchange.col.report"),
    t("liaison.exchange.col.delivery"),
    t("liaison.exchange.col.signature"),
    t("liaison.exchange.col.attempts"),
    t("liaison.exchange.col.error"),
  ];
  return (
    <>
      <div className="liaison-filters">
        <select
          aria-label={t("liaison.exchange.col.direction")}
          value={filter.direction}
          onChange={(e) =>
            setFilter({
              ...filter,
              direction: e.target.value as ExchangeFilter["direction"],
            })
          }
        >
          <option value="">{t("liaison.exchange.allDirections")}</option>
          <option value="out">{t("liaison.exchange.out")}</option>
          <option value="in">{t("liaison.exchange.in")}</option>
        </select>
        <select
          aria-label={t("liaison.exchange.col.delivery")}
          value={filter.delivery}
          onChange={(e) =>
            setFilter({ ...filter, delivery: e.target.value as Delivery | "" })
          }
        >
          <option value="">{t("liaison.exchange.allDeliveries")}</option>
          {DELIVERIES.map((d) => (
            <option key={d} value={d}>
              {t(`liaison.exchange.delivery.${d}`)}
            </option>
          ))}
        </select>
        <select
          aria-label={t("liaison.exchange.days")}
          value={filter.days}
          onChange={(e) =>
            setFilter({ ...filter, days: Number(e.target.value) })
          }
        >
          {[1, 7, 30, 90].map((d) => (
            <option key={d} value={d}>
              {t("liaison.exchange.lastDays", { n: d })}
            </option>
          ))}
        </select>
        <input
          id={`${base}-q`}
          type="search"
          aria-label={t("liaison.exchange.search")}
          placeholder={t("liaison.exchange.search")}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <ExportButtons
          label={t("liaison.tab.exchange")}
          disabled={rows.length === 0}
          table={() =>
            oneSheet(
              "liaison-exchange",
              t("liaison.tab.exchange"),
              head,
              rows.map((r) => [
                fmt.dateTime(r.at),
                t(`liaison.exchange.${r.direction}`),
                r.body_name,
                `${r.simulated ? "[SIM] " : ""}${r.event}`,
                r.incident_title,
                t(`liaison.exchange.delivery.${r.delivery}`),
                r.signature_ok === null ? "—" : r.signature_ok ? "✓" : "✗",
                r.attempts,
                r.error,
              ]),
            )
          }
        />
      </div>
      <p className="muted">{t("liaison.exchange.rule")}</p>
      {list.isLoading && <Loading />}
      {list.isError && (
        <ErrorBox error={list.error} onRetry={() => void list.refetch()} />
      )}
      {list.data && rows.length === 0 && (
        <p className="muted">{t("liaison.exchange.empty")}</p>
      )}
      {rows.length > 0 && (
        <div className="table-scroll">
          <table className="table liaison-exchange">
            <thead>
              <tr>
                {head.map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="mono">{fmt.dateTime(r.at)}</td>
                  <td>
                    <Icon
                      name={
                        r.direction === "out" ? "chevronLeft" : "chevronRight"
                      }
                      size={14}
                    />{" "}
                    {t(`liaison.exchange.${r.direction}`)}
                  </td>
                  <td dir="auto">{r.body_name ?? "—"}</td>
                  <td className="mono" dir="ltr">
                    <button
                      type="button"
                      className="btn btn--small btn--ghost"
                      onClick={() => setOpen(r.id)}
                    >
                      {r.event}
                    </button>
                    {r.simulated && <span className="tag tag--sim">[SIM]</span>}
                  </td>
                  <td dir="auto">
                    {r.incident_id ? (
                      <Link to={`/incidents/${r.incident_id}`}>
                        {r.incident_title ?? "—"}
                      </Link>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td>
                    <Pill tone={DELIVERY_TONE[r.delivery]}>
                      {t(`liaison.exchange.delivery.${r.delivery}`)}
                    </Pill>
                  </td>
                  <td>
                    {r.signature_ok === null
                      ? "—"
                      : r.signature_ok
                        ? t("liaison.exchange.signed")
                        : t("liaison.exchange.unsigned")}
                  </td>
                  <td className="mono">{r.attempts}</td>
                  <td className="mono" dir="ltr">
                    {r.error ?? ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {open && (
        <div
          className="card liaison-exchange__detail"
          role="region"
          aria-label={t("liaison.exchange.detail")}
        >
          <div className="actions">
            <strong>{t("liaison.exchange.detail")}</strong>
            <button
              type="button"
              className="btn btn--small btn--ghost"
              onClick={() => setOpen(null)}
            >
              {t("common.close")}
            </button>
          </div>
          {detail.isLoading && <Loading />}
          {detail.isError && <ErrorBox error={detail.error} />}
          {detail.data && (
            <>
              <p className="muted mono" dir="ltr">
                Idempotency-Key: {detail.data.idempotency_key}
              </p>
              <pre dir="ltr">
                {JSON.stringify(detail.data.payload, null, 2)}
              </pre>
            </>
          )}
        </div>
      )}
    </>
  );
}
