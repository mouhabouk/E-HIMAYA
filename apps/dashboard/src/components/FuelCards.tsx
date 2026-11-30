// covers: the Agilis cards (Yamen 2026-11-30): the directorate's main card loaded at the start of the year and the card
// of each vehicle fed from it as needed, whatever the vehicle's fuel. For a month or a year: what remains on the main
// card, each vehicle's card balance with its top-ups and its refuels (the used vouchers, in dinars and litres), its
// interventions and its km (the tracker's, Traccar, beside the written), and the months of the year. A movement typed
// by mistake is cancelled with its reason, never deleted. The screen reads the API's numbers and computes nothing.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Fragment, useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import {
  Kpi,
  matches,
  MutationError,
  SearchField,
  vehicleName,
} from "./FleetUpkeep";
import { MonthColumns } from "./MonthColumns";
import { InlineDialog } from "./Phase9Bits";
import { Stepper } from "./Stepper";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import {
  CARD_TONE,
  isoDay,
  upkeepKeys,
  useFuelTypes,
  type CardMove,
  type CardPeriod,
  type CardRow,
  type CardTopupBody,
  type CardTotals,
  type CardsOverview as CardsOverviewData,
  type RankedVehicle,
} from "../lib/fleetUpkeep";
import { useFormat, useGouvernorats } from "../lib/hooks";

const ALL = ["tracking"] as const;
const WRITERS = ["sysadmin", "maintenance_officer", "ops_manager"];

function years(): number[] {
  const y = Number(isoDay().slice(0, 4));
  return [y, y - 1, y - 2];
}

/** A card number typed with or without its spaces. */
function cardMatches(no: string | null | undefined, text: string): boolean {
  const s = text.replace(/\s/g, "");
  return (
    !!no &&
    s.length >= 3 &&
    no.replace(/\s/g, "").toLowerCase().includes(s.toLowerCase())
  );
}

type PeriodMode = "month" | "year" | "range";

