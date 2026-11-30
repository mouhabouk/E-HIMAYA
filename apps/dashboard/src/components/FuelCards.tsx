// covers: the Agilis cards (Yamen 2026-11-30): the directorate's main card loaded at the start of the year and the card
// of each vehicle fed from it as needed, whatever the vehicle's fuel. For a month or a year: what remains on the main
// card, each vehicle's card balance with its top-ups and its refuels (the used vouchers, in dinars and litres), its
// interventions and its km (the tracker's, Traccar, beside the written), and the months of the year. A movement typed
// by mistake is cancelled with its reason, never deleted. The screen reads the API's numbers and computes nothing.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { Kpi, matches, MutationError, SearchField, vehicleName } from "./FleetUpkeep";
import { MonthColumns } from "./MonthColumns";
import { InlineDialog } from "./Phase9Bits";
import { Stepper } from "./Stepper";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import { CARD_TONE, isoDay, upkeepKeys, useFuelTypes, type CardMove, type CardPeriod, type CardRow, type CardTopupBody } from "../lib/fleetUpkeep";
import { useFormat } from "../lib/hooks";

const ALL = ["tracking"] as const;
const WRITERS = ["sysadmin", "maintenance_officer", "ops_manager"];

function years(): number[] {
  const y = Number(isoDay().slice(0, 4));
  return [y, y - 1, y - 2];
}

function useDinars() {
  const fmt = useFormat();
  return (n: number | null | undefined) => (n === null || n === undefined ? "—" : fmt.dinars(Math.round(n * 1000)));
}

