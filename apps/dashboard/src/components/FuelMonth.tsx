// covers: the fuel month (Yamen 2026-11-30, the ideas of the Sfax «Gazoil» application joined to the platform): the
// month's budget against the balance of the Agilis card, the reconciliation of each vehicle (the km written, the km
// the GPS read, the km kept and the litres kept), the maintenance department's decision on a disagreement, the
// closing that freezes the month, and the same litres by unit and by intervention. One source for each figure:
// the screens read the API's numbers, they compute nothing of their own.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { InlineDialog } from "./Phase9Bits";
import { Stepper } from "./Stepper";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { upkeepKeys, useFuelTypes, type FuelBudgetBody, type FuelLine, type FuelLineStatus, type FuelMonth, type Signatory } from "../lib/fleetUpkeep";
import { useFormat } from "../lib/hooks";
import { saveDownload } from "../lib/layersApi";

const ALL = ["tracking"] as const;
const WRITERS = ["sysadmin", "maintenance_officer", "ops_manager"];
const DECIDERS = ["sysadmin", "maintenance_officer"];
const STATUS_TONE: Record<FuelLineStatus, string> = {
  match: "green",
  dispute: "red",
  decided: "violet",
  no_gps: "amber",
  idle: "slate",
  out: "slate",
};

/** «2026-11» in Tunisia's calendar. */
export function thisMonth(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Africa/Tunis", year: "numeric", month: "2-digit" }).format(new Date());
}

function vehicleName(r: { code: string | null; label: string }): string {
  return r.code ? `${r.code} · ${r.label}` : r.label;
}

function useRoles(): string[] {
  const { user } = useAuth();
  return user?.identity.roles ?? [];
}

function Kpi({ value, label, tone }: { value: ReactNode; label: string; tone?: string }) {
  return (
    <div className={`kpi card${tone ? ` tone-${tone}` : ""}`}>
      <span className="kpi__value">{value}</span>
      <span className="kpi__label">{label}</span>
    </div>
  );
}

function MutationError({ error }: { error: unknown }) {
  const { t } = useTranslation();
  if (!error) return null;
  return (
    <p className="alert alert--error" role="alert">
      {t(errorMessageKey(error))}
    </p>
  );
}

function MonthField({ value, onChange }: { value: string; onChange: (m: string) => void }) {
  const { t } = useTranslation();
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{t("fuelMonth.month")}</label>
      <input id={id} type="month" dir="ltr" max={thisMonth()} value={value} onChange={(e) => e.target.value && onChange(e.target.value)} />
    </div>
  );
}

function useDinars() {
  const fmt = useFormat();
  return (n: number | null | undefined) => (n === null || n === undefined ? "—" : fmt.dinars(Math.round(n * 1000)));
}

// ---------------------------------------------------------------- the month: budget and reconciliation