/** A month, a whole year, or the consumption between two dates. */
function PeriodPicker({
  period,
  onChange,
}: {
  period: CardPeriod;
  onChange: (p: CardPeriod) => void;
}) {
  const { t, i18n } = useTranslation();
  const ids = useId();
  const today = isoDay();
  const thisYear = Number(today.slice(0, 4));
  const mode: PeriodMode =
    period.start && period.end ? "range" : period.month ? "month" : "year";
  const lastMonth = period.year === thisYear ? Number(today.slice(5, 7)) : 12;
  const monthName = new Intl.DateTimeFormat(i18n.language, {
    month: "long",
    timeZone: "UTC",
  });
  const setMode = (m: PeriodMode) => {
    if (m === "range")
      onChange({
        year: period.year,
        month: null,
        start: `${today.slice(0, 8)}01`,
        end: today,
      });
    else if (m === "year") onChange({ year: period.year, month: null });
    else
      onChange({
        year: period.year,
        month: period.year === thisYear ? Number(today.slice(5, 7)) : 12,
      });
  };
  return (
    <>
      <div className="field">
        <label htmlFor={`${ids}-mode`}>{t("fuelCards.period.label")}</label>
        <select
          id={`${ids}-mode`}
          value={mode}
          onChange={(e) => setMode(e.target.value as PeriodMode)}
        >
          <option value="month">{t("fuelCards.period.month")}</option>
          <option value="year">{t("fuelCards.period.year")}</option>
          <option value="range">{t("fuelCards.period.range")}</option>
        </select>
      </div>
      {mode !== "range" && (
        <div className="field">
          <label htmlFor={`${ids}-year`}>{t("fuelCards.year")}</label>
          <select
            id={`${ids}-year`}
            value={period.year}
            onChange={(e) => {
              const year = Number(e.target.value);
              const last = year === thisYear ? Number(today.slice(5, 7)) : 12;
              onChange({
                year,
                month:
                  period.month && period.month > last ? last : period.month,
              });
            }}
          >
            {years().map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>
      )}
      {mode === "month" && (
        <div className="field">
          <label htmlFor={`${ids}-month`}>{t("fuelCards.month")}</label>
          <select
            id={`${ids}-month`}
            value={period.month ?? ""}
            onChange={(e) =>
              onChange({ year: period.year, month: Number(e.target.value) })
            }
          >
            {Array.from({ length: lastMonth }, (_, i) => i + 1).map((m) => (
              <option key={m} value={m}>
                {monthName.format(new Date(Date.UTC(2000, m - 1, 1)))}
              </option>
            ))}
          </select>
        </div>
      )}
      {mode === "range" && (
        <>
          <div className="field">
            <label htmlFor={`${ids}-start`}>{t("fuelCards.period.from")}</label>
            <input
              id={`${ids}-start`}
              type="date"
              dir="ltr"
              max={period.end ?? today}
              value={period.start ?? ""}
              onChange={(e) =>
                e.target.value && onChange({ ...period, start: e.target.value })
              }
            />
          </div>
          <div className="field">
            <label htmlFor={`${ids}-end`}>{t("fuelCards.period.to")}</label>
            <input
              id={`${ids}-end`}
              type="date"
              dir="ltr"
              min={period.start}
              max={today}
              value={period.end ?? ""}
              onChange={(e) =>
                e.target.value && onChange({ ...period, end: e.target.value })
              }
            />
          </div>
        </>
      )}
    </>
  );
}

function useDinars() {
  const fmt = useFormat();
  return (n: number | null | undefined) =>
    n === null || n === undefined ? "—" : fmt.dinars(Math.round(n * 1000));
}

export function FuelCardsView({
  gouvernorat,
  onPick,
}: {
  gouvernorat: number | null;
  onPick?: (code: number) => void;
}) {
  const { t, i18n } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const roles = user?.identity.roles ?? [];
  const writer = WRITERS.some((r) => roles.includes(r));
  const canLoad = useCan("tracking.card_load", writer);
  const canTopup = useCan("tracking.card_topup", writer);
  const canCancel = useCan("tracking.card_cancel", writer);
  const canNumber = useCan("tracking.card_number", writer);
  const [numbering, setNumbering] = useState<{
    resourceId: string | null;
    label: string;
    current: string | null;
  } | null>(null);
  const needsGov = (user?.identity.national ?? false) && gouvernorat === null;
  const today = isoDay();
  const [period, setPeriod] = useState<CardPeriod>({
    year: Number(today.slice(0, 4)),
    month: Number(today.slice(5, 7)),
  });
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
  const b = q.data;
  const monthName = new Intl.DateTimeFormat(i18n.language, {
    month: "long",
    timeZone: "UTC",
  });
  const shortMonth = new Intl.DateTimeFormat(i18n.language, {
    month: "short",
    timeZone: "UTC",
  });
  const rows = (b?.rows ?? []).filter(
    (r) => matches(r, search) || cardMatches(r.card_no, search),
  );
  return (
    <div className="upkeep-view">
      <p className="muted">
        {t(needsGov ? "fuelCards.overview.intro" : "fuelCards.intro")}
      </p>
      <div className="filters__row">
        <PeriodPicker period={period} onChange={setPeriod} />
        <SearchField value={search} onChange={setSearch} />
      </div>
      {needsGov && (
        <CardsOverview period={period} search={search} onPick={onPick} />
      )}
      {!needsGov && q.isPending && <Loading />}
      {!needsGov && q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {!needsGov && b && (
        <>
          <section className="card" aria-labelledby={`${ids}-main`}>
            <div className="card__head">
              <h2 id={`${ids}-main`}>
                {t("fuelCards.main.title")}
                {b.main.card_no && (
                  <span className="muted inventory-sub" dir="ltr">
                    {t("fuelCards.number.shown", { no: b.main.card_no })}
                  </span>
                )}
              </h2>
              {canNumber && (
                <button
                  type="button"
                  className="btn btn--ghost btn--small"
                  data-feature="tracking.card_number"
                  onClick={() =>
                    setNumbering({
                      resourceId: null,
                      label: t("fuelCards.main.title"),
                      current: b.main.card_no ?? null,
                    })
                  }
                >
                  {t("fuelCards.number.edit")}
                </button>
              )}
              {canLoad && (
                <button
                  type="button"
                  className="btn btn--primary"
                  data-feature="tracking.card_load"
                  onClick={() => setLoading(true)}
                >
                  {t("fuelCards.main.load")}
                </button>
              )}
            </div>
            <div className="kpis kpis--money">
              <Kpi
                value={d(b.main.opening)}
                label={t("fuelCards.main.opening")}
              />
              <Kpi value={d(b.main.loads)} label={t("fuelCards.main.loads")} />
              <Kpi
                value={d(b.main.topups)}
                label={t("fuelCards.main.topups")}
              />
              <Kpi
                value={d(b.main.returns)}
                label={t("fuelCards.main.returns")}
              />
              <Kpi
                value={d(b.main.closing)}
                label={t("fuelCards.main.closing")}
                tone={b.main.closing < 0 ? "red" : "green"}
              />
            </div>
            <div className="kpis kpis--money">
              <Kpi
                value={d(b.spent)}
                label={t("fuelCards.total.spent", {
                  litres: fmt.number(b.litres),
                })}
              />
              <Kpi
                value={d(b.cards_balance)}
                label={t("fuelCards.total.cards")}
                tone={b.cards_balance < 0 ? "red" : undefined}
              />
              <Kpi
                value={fmt.number(b.interventions)}
                label={t("fuelCards.total.interventions")}
              />
              <Kpi
                value={fmt.number(b.km_gps)}
                label={t("fuelCards.total.kmGps")}
              />
              <Kpi
                value={fmt.number(b.km_written)}
                label={t("fuelCards.total.kmWritten")}
              />
            </div>
            <p className="muted">{t("fuelCards.main.rule")}</p>
          </section>

          {b.months.length > 0 && (
            <section className="card" aria-labelledby={`${ids}-months`}>
              <div className="card__head">
                <h2 id={`${ids}-months`}>
                  {period.start && period.end
                    ? t("fuelCards.months.titleRange", {
                        start: fmt.date(period.start),
                        end: fmt.date(period.end),
                      })
                    : t("fuelCards.months.title", { year: period.year })}
                </h2>
              </div>
              <MonthColumns
                caption={t("fuelCards.months.chart")}
                series={[
                  {
                    key: "topups",
                    label: t("fuelCards.main.topups"),
                    tone: "sky",
                  },
                  {
                    key: "spent",
                    label: t("fuelCards.col.spent"),
                    tone: "amber",
                  },
                ]}
                groups={b.months.map((m) => ({
                  key: m.month,
                  label: shortMonth.format(new Date(`${m.month}T00:00:00Z`)),
                  values: [m.topups, m.spent],
                }))}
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
                        <th scope="row">
                          {monthName.format(new Date(`${m.month}T00:00:00Z`))}
                        </th>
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
              <h2 id={`${ids}-cards`}>
                {t("fuelCards.cards.title", { n: rows.length })}
              </h2>
              <ExportButtons
                label={t("upkeep.export")}
                file={(format) =>
                  api.exportFuelCards(period, gouvernorat, format)
                }
              />
            </div>
            <p className="muted">
              {t("fuelCards.cards.rule", { low: d(b.low_dt) })}
            </p>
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
                      {(canTopup || canNumber) && (
                        <th scope="col">
                          <span className="sr-only">
                            {t("fuelCards.actions")}
                          </span>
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
                          {r.card_no && (
                            <span className="muted inventory-sub" dir="ltr">
                              {t("fuelCards.number.shown", { no: r.card_no })}
                            </span>
                          )}
                        </th>
                        <td>{r.followed ? d(r.opening) : "—"}</td>
                        <td>
                          {d(r.topups)}
                          {r.returns > 0 && (
                            <span className="muted inventory-sub">
                              {t("fuelCards.col.returned", { n: d(r.returns) })}
                            </span>
                          )}
                        </td>
                        <td>
                          {d(r.spent)}
                          <span className="muted inventory-sub">
                            {t("fuelCards.col.refuels", {
                              litres: fmt.number(r.litres),
                              n: r.refuels,
                            })}
                          </span>
                        </td>
                        <td>
                          <strong>
                            {r.followed || r.spent > 0 ? d(r.closing) : "—"}
                          </strong>
                          {(r.followed || r.spent > 0) && r.state !== "ok" && (
                            <span className={`pill tone-${CARD_TONE[r.state]}`}>
                              {t(`fuelCards.state.${r.state}`)}
                            </span>
                          )}
                          {!r.followed && r.spent === 0 && (
                            <span className="muted inventory-sub">
                              {t("fuelCards.col.notFollowed")}
                            </span>
                          )}
                        </td>
                        <td>{fmt.number(r.interventions)}</td>
                        <td>
                          {r.km_gps !== null ? (
                            fmt.number(r.km_gps)
                          ) : (
                            <span className="muted">
                              {r.tracked ? "—" : t("fuelCards.col.noTracker")}
                            </span>
                          )}
                        </td>
                        <td>
                          {r.km_written !== null
                            ? fmt.number(r.km_written)
                            : "—"}
                        </td>
                        {(canTopup || canNumber) && (
                          <td>
                            <div className="actions">
                              {canTopup && (
                                <button
                                  type="button"
                                  className="btn btn--ghost btn--small"
                                  data-feature="tracking.card_topup"
                                  onClick={() => setFeeding(r)}
                                >
                                  {t("fuelCards.topup.open")}
                                </button>
                              )}
                              {canNumber && (
                                <button
                                  type="button"
                                  className="btn btn--ghost btn--small"
                                  data-feature="tracking.card_number"
                                  onClick={() =>
                                    setNumbering({
                                      resourceId: r.id,
                                      label: vehicleName(r),
                                      current: r.card_no,
                                    })
                                  }
                                >
                                  {t("fuelCards.number.edit")}
                                </button>
                              )}
                            </div>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <Movements
            period={period}
            gouvernorat={gouvernorat}
            canCancel={canCancel}
          />
          {loading && (
            <LoadDialog
              gouvernorat={gouvernorat}
              onClose={() => setLoading(false)}
            />
          )}
          {feeding && (
            <TopupDialog row={feeding} onClose={() => setFeeding(null)} />
          )}
          {numbering && (
            <NumberDialog
              gouvernorat={gouvernorat}
              {...numbering}
              onClose={() => setNumbering(null)}
            />
          )}
        </>
      )}
    </div>
  );
}

function Movements({
  period,
  gouvernorat,
  canCancel,
}: {
  period: CardPeriod;
  gouvernorat: number | null;
  canCancel: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const d = useDinars();
  const ids = useId();
  const [cancelling, setCancelling] = useState<CardMove | null>(null);
  const q = useQuery({
    queryKey: upkeepKeys.cardMoves(period, gouvernorat),
    queryFn: ({ signal }) => api.cardMoves(period, gouvernorat, signal),
  });
  const moves = q.data ?? [];
  return (
    <section className="card" aria-labelledby={`${ids}-moves`}>
      <div className="card__head">
        <h2 id={`${ids}-moves`}>
          {t("fuelCards.moves.title", { n: moves.length })}
        </h2>
        <ExportButtons
          label={t("upkeep.export")}
          file={(format) => api.exportCardMoves(period, gouvernorat, format)}
        />
      </div>
      {q.isPending && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {q.data && moves.length === 0 && (
        <p className="muted">{t("upkeep.empty")}</p>
      )}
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
                      <span
                        className="pill tone-slate"
                        title={m.cancel_reason ?? undefined}
                      >
                        {t("fuelCards.moves.cancelled")}
                      </span>
                    )}
                  </td>
                  <td dir="auto">{m.vehicle ?? t("fuelCards.main.title")}</td>
                  <td>
                    {m.state === "cancelled" ? (
                      <s>{d(m.amount)}</s>
                    ) : (
                      d(m.amount)
                    )}
                  </td>
                  <td dir="auto">
                    {m.state === "cancelled"
                      ? m.cancel_reason
                      : (m.note ?? "—")}
                  </td>
                  <td dir="auto">{m.created_by_name ?? "—"}</td>
                  {canCancel && (
                    <td>
                      {m.state === "active" && (
                        <button
                          type="button"
                          className="btn btn--ghost btn--small"
                          data-feature="tracking.card_cancel"
                          onClick={() => setCancelling(m)}
                        >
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
      {cancelling && (
        <CancelDialog move={cancelling} onClose={() => setCancelling(null)} />
      )}
    </section>
  );
}

function LoadDialog({
  gouvernorat,
  onClose,
}: {
  gouvernorat: number | null;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const ids = useId();
  const [onDate, setOnDate] = useState(isoDay());
  const [amount, setAmount] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const save = useMutation({
    mutationFn: () =>
      api.loadMainCard({
        gouvernorat,
        on_date: onDate,
        amount: amount ?? 0,
        note: note.trim() || null,
      }),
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
            <input
              id={`${ids}-date`}
              type="date"
              dir="ltr"
              max={isoDay()}
              required
              value={onDate}
              onChange={(e) => setOnDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`${ids}-amount`}>
              {t("fuelCards.moves.amountDt")}
            </label>
            <Stepper
              id={`${ids}-amount`}
              value={amount}
              onChange={setAmount}
              onClear={() => setAmount(null)}
              min={0}
              max={100_000_000}
              step={1000}
              className="stepper--wide"
            />
          </div>
        </div>
        <div className="field">
          <label htmlFor={`${ids}-note`}>{t("fuelCards.moves.note")}</label>
          <input
            id={`${ids}-note`}
            dir="auto"
            maxLength={300}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>
        <MutationError error={save.error} />
        <button
          type="submit"
          className="btn btn--primary"
          data-feature="tracking.card_load"
          disabled={!amount || save.isPending}
        >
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
  const [kind, setKind] = useState<CardTopupBody["kind"]>(
    row.followed ? "topup" : "opening",
  );
  const [onDate, setOnDate] = useState(isoDay());
  const [amount, setAmount] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const save = useMutation({
    mutationFn: () =>
      api.topupCard({
        resource_id: row.id,
        kind,
        on_date: onDate,
        amount: amount ?? 0,
        note: note.trim() || null,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog
      title={t("fuelCards.topup.title", { vehicle: vehicleName(row) })}
      onClose={onClose}
    >
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <p className="muted">
          {t("fuelCards.topup.balance", { n: d(row.closing) })}
        </p>
        <div className="form__grid">
          <div className="field">
            <label htmlFor={`${ids}-kind`}>{t("fuelCards.moves.kind")}</label>
            <select
              id={`${ids}-kind`}
              value={kind}
              onChange={(e) => setKind(e.target.value as CardTopupBody["kind"])}
            >
              {(["topup", "return", "opening"] as const).map((k) => (
                <option key={k} value={k}>
                  {t(`fuelCards.kind.${k}`)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={`${ids}-date`}>{t("fuelCards.moves.date")}</label>
            <input
              id={`${ids}-date`}
              type="date"
              dir="ltr"
              max={isoDay()}
              required
              value={onDate}
              onChange={(e) => setOnDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`${ids}-amount`}>
              {t("fuelCards.moves.amountDt")}
            </label>
            <Stepper
              id={`${ids}-amount`}
              value={amount}
              onChange={setAmount}
              onClear={() => setAmount(null)}
              min={0}
              max={10_000_000}
              step={50}
              className="stepper--wide"
            />
          </div>
        </div>
        <p className="muted">{t(`fuelCards.topup.help.${kind}`)}</p>
        <div className="field">
          <label htmlFor={`${ids}-note`}>{t("fuelCards.moves.note")}</label>
          <input
            id={`${ids}-note`}
            dir="auto"
            maxLength={300}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>
        <MutationError error={save.error} />
        <button
          type="submit"
          className="btn btn--primary"
          data-feature="tracking.card_topup"
          disabled={!amount || save.isPending}
        >
          {t("upkeep.save")}
        </button>
      </form>
    </InlineDialog>
  );
}

function CancelDialog({
  move,
  onClose,
}: {
  move: CardMove;
  onClose: () => void;
}) {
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
          <input
            id={`${ids}-reason`}
            dir="auto"
            required
            minLength={3}
            maxLength={300}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </div>
        <MutationError error={save.error} />
        <button
          type="submit"
          className="btn btn--danger"
          data-feature="tracking.card_cancel"
          disabled={reason.trim().length < 3 || save.isPending}
        >
          {t("fuelCards.moves.cancel")}
        </button>
      </form>
    </InlineDialog>
  );
}

// ---------------------------------------------------------------- the general board of every directorate

/**
 * The board of the official who allots the budgets (Yamen 2026-11-30): every directorate's main card (its balance at
 * the start and what remains), the consumption, the vehicle cards, the interventions, the repairs and oil changes, the
 * km and the stops outside the stations, then the units with the same figures (to prepare the analytic accounting),
 * and a window of statistics: the units and vehicles that consumed the most and the least. A directorate opens its
 * own cards in one click.
 */
function CardsOverview({
  period,
  search,
  onPick,
}: {
  period: CardPeriod;
  search: string;
  onPick?: (code: number) => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const gouvernorats = useGouvernorats();
  const ids = useId();
  // Every directorate (none ticked), or the ones ticked.
  const [chosen, setChosen] = useState<number[]>([]);
  const q = useQuery({
    queryKey: upkeepKeys.cardsOverview(period, chosen),
    queryFn: ({ signal }) => api.cardsOverview(period, chosen, signal),
  });
  const toggle = (code: number) =>
    setChosen((c) =>
      c.includes(code)
        ? c.filter((x) => x !== code)
        : [...c, code].sort((a, b) => a - b),
    );
  return (
    <>
      <details className="card cards-govs">
        <summary>
          {t("fuelCards.overview.choose")}{" "}
          <strong>
            {chosen.length === 0
              ? t("fuelCards.overview.allGovs")
              : chosen.map((c) => gouvernorats.nameOf(c)).join("، ")}
          </strong>
        </summary>
        <fieldset className="cards-govs__list">
          <legend className="sr-only">{t("fuelCards.overview.choose")}</legend>
          {gouvernorats.list.map((g) => (
            <label key={g.code} htmlFor={`${ids}-g${g.code}`}>
              <input
                id={`${ids}-g${g.code}`}
                type="checkbox"
                checked={chosen.includes(g.code)}
                onChange={() => toggle(g.code)}
              />{" "}
              {gouvernorats.nameOf(g.code)}
            </label>
          ))}
        </fieldset>
        {chosen.length > 0 && (
          <button
            type="button"
            className="btn btn--ghost btn--small"
            onClick={() => setChosen([])}
          >
            {t("fuelCards.overview.allGovs")}
          </button>
        )}
      </details>
      {q.isPending && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {q.data && (
        <OverviewBody
          o={q.data}
          period={period}
          chosen={chosen}
          search={search}
          onPick={onPick}
        />
      )}
    </>
  );
}

function OverviewBody({
  o,
  period,
  chosen,
  search,
  onPick,
}: {
  o: CardsOverviewData;
  period: CardPeriod;
  chosen: number[];
  search: string;
  onPick?: (code: number) => void;
}) {
  const { t, i18n } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const d = useDinars();
  const gouvernorats = useGouvernorats();
  const ids = useId();
  const [open, setOpen] = useState<string | null>(null);
  const s = search.trim().toLowerCase();
  const gov = (code: number) => gouvernorats.nameOf(code) ?? String(code);
  const units = o.units.filter(
    (u) =>
      !s ||
      u.unit_name.toLowerCase().includes(s) ||
      gov(u.gouvernorat_code).toLowerCase().includes(s),
  );
  // A vehicle found by its name, its code or its card number.
  const found = s
    ? o.vehicles.filter(
        (v) => matches(v, search) || cardMatches(v.card_no, search),
      )
    : [];
  const vehiclesOf = (unitId: string) =>
    o.vehicles.filter((v) => v.unit_id === unitId);
  const shortMonth = new Intl.DateTimeFormat(i18n.language, {
    month: "short",
    timeZone: "UTC",
  });
  const per = (x: {
    per_intervention: number | null;
    per_100km: number | null;
  }) => (
    <>
      {x.per_intervention !== null && (
        <span className="muted inventory-sub">
          {t("fuelCards.overview.perIntervention", {
            n: d(x.per_intervention),
          })}
        </span>
      )}
      {x.per_100km !== null && (
        <span className="muted inventory-sub">
          {t("fuelCards.overview.per100", { n: d(x.per_100km) })}
        </span>
      )}
    </>
  );
  const stops = (x: CardTotals) => (
    <>
      {fmt.number(x.stops)}
      <span className="muted inventory-sub">
        {t("fuelCards.overview.stopHours", {
          h: fmt.number(x.stop_hours),
          open: x.stops_open,
        })}
      </span>
    </>
  );
  return (
    <>
      <section className="card" aria-labelledby={`${ids}-total`}>
        <div className="card__head">
          <h2 id={`${ids}-total`}>{t("fuelCards.overview.title")}</h2>
          <ExportButtons
            label={t("upkeep.export")}
            file={(format) => api.exportCardsOverview(period, chosen, format)}
          />
        </div>
        <div className="kpis kpis--money">
          <Kpi
            value={d(o.total.main.opening + o.total.main.loads)}
            label={t("fuelCards.overview.initial")}
          />
          <Kpi
            value={d(o.total.spent)}
            label={t("fuelCards.total.spent", {
              litres: fmt.number(o.total.litres),
            })}
          />
          <Kpi
            value={d(o.total.main.closing)}
            label={t("fuelCards.overview.mainLeft")}
            tone={o.total.main.closing < 0 ? "red" : "green"}
          />
          <Kpi
            value={d(o.total.cards_balance)}
            label={t("fuelCards.total.cards")}
            tone={o.total.cards_balance < 0 ? "red" : undefined}
          />
          <Kpi
            value={d(o.total.total_cost)}
            label={t("fuelCards.overview.totalCost")}
          />
        </div>
        <div className="kpis">
          <Kpi
            value={fmt.number(o.total.interventions)}
            label={t("fuelCards.total.interventions")}
          />
          <Kpi
            value={fmt.number(o.total.repairs)}
            label={t("fuelCards.overview.repairs")}
          />
          <Kpi
            value={fmt.number(o.total.oil_changes)}
            label={t("fuelCards.overview.oil")}
          />
          <Kpi
            value={fmt.number(o.total.km)}
            label={t("fuelCards.overview.km")}
          />
          <Kpi
            value={fmt.number(o.total.stops)}
            label={t("fuelCards.overview.stops")}
            tone={o.total.stops_open > 0 ? "amber" : undefined}
          />
          <Kpi
            value={fmt.number(o.total.low + o.total.negative)}
            label={t("fuelCards.overview.lowCards")}
            tone={
              o.total.negative > 0
                ? "red"
                : o.total.low > 0
                  ? "amber"
                  : undefined
            }
          />
        </div>
        <p className="muted">{t("fuelCards.overview.rule")}</p>
      </section>

      <section className="card" aria-labelledby={`${ids}-stats`}>
        <div className="card__head">
          <h2 id={`${ids}-stats`}>{t("fuelCards.overview.statsTitle")}</h2>
        </div>
        <div className="cards-ranks">
          <RankList
            title={t("fuelCards.overview.unitsMost")}
            items={o.stats.units_most.map((u) => ({
              key: u.unit_id,
              name: u.unit_name,
              sub: gov(u.gouvernorat_code),
              value: u.spent,
              extra: per(u),
            }))}
          />
          <RankList
            title={t("fuelCards.overview.unitsLeast")}
            items={o.stats.units_least.map((u) => ({
              key: u.unit_id,
              name: u.unit_name,
              sub: gov(u.gouvernorat_code),
              value: u.spent,
              extra: per(u),
            }))}
          />
          <RankList
            title={t("fuelCards.overview.vehiclesMost")}
            items={o.stats.vehicles_most.map((v) => ({
              key: v.id,
              name: vehicleName(v),
              sub: `${v.unit_name} · ${gov(v.gouvernorat_code)}`,
              value: v.spent,
              extra: per(v),
            }))}
          />
          <RankList
            title={t("fuelCards.overview.vehiclesLeast")}
            items={o.stats.vehicles_least.map((v) => ({
              key: v.id,
              name: vehicleName(v),
              sub: `${v.unit_name} · ${gov(v.gouvernorat_code)}`,
              value: v.spent,
              extra: per(v),
            }))}
          />
        </div>
        {o.stats.idle_vehicles > 0 && (
          <p className="muted">
            {t("fuelCards.overview.idle", { n: o.stats.idle_vehicles })}
          </p>
        )}
      </section>

      {o.months.length > 0 && (
        <section className="card" aria-labelledby={`${ids}-months`}>
          <div className="card__head">
            <h2 id={`${ids}-months`}>
              {t("fuelCards.months.title", { year: period.year })}
            </h2>
          </div>
          <MonthColumns
            caption={t("fuelCards.months.chart")}
            series={[
              { key: "topups", label: t("fuelCards.main.topups"), tone: "sky" },
              { key: "spent", label: t("fuelCards.col.spent"), tone: "amber" },
            ]}
            groups={o.months.map((m) => ({
              key: m.month,
              label: shortMonth.format(new Date(`${m.month}T00:00:00Z`)),
              values: [m.topups, m.spent],
            }))}
            emptyText={t("upkeep.empty")}
          />
        </section>
      )}

      <section className="card" aria-labelledby={`${ids}-govs`}>
        <div className="card__head">
          <h2 id={`${ids}-govs`}>
            {t("fuelCards.overview.directorates", { n: o.directorates.length })}
          </h2>
        </div>
        {o.directorates.length === 0 && (
          <p className="muted">{t("upkeep.empty")}</p>
        )}
        {o.directorates.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("fuelCards.overview.directorate")}</th>
                  <th scope="col">{t("fuelCards.overview.initial")}</th>
                  <th scope="col">{t("fuelCards.col.spent")}</th>
                  <th scope="col">{t("fuelCards.overview.mainLeft")}</th>
                  <th scope="col">{t("fuelCards.total.cards")}</th>
                  <th scope="col">{t("fuelCards.col.interventions")}</th>
                  <th scope="col">{t("fuelCards.overview.repairsOil")}</th>
                  <th scope="col">{t("fuelCards.overview.km")}</th>
                  <th scope="col">{t("fuelCards.overview.stops")}</th>
                  <th scope="col">{t("fuelCards.overview.totalCost")}</th>
                </tr>
              </thead>
              <tbody>
                {o.directorates.map((g) => (
                  <tr key={g.gouvernorat_code}>
                    <th scope="row">
                      {onPick ? (
                        <button
                          type="button"
                          className="btn btn--ghost btn--small"
                          onClick={() => onPick(g.gouvernorat_code)}
                        >
                          {gov(g.gouvernorat_code)}
                        </button>
                      ) : (
                        gov(g.gouvernorat_code)
                      )}
                      <span className="muted inventory-sub">
                        {t("fuelCards.overview.vehicles", {
                          n: g.vehicles,
                          followed: g.followed,
                        })}
                      </span>
                    </th>
                    <td>{d(g.main.opening + g.main.loads)}</td>
                    <td>
                      {d(g.spent)}
                      <span className="muted inventory-sub">
                        {t("fuelCards.col.refuels", {
                          litres: fmt.number(g.litres),
                          n: g.refuels,
                        })}
                      </span>
                    </td>
                    <td>
                      <strong>{d(g.main.closing)}</strong>
                    </td>
                    <td>
                      {d(g.cards_balance)}
                      {g.low + g.negative > 0 && (
                        <span
                          className={`pill tone-${g.negative > 0 ? "red" : "amber"}`}
                        >
                          {t("fuelCards.overview.lowN", {
                            n: g.low + g.negative,
                          })}
                        </span>
                      )}
                    </td>
                    <td>
                      {fmt.number(g.interventions)}
                      {per(g)}
                    </td>
                    <td>
                      {fmt.number(g.repairs)} · {fmt.number(g.oil_changes)}
                    </td>
                    <td>{fmt.number(g.km)}</td>
                    <td>{stops(g)}</td>
                    <td>{d(g.total_cost)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {s && (
        <section
          className="card"
          aria-label={t("fuelCards.overview.found", { n: found.length })}
        >
          <VehicleTable
            title={t("fuelCards.overview.found", { n: found.length })}
            rows={found}
            gov={gov}
          />
        </section>
      )}

      <section className="card" aria-labelledby={`${ids}-units`}>
        <div className="card__head">
          <h2 id={`${ids}-units`}>
            {t("fuelCards.overview.units", { n: units.length })}
          </h2>
        </div>
        <p className="muted">{t("fuelCards.overview.unitsHelp")}</p>
        {units.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
        {units.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("fuelCards.overview.unit")}</th>
                  <th scope="col">{t("fuelCards.col.spent")}</th>
                  <th scope="col">{t("fuelCards.total.cards")}</th>
                  <th scope="col">{t("fuelCards.col.interventions")}</th>
                  <th scope="col">{t("fuelCards.overview.repairsOil")}</th>
                  <th scope="col">{t("fuelCards.overview.upkeepCost")}</th>
                  <th scope="col">{t("fuelCards.overview.km")}</th>
                  <th scope="col">{t("fuelCards.overview.stops")}</th>
                  <th scope="col">{t("fuelCards.overview.totalCost")}</th>
                </tr>
              </thead>
              <tbody>
                {units.map((u) => (
                  <Fragment key={u.unit_id}>
                    <tr>
                      <th scope="row" dir="auto">
                        <button
                          type="button"
                          className="btn btn--ghost btn--small"
                          aria-expanded={open === u.unit_id}
                          onClick={() =>
                            setOpen(open === u.unit_id ? null : u.unit_id)
                          }
                        >
                          {u.unit_name}
                        </button>
                        <span className="muted inventory-sub">
                          {gov(u.gouvernorat_code)} ·{" "}
                          {t("fuelCards.overview.vehicles", {
                            n: u.vehicles,
                            followed: u.followed,
                          })}
                        </span>
                      </th>
                      <td>
                        {d(u.spent)}
                        <span className="muted inventory-sub">
                          {t("fuelCards.col.refuels", {
                            litres: fmt.number(u.litres),
                            n: u.refuels,
                          })}
                        </span>
                      </td>
                      <td>{d(u.cards_balance)}</td>
                      <td>
                        {fmt.number(u.interventions)}
                        {per(u)}
                      </td>
                      <td>
                        {fmt.number(u.repairs)} · {fmt.number(u.oil_changes)}
                      </td>
                      <td>{d(u.oil_cost + u.maintenance_cost)}</td>
                      <td>{fmt.number(u.km)}</td>
                      <td>{stops(u)}</td>
                      <td>{d(u.total_cost)}</td>
                    </tr>
                    {open === u.unit_id && (
                      <tr>
                        <td colSpan={9}>
                          <VehicleTable
                            title={t("fuelCards.overview.unitVehicles", {
                              unit: u.unit_name,
                            })}
                            rows={vehiclesOf(u.unit_id)}
                            gov={gov}
                          />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function VehicleTable({
  title,
  rows,
  gov,
}: {
  title: string;
  rows: RankedVehicle[];
  gov: (code: number) => string;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const d = useDinars();
  return (
    <div>
      <h3>{title}</h3>
      {rows.length === 0 ? (
        <p className="muted">{t("upkeep.empty")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("upkeep.vehicle")}</th>
                <th scope="col">{t("fuelCards.col.topups")}</th>
                <th scope="col">{t("fuelCards.col.spent")}</th>
                <th scope="col">{t("fuelCards.col.closing")}</th>
                <th scope="col">{t("fuelCards.col.interventions")}</th>
                <th scope="col">{t("fuelCards.overview.repairsOil")}</th>
                <th scope="col">{t("fuelCards.overview.km")}</th>
                <th scope="col">{t("fuelCards.overview.stops")}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((v) => (
                <tr key={v.id}>
                  <th scope="row" dir="auto">
                    {vehicleName(v)}
                    <span className="muted inventory-sub">
                      {v.unit_name} · {gov(v.gouvernorat_code)}
                    </span>
                    {v.card_no && (
                      <span className="muted inventory-sub" dir="ltr">
                        {t("fuelCards.number.shown", { no: v.card_no })}
                      </span>
                    )}
                  </th>
                  <td>{d(v.topups)}</td>
                  <td>
                    {d(v.spent)}
                    <span className="muted inventory-sub">
                      {t("fuelCards.col.refuels", {
                        litres: fmt.number(v.litres),
                        n: v.refuels,
                      })}
                    </span>
                  </td>
                  <td>
                    {d(v.closing)}
                    {v.state !== "ok" && (
                      <span className={`pill tone-${CARD_TONE[v.state]}`}>
                        {t(`fuelCards.state.${v.state}`)}
                      </span>
                    )}
                  </td>
                  <td>{fmt.number(v.interventions)}</td>
                  <td>
                    {fmt.number(v.repairs)} · {fmt.number(v.oil_changes)}
                  </td>
                  <td>{v.km !== null ? fmt.number(v.km) : "—"}</td>
                  <td>{fmt.number(v.stops)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function RankList({
  title,
  items,
}: {
  title: string;
  items: {
    key: string;
    name: string;
    sub: string;
    value: number;
    extra: ReactNode;
  }[];
}) {
  const { t } = useTranslation();
  const d = useDinars();
  return (
    <div>
      <h3>{title}</h3>
      {items.length === 0 ? (
        <p className="muted">{t("upkeep.empty")}</p>
      ) : (
        <ol className="rank-list">
          {items.map((x) => (
            <li key={x.key}>
              <strong dir="auto">{x.name}</strong> · {d(x.value)}
              <span className="muted inventory-sub" dir="auto">
                {x.sub}
              </span>
              {x.extra}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function NumberDialog({
  gouvernorat,
  resourceId,
  label,
  current,
  onClose,
}: {
  gouvernorat: number | null;
  resourceId: string | null;
  label: string;
  current: string | null;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const ids = useId();
  const [no, setNo] = useState(current ?? "");
  const save = useMutation({
    mutationFn: () =>
      api.setCardNumber({
        gouvernorat,
        resource_id: resourceId,
        card_no: no.trim() || null,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog
      title={t("fuelCards.number.title", { card: label })}
      onClose={onClose}
    >
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <p className="muted">{t("fuelCards.number.help")}</p>
        <div className="field">
          <label htmlFor={`${ids}-no`}>{t("fuelCards.number.label")}</label>
          <input
            id={`${ids}-no`}
            dir="ltr"
            inputMode="numeric"
            autoComplete="off"
            maxLength={30}
            pattern="[0-9A-Za-z][0-9A-Za-z -]{2,28}[0-9A-Za-z]"
            value={no}
            onChange={(e) => setNo(e.target.value)}
          />
        </div>
        <MutationError error={save.error} />
        <button
          type="submit"
          className="btn btn--primary"
          data-feature="tracking.card_number"
          disabled={save.isPending || no.trim() === (current ?? "")}
        >
          {t("upkeep.save")}
        </button>
      </form>
    </InlineDialog>
  );
}