export function FuelCardsView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t, i18n } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const roles = user?.identity.roles ?? [];
  const writer = WRITERS.some((r) => roles.includes(r));
  const canLoad = useCan("tracking.card_load", writer);
  const canTopup = useCan("tracking.card_topup", writer);
  const canCancel = useCan("tracking.card_cancel", writer);
  const needsGov = (user?.identity.national ?? false) && gouvernorat === null;
  const today = isoDay();
  const [period, setPeriod] = useState<CardPeriod>({ year: Number(today.slice(0, 4)), month: Number(today.slice(5, 7)) });
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [feeding, setFeeding] = useState<CardRow | null>(null);
  const ids = useId();
  const fmt = useFormat();
  const d = useDinars();
  const { nameOf: fuelName } = useFuelTypes();
  const q = useQuery({
    queryKey: upkeepKeys.cards(period, gouvernorat),
    enabled: !needsGov,
    queryFn: ({ signal }) => api.fuelCards(period, gouvernorat, signal),
  });
  if (needsGov) return <p className="card ops-empty">{t("fuelCards.pickGouvernorat")}</p>;
  const b = q.data;
  const monthName = new Intl.DateTimeFormat(i18n.language, { month: "long", timeZone: "UTC" });
  const shortMonth = new Intl.DateTimeFormat(i18n.language, { month: "short", timeZone: "UTC" });
  const thisYear = Number(today.slice(0, 4));
  const lastMonth = period.year === thisYear ? Number(today.slice(5, 7)) : 12;
  const rows = (b?.rows ?? []).filter((r) => matches(r, search));
  return (
    <div className="upkeep-view">
      <p className="muted">{t("fuelCards.intro")}</p>
      <div className="filters__row">
        <div className="field">
          <label htmlFor={`${ids}-year`}>{t("fuelCards.year")}</label>
          <select
            id={`${ids}-year`}
            value={period.year}
            onChange={(e) => {
              const year = Number(e.target.value);
              setPeriod({ year, month: period.month && year === thisYear && period.month > lastMonth ? lastMonth : period.month });
            }}
          >
            {years().map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={`${ids}-month`}>{t("fuelCards.month")}</label>
          <select id={`${ids}-month`} value={period.month ?? ""} onChange={(e) => setPeriod({ ...period, month: e.target.value ? Number(e.target.value) : null })}>
            <option value="">{t("fuelCards.wholeYear")}</option>
            {Array.from({ length: lastMonth }, (_, i) => i + 1).map((m) => (
              <option key={m} value={m}>
                {monthName.format(new Date(Date.UTC(2000, m - 1, 1)))}
              </option>
            ))}
          </select>
        </div>
        <SearchField value={search} onChange={setSearch} />
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {b && (
        <>
          <section className="card" aria-labelledby={`${ids}-main`}>
            <div className="card__head">
              <h2 id={`${ids}-main`}>{t("fuelCards.main.title")}</h2>
              {canLoad && (
                <button type="button" className="btn btn--primary" data-feature="tracking.card_load" onClick={() => setLoading(true)}>
                  {t("fuelCards.main.load")}
                </button>
              )}
            </div>
            <div className="kpis kpis--money">
              <Kpi value={d(b.main.opening)} label={t("fuelCards.main.opening")} />
              <Kpi value={d(b.main.loads)} label={t("fuelCards.main.loads")} />
              <Kpi value={d(b.main.topups)} label={t("fuelCards.main.topups")} />
              <Kpi value={d(b.main.returns)} label={t("fuelCards.main.returns")} />
              <Kpi value={d(b.main.closing)} label={t("fuelCards.main.closing")} tone={b.main.closing < 0 ? "red" : "green"} />
            </div>
            <div className="kpis kpis--money">
              <Kpi value={d(b.spent)} label={t("fuelCards.total.spent", { litres: fmt.number(b.litres) })} />
              <Kpi value={d(b.cards_balance)} label={t("fuelCards.total.cards")} tone={b.cards_balance < 0 ? "red" : undefined} />
              <Kpi value={fmt.number(b.interventions)} label={t("fuelCards.total.interventions")} />
              <Kpi value={fmt.number(b.km_gps)} label={t("fuelCards.total.kmGps")} />
              <Kpi value={fmt.number(b.km_written)} label={t("fuelCards.total.kmWritten")} />
            </div>
            <p className="muted">{t("fuelCards.main.rule")}</p>
          </section>

          {b.months.length > 0 && (
            <section className="card" aria-labelledby={`${ids}-months`}>
              <div className="card__head">
                <h2 id={`${ids}-months`}>{t("fuelCards.months.title", { year: period.year })}</h2>
              </div>
              <MonthColumns
                caption={t("fuelCards.months.chart")}
                series={[
                  { key: "topups", label: t("fuelCards.main.topups"), tone: "sky" },
                  { key: "spent", label: t("fuelCards.col.spent"), tone: "amber" },
                ]}
                groups={b.months.map((m) => ({ key: m.month, label: shortMonth.format(new Date(`${m.month}T00:00:00Z`)), values: [m.topups, m.spent] }))}
                emptyText={t("upkeep.empty")}
              />
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("fuelCards.month")}</th>
                      <th scope="col">{t("fuelCards.main.loads")}</th>
                      <th scope="col">{t("fuelCards.main.topups")}</th>
                      <th scope="col">{t("fuelCards.main.returns")}</th>
                      <th scope="col">{t("fuelCards.col.spent")}</th>
                      <th scope="col">{t("fuelCards.col.litres")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {b.months.map((m) => (
                      <tr key={m.month}>
                        <th scope="row">{monthName.format(new Date(`${m.month}T00:00:00Z`))}</th>
                        <td>{d(m.loads)}</td>
                        <td>{d(m.topups)}</td>
                        <td>{d(m.returns)}</td>
                        <td>{d(m.spent)}</td>
                        <td>{fmt.number(m.litres)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          <section className="card" aria-labelledby={`${ids}-cards`}>
            <div className="card__head">
              <h2 id={`${ids}-cards`}>{t("fuelCards.cards.title", { n: rows.length })}</h2>
              <ExportButtons label={t("upkeep.export")} file={(format) => api.exportFuelCards(period, gouvernorat, format)} />
            </div>
            <p className="muted">{t("fuelCards.cards.rule", { low: d(b.low_dt) })}</p>
            {rows.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
            {rows.length > 0 && (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("upkeep.vehicle")}</th>
                      <th scope="col">{t("fuelCards.col.opening")}</th>
                      <th scope="col">{t("fuelCards.col.topups")}</th>
                      <th scope="col">{t("fuelCards.col.spent")}</th>
                      <th scope="col">{t("fuelCards.col.closing")}</th>
                      <th scope="col">{t("fuelCards.col.interventions")}</th>
                      <th scope="col">{t("fuelCards.col.kmGps")}</th>
                      <th scope="col">{t("fuelCards.col.kmWritten")}</th>
                      {canTopup && (
                        <th scope="col">
                          <span className="sr-only">{t("fuelCards.actions")}</span>
                        </th>
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.id}>
                        <th scope="row" dir="auto">
                          {vehicleName(r)}
                          <span className="muted inventory-sub">
                            {r.unit_name} · {fuelName(r.fuel_type)}
                          </span>
                        </th>
                        <td>{r.followed ? d(r.opening) : "—"}</td>
                        <td>
                          {d(r.topups)}
                          {r.returns > 0 && <span className="muted inventory-sub">{t("fuelCards.col.returned", { n: d(r.returns) })}</span>}
                        </td>
                        <td>
                          {d(r.spent)}
                          <span className="muted inventory-sub">{t("fuelCards.col.refuels", { litres: fmt.number(r.litres), n: r.refuels })}</span>
                        </td>
                        <td>
                          <strong>{r.followed || r.spent > 0 ? d(r.closing) : "—"}</strong>
                          {(r.followed || r.spent > 0) && r.state !== "ok" && (
                            <span className={`pill tone-${CARD_TONE[r.state]}`}>{t(`fuelCards.state.${r.state}`)}</span>
                          )}
                          {!r.followed && r.spent === 0 && <span className="muted inventory-sub">{t("fuelCards.col.notFollowed")}</span>}
                        </td>
                        <td>{fmt.number(r.interventions)}</td>
                        <td>{r.km_gps !== null ? fmt.number(r.km_gps) : <span className="muted">{r.tracked ? "—" : t("fuelCards.col.noTracker")}</span>}</td>
                        <td>{r.km_written !== null ? fmt.number(r.km_written) : "—"}</td>
                        {canTopup && (
                          <td>
                            <button type="button" className="btn btn--ghost btn--small" data-feature="tracking.card_topup" onClick={() => setFeeding(r)}>
                              {t("fuelCards.topup.open")}
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <Movements period={period} gouvernorat={gouvernorat} canCancel={canCancel} />
          {loading && <LoadDialog gouvernorat={gouvernorat} onClose={() => setLoading(false)} />}
          {feeding && <TopupDialog row={feeding} onClose={() => setFeeding(null)} />}
        </>
      )}
    </div>
  );
}

function Movements({ period, gouvernorat, canCancel }: { period: CardPeriod; gouvernorat: number | null; canCancel: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const d = useDinars();
  const ids = useId();
  const [cancelling, setCancelling] = useState<CardMove | null>(null);
  const q = useQuery({ queryKey: upkeepKeys.cardMoves(period, gouvernorat), queryFn: ({ signal }) => api.cardMoves(period, gouvernorat, signal) });
  const moves = q.data ?? [];
  return (
    <section className="card" aria-labelledby={`${ids}-moves`}>
      <div className="card__head">
        <h2 id={`${ids}-moves`}>{t("fuelCards.moves.title", { n: moves.length })}</h2>
        <ExportButtons label={t("upkeep.export")} file={(format) => api.exportCardMoves(period, gouvernorat, format)} />
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && moves.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
      {moves.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("fuelCards.moves.date")}</th>
                <th scope="col">{t("fuelCards.moves.kind")}</th>
                <th scope="col">{t("upkeep.vehicle")}</th>
                <th scope="col">{t("fuelCards.moves.amount")}</th>
                <th scope="col">{t("fuelCards.moves.note")}</th>
                <th scope="col">{t("fuelCards.moves.by")}</th>
                {canCancel && (
                  <th scope="col">
                    <span className="sr-only">{t("fuelCards.actions")}</span>
                  </th>
                )}
              </tr>
            </thead>
            <tbody>
              {moves.map((m) => (
                <tr key={m.id}>
                  <th scope="row">{fmt.date(m.on_date)}</th>
                  <td>
                    {t(`fuelCards.kind.${m.kind}`)}
                    {m.state === "cancelled" && (
                      <span className="pill tone-slate" title={m.cancel_reason ?? undefined}>
                        {t("fuelCards.moves.cancelled")}
                      </span>
                    )}
                  </td>
                  <td dir="auto">{m.vehicle ?? t("fuelCards.main.title")}</td>
                  <td>{m.state === "cancelled" ? <s>{d(m.amount)}</s> : d(m.amount)}</td>
                  <td dir="auto">{m.state === "cancelled" ? m.cancel_reason : (m.note ?? "—")}</td>
                  <td dir="auto">{m.created_by_name ?? "—"}</td>
                  {canCancel && (
                    <td>
                      {m.state === "active" && (
                        <button type="button" className="btn btn--ghost btn--small" data-feature="tracking.card_cancel" onClick={() => setCancelling(m)}>
                          {t("fuelCards.moves.cancel")}
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {cancelling && <CancelDialog move={cancelling} onClose={() => setCancelling(null)} />}
    </section>
  );
}

function LoadDialog({ gouvernorat, onClose }: { gouvernorat: number | null; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const ids = useId();
  const [onDate, setOnDate] = useState(isoDay());
  const [amount, setAmount] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const save = useMutation({
    mutationFn: () => api.loadMainCard({ gouvernorat, on_date: onDate, amount: amount ?? 0, note: note.trim() || null }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog title={t("fuelCards.main.load")} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <p className="muted">{t("fuelCards.main.loadHelp")}</p>
        <div className="form__grid">
          <div className="field">
            <label htmlFor={`${ids}-date`}>{t("fuelCards.moves.date")}</label>
            <input id={`${ids}-date`} type="date" dir="ltr" max={isoDay()} required value={onDate} onChange={(e) => setOnDate(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor={`${ids}-amount`}>{t("fuelCards.moves.amountDt")}</label>
            <Stepper id={`${ids}-amount`} value={amount} onChange={setAmount} onClear={() => setAmount(null)} min={0} max={100_000_000} step={1000} className="stepper--wide" />
          </div>
        </div>
        <div className="field">
          <label htmlFor={`${ids}-note`}>{t("fuelCards.moves.note")}</label>
          <input id={`${ids}-note`} dir="auto" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" data-feature="tracking.card_load" disabled={!amount || save.isPending}>
          {t("upkeep.save")}
        </button>
      </form>
    </InlineDialog>
  );
}

function TopupDialog({ row, onClose }: { row: CardRow; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const ids = useId();
  const d = useDinars();
  const [kind, setKind] = useState<CardTopupBody["kind"]>(row.followed ? "topup" : "opening");
  const [onDate, setOnDate] = useState(isoDay());
  const [amount, setAmount] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const save = useMutation({
    mutationFn: () => api.topupCard({ resource_id: row.id, kind, on_date: onDate, amount: amount ?? 0, note: note.trim() || null }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog title={t("fuelCards.topup.title", { vehicle: vehicleName(row) })} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <p className="muted">{t("fuelCards.topup.balance", { n: d(row.closing) })}</p>
        <div className="form__grid">
          <div className="field">
            <label htmlFor={`${ids}-kind`}>{t("fuelCards.moves.kind")}</label>
            <select id={`${ids}-kind`} value={kind} onChange={(e) => setKind(e.target.value as CardTopupBody["kind"])}>
              {(["topup", "return", "opening"] as const).map((k) => (
                <option key={k} value={k}>
                  {t(`fuelCards.kind.${k}`)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={`${ids}-date`}>{t("fuelCards.moves.date")}</label>
            <input id={`${ids}-date`} type="date" dir="ltr" max={isoDay()} required value={onDate} onChange={(e) => setOnDate(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor={`${ids}-amount`}>{t("fuelCards.moves.amountDt")}</label>
            <Stepper id={`${ids}-amount`} value={amount} onChange={setAmount} onClear={() => setAmount(null)} min={0} max={10_000_000} step={50} className="stepper--wide" />
          </div>
        </div>
        <p className="muted">{t(`fuelCards.topup.help.${kind}`)}</p>
        <div className="field">
          <label htmlFor={`${ids}-note`}>{t("fuelCards.moves.note")}</label>
          <input id={`${ids}-note`} dir="auto" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" data-feature="tracking.card_topup" disabled={!amount || save.isPending}>
          {t("upkeep.save")}
        </button>
      </form>
    </InlineDialog>
  );
}

function CancelDialog({ move, onClose }: { move: CardMove; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const ids = useId();
  const [reason, setReason] = useState("");
  const save = useMutation({
    mutationFn: () => api.cancelCardMove(move.id, reason.trim()),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog title={t("fuelCards.moves.cancelTitle")} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <p className="muted">{t("fuelCards.moves.cancelHelp")}</p>
        <div className="field">
          <label htmlFor={`${ids}-reason`}>{t("fuelCards.moves.reason")}</label>
          <input id={`${ids}-reason`} dir="auto" required minLength={3} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--danger" data-feature="tracking.card_cancel" disabled={reason.trim().length < 3 || save.isPending}>
          {t("fuelCards.moves.cancel")}
        </button>
      </form>
    </InlineDialog>
  );
}