export function FuelMonthView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const national = user?.identity.national ?? false;
  const [month, setMonth] = useState(thisMonth());
  const [search, setSearch] = useState("");
  const [tank, setTank] = useState<FuelLine | null>(null);
  const [deciding, setDeciding] = useState<FuelLine | null>(null);
  const roles = useRoles();
  const canBudget = useCan("tracking.fuel_budget", WRITERS.some((r) => roles.includes(r)));
  const canTank = useCan("tracking.fuel_tank", WRITERS.some((r) => roles.includes(r)));
  const canDecide = useCan("tracking.fuel_decide", DECIDERS.some((r) => roles.includes(r)));
  const canClose = useCan("tracking.fuel_close", DECIDERS.some((r) => roles.includes(r)));
  const canSearch = useCan("tracking.search", true);
  const searchId = useId();
  const needsGov = national && gouvernorat === null;
  const q = useQuery({
    queryKey: upkeepKeys.fuelMonth(month, gouvernorat),
    enabled: !needsGov,
    queryFn: ({ signal }) => api.fuelMonth(month, gouvernorat, signal),
  });
  const fmt = useFormat();
  const d = useDinars();
  const { nameOf: fuelName } = useFuelTypes();
  if (needsGov) return <p className="card ops-empty">{t("fuelMonth.pickGouvernorat")}</p>;
  const m = q.data;
  const open = m?.state === "open";
  const s = search.trim().toLowerCase();
  const lines = (m?.lines ?? []).filter((x) => !s || [x.code ?? "", x.label, x.unit_name].some((v) => v.toLowerCase().includes(s)));
  return (
    <div className="upkeep-view">
      <p className="muted">{t("fuelMonth.intro")}</p>
      <div className="filters__row">
        <MonthField value={month} onChange={setMonth} />
        {canSearch && (
          <div className="field">
            <label htmlFor={searchId}>{t("upkeep.search")}</label>
            <input id={searchId} type="search" data-feature="tracking.search" value={search} placeholder={t("upkeep.searchHint")} onChange={(e) => setSearch(e.target.value)} />
          </div>
        )}
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {m && (
        <>
          <Budget month={m} gouvernorat={gouvernorat} canEdit={open && canBudget} canClose={open && canClose} />
          <OfficialReport month={m} gouvernorat={gouvernorat} canEdit={open && canBudget} />
          <section className="card" aria-labelledby="fuel-reconcile">
            <div className="card__head">
              <h2 id="fuel-reconcile">{t("fuelMonth.reconcile.title", { n: lines.length })}</h2>
              <ExportButtons label={t("upkeep.export")} file={(format) => api.exportFuelMonth(month, gouvernorat, format)} />
            </div>
            <p className="muted">{t("fuelMonth.reconcile.rule", { gap: m.gap_pct, coverage: m.coverage_pct })}</p>
            {m.fuels.length > 0 && (
              <ul className="fuel-totals" aria-label={t("fuelMonth.byFuel")}>
                {m.fuels.map((f) => (
                  <li key={f.fuel_type}>
                    <strong dir="auto">{fuelName(f.fuel_type)}</strong> {fmt.number(f.litres)} {t("upkeep.litreUnit")} · {d(f.cost)}{" "}
                    <span className="muted">{t("fuelMonth.atPrice", { price: d(f.price) })}</span>
                  </li>
                ))}
              </ul>
            )}
            {lines.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
            {lines.length > 0 && (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("upkeep.vehicle")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.declared")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.gps")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.gap")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.kept")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.hours")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.refuel")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.tanks")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.litres")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.l100")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.cost")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.status")}</th>
                      {open && (canTank || canDecide) && (
                        <th scope="col">
                          <span className="sr-only">{t("fuelMonth.actions")}</span>
                        </th>
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {lines.map((x) => (
                      <tr key={x.resource_id}>
                        <th scope="row" dir="auto">
                          {vehicleName(x)}
                          <span className="muted inventory-sub">{x.unit_name}</span>
                        </th>
                        <td>{x.km_declared !== null ? fmt.number(x.km_declared) : "—"}</td>
                        <td>
                          {x.km_gps !== null ? fmt.number(x.km_gps) : "—"}
                          {x.coverage !== null && <span className="muted inventory-sub">{t("fuelMonth.reconcile.coverage", { n: x.coverage })}</span>}
                        </td>
                        <td>
                          {x.gap_pct !== null ? (
                            <bdi dir="ltr">{fmt.signed(x.gap_pct)} %</bdi>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td>
                          <strong>{x.km_kept !== null ? fmt.number(x.km_kept) : "—"}</strong>
                          {x.decided_reason && (
                            <span className="muted inventory-sub" dir="auto">
                              {t("fuelMonth.reconcile.decidedBy", { reason: x.decided_reason, name: x.decided_by_name ?? "—" })}
                            </span>
                          )}
                        </td>
                        <td>{x.hours !== null ? fmt.number(x.hours) : "—"}</td>
                        <td>{fmt.number(x.refuel_l)}</td>
                        <td>
                          <bdi dir="ltr">
                            {x.tank_start_l !== null ? fmt.number(x.tank_start_l) : "?"} → {x.tank_end_l !== null ? fmt.number(x.tank_end_l) : "?"}
                          </bdi>
                        </td>
                        <td>
                          <strong>{x.litres !== null ? fmt.number(x.litres) : "—"}</strong>
                        </td>
                        <td>
                          {x.l100 !== null ? fmt.number(x.l100) : "—"}
                          {x.norm_l100 !== null && <span className="muted inventory-sub">{t("fuelMonth.reconcile.norm", { n: fmt.number(x.norm_l100) })}</span>}
                        </td>
                        <td>
                          {d(x.cost)}
                          <span className="muted inventory-sub" dir="auto">
                            {fuelName(x.fuel_type)} · {t("fuelMonth.atPrice", { price: d(x.price) })}
                          </span>
                        </td>
                        <td>
                          <span className={`pill tone-${STATUS_TONE[x.status]}`}>{t(`fuelMonth.status.${x.status}`)}</span>
                          {x.issues.map((i) => (
                            <span key={i} className="muted inventory-sub">
                              {t(`fuelMonth.issue.${i}`, { defaultValue: i })}
                            </span>
                          ))}
                        </td>
                        {open && (canTank || canDecide) && (
                          <td>
                            <div className="actions">
                              {canTank && (
                                <button type="button" className="btn btn--ghost btn--small" data-feature="tracking.fuel_tank" onClick={() => setTank(x)}>
                                  {t("fuelMonth.tank.edit")}
                                </button>
                              )}
                              {canDecide && (x.status === "dispute" || x.status === "decided") && (
                                <button type="button" className="btn btn--primary btn--small" data-feature="tracking.fuel_decide" onClick={() => setDeciding(x)}>
                                  {t("fuelMonth.decide.open")}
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
            <p className="muted">
              <span className="pill tone-amber">[SIM]</span> {t("fuelMonth.simNote")}
            </p>
          </section>
          {tank && <TankDialog line={tank} month={month} onClose={() => setTank(null)} />}
          {deciding && <DecisionDialog line={deciding} month={month} onClose={() => setDeciding(null)} />}
        </>
      )}
    </div>
  );
}

function Budget({ month: m, gouvernorat, canEdit, canClose }: { month: FuelMonth; gouvernorat: number | null; canEdit: boolean; canClose: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const d = useDinars();
  const ids = useId();
  const label = m.month.slice(0, 7);
  const [draft, setDraft] = useState<FuelBudgetBody | null>(null);
  const shown: FuelBudgetBody = draft ?? {
    month: label,
    carry_in: m.carry_in,
    allocation: m.allocation,
    extra: m.extra,
    agilis_balance: m.agilis_balance,
    gap_reason: m.gap_reason,
  };
  const refresh = (out: FuelMonth) => {
    qc.setQueryData(upkeepKeys.fuelMonth(label, gouvernorat), out);
    void qc.invalidateQueries({ queryKey: ALL });
  };
  const save = useMutation({
    mutationFn: () => {
      const body: FuelBudgetBody = { month: label, gouvernorat, allocation: shown.allocation, extra: shown.extra, agilis_balance: shown.agilis_balance, gap_reason: shown.gap_reason || null };
      // The carry-over is typed for the first month only; later ones come from the month before.
      if (m.carry_in === null || m.carry_in_typed) body.carry_in = shown.carry_in;
      return api.saveFuelBudget(body);
    },
    onSuccess: (out) => {
      setDraft(null);
      refresh(out);
    },
  });
  const close = useMutation({ mutationFn: () => api.closeFuelMonth(label, gouvernorat), onSuccess: refresh });
  const set = (k: "carry_in" | "allocation" | "extra" | "agilis_balance") => (v: number | null) => setDraft({ ...shown, [k]: v });
  const gapTone = m.agilis_gap === null ? undefined : Math.abs(m.agilis_gap) < 0.001 ? "green" : "red";
  return (
    <section className="card" aria-labelledby="fuel-budget">
      <div className="card__head">
        <h2 id="fuel-budget">{t("fuelMonth.budget.title")}</h2>
        <span className={`pill tone-${m.state === "closed" ? "slate" : "sky"}`}>
          {m.state === "closed"
            ? t("fuelMonth.budget.closed", { name: m.closed_by_name ?? "—", at: m.closed_at ? fmt.date(m.closed_at) : "—" })
            : t("fuelMonth.budget.open")}
        </span>
      </div>
      <div className="kpis kpis--money">
        <Kpi value={d(m.carry_in)} label={t("fuelMonth.budget.carryIn")} />
        <Kpi value={d(m.allocation + m.extra)} label={t("fuelMonth.budget.allocated")} />
        <Kpi value={d(m.consumed)} label={t("fuelMonth.budget.consumed", { litres: fmt.number(m.litres) })} />
        <Kpi value={d(m.remaining)} label={t("fuelMonth.budget.remaining")} />
        <Kpi value={d(m.agilis_balance)} label={t("fuelMonth.budget.agilis")} />
        <Kpi value={m.agilis_gap === null ? "—" : d(m.agilis_gap)} label={t("fuelMonth.budget.agilisGap")} tone={gapTone} />
      </div>
      {canEdit && (
        <form
          className="form"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <div className="form__grid">
            {(m.carry_in === null || m.carry_in_typed) && (
              <div className="field">
                <label htmlFor={`${ids}-carry`}>{t("fuelMonth.budget.carryInTyped")}</label>
                <Stepper id={`${ids}-carry`} value={shown.carry_in ?? null} onChange={set("carry_in")} onClear={() => set("carry_in")(null)} min={-1_000_000} max={100_000_000} step={100} className="stepper--wide" />
              </div>
            )}
            <div className="field">
              <label htmlFor={`${ids}-alloc`}>{t("fuelMonth.budget.allocation")}</label>
              <Stepper id={`${ids}-alloc`} value={shown.allocation ?? 0} onChange={set("allocation")} min={0} max={100_000_000} step={100} className="stepper--wide" />
            </div>
            <div className="field">
              <label htmlFor={`${ids}-extra`}>{t("fuelMonth.budget.extra")}</label>
              <Stepper id={`${ids}-extra`} value={shown.extra ?? 0} onChange={set("extra")} min={0} max={100_000_000} step={100} className="stepper--wide" />
            </div>
            <div className="field">
              <label htmlFor={`${ids}-agilis`}>{t("fuelMonth.budget.agilisTyped")}</label>
              <Stepper id={`${ids}-agilis`} value={shown.agilis_balance ?? null} onChange={set("agilis_balance")} onClear={() => set("agilis_balance")(null)} min={-1_000_000} max={100_000_000} step={1} className="stepper--wide" />
            </div>
            <div className="field">
              <label htmlFor={`${ids}-reason`}>{t("fuelMonth.budget.gapReason")}</label>
              <input id={`${ids}-reason`} dir="auto" maxLength={500} value={shown.gap_reason ?? ""} onChange={(e) => setDraft({ ...shown, gap_reason: e.target.value })} />
            </div>
          </div>
          <MutationError error={save.error} />
          <button type="submit" className="btn btn--primary" data-feature="tracking.fuel_budget" disabled={!draft || save.isPending}>
            {t("upkeep.save")}
          </button>
        </form>
      )}
      {m.state === "open" && m.blockers.length > 0 && (
        <div className="alert alert--warning" role="status">
          <strong>{t("fuelMonth.blockers.title")}</strong>
          <ul>
            {m.blockers.map((b) => (
              <li key={b}>{t(`fuelMonth.blockers.${b}`, { defaultValue: b })}</li>
            ))}
          </ul>
        </div>
      )}
      {canClose && (
        <div className="actions">
          <button type="button" className="btn btn--primary" data-feature="tracking.fuel_close" disabled={m.blockers.length > 0 || close.isPending} onClick={() => close.mutate()}>
            {t("fuelMonth.close")}
          </button>
          <span className="muted">{t("fuelMonth.closeHint")}</span>
        </div>
      )}
      <MutationError error={close.error} />
    </section>
  );
}

/**
 * The official report of the month for one fuel (Yamen 2026-11-30, «تقرير استهلاك غازوال 50 مارس.xlsx»): the paper
 * the directorate signs, printed from the month (PDF) or opened as its workbook (Excel). Its number, notes and
 * signatures are typed here and kept with the month; the signatures carry to the next one.
 */
function OfficialReport({ month: m, gouvernorat, canEdit }: { month: FuelMonth; gouvernorat: number | null; canEdit: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const ids = useId();
  const label = m.month.slice(0, 7);
  const { types, nameOf } = useFuelTypes();
  const used = new Set(m.lines.map((x) => x.fuel_type));
  const offered = types.filter((f) => f.active || used.has(f.key));
  const [fuel, setFuel] = useState<string | null>(null);
  const chosen = fuel ?? (m.fuels[0]?.fuel_type || "gasoil");
  const [draft, setDraft] = useState<{ report_no: string; notes: string; signatories: Signatory[] } | null>(null);
  const shown = draft ?? { report_no: m.report_no ?? "", notes: m.notes ?? "", signatories: m.signatories };
  const [busy, setBusy] = useState<"pdf" | "xlsx" | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const save = useMutation({
    mutationFn: () =>
      api.saveFuelBudget({
        month: label,
        gouvernorat,
        report_no: shown.report_no.trim() || null,
        notes: shown.notes.trim() || null,
        signatories: shown.signatories.filter((s) => s.title.trim()).map((s) => ({ title: s.title.trim(), name: s.name.trim() })),
      }),
    onSuccess: (out) => {
      setDraft(null);
      qc.setQueryData(upkeepKeys.fuelMonth(label, gouvernorat), out);
      void qc.invalidateQueries({ queryKey: ALL });
    },
  });
  const get = (format: "pdf" | "xlsx") => {
    setBusy(format);
    setFailed(null);
    api
      .fuelReport(label, gouvernorat, chosen, format)
      .then(saveDownload)
      .catch(setFailed)
      .finally(() => setBusy(null));
  };
  const sign = (i: number, k: keyof Signatory, v: string) =>
    setDraft({ ...shown, signatories: shown.signatories.map((s, j) => (j === i ? { ...s, [k]: v } : s)) });
  return (
    <section className="card" aria-labelledby="fuel-report">
      <div className="card__head">
        <h2 id="fuel-report">{t("fuelMonth.report.title")}</h2>
      </div>
      <p className="muted">{t("fuelMonth.report.help")}</p>
      <div className="filters__row">
        <div className="field">
          <label htmlFor={`${ids}-fuel`}>{t("upkeep.fuelType")}</label>
          <select id={`${ids}-fuel`} value={chosen} onChange={(e) => setFuel(e.target.value)}>
            {offered.length === 0 && <option value={chosen}>{nameOf(chosen)}</option>}
            {offered.map((f) => (
              <option key={f.key} value={f.key}>
                {nameOf(f.key)}
              </option>
            ))}
          </select>
        </div>
        <div className="actions">
          <button type="button" className="btn btn--primary" disabled={busy !== null} onClick={() => get("pdf")}>
            {t("fuelMonth.report.pdf")}
          </button>
          <button type="button" className="btn btn--ghost" disabled={busy !== null} onClick={() => get("xlsx")}>
            {t("fuelMonth.report.xlsx")}
          </button>
        </div>
      </div>
      <MutationError error={failed} />
      {canEdit ? (
        <form
          className="form"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <div className="form__grid">
            <div className="field">
              <label htmlFor={`${ids}-no`}>{t("fuelMonth.report.number")}</label>
              <input id={`${ids}-no`} dir="auto" maxLength={30} value={shown.report_no} onChange={(e) => setDraft({ ...shown, report_no: e.target.value })} />
            </div>
          </div>
          <div className="field">
            <label htmlFor={`${ids}-notes`}>{t("fuelMonth.report.notes")}</label>
            <textarea id={`${ids}-notes`} dir="auto" rows={3} maxLength={2000} placeholder={t("fuelMonth.report.notesHint")} value={shown.notes} onChange={(e) => setDraft({ ...shown, notes: e.target.value })} />
          </div>
          <fieldset className="field">
            <legend>{t("fuelMonth.report.signatories")}</legend>
            {shown.signatories.map((s, i) => (
              <div className="form__grid" key={i}>
                <div className="field">
                  <label htmlFor={`${ids}-st-${i}`}>{t("fuelMonth.report.signTitle")}</label>
                  <input id={`${ids}-st-${i}`} dir="auto" maxLength={120} value={s.title} onChange={(e) => sign(i, "title", e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor={`${ids}-sn-${i}`}>{t("fuelMonth.report.signName")}</label>
                  <input id={`${ids}-sn-${i}`} dir="auto" maxLength={120} value={s.name} onChange={(e) => sign(i, "name", e.target.value)} />
                </div>
              </div>
            ))}
            {shown.signatories.length < 6 && (
              <button type="button" className="btn btn--ghost btn--small" onClick={() => setDraft({ ...shown, signatories: [...shown.signatories, { title: "", name: "" }] })}>
                {t("fuelMonth.report.addSign")}
              </button>
            )}
          </fieldset>
          <MutationError error={save.error} />
          <button type="submit" className="btn btn--primary" data-feature="tracking.fuel_budget" disabled={!draft || save.isPending}>
            {t("upkeep.save")}
          </button>
        </form>
      ) : (
        (m.notes || m.report_no) && (
          <p className="muted" dir="auto">
            {m.report_no ? `${t("fuelMonth.report.number")}: ${m.report_no}. ` : ""}
            {m.notes}
          </p>
        )
      )}
    </section>
  );
}

function TankDialog({ line, month, onClose }: { line: FuelLine; month: string; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const ids = useId();
  const startTyped = line.tank_start_l === null || line.tank_start_typed;
  const [start, setStart] = useState<number | null>(line.tank_start_l);
  const [end, setEnd] = useState<number | null>(line.tank_end_l);
  const [out, setOut] = useState(line.out_reason ?? "");
  const save = useMutation({
    mutationFn: () =>
      api.saveFuelTank(line.resource_id, {
        month,
        ...(startTyped ? { tank_start_l: start } : {}),
        tank_end_l: end,
        out_reason: out.trim() || null,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog title={t("fuelMonth.tank.title", { vehicle: vehicleName(line) })} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <div className="form__grid">
          <div className="field">
            <label htmlFor={`${ids}-s`}>{t("fuelMonth.tank.start")}</label>
            <Stepper id={`${ids}-s`} value={start} onChange={setStart} onClear={() => setStart(null)} min={0} max={2000} step={5} readOnly={!startTyped} />
            {!startTyped && <span className="muted">{t("fuelMonth.tank.fromPrevious")}</span>}
          </div>
          <div className="field">
            <label htmlFor={`${ids}-e`}>{t("fuelMonth.tank.end")}</label>
            <Stepper id={`${ids}-e`} value={end} onChange={setEnd} onClear={() => setEnd(null)} min={0} max={2000} step={5} />
          </div>
          <div className="field">
            <label htmlFor={`${ids}-o`}>{t("fuelMonth.tank.out")}</label>
            <input id={`${ids}-o`} dir="auto" maxLength={300} value={out} onChange={(e) => setOut(e.target.value)} />
          </div>
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" disabled={save.isPending}>
          {t("upkeep.save")}
        </button>
      </form>
    </InlineDialog>
  );
}

function DecisionDialog({ line, month, onClose }: { line: FuelLine; month: string; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const ids = useId();
  const [km, setKm] = useState<number | null>(line.decided_km ?? line.km_gps ?? line.km_declared);
  const [reason, setReason] = useState(line.decided_reason ?? "");
  const valid = km !== null && reason.trim().length >= 3;
  const save = useMutation({
    mutationFn: () => api.decideFuel(line.resource_id, { month, decided_km: km ?? 0, reason: reason.trim() }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog title={t("fuelMonth.decide.title", { vehicle: vehicleName(line) })} onClose={onClose}>
      <p className="muted">
        {t("fuelMonth.decide.facts", {
          declared: line.km_declared !== null ? fmt.number(line.km_declared) : "—",
          gps: line.km_gps !== null ? fmt.number(line.km_gps) : "—",
          coverage: line.coverage ?? "—",
        })}
      </p>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          if (valid) save.mutate();
        }}
      >
        <div className="form__grid">
          <div className="field">
            <label htmlFor={`${ids}-km`}>{t("fuelMonth.decide.km")}</label>
            <Stepper id={`${ids}-km`} value={km} onChange={setKm} onClear={() => setKm(null)} min={0} max={100_000} step={10} className="stepper--wide" />
          </div>
          <div className="field">
            <label htmlFor={`${ids}-r`}>{t("fuelMonth.decide.reason")}</label>
            <input id={`${ids}-r`} dir="auto" maxLength={500} value={reason} aria-invalid={!valid || undefined} onChange={(e) => setReason(e.target.value)} />
          </div>
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" disabled={!valid || save.isPending}>
          {t("fuelMonth.decide.save")}
        </button>
      </form>
    </InlineDialog>
  );
}

// ---------------------------------------------------------------- the same litres by unit and by intervention

export function FuelConsumptionView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const d = useDinars();
  const [month, setMonth] = useState(thisMonth());
  const needsGov = (user?.identity.national ?? false) && gouvernorat === null;
  const q = useQuery({
    queryKey: upkeepKeys.fuelConsumption(month, gouvernorat),
    enabled: !needsGov,
    queryFn: ({ signal }) => api.fuelConsumption(month, gouvernorat, signal),
  });
  const { nameOf: fuelName } = useFuelTypes();
  if (needsGov) return <p className="card ops-empty">{t("fuelMonth.pickGouvernorat")}</p>;
  const c = q.data;
  return (
    <div className="upkeep-view">
      <p className="muted">{t(c?.state === "closed" ? "fuelMonth.consumption.introClosed" : "fuelMonth.consumption.introOpen")}</p>
      <div className="filters__row">
        <MonthField value={month} onChange={setMonth} />
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {c && (
        <>
          <div className="kpis kpis--money">
            <Kpi value={fmt.number(c.litres)} label={t("fuelMonth.consumption.litres")} />
            <Kpi value={d(c.consumed)} label={t("fuelMonth.consumption.cost")} />
            <Kpi value={fmt.number(c.interventions.length)} label={t("fuelMonth.consumption.interventions")} />
            <Kpi value={fmt.number(c.outside_missions_l)} label={t("fuelMonth.consumption.outside")} />
          </div>
          {c.fuels.length > 0 && (
            <ul className="fuel-totals" aria-label={t("fuelMonth.byFuel")}>
              {c.fuels.map((f) => (
                <li key={f.fuel_type}>
                  <strong dir="auto">{fuelName(f.fuel_type)}</strong> {fmt.number(f.litres)} {t("upkeep.litreUnit")} · {d(f.cost)}{" "}
                  <span className="muted">{t("fuelMonth.atPrice", { price: d(f.price) })}</span>
                </li>
              ))}
            </ul>
          )}
          <section className="card" aria-labelledby="fuel-units">
            <div className="card__head">
              <h2 id="fuel-units">{t("fuelMonth.consumption.byUnit")}</h2>
              <ExportButtons label={t("upkeep.export")} file={(format) => api.exportFuelConsumption(month, gouvernorat, "unit", format)} />
            </div>
            {c.units.length === 0 ? (
              <p className="muted">{t("upkeep.empty")}</p>
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("fuelMonth.consumption.unit")}</th>
                      <th scope="col">{t("fuelMonth.consumption.vehicles")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.kept")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.hours")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.litres")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.cost")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {c.units.map((u) => (
                      <tr key={u.unit_id}>
                        <th scope="row" dir="auto">
                          {u.unit_name}
                        </th>
                        <td>{fmt.number(u.vehicles)}</td>
                        <td>{fmt.number(u.km)}</td>
                        <td>{fmt.number(u.hours)}</td>
                        <td>{fmt.number(u.litres)}</td>
                        <td>{d(u.cost)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
          <section className="card" aria-labelledby="fuel-incidents">
            <div className="card__head">
              <h2 id="fuel-incidents">{t("fuelMonth.consumption.byIntervention")}</h2>
              <ExportButtons label={t("upkeep.export")} file={(format) => api.exportFuelConsumption(month, gouvernorat, "intervention", format)} />
            </div>
            <p className="muted">
              {t("fuelMonth.consumption.costLink")} <Link to="/fleet/consumables">{t("fuelMonth.consumption.costLinkText")}</Link>
            </p>
            {c.interventions.length === 0 ? (
              <p className="muted">{t("upkeep.empty")}</p>
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("fuelMonth.consumption.date")}</th>
                      <th scope="col">{t("fuelMonth.consumption.intervention")}</th>
                      <th scope="col">{t("fuelMonth.consumption.vehicles")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.litres")}</th>
                      <th scope="col">{t("fuelMonth.reconcile.cost")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {c.interventions.map((i) => (
                      <tr key={i.incident_id}>
                        <td>{i.at ? fmt.date(i.at) : "—"}</td>
                        <th scope="row" dir="auto">
                          {i.title ?? i.category ?? "—"}
                          {i.estimated && <span className="pill tone-amber">{t("fuelMonth.consumption.estimated")}</span>}
                        </th>
                        <td>{fmt.number(i.vehicles)}</td>
                        <td>{fmt.number(i.litres)}</td>
                        <td>{d(i.cost)}</td>
                      </tr>
                    ))}
                    <tr>
                      <td />
                      <th scope="row">{t("fuelMonth.consumption.outsideRow")}</th>
                      <td />
                      <td>{fmt.number(c.outside_missions_l)}</td>
                      <td />
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
