// covers: OS11 package B (Yamen 2026-11-19): the odometer of the vehicles and its correction, the oil changes and their
// reminders, the fuel vouchers and the refuels they authorise, the consumption against the norms, and the cost of each
// vehicle (fuel and oil entered here, maintenance and parts counted from the workshop records of OS3). Each directorate
// sees its own vehicles; the central room and the inspector general see all; the system administrator holds every tab
// and button (catalogue keys «tracking.*»). Every table exports as CSV, Excel and PDF; a voucher prints as a PDF.
import type { TFunction } from "i18next";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { InlineDialog } from "./Phase9Bits";
import { Stepper } from "./Stepper";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { fleetKeys } from "../lib/fleet";
import {
  daysBefore,
  isoDay,
  OIL_TONE,
  upkeepKeys,
  useFuelTypes,
  VOUCHER_STATES,
  VOUCHER_TONE,
  type BoardRow,
  type FleetSettings,
  type FuelType,
  type KindRule,
  type OilChange,
  type OilRow,
  type Period,
  type Voucher,
  type VoucherState,
} from "../lib/fleetUpkeep";
import { saveDownload } from "../lib/layersApi";
import { useFormat, useGouvernorats } from "../lib/hooks";

const ALL = ["tracking"] as const;

function useRoles() {
  const { user } = useAuth();
  return { roles: user?.identity.roles ?? [], national: user?.identity.national ?? false };
}

export function vehicleName(r: { code: string | null; label: string }): string {
  return r.code ? `${r.code} · ${r.label}` : r.label;
}

function Corrected() {
  const { t } = useTranslation();
  return (
    <span className="pill tone-violet" title={t("upkeep.correctedHint")}>
      {t("upkeep.corrected")}
    </span>
  );
}

/** The period of a tab (from, to), the same two fields on every tab. */
export function PeriodFields({ period, onChange }: { period: Required<Pick<Period, "start" | "end">>; onChange: (p: { start: string; end: string }) => void }) {
  const { t } = useTranslation();
  const from = useId();
  const to = useId();
  return (
    <>
      <div className="field">
        <label htmlFor={from}>{t("upkeep.from")}</label>
        <input id={from} type="date" value={period.start} max={period.end} onChange={(e) => e.target.value && onChange({ ...period, start: e.target.value })} />
      </div>
      <div className="field">
        <label htmlFor={to}>{t("upkeep.to")}</label>
        <input id={to} type="date" value={period.end} min={period.start} max={isoDay()} onChange={(e) => e.target.value && onChange({ ...period, end: e.target.value })} />
      </div>
    </>
  );
}

/** The search of a tab (the button «البحث» of the page, catalogue key «tracking.search»): the vehicle or its unit. */
export function SearchField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const { t } = useTranslation();
  const id = useId();
  const allowed = useCan("tracking.search", true);
  if (!allowed) return null;
  return (
    <div className="field">
      <label htmlFor={id}>{t("upkeep.search")}</label>
      <input id={id} type="search" data-feature="tracking.search" value={value} placeholder={t("upkeep.searchHint")} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

export function matches(r: { code: string | null; label: string; unit_name?: string }, text: string): boolean {
  const s = text.trim().toLowerCase();
  if (!s) return true;
  return [r.code ?? "", r.label, r.unit_name ?? ""].some((x) => x.toLowerCase().includes(s));
}

function usePeriod(days = 30) {
  const end = isoDay();
  const [period, setPeriod] = useState({ start: daysBefore(end, days - 1), end });
  return [period, setPeriod] as const;
}

export function MutationError({ error }: { error: unknown }) {
  const { t } = useTranslation();
  if (!error) return null;
  return (
    <p className="alert alert--error" role="alert">
      {t(errorMessageKey(error))}
    </p>
  );
}

export function Kpi({ value, label, tone }: { value: ReactNode; label: string; tone?: string }) {
  return (
    <div className={`kpi card${tone ? ` tone-${tone}` : ""}`}>
      <span className="kpi__value">{value}</span>
      <span className="kpi__label">{label}</span>
    </div>
  );
}

// ---------------------------------------------------------------- the odometer

export function OdometerView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const { roles } = useRoles();
  const [period, setPeriod] = usePeriod();
  const [search, setSearch] = useState("");
  const [fixing, setFixing] = useState<BoardRow | null>(null);
  const canFix = useCan("tracking.odo_fix", roles.includes("sysadmin"));
  const p: Period = { ...period, gouvernorat };
  const board = useQuery({ queryKey: upkeepKeys.odometer(p), queryFn: ({ signal }) => api.odometerBoard(p, signal) });
  const fixes = useQuery({ queryKey: upkeepKeys.fixes(), queryFn: ({ signal }) => api.odometerFixes(undefined, signal) });
  const rows = (board.data ?? []).filter((r) => matches(r, search));
  return (
    <div className="upkeep-view">
      <p className="muted">{t("upkeep.odometer.intro")}</p>
      <div className="filters__row">
        <PeriodFields period={period} onChange={setPeriod} />
        <SearchField value={search} onChange={setSearch} />
      </div>
      <section className="card" aria-labelledby="upkeep-odometer">
        <div className="card__head">
          <h2 id="upkeep-odometer">{t("upkeep.odometer.title", { n: rows.length })}</h2>
          <ExportButtons label={t("upkeep.export")} file={(format) => api.exportOdometer(p, format)} />
        </div>
        {board.isPending && <Loading />}
        {board.isError && <ErrorBox error={board.error} onRetry={() => void board.refetch()} />}
        {board.data && rows.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
        {rows.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("upkeep.vehicle")}</th>
                  <th scope="col">{t("upkeep.odometer.positioning")}</th>
                  <th scope="col">{t("upkeep.odometer.lastPlace")}</th>
                  <th scope="col">{t("upkeep.odometer.start", { day: fmt.date(period.start) })}</th>
                  <th scope="col">{t("upkeep.odometer.end", { day: fmt.date(period.end) })}</th>
                  <th scope="col">{t("upkeep.odometer.km")}</th>
                  <th scope="col">{t("upkeep.odometer.kmDay")}</th>
                  {canFix && <th scope="col">{t("upkeep.actions")}</th>}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <th scope="row" dir="auto">
                      {vehicleName(r)} {r.corrected && <Corrected />}
                      <span className="muted inventory-sub">{r.unit_name}</span>
                    </th>
                    <td>
                      <span className={`pill tone-${r.tracked ? "green" : "slate"}`}>{t(`upkeep.odometer.mode.${r.tracked ? "gps" : r.positioning}`)}</span>
                    </td>
                    <td>
                      {r.location_at ? (
                        <>
                          {fmt.dateTime(r.location_at)}{" "}
                          <span className="muted inventory-sub">{t(`upkeep.odometer.source.${r.location_source ?? "phone"}`)}</span>
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>{r.odometer_start !== null ? fmt.number(r.odometer_start) : "—"}</td>
                    <td>{r.odometer_end !== null ? fmt.number(r.odometer_end) : "—"}</td>
                    <td>{r.km !== null ? fmt.number(r.km) : "—"}</td>
                    <td>{r.km_day !== null ? fmt.decimal(r.km_day) : "—"}</td>
                    {canFix && (
                      <td>
                        {r.tracked && (
                          <button type="button" className="btn btn--small btn--ghost" data-feature="tracking.odo_fix" onClick={() => setFixing(r)}>
                            {t("upkeep.odometer.fix")}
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
      </section>
      {fixing && <OdoFixDialog row={fixing} onClose={() => setFixing(null)} />}
      <section className="card" aria-labelledby="upkeep-fixes">
        <div className="card__head">
          <h2 id="upkeep-fixes">{t("upkeep.odometer.fixes")}</h2>
          <ExportButtons label={t("upkeep.export")} file={(format) => api.exportOdometerFixes(format)} />
        </div>
        {fixes.isError && <ErrorBox error={fixes.error} onRetry={() => void fixes.refetch()} />}
        {fixes.data && fixes.data.length === 0 && <p className="muted">{t("upkeep.odometer.noFixes")}</p>}
        {fixes.data && fixes.data.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("upkeep.vehicle")}</th>
                  <th scope="col">{t("upkeep.odometer.readAt")}</th>
                  <th scope="col">{t("upkeep.odometer.trackerKm")}</th>
                  <th scope="col">{t("upkeep.odometer.offset")}</th>
                  <th scope="col">{t("upkeep.odometer.correctKm")}</th>
                  <th scope="col">{t("upkeep.reason")}</th>
                  <th scope="col">{t("upkeep.by")}</th>
                </tr>
              </thead>
              <tbody>
                {fixes.data.map((f) => (
                  <tr key={f.id}>
                    <th scope="row" dir="auto">
                      {vehicleName(f)}
                    </th>
                    <td>{fmt.dateTime(f.read_at)}</td>
                    <td>{fmt.decimal(f.tracker_km)}</td>
                    <td dir="ltr">{fmt.signed(f.offset_km)}</td>
                    <td>{fmt.number(f.correct_km)}</td>
                    <td dir="auto">{f.reason}</td>
                    <td dir="auto">{f.created_by_name ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function OdoFixDialog({ row, onClose }: { row: BoardRow; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const kmId = useId();
  const atId = useId();
  const reasonId = useId();
  const [km, setKm] = useState<number | null>(row.odometer_end);
  const [at, setAt] = useState("");
  const [reason, setReason] = useState("");
  const save = useMutation({
    mutationFn: () =>
      api.fixOdometer(row.id, { correct_km: km ?? 0, reason: reason.trim(), ...(at ? { read_at: new Date(at).toISOString() } : {}) }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      void qc.invalidateQueries({ queryKey: fleetKeys.all });
      onClose();
    },
  });
  const valid = km !== null && reason.trim().length >= 3;
  return (
    <InlineDialog title={t("upkeep.odometer.fixTitle", { vehicle: vehicleName(row) })} onClose={onClose}>
      <p className="muted">{t("upkeep.odometer.fixIntro")}</p>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          if (valid) save.mutate();
        }}
      >
        <div className="field">
          <label htmlFor={kmId}>
            {t("upkeep.odometer.correctKm")} <span className="required">*</span>
          </label>
          <Stepper id={kmId} value={km} onChange={setKm} min={0} max={5_000_000} step={1} unit={t("upkeep.kmUnit")} required className="stepper--wide" />
        </div>
        <div className="field">
          <label htmlFor={atId}>{t("upkeep.odometer.readAt")}</label>
          <input id={atId} type="datetime-local" value={at} max={`${isoDay()}T23:59`} onChange={(e) => setAt(e.target.value)} />
          <span className="muted">{t("upkeep.odometer.readAtHint")}</span>
        </div>
        <div className="field">
          <label htmlFor={reasonId}>
            {t("upkeep.reason")}
          </label>
          <textarea id={reasonId} value={reason} maxLength={300} required onChange={(e) => setReason(e.target.value)} />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" disabled={!valid || save.isPending}>
          {t("upkeep.odometer.fixSave")}
        </button>
      </form>
    </InlineDialog>
  );
}

// ---------------------------------------------------------------- oil

export function OilView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const gouvernorats = useGouvernorats();
  const { roles, national } = useRoles();
  const [params] = useSearchParams();
  const only = params.get("vehicle");
  const [search, setSearch] = useState("");
  const [adding, setAdding] = useState<OilRow | null>(null);
  const [history, setHistory] = useState<OilRow | null>(null);
  const writer = ["sysadmin", "maintenance_officer", "ops_manager", "operator"].some((r) => roles.includes(r));
  const canAdd = useCan("tracking.oil_add", writer);
  const canSettings = useCan("tracking.fleet_settings", national && ["sysadmin", "maintenance_officer"].some((r) => roles.includes(r)));
  const board = useQuery({ queryKey: upkeepKeys.oil(gouvernorat), queryFn: ({ signal }) => api.oilBoard(gouvernorat, signal) });
  const summary = useQuery({ queryKey: upkeepKeys.oilSummary, queryFn: ({ signal }) => api.oilSummary(signal), enabled: national });
  const all = board.data ?? [];
  const rows = all.filter((r) => (only ? r.id === only : matches(r, search)));
  const count = (s: OilRow["state"]) => all.filter((r) => r.state === s).length;
  return (
    <div className="upkeep-view">
      <p className="muted">{t("upkeep.oil.intro")}</p>
      <div className="kpis">
        <Kpi value={fmt.number(count("over"))} label={t("upkeep.oil.state.over")} tone="red" />
        <Kpi value={fmt.number(count("due"))} label={t("upkeep.oil.state.due")} tone="amber" />
        <Kpi value={fmt.number(count("unregistered"))} label={t("upkeep.oil.state.unregistered")} />
        <Kpi value={fmt.number(count("ok"))} label={t("upkeep.oil.state.ok")} tone="green" />
      </div>
      <div className="filters__row">
        <SearchField value={search} onChange={setSearch} />
        {only && (
          <Link className="btn btn--small btn--ghost" to="/fleet/tracking/oil">
            {t("upkeep.oil.showAll")}
          </Link>
        )}
      </div>
      <section className="card" aria-labelledby="upkeep-oil">
        <div className="card__head">
          <h2 id="upkeep-oil">{t("upkeep.oil.title", { n: rows.length })}</h2>
          <ExportButtons label={t("upkeep.export")} file={(format) => api.exportOil(gouvernorat, format)} />
        </div>
        {board.isPending && <Loading />}
        {board.isError && <ErrorBox error={board.error} onRetry={() => void board.refetch()} />}
        {board.data && rows.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
        {rows.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("upkeep.vehicle")}</th>
                  <th scope="col">{t("upkeep.oil.plan")}</th>
                  <th scope="col">{t("upkeep.oil.last")}</th>
                  <th scope="col">{t("upkeep.oil.odometer")}</th>
                  <th scope="col">{t("upkeep.oil.left")}</th>
                  <th scope="col">{t("upkeep.oil.daysLeft")}</th>
                  <th scope="col">{t("upkeep.state")}</th>
                  <th scope="col">{t("upkeep.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <th scope="row" dir="auto">
                      {vehicleName(r)} {r.corrected && <Corrected />}
                      <span className="muted inventory-sub">{r.unit_name}</span>
                    </th>
                    <td>{fmt.number(r.plan_km)}</td>
                    <td>{r.last_on ? `${fmt.date(r.last_on)} · ${fmt.number(r.last_km ?? 0)}` : "—"}</td>
                    <td>
                      {r.odometer_km !== null ? fmt.number(r.odometer_km) : "—"}
                      {r.reading_old && <span className="pill tone-amber">{t("upkeep.oil.readingOld")}</span>}
                    </td>
                    <td dir="ltr">{r.left_km !== null ? fmt.number(r.left_km) : "—"}</td>
                    <td>{r.days_left !== null ? fmt.number(r.days_left) : "—"}</td>
                    <td>
                      <span className={`pill tone-${OIL_TONE[r.state]}`}>{t(`upkeep.oil.state.${r.state}`)}</span>
                      {r.next_reminder_km !== null && (
                        <span className="muted inventory-sub">{t("upkeep.oil.nextReminder", { km: fmt.number(r.next_reminder_km) })}</span>
                      )}
                      {r.central && <span className="pill tone-red">{t("upkeep.oil.central")}</span>}
                    </td>
                    <td>
                      {canAdd && (
                        <button type="button" className="btn btn--small btn--primary" data-feature="tracking.oil_add" onClick={() => setAdding(r)}>
                          {t("upkeep.oil.add")}
                        </button>
                      )}{" "}
                      {r.registered && (
                        <button type="button" className="btn btn--small btn--ghost" onClick={() => setHistory(r)}>
                          {t("upkeep.oil.history")}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {adding && <OilDialog row={adding} onClose={() => setAdding(null)} />}
      {history && <OilHistory row={history} onClose={() => setHistory(null)} />}
      {national && summary.data && summary.data.length > 0 && (
        <section className="card" aria-labelledby="upkeep-oil-summary">
          <div className="card__head">
            <h2 id="upkeep-oil-summary">{t("upkeep.oil.summary")}</h2>
            <ExportButtons label={t("upkeep.export")} file={(format) => api.exportOilSummary(format)} />
          </div>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("filters.gouvernorat")}</th>
                  <th scope="col">{t("upkeep.oil.vehicles")}</th>
                  <th scope="col">{t("upkeep.oil.state.over")}</th>
                  <th scope="col">{t("upkeep.oil.soon")}</th>
                  <th scope="col">{t("upkeep.oil.state.unregistered")}</th>
                  <th scope="col">{t("upkeep.oil.carL")}</th>
                  <th scope="col">{t("upkeep.oil.truckL")}</th>
                </tr>
              </thead>
              <tbody>
                {summary.data.map((g) => (
                  <tr key={g.gouvernorat_code}>
                    <th scope="row">{gouvernorats.nameOf(g.gouvernorat_code)}</th>
                    <td>{fmt.number(g.vehicles)}</td>
                    <td>
                      {fmt.number(g.over)} {g.central > 0 && <span className="pill tone-red">{t("upkeep.oil.centralN", { n: g.central })}</span>}
                    </td>
                    <td>{fmt.number(g.soon)}</td>
                    <td>{fmt.number(g.unregistered)}</td>
                    <td>{fmt.decimal(g.car_l)}</td>
                    <td>{fmt.decimal(g.truck_l)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {canSettings && <SettingsCard />}
    </div>
  );
}

function OilDialog({ row, change, onClose }: { row: { id: string; code: string | null; label: string; odometer_km: number | null; plan_km: number }; change?: OilChange; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const dayId = useId();
  const kmId = useId();
  const planId = useId();
  const litresId = useId();
  const costId = useId();
  const gradeId = useId();
  const noteId = useId();
  const [day, setDay] = useState(change?.done_on ?? isoDay());
  const [km, setKm] = useState<number | null>(change?.odometer_km ?? row.odometer_km);
  const [plan, setPlan] = useState<number | null>(change?.plan_km ?? row.plan_km);
  const [litres, setLitres] = useState<number | null>(change?.litres ?? null);
  const [cost, setCost] = useState<number | null>(change?.cost ?? null);
  const [grade, setGrade] = useState(change?.grade ?? "");
  const [note, setNote] = useState(change?.note ?? "");
  const save = useMutation({
    mutationFn: () => {
      const body = { done_on: day, odometer_km: km, plan_km: plan, litres, cost, grade: grade.trim() || null, note: note.trim() || null };
      return change ? api.editOil(change.id, body) : api.recordOil(row.id, body);
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog title={t(change ? "upkeep.oil.editTitle" : "upkeep.oil.addTitle", { vehicle: vehicleName(row) })} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <div className="field">
          <label htmlFor={dayId}>
            {t("upkeep.oil.doneOn")}
          </label>
          <input id={dayId} type="date" required value={day} max={isoDay()} onChange={(e) => setDay(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={kmId}>
            {t("upkeep.oil.odometerAt")} <span className="required">*</span>
          </label>
          <Stepper id={kmId} value={km} onChange={setKm} min={0} max={5_000_000} step={100} unit={t("upkeep.kmUnit")} required className="stepper--wide" />
        </div>
        <div className="field">
          <label htmlFor={planId}>{t("upkeep.oil.plan")}</label>
          <Stepper id={planId} value={plan} onChange={setPlan} min={1000} max={100_000} step={500} unit={t("upkeep.kmUnit")} className="stepper--wide" />
        </div>
        <div className="field">
          <label htmlFor={litresId}>{t("upkeep.oil.litres")}</label>
          <Stepper id={litresId} value={litres} onChange={setLitres} onClear={() => setLitres(null)} min={1} max={200} step={1} unit={t("upkeep.litreUnit")} />
        </div>
        <div className="field">
          <label htmlFor={costId}>{t("upkeep.oil.cost")}</label>
          <Stepper id={costId} value={cost} onChange={setCost} onClear={() => setCost(null)} min={0} max={1_000_000} step={5} unit={t("upkeep.dinarUnit")} />
        </div>
        <div className="field">
          <label htmlFor={gradeId}>{t("upkeep.oil.grade")}</label>
          <input id={gradeId} value={grade} maxLength={40} dir="ltr" placeholder="15W-40" onChange={(e) => setGrade(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={noteId}>{t("upkeep.note")}</label>
          <textarea id={noteId} value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" disabled={km === null || save.isPending}>
          {t("upkeep.save")}
        </button>
      </form>
    </InlineDialog>
  );
}

function OilHistory({ row, onClose }: { row: OilRow; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const { roles } = useRoles();
  const writer = ["sysadmin", "maintenance_officer", "ops_manager", "operator"].some((r) => roles.includes(r));
  const canEdit = useCan("tracking.oil_edit", writer);
  const canDelete = useCan("tracking.oil_delete", ["sysadmin", "maintenance_officer", "ops_manager", "operator"].some((r) => roles.includes(r)));
  const [editing, setEditing] = useState<OilChange | null>(null);
  const q = useQuery({ queryKey: upkeepKeys.oilHistory(row.id), queryFn: ({ signal }) => api.oilHistory(row.id, signal) });
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteOil(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ALL }),
  });
  return (
    <InlineDialog title={t("upkeep.oil.historyTitle", { vehicle: vehicleName(row) })} onClose={onClose}>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      <MutationError error={remove.error} />
      {q.data && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("upkeep.oil.doneOn")}</th>
                <th scope="col">{t("upkeep.oil.odometerAt")}</th>
                <th scope="col">{t("upkeep.oil.plan")}</th>
                <th scope="col">{t("upkeep.oil.litres")}</th>
                <th scope="col">{t("upkeep.oil.cost")}</th>
                <th scope="col">{t("upkeep.by")}</th>
                {(canEdit || canDelete) && <th scope="col">{t("upkeep.actions")}</th>}
              </tr>
            </thead>
            <tbody>
              {q.data.map((c) => (
                <tr key={c.id}>
                  <th scope="row">{fmt.date(c.done_on)}</th>
                  <td>{fmt.number(c.odometer_km)}</td>
                  <td>{fmt.number(c.plan_km)}</td>
                  <td>{c.litres !== null ? fmt.decimal(c.litres) : "—"}</td>
                  <td>{c.cost !== null ? fmt.dinars(Math.round(c.cost * 1000)) : "—"}</td>
                  <td dir="auto">{c.created_by_name ?? "—"}</td>
                  {(canEdit || canDelete) && (
                    <td>
                      {canEdit && (
                        <button type="button" className="btn btn--small btn--ghost" data-feature="tracking.oil_edit" onClick={() => setEditing(c)}>
                          {t("upkeep.edit")}
                        </button>
                      )}{" "}
                      {canDelete && (
                        <button type="button" className="btn btn--small btn--danger" data-feature="tracking.oil_delete" disabled={remove.isPending} onClick={() => remove.mutate(c.id)}>
                          {t("upkeep.delete")}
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
      {editing && <OilDialog row={row} change={editing} onClose={() => setEditing(null)} />}
    </InlineDialog>
  );
}

// ---------------------------------------------------------------- fuel vouchers

export function VouchersView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const { roles } = useRoles();
  const [period, setPeriod] = usePeriod();
  const [state, setState] = useState<VoucherState | null>(null);
  const [search, setSearch] = useState("");
  const [refuelling, setRefuelling] = useState<Voucher | null>(null);
  const { nameOf: fuelName } = useFuelTypes();
  const [cancelling, setCancelling] = useState<Voucher | null>(null);
  const [issuing, setIssuing] = useState(false);
  const stateName = useId();
  const writer = ["sysadmin", "maintenance_officer", "ops_manager"].some((r) => roles.includes(r));
  const canIssue = useCan("tracking.voucher_issue", writer);
  const canRefuel = useCan("tracking.refuel", writer);
  const canCancel = useCan("tracking.voucher_cancel", writer);
  const p: Period = { ...period, gouvernorat };
  const list = useQuery({ queryKey: upkeepKeys.vouchers(p, state), queryFn: ({ signal }) => api.vouchers(p, state, signal) });
  const rows = (list.data ?? []).filter((v) => matches(v, search) || v.number.toLowerCase().includes(search.trim().toLowerCase()));
  const print = useMutation({ mutationFn: (v: Voucher) => api.voucherPdf(v.id, v.number), onSuccess: saveDownload });
  return (
    <div className="upkeep-view">
      <p className="muted">{t("upkeep.vouchers.intro")}</p>
      <div className="filters__row">
        <PeriodFields period={period} onChange={setPeriod} />
        <SearchField value={search} onChange={setSearch} />
      </div>
      <fieldset className="segmented">
        <legend className="visually-hidden">{t("upkeep.state")}</legend>
        {[null, ...VOUCHER_STATES].map((s) => (
          <label key={s ?? "all"} className="segmented__item">
            <input type="radio" name={`${stateName}-state`} checked={state === s} onChange={() => setState(s)} />
            <span>{t(s ? `upkeep.vouchers.state.${s}` : "upkeep.vouchers.all")}</span>
          </label>
        ))}
      </fieldset>
      <section className="card" aria-labelledby="upkeep-vouchers">
        <div className="card__head">
          <h2 id="upkeep-vouchers">{t("upkeep.vouchers.title", { n: rows.length })}</h2>
          {canIssue && (
            <button type="button" className="btn btn--primary btn--small" data-feature="tracking.voucher_issue" onClick={() => setIssuing(true)}>
              {t("upkeep.vouchers.issue")}
            </button>
          )}
          <ExportButtons label={t("upkeep.export")} file={(format) => api.exportVouchers(p, state, format)} />
        </div>
        <MutationError error={print.error} />
        {list.isPending && <Loading />}
        {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
        {list.data && rows.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
        {rows.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("upkeep.vouchers.number")}</th>
                  <th scope="col">{t("upkeep.vehicle")}</th>
                  <th scope="col">{t("upkeep.vouchers.litres")}</th>
                  <th scope="col">{t("upkeep.fuelType")}</th>
                  <th scope="col">{t("upkeep.vouchers.issuedOn")}</th>
                  <th scope="col">{t("upkeep.vouchers.refuel")}</th>
                  <th scope="col">{t("upkeep.state")}</th>
                  <th scope="col">{t("upkeep.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((v) => {
                  const open = v.state === "issued" || v.state === "late";
                  return (
                    <tr key={v.id}>
                      <th scope="row" dir="ltr">
                        {v.number}
                      </th>
                      <td dir="auto">
                        {vehicleName(v)}
                        <span className="muted inventory-sub">{v.unit_name}</span>
                      </td>
                      <td>{fmt.number(v.litres)}</td>
                      <td dir="auto">{fuelName(v.fuel_type)}</td>
                      <td>
                        {fmt.date(v.issued_on)}
                        <span className="muted inventory-sub">{v.issued_by_name ?? ""}</span>
                      </td>
                      <td>
                        {v.used_on ? (
                          <>
                            {fmt.date(v.used_on)} · {fmt.decimal(v.litres_given ?? 0)} {t("upkeep.litreUnit")}
                            <span className="muted inventory-sub">
                              {v.cost !== null ? fmt.dinars(Math.round(v.cost * 1000)) : ""} {v.station ?? ""}
                            </span>
                          </>
                        ) : v.cancel_reason ? (
                          <span className="muted" dir="auto">
                            {v.cancel_reason}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td>
                        <span className={`pill tone-${VOUCHER_TONE[v.state]}`}>{t(`upkeep.vouchers.state.${v.state}`)}</span>
                      </td>
                      <td>
                        <button type="button" className="btn btn--small btn--ghost" disabled={print.isPending} onClick={() => print.mutate(v)}>
                          {t("upkeep.vouchers.print")}
                        </button>{" "}
                        {open && canRefuel && (
                          <button type="button" className="btn btn--small btn--primary" data-feature="tracking.refuel" onClick={() => setRefuelling(v)}>
                            {t("upkeep.vouchers.recordRefuel")}
                          </button>
                        )}{" "}
                        {open && canCancel && (
                          <button type="button" className="btn btn--small btn--danger" data-feature="tracking.voucher_cancel" onClick={() => setCancelling(v)}>
                            {t("upkeep.vouchers.cancel")}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {issuing && <IssueDialog gouvernorat={gouvernorat} onClose={() => setIssuing(false)} />}
      {refuelling && <RefuelDialog voucher={refuelling} gouvernorat={gouvernorat} onClose={() => setRefuelling(null)} />}
      {cancelling && <CancelDialog voucher={cancelling} onClose={() => setCancelling(null)} />}
    </div>
  );
}

function useVehicleChoices(gouvernorat: number | null) {
  const { api } = useServices();
  const q = useQuery({ queryKey: fleetKeys.vehicles(gouvernorat), queryFn: ({ signal }) => api.fleetVehicles(gouvernorat, signal) });
  return useMemo(() => (q.data?.items ?? []).filter((v) => v.state !== "retired"), [q.data]);
}

function IssueDialog({ gouvernorat, onClose }: { gouvernorat: number | null; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const vehicleId = useId();
  const litresId = useId();
  const choices = useVehicleChoices(gouvernorat);
  const [vehicle, setVehicle] = useState("");
  const [litres, setLitres] = useState<number | null>(40);
  const save = useMutation({
    mutationFn: () => api.issueVoucher({ resource_id: vehicle, litres: litres ?? 0 }),
    onSuccess: (v) => {
      void qc.invalidateQueries({ queryKey: ALL });
      void api.voucherPdf(v.id, v.number).then(saveDownload, () => undefined);
      onClose();
    },
  });
  return (
    <InlineDialog title={t("upkeep.vouchers.issue")} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          if (vehicle && litres) save.mutate();
        }}
      >
        <div className="field">
          <label htmlFor={vehicleId}>
            {t("upkeep.vehicle")}
          </label>
          <select id={vehicleId} required value={vehicle} onChange={(e) => setVehicle(e.target.value)}>
            <option value="">{t("upkeep.pickVehicle")}</option>
            {choices.map((v) => (
              <option key={v.id} value={v.id}>
                {v.code ? `${v.code} · ${v.label}` : v.label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={litresId}>
            {t("upkeep.vouchers.litres")} <span className="required">*</span>
          </label>
          <Stepper id={litresId} value={litres} onChange={setLitres} min={1} max={2000} step={5} unit={t("upkeep.litreUnit")} required />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" disabled={!vehicle || !litres || save.isPending}>
          {t("upkeep.vouchers.issueSave")}
        </button>
      </form>
    </InlineDialog>
  );
}

function RefuelDialog({ voucher, gouvernorat, onClose }: { voucher: Voucher; gouvernorat: number | null; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const vehicleId = useId();
  const litresId = useId();
  const dayId = useId();
  const kmId = useId();
  const stationId = useId();
  const choices = useVehicleChoices(gouvernorat);
  // The vehicle is picked again at the pump, not copied from the voucher: a voucher used for another vehicle is refused.
  const [vehicle, setVehicle] = useState("");
  const [litres, setLitres] = useState<number | null>(voucher.litres);
  const [day, setDay] = useState(isoDay());
  const [km, setKm] = useState<number | null>(null);
  const [station, setStation] = useState("");
  const save = useMutation({
    mutationFn: () =>
      api.refuel(voucher.id, { resource_id: vehicle, litres_given: litres ?? 0, used_on: day, odometer_km: km, station: station.trim() || null }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog title={t("upkeep.vouchers.refuelTitle", { number: voucher.number })} onClose={onClose}>
      <p className="muted">{t("upkeep.vouchers.refuelIntro", { litres: voucher.litres })}</p>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          if (vehicle && litres) save.mutate();
        }}
      >
        <div className="field">
          <label htmlFor={vehicleId}>
            {t("upkeep.vouchers.refuelVehicle")}
          </label>
          <select id={vehicleId} required value={vehicle} onChange={(e) => setVehicle(e.target.value)}>
            <option value="">{t("upkeep.pickVehicle")}</option>
            {choices.map((v) => (
              <option key={v.id} value={v.id}>
                {v.code ? `${v.code} · ${v.label}` : v.label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={litresId}>
            {t("upkeep.vouchers.litresGiven")} <span className="required">*</span>
          </label>
          <Stepper id={litresId} value={litres} onChange={setLitres} min={1} max={voucher.litres} step={1} unit={t("upkeep.litreUnit")} required />
        </div>
        <div className="field">
          <label htmlFor={dayId}>{t("upkeep.vouchers.usedOn")}</label>
          <input id={dayId} type="date" value={day} min={voucher.issued_on} max={isoDay()} onChange={(e) => setDay(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={kmId}>{t("upkeep.vouchers.odometer")}</label>
          <Stepper id={kmId} value={km} onChange={setKm} onClear={() => setKm(null)} min={0} max={5_000_000} step={100} unit={t("upkeep.kmUnit")} className="stepper--wide" />
        </div>
        <div className="field">
          <label htmlFor={stationId}>{t("upkeep.vouchers.station")}</label>
          <input id={stationId} value={station} maxLength={120} onChange={(e) => setStation(e.target.value)} />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--primary" disabled={!vehicle || !litres || save.isPending}>
          {t("upkeep.vouchers.recordRefuel")}
        </button>
      </form>
    </InlineDialog>
  );
}

function CancelDialog({ voucher, onClose }: { voucher: Voucher; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const reasonId = useId();
  const [reason, setReason] = useState("");
  const save = useMutation({
    mutationFn: () => api.cancelVoucher(voucher.id, reason.trim()),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ALL });
      onClose();
    },
  });
  return (
    <InlineDialog title={t("upkeep.vouchers.cancelTitle", { number: voucher.number })} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          if (reason.trim().length >= 3) save.mutate();
        }}
      >
        <div className="field">
          <label htmlFor={reasonId}>
            {t("upkeep.reason")}
          </label>
          <textarea id={reasonId} required value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} />
        </div>
        <MutationError error={save.error} />
        <button type="submit" className="btn btn--danger" disabled={reason.trim().length < 3 || save.isPending}>
          {t("upkeep.vouchers.cancel")}
        </button>
      </form>
    </InlineDialog>
  );
}

// ---------------------------------------------------------------- fuel and consumption

export function FuelView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const [period, setPeriod] = usePeriod();
  const [search, setSearch] = useState("");
  const p: Period = { ...period, gouvernorat };
  const q = useQuery({ queryKey: upkeepKeys.fuel(p), queryFn: ({ signal }) => api.fuelBoard(p, signal) });
  const { nameOf: fuelName } = useFuelTypes();
  const rows = (q.data?.rows ?? []).filter((r) => matches(r, search));
  return (
    <div className="upkeep-view">
      <p className="muted">{t("upkeep.fuel.intro")}</p>
      <div className="filters__row">
        <PeriodFields period={period} onChange={setPeriod} />
        <SearchField value={search} onChange={setSearch} />
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && (
        <>
          <div className="kpis">
            <Kpi value={fmt.decimal(q.data.litres)} label={t("upkeep.fuel.litres")} />
            <Kpi value={fmt.dinars(Math.round(q.data.cost * 1000))} label={t("upkeep.fuel.cost")} />
            {q.data.fuels.map((f) => (
              <Kpi
                key={f.fuel_type}
                value={`${fmt.decimal(f.litres)} ${t("upkeep.litreUnit")}`}
                label={t("upkeep.fuel.byFuel", { fuel: fuelName(f.fuel_type), price: fmt.dinars(Math.round(f.price * 1000)) })}
              />
            ))}
            <Kpi value={fmt.number(q.data.anomalies.length)} label={t("upkeep.fuel.anomalies")} tone={q.data.anomalies.length ? "amber" : "green"} />
          </div>
          {q.data.anomalies.length > 0 && (
            <section className="card" aria-labelledby="upkeep-anomalies">
              <h2 id="upkeep-anomalies">{t("upkeep.fuel.anomalies")}</h2>
              <ul className="upkeep-anomalies">
                {q.data.anomalies.map((a, i) => (
                  <li key={`${a.kind}-${a.resource_id}-${i}`}>
                    <span className={`pill tone-${a.level}`}>{t(`upkeep.fuel.kind.${a.kind}`)}</span>{" "}
                    <span dir="auto">{vehicleName(a)}</span>{" "}
                    <span className="muted">
                      {t(`upkeep.fuel.detail.${a.kind}`, {
                        number: a.number ?? "",
                        litres: a.litres ?? 0,
                        tank: a.tank_l ?? 0,
                        l100: a.l100 ?? 0,
                        norm: a.norm ?? 0,
                        pct: a.deviation_pct ?? 0,
                        days: a.days ?? 0,
                        on: a.on ? fmt.date(a.on) : a.read_on ? fmt.date(a.read_on) : "—",
                      })}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section className="card" aria-labelledby="upkeep-fuel">
            <div className="card__head">
              <h2 id="upkeep-fuel">{t("upkeep.fuel.title", { n: rows.length })}</h2>
              <ExportButtons label={t("upkeep.export")} file={(format) => api.exportFuel(p, format)} />
            </div>
            {rows.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
            {rows.length > 0 && (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("upkeep.vehicle")}</th>
                      <th scope="col">{t("upkeep.fuelType")}</th>
                      <th scope="col">{t("upkeep.fuel.vouchers")}</th>
                      <th scope="col">{t("upkeep.fuel.litres")}</th>
                      <th scope="col">{t("upkeep.odometer.km")}</th>
                      <th scope="col">{t("upkeep.fuel.l100")}</th>
                      <th scope="col">{t("upkeep.fuel.norm")}</th>
                      <th scope="col">{t("upkeep.fuel.deviation")}</th>
                      <th scope="col">{t("upkeep.fuel.cost")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.id}>
                        <th scope="row" dir="auto">
                          {vehicleName(r)} {r.corrected && <Corrected />}
                          <span className="muted inventory-sub">{r.unit_name}</span>
                        </th>
                        <td dir="auto">{fuelName(r.fuel_type)}</td>
                        <td>{fmt.number(r.vouchers)}</td>
                        <td>{fmt.decimal(r.litres)}</td>
                        <td>{r.km !== null ? fmt.number(r.km) : "—"}</td>
                        <td>{r.l100 !== null ? fmt.decimal(r.l100) : "—"}</td>
                        <td>{r.norm !== null ? fmt.decimal(r.norm) : "—"}</td>
                        <td dir="ltr">
                          {r.deviation_pct !== null ? (
                            <span className={`pill tone-${r.deviation_pct >= 20 ? "red" : r.deviation_pct >= 10 ? "amber" : "green"}`}>{fmt.signed(r.deviation_pct)} %</span>
                          ) : (
                            "—"
                          )}
                        </td>
                        <td>{fmt.dinars(Math.round(r.cost * 1000))}</td>
                      </tr>
                    ))}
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

// ---------------------------------------------------------------- costs

/** «الماء (م³) 12 · المادة الرغوية (لتر) 40», in the order of the mission record. */
function consumablesText(used: Record<string, number>, t: TFunction, num: (n: number) => string): string {
  return Object.entries(used)
    .filter(([, v]) => v)
    .map(([k, v]) => `${t(`record.consumable.${k}`)} ${num(v)}`)
    .join(" · ");
}

export function CostsView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const [period, setPeriod] = usePeriod();
  const [search, setSearch] = useState("");
  const p: Period = { ...period, gouvernorat };
  const q = useQuery({ queryKey: upkeepKeys.costs(p), queryFn: ({ signal }) => api.costBoard(p, signal) });
  const rows = (q.data?.rows ?? []).filter((r) => matches(r, search));
  const d = (n: number) => fmt.dinars(Math.round(n * 1000));
  return (
    <div className="upkeep-view">
      <p className="muted">{t("upkeep.costs.intro")}</p>
      <div className="filters__row">
        <PeriodFields period={period} onChange={setPeriod} />
        <SearchField value={search} onChange={setSearch} />
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && (
        <>
          <div className="kpis">
            <Kpi value={fmt.number(q.data.totals.interventions)} label={t("upkeep.costs.interventions")} />
            <Kpi value={fmt.number(q.data.totals.repairs)} label={t("upkeep.costs.repairs")} />
            <Kpi value={d(q.data.totals.total)} label={t("upkeep.costs.total")} />
            <Kpi value={d(q.data.totals.fuel)} label={t("upkeep.costs.fuel")} />
            <Kpi value={d(q.data.totals.oil)} label={t("upkeep.costs.oil")} />
            <Kpi value={d(q.data.totals.maintenance + q.data.totals.parts)} label={t("upkeep.costs.workshop")} />
            <Kpi value={q.data.totals.per_km !== null ? d(q.data.totals.per_km) : "—"} label={t("upkeep.costs.perKm")} />
          </div>
          <p className="muted">{t("upkeep.costs.compare", { start: fmt.date(q.data.cmp_start), end: fmt.date(q.data.cmp_end), total: d(q.data.totals.previous) })}</p>
          <section className="card" aria-labelledby="upkeep-costs">
            <div className="card__head">
              <h2 id="upkeep-costs">{t("upkeep.costs.title", { n: rows.length })}</h2>
              <ExportButtons label={t("upkeep.export")} file={(format) => api.exportCosts(p, format)} />
            </div>
            {rows.length === 0 && <p className="muted">{t("upkeep.empty")}</p>}
            {rows.length > 0 && (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("upkeep.vehicle")}</th>
                      <th scope="col">{t("upkeep.costs.interventions")}</th>
                      <th scope="col">{t("upkeep.odometer.km")}</th>
                      <th scope="col">{t("upkeep.costs.consumables")}</th>
                      <th scope="col">{t("upkeep.costs.repairs")}</th>
                      <th scope="col">{t("upkeep.costs.fuel")}</th>
                      <th scope="col">{t("upkeep.costs.oil")}</th>
                      <th scope="col">{t("upkeep.costs.maintenance")}</th>
                      <th scope="col">{t("upkeep.costs.parts")}</th>
                      <th scope="col">{t("upkeep.costs.total")}</th>
                      <th scope="col">{t("upkeep.costs.perKm")}</th>
                      <th scope="col">{t("upkeep.costs.previous")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.id}>
                        <th scope="row" dir="auto">
                          {vehicleName(r)}
                          <span className="muted inventory-sub">{r.unit_name}</span>
                        </th>
                        <td>
                          {fmt.number(r.interventions)}
                          {r.missions !== r.interventions && <span className="muted inventory-sub">{t("upkeep.costs.missions", { n: r.missions })}</span>}
                        </td>
                        <td>{r.km !== null ? fmt.number(r.km) : "—"}</td>
                        <td dir="auto">{consumablesText(r.consumables, t, (n) => fmt.number(n)) || "—"}</td>
                        <td dir="auto">
                          {fmt.number(r.repairs)}
                          {r.spare_parts.length > 0 && (
                            <span className="muted inventory-sub">
                              {r.spare_parts.map((s) => `${s.name}${s.ref ? ` (${s.ref})` : ""} × ${fmt.number(s.qty)}${s.unit ? ` ${s.unit}` : ""}`).join("، ")}
                            </span>
                          )}
                        </td>
                        <td>{d(r.fuel)}</td>
                        <td>{d(r.oil)}</td>
                        <td>{d(r.maintenance)}</td>
                        <td>{d(r.parts)}</td>
                        <td>
                          <strong>{d(r.total)}</strong>
                        </td>
                        <td>{r.per_km !== null ? d(r.per_km) : "—"}</td>
                        <td>
                          {d(r.previous)}{" "}
                          {r.change_pct !== null && (
                            <span className={`pill tone-${r.change_pct > 0 ? "amber" : "green"}`} dir="ltr">
                              {fmt.signed(r.change_pct)} %
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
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

// ---------------------------------------------------------------- settings (national, maintenance department)

type NumberKey = Exclude<keyof FleetSettings, "updated_by_name" | "rules" | "fuel_types" | "fuel_price">;
const SETTING_STEPS: [NumberKey, number, number, number][] = [
  ["oil_default_km", 1000, 100_000, 500],
  ["oil_first_km", 50, 5000, 50],
  ["oil_step_km", 10, 1000, 10],
  ["oil_car_l", 1, 100, 1],
  ["oil_truck_l", 1, 100, 1],
  ["voucher_late_days", 1, 90, 1],
  ["reading_days", 1, 365, 1],
  ["central_over_days", 1, 90, 1],
  ["gap_pct", 1, 100, 1],
  ["coverage_pct", 10, 100, 5],
];

function SettingsCard() {
  const { t, i18n } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: upkeepKeys.settings, queryFn: ({ signal }) => api.fleetSettings(signal) });
  const [draft, setDraft] = useState<FleetSettings | null>(null);
  const shown = draft ?? q.data ?? null;
  const save = useMutation({
    mutationFn: (s: FleetSettings) => {
      const { updated_by_name: _ignored, ...body } = s;
      return api.saveFleetSettings(body);
    },
    onSuccess: (s) => {
      qc.setQueryData(upkeepKeys.settings, s);
      setDraft(null);
      void qc.invalidateQueries({ queryKey: ALL });
    },
  });
  const setRule = (kind: string, patch: Partial<KindRule>) =>
    shown && setDraft({ ...shown, rules: shown.rules.map((r) => (r.kind === kind ? { ...r, ...patch } : r)) });
  const setFuel = (key: string, patch: Partial<FuelType>) =>
    shown && setDraft({ ...shown, fuel_types: shown.fuel_types.map((f) => (f.key === key ? { ...f, ...patch } : f)) });
  const addFuel = () =>
    shown &&
    setDraft({
      ...shown,
      fuel_types: [
        ...shown.fuel_types,
        { key: `fuel_${Date.now().toString(36)}`, name: { ar: "" }, price: 2, sort: (shown.fuel_types.length + 1) * 10, active: true, builtin: false },
      ],
    });
  const lang = i18n.language as "ar" | "fr" | "en";
  const fuelLabel = (f: FuelType) => f.name[lang] ?? f.name.ar;
  return (
    <section className="card" aria-labelledby="upkeep-settings">
      <div className="card__head">
        <h2 id="upkeep-settings">{t("upkeep.settings.title")}</h2>
        {shown?.updated_by_name && <span className="muted">{t("upkeep.settings.by", { name: shown.updated_by_name })}</span>}
      </div>
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {shown && (
        <form
          className="form"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate(shown);
          }}
        >
          <div className="form__grid">
            {SETTING_STEPS.map(([key, min, max, step]) => (
              <div className="field" key={key}>
                <label htmlFor={`setting-${key}`}>{t(`upkeep.settings.${key}`)}</label>
                <Stepper id={`setting-${key}`} value={shown[key]} onChange={(v) => setDraft({ ...shown, [key]: v })} min={min} max={max} step={step} className="stepper--wide" />
              </div>
            ))}
          </div>
          <section aria-labelledby="upkeep-fuels">
            <div className="card__head">
              <h3 id="upkeep-fuels">{t("upkeep.settings.fuels")}</h3>
              <button type="button" className="btn btn--secondary" onClick={addFuel}>
                {t("upkeep.settings.addFuel")}
              </button>
            </div>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">{t("upkeep.settings.fuelName")}</th>
                    <th scope="col">{t("upkeep.settings.fuelPrice")}</th>
                    <th scope="col">{t("upkeep.settings.fuelActive")}</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.fuel_types.map((f) => (
                    <tr key={f.key}>
                      <th scope="row">
                        {f.builtin ? (
                          <span dir="auto">{fuelLabel(f)}</span>
                        ) : (
                          <input
                            type="text"
                            dir="auto"
                            aria-label={t("upkeep.settings.fuelName")}
                            value={f.name.ar}
                            maxLength={60}
                            required
                            minLength={2}
                            onChange={(e) => setFuel(f.key, { name: { ...f.name, ar: e.target.value } })}
                          />
                        )}
                      </th>
                      <td>
                        <Stepper value={f.price} onChange={(v) => setFuel(f.key, { price: v })} min={0.1} max={99} step={0.005} label={t("upkeep.settings.fuelPrice")} className="stepper--wide" />
                      </td>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={t("upkeep.settings.fuelActive")}
                          checked={f.active}
                          disabled={f.builtin}
                          onChange={(e) => setFuel(f.key, { active: e.target.checked })}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("upkeep.settings.kind")}</th>
                  <th scope="col">{t("upkeep.fuelType")}</th>
                  <th scope="col">{t("upkeep.settings.oilKm")}</th>
                  <th scope="col">{t("upkeep.settings.norm")}</th>
                  <th scope="col">{t("upkeep.settings.normLh")}</th>
                  <th scope="col">{t("upkeep.settings.tank")}</th>
                </tr>
              </thead>
              <tbody>
                {shown.rules.map((r) => (
                  <tr key={r.kind}>
                    <th scope="row">{t(`resources.kind.${r.kind}`, { defaultValue: r.kind })}</th>
                    <td>
                      <select aria-label={t("upkeep.fuelType")} value={r.fuel_type ?? ""} onChange={(e) => setRule(r.kind, { fuel_type: e.target.value || null })}>
                        <option value="">{t("upkeep.settings.defaultFuel")}</option>
                        {shown.fuel_types
                          .filter((f) => f.active || f.key === r.fuel_type)
                          .map((f) => (
                            <option key={f.key} value={f.key}>
                              {fuelLabel(f)}
                            </option>
                          ))}
                      </select>
                    </td>
                    <td>
                      <Stepper value={r.oil_km} onChange={(v) => setRule(r.kind, { oil_km: v })} onClear={() => setRule(r.kind, { oil_km: null })} min={1000} max={100_000} step={500} label={t("upkeep.settings.oilKm")} className="stepper--wide" />
                    </td>
                    <td>
                      <Stepper value={r.fuel_l100} onChange={(v) => setRule(r.kind, { fuel_l100: v })} onClear={() => setRule(r.kind, { fuel_l100: null })} min={1} max={199} step={1} label={t("upkeep.settings.norm")} />
                    </td>
                    <td>
                      <Stepper value={r.fuel_lh ?? null} onChange={(v) => setRule(r.kind, { fuel_lh: v })} onClear={() => setRule(r.kind, { fuel_lh: null })} min={1} max={199} step={0.5} label={t("upkeep.settings.normLh")} />
                    </td>
                    <td>
                      <Stepper value={r.tank_l} onChange={(v) => setRule(r.kind, { tank_l: v })} onClear={() => setRule(r.kind, { tank_l: null })} min={10} max={2000} step={10} label={t("upkeep.settings.tank")} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">
            <span className="pill tone-amber">[SIM]</span> {t("upkeep.settings.simNote")}
          </p>
          <MutationError error={save.error} />
          <button type="submit" className="btn btn--primary" disabled={!draft || save.isPending}>
            {t("upkeep.save")}
          </button>
        </form>
      )}
    </section>
  );
}

/** The card's oil line and the «corrected» badge (OS11 package B on the vehicle card of the map). */
export function UpkeepLine({ upkeep }: { upkeep: { corrected: boolean; oil_state: string; oil_left_km: number | null; plan_km: number } | null | undefined }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  if (!upkeep) return null;
  const state = upkeep.oil_state;
  const tones: Record<string, string> = OIL_TONE;
  return (
    <p>
      <span className={`pill tone-${tones[state] ?? "slate"}`}>{t(`upkeep.oil.state.${state}`)}</span>{" "}
      {upkeep.oil_left_km !== null &&
        (upkeep.oil_left_km < 0 ? t("upkeep.oil.overBy", { km: fmt.number(-upkeep.oil_left_km) }) : t("upkeep.oil.leftKm", { km: fmt.number(upkeep.oil_left_km) }))}{" "}
      {upkeep.corrected && <Corrected />}
    </p>
  );
}
