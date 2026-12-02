// covers: OS6 (docs/phase-os6/design-os6.md §3, Yamen 2026-11-16): the consumables on the vehicles and their expiry,
// inside the fleet (no page of its own): a tab of the fleet for the regional view and the standard kit, a column
// «المحتوى» in the vehicles table and a panel «المحتوى والصلاحية» on each vehicle. The system administrator reveals
// or withdraws every part from the permissions page (feature «consumables» and its buttons).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExportButtons } from "./ExportButtons";
import { useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import {
  ITEM_TONE,
  itemName,
  itemUnit,
  KIT_TONE,
  kitKeys,
  useKitItems,
  type KitEvent,
  type KitItem,
  type KitLine,
  type KitLot,
  type KitState,
  type KitStateRow,
  type RestockRequest,
  type StandardRow,
  type UnitPrices,
} from "../lib/consumables";
import { Stepper } from "./Stepper";
import { useCan } from "../lib/features";
import { useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { inventoryKeys } from "../lib/inventory";
import { ErrorBox, Loading } from "./Feedback";
import { IconTile } from "./Icon";
import { categoryName } from "./InventoryForms";
import { InlineDialog, ReasonField } from "./Phase9Bits";
import { SimTag } from "./StreamBits";
import { ListSearch, matches } from "./ListSearch";

const MIN_REASON = { min: 5, max: 300 };

/** The kit state of a vehicle, as a pill (the vehicles table, the panel). */
export function KitPill({ state, row }: { state: KitState | null; row?: KitStateRow }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  if (!state) return <span className="muted">—</span>;
  return (
    <span className={`pill tone-${KIT_TONE[state]}`}>
      {t(`consumables.state.${state}`)}
      {row && row.short > 0 && ` · ${fmt.number(row.short)}`}
      {row && row.expiring > 0 && (
        <span className="visually-hidden">{t("consumables.expiringN", { n: fmt.number(row.expiring) })}</span>
      )}
    </span>
  );
}

function sumItems(items: Record<string, number>, all: readonly KitItem[] | undefined, lang: string, num: (n: number) => string) {
  return Object.entries(items)
    .map(([k, n]) => `${itemName(all, k, lang)} ${num(n)}`)
    .join("، ");
}

// ---------------------------------------------------------------- the fleet's tab

/** The tab «المستهلكات» of the fleet: the regional view, the restock requests, the expiring lots, the usage and the
 * standard kit of each vehicle type. */
export function ConsumablesView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const lang = useLanguage();
  const monthId = useId();
  const [month, setMonth] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [listQ, setListQ] = useState("");
  const items = useKitItems();
  // The general inventory and its export, revealed or withheld by the system administrator (Yamen 2026-11-16).
  const accounting = useCan("consumables.accounting", true);
  // The unit prices (Yamen 2026-11-30), read by everyone who sees the consumables; set by the maintenance department.
  const prices = useCan("consumables.prices", true);
  const q = useQuery({
    queryKey: kitKeys.overview(gouvernorat, month),
    queryFn: ({ signal }) => api.kitOverview({ gouvernorat, month }, signal),
  });
  if (q.isPending || items.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  if (items.isError) return <ErrorBox error={items.error} onRetry={() => void items.refetch()} />;
  const o = q.data;
  const all = items.data.items;
  const sim = all.some((i) => i.simulated);
  const expiring = o.expiring.filter((l) =>
    matches(listQ, l.vehicle_label, l.unit_name, itemName(all, l.item_key, lang), l.batch),
  );
  const kpis: [string, number, "navy" | "green" | "amber" | "red" | "orange"][] = [
    ["vehicles", o.vehicles, "navy"],
    ["complete", o.complete, "green"],
    ["short", o.short, "amber"],
    ["essential_short", o.essential_short, "red"],
    ["expiring_lots", o.expiring_lots, "orange"],
  ];
  return (
    <div className="kit-view">
      <p className="muted">
        {t("consumables.intro", { n: fmt.number(o.warn_days) })} {sim && <SimTag label={t("consumables.simItems")} />}
      </p>
      <dl className="kpis">
        {kpis.map(([k, n, tone]) => (
          <div key={k} className="kpi kpi--with-icon card">
            <IconTile name={k === "complete" || k === "vehicles" ? "inventory2" : "warning"} tone={tone} soft />
            <dt className="kpi__label">{t(`consumables.kpi.${k}`)}</dt>
            <dd className="kpi__value">{fmt.number(n)}</dd>
          </div>
        ))}
      </dl>
      {open && <VehicleKitPanel vehicleId={open} onClose={() => setOpen(null)} />}

      <section className="card" aria-labelledby="kit-requests">
        <h2 id="kit-requests">{t("consumables.requests.title")}</h2>
        {o.requests.length === 0 ? (
          <p className="muted">{t("consumables.requests.empty")}</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("inventory.field.label")}</th>
                  <th scope="col">{t("inventory.field.unit")}</th>
                  <th scope="col">{t("consumables.requests.items")}</th>
                  <th scope="col">{t("consumables.requests.opened")}</th>
                  <th scope="col">
                    <span className="visually-hidden">{t("inventory.actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {o.requests.map((r) => (
                  <RequestRow key={r.id} r={r} all={all} onOpen={() => setOpen(r.vehicle_id)} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="kit-expiring">
        <h2 id="kit-expiring">{t("consumables.expiring.title", { n: fmt.number(o.warn_days) })}</h2>
        <ListSearch feature="consumables.search" value={listQ} onChange={setListQ} />
        {o.expiring.length === 0 ? (
          <p className="muted">{t("consumables.expiring.empty")}</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("inventory.field.label")}</th>
                  <th scope="col">{t("consumables.field.item")}</th>
                  <th scope="col">{t("consumables.field.qty")}</th>
                  <th scope="col">{t("consumables.field.batch")}</th>
                  <th scope="col">{t("consumables.field.expiresOn")}</th>
                </tr>
              </thead>
              <tbody>
                {expiring.map((l) => (
                  <tr key={l.lot_id}>
                    <th scope="row" dir="auto">
                      <button type="button" className="btn btn--link" onClick={() => setOpen(l.vehicle_id)}>
                        {l.vehicle_label}
                      </button>
                      <span className="muted inventory-sub">{l.unit_name}</span>
                    </th>
                    <td dir="auto">{itemName(all, l.item_key, lang)}</td>
                    <td className="num">
                      {fmt.number(l.qty)} {itemUnit(all, l.item_key, lang)}
                    </td>
                    <td dir="ltr">{l.batch ?? "—"}</td>
                    <td>
                      <DaysTag expiresOn={l.expires_on} days={l.days} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="kit-usage">
        <div className="card__head">
          <h2 id="kit-usage">{t("consumables.usage.title")}</h2>
          <div className="field kit-month">
            <label htmlFor={monthId}>{t("consumables.usage.month")}</label>
            <input
              id={monthId}
              type="month"
              dir="ltr"
              value={month ?? o.month}
              onChange={(e) => setMonth(e.target.value || null)}
            />
          </div>
        </div>
        <Usage usage={o.usage} all={all} />
      </section>

      {accounting && <AccountingSection gouvernorat={gouvernorat} month={month ?? o.month} all={all} />}
      {prices && <PricesSection />}

      <StandardSection />
    </div>
  );
}

const RECORD_KEYS = ["water_m3", "foam_l", "powder_kg", "co2_kg", "extinguishers", "oxygen_l", "fuel_l", "sandbags", "absorbent_kg"];

/** The general inventory by unit for the month (Yamen 2026-11-16): missions, distance travelled from the odometers,
 * what the records used, the kit taken and put back; the workbook goes to analytical accounting as it is. */
function AccountingSection({ gouvernorat, month, all }: { gouvernorat: number | null; month: string; all: readonly KitItem[] }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const lang = useLanguage();
  const gouvernorats = useGouvernorats();
  const q = useQuery({
    queryKey: kitKeys.accounting(gouvernorat, month),
    queryFn: ({ signal }) => api.kitAccounting({ gouvernorat, month }, signal),
  });
  const data = q.data;
  // Yamen 2026-11-30: the fuel of the missions and its cost; the server leaves it out when it is withheld.
  const fuel = useCan("consumables.fuel", true) && data?.fuel_l != null;
  // Yamen 2026-11-30: the consumables at their unit prices and the estimated cost («consumables.prices»).
  const costs = useCan("consumables.prices", true) && data?.cost != null;
  const dinars = (v: number | null) => (v === null ? "—" : fmt.dinars(Math.round(v * 1000)));
  const several = data ? new Set(data.units.map((u) => u.gouvernorat_code)).size > 1 : false;
  const used = data ? RECORD_KEYS.filter((k) => data.units.some((u) => (u.record[k] ?? 0) > 0)) : [];
  return (
    <section className="card" aria-labelledby="kit-accounting">
      <div className="card__head">
        <h2 id="kit-accounting">{t("consumables.accounting.title", { month })}</h2>
        <ExportButtons
          label={t("consumables.accounting.export")}
          file={(format) => api.kitAccountingExport({ gouvernorat, month }, format)}
        />
      </div>
      <p className="muted">{t("consumables.accounting.intro")}</p>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {data && data.units.length === 0 && <p className="muted">{t("consumables.accounting.empty")}</p>}
      {data && data.units.length > 0 && (
        <>
          <dl className="kpis">
            <div className="kpi card">
              <dt className="kpi__label">{t("consumables.accounting.missions")}</dt>
              <dd className="kpi__value">{fmt.number(data.missions)}</dd>
            </div>
            <div className="kpi card">
              <dt className="kpi__label">{t("consumables.accounting.distance")}</dt>
              <dd className="kpi__value">{fmt.number(data.distance_km)}</dd>
            </div>
            <div className="kpi card">
              <dt className="kpi__label">{t("consumables.accounting.withoutOdometer")}</dt>
              <dd className="kpi__value">{fmt.number(data.without_odometer)}</dd>
            </div>
            {fuel && (
              <>
                <div className="kpi card">
                  <dt className="kpi__label">{t("consumables.accounting.fuel")}</dt>
                  <dd className="kpi__value">{fmt.number(data.fuel_l ?? 0)}</dd>
                </div>
                <div className="kpi card">
                  <dt className="kpi__label">{t("consumables.accounting.fuelCost")}</dt>
                  <dd className="kpi__value">{dinars(data.fuel_cost)}</dd>
                </div>
              </>
            )}
            {costs && (
              <>
                <div className="kpi card">
                  <dt className="kpi__label">{t("consumables.accounting.consumablesCost")}</dt>
                  <dd className="kpi__value">{dinars(data.consumables_cost ?? null)}</dd>
                </div>
                <div className="kpi card">
                  <dt className="kpi__label">{t("consumables.accounting.cost")}</dt>
                  <dd className="kpi__value">{dinars(data.cost ?? null)}</dd>
                </div>
              </>
            )}
          </dl>
          {costs && (data.unpriced ?? 0) > 0 && (
            <p className="muted">{t("consumables.accounting.unpriced", { n: fmt.number(data.unpriced ?? 0) })}</p>
          )}
          {fuel && (
            <p className="muted">
              {t("consumables.accounting.fuelRule", {
                price: dinars(data.fuel_price),
                n: fmt.number(data.without_fuel ?? 0),
              })}
            </p>
          )}
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("inventory.field.unit")}</th>
                  <th scope="col">{t("consumables.accounting.missions")}</th>
                  <th scope="col">{t("consumables.accounting.distance")}</th>
                  {used.map((k) => (
                    <th key={k} scope="col">
                      {t(`record.consumable.${k}`)}
                    </th>
                  ))}
                  {fuel && (
                    <>
                      <th scope="col">{t("consumables.accounting.fuel")}</th>
                      <th scope="col">{t("consumables.accounting.fuelCost")}</th>
                    </>
                  )}
                  {costs && (
                    <>
                      <th scope="col">{t("consumables.accounting.consumablesCost")}</th>
                      <th scope="col">{t("consumables.accounting.cost")}</th>
                    </>
                  )}
                  <th scope="col">{t("consumables.accounting.kit")}</th>
                </tr>
              </thead>
              <tbody>
                {data.units.map((u) => (
                  <tr key={u.unit_id}>
                    <th scope="row" dir="auto">
                      {u.unit_name}
                      {several && (
                        <span className="muted inventory-sub">{gouvernorats.nameOf(u.gouvernorat_code)}</span>
                      )}
                    </th>
                    <td className="num">{fmt.number(u.missions)}</td>
                    <td className="num">
                      {fmt.number(u.distance_km)}
                      {u.without_odometer > 0 && (
                        <span className="muted inventory-sub">
                          {t("consumables.accounting.missing", { n: fmt.number(u.without_odometer) })}
                        </span>
                      )}
                    </td>
                    {used.map((k) => (
                      <td key={k} className="num">
                        {fmt.number(u.record[k] ?? 0)}
                      </td>
                    ))}
                    {fuel && (
                      <>
                        <td className="num">
                          {fmt.number(u.fuel_l ?? 0)}
                          {(u.fuel_norm_l ?? 0) > 0 && (
                            <span className="muted inventory-sub">
                              {t("consumables.accounting.fuelNorm", { n: fmt.number(u.fuel_norm_l ?? 0) })}
                            </span>
                          )}
                        </td>
                        <td className="num">{dinars(u.fuel_cost)}</td>
                      </>
                    )}
                    {costs && (
                      <>
                        <td className="num">{dinars(u.consumables_cost ?? null)}</td>
                        <td className="num">
                          <strong>{dinars(u.cost ?? null)}</strong>
                        </td>
                      </>
                    )}
                    <td dir="auto">
                      {Object.entries(u.kit_used)
                        .map(([k, n]) => `${itemName(all, k, lang)} ${fmt.number(n)}`)
                        .join("، ") || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {(fuel || costs) && data.incidents && data.incidents.length > 0 && (
            <>
              <h3>{t("consumables.accounting.byIncident")}</h3>
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("consumables.accounting.date")}</th>
                      <th scope="col">{t("consumables.accounting.incident")}</th>
                      <th scope="col">{t("consumables.accounting.vehicles")}</th>
                      <th scope="col">{t("consumables.accounting.distance")}</th>
                      <th scope="col">{t("consumables.accounting.fuel")}</th>
                      <th scope="col">{t("consumables.accounting.fuelCost")}</th>
                      {costs && (
                        <>
                          <th scope="col">{t("consumables.accounting.consumablesCost")}</th>
                          <th scope="col">{t("consumables.accounting.incidentCost")}</th>
                        </>
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {data.incidents.map((i) => (
                      <tr key={i.incident_id}>
                        <td>{fmt.dateTime(i.at)}</td>
                        <th scope="row" dir="auto">
                          {i.title ?? (i.category ? t(`category.${i.category}`, { defaultValue: i.category }) : "—")}
                        </th>
                        <td className="num">{fmt.number(i.vehicles)}</td>
                        <td className="num">{fmt.number(i.distance_km)}</td>
                        <td className="num">
                          {fmt.number(i.fuel_l)}
                          {i.without_fuel > 0 && (
                            <span className="muted inventory-sub">
                              {t("consumables.accounting.withoutFuel", { n: fmt.number(i.without_fuel) })}
                            </span>
                          )}
                        </td>
                        <td className="num">{dinars(i.fuel_cost)}</td>
                        {costs && (
                          <>
                            <td className="num">{dinars(i.consumables_cost ?? null)}</td>
                            <td className="num">
                              <strong>{dinars(i.cost ?? null)}</strong>
                            </td>
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </>
      )}
    </section>
  );
}

/** The price of one unit of each consumable (Yamen 2026-11-30: «إدخال سعر الوحدة من قسم الصيانة وهو للقراءة فقط
 * بالنسبة للعون»): the maintenance department sets them, everyone else reads them; the server refuses the others. */
function PricesSection() {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const lang = useLanguage();
  const q = useQuery({ queryKey: kitKeys.prices, queryFn: ({ signal }) => api.kitPrices(signal) });
  const canEdit = useCan("consumables.prices_edit", true) && (q.data?.can_edit ?? false);
  const [draft, setDraft] = useState<Record<string, number | null>>({});
  const save = useMutation({
    mutationFn: () => {
      const items: Record<string, number | null> = {};
      const records: Record<string, number | null> = {};
      for (const r of q.data?.rows ?? []) if (r.key in draft) (r.kind === "item" ? items : records)[r.key] = draft[r.key] ?? null;
      return api.saveKitPrices({ items, records });
    },
    onSuccess: (out) => {
      qc.setQueryData(kitKeys.prices, out);
      setDraft({});
      void qc.invalidateQueries({ queryKey: ["consumables"] });
    },
  });
  const name = (r: UnitPrices["rows"][number]) =>
    r.kind === "item" ? (r.name[lang] ?? r.name.ar ?? r.key) : t(`record.consumable.${r.key}`, { defaultValue: r.key });
  return (
    <section className="card" aria-labelledby="kit-prices">
      <div className="card__head">
        <h2 id="kit-prices">{t("consumables.prices.title")}</h2>
        <ExportButtons label={t("consumables.accounting.export")} file={(format) => api.kitPricesExport(format)} />
      </div>
      <p className="muted">{t(canEdit ? "consumables.prices.introEdit" : "consumables.prices.introRead")}</p>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("consumables.prices.item")}</th>
                  <th scope="col">{t("consumables.prices.unit")}</th>
                  <th scope="col">{t("consumables.prices.price")}</th>
                </tr>
              </thead>
              <tbody>
                {q.data.rows.map((r) => {
                  const value = r.key in draft ? draft[r.key] : r.unit_price;
                  return (
                    <tr key={`${r.kind}-${r.key}`}>
                      <th scope="row" dir="auto">
                        {name(r)}
                      </th>
                      <td dir="auto">{r.unit[lang] ?? r.unit.ar ?? ""}</td>
                      <td className="num">
                        {canEdit ? (
                          <Stepper
                            value={value ?? null}
                            onChange={(v) => setDraft({ ...draft, [r.key]: v })}
                            onClear={() => setDraft({ ...draft, [r.key]: null })}
                            min={0}
                            max={1_000_000}
                            step={0.5}
                            label={t("consumables.prices.price")}
                          />
                        ) : value === null || value === undefined ? (
                          "—"
                        ) : (
                          fmt.dinars(Math.round(value * 1000))
                        )}
                      </td>
                    </tr>
                  );
                })}
                {q.data.fuels
                  .filter((f) => f.active)
                  .map((f) => (
                    <tr key={`fuel-${f.key}`}>
                      <th scope="row" dir="auto">
                        {f.name[lang] ?? f.name.ar}
                      </th>
                      <td>{t("consumables.prices.litre")}</td>
                      <td className="num">
                        {fmt.dinars(Math.round(f.price * 1000))}
                        <span className="muted inventory-sub">{t("consumables.prices.fuelFrom")}</span>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          {save.isError && (
            <p className="alert alert--error" role="alert">
              {t(errorMessageKey(save.error))}
            </p>
          )}
          {canEdit && (
            <button type="submit" className="btn btn--primary" data-feature="consumables.prices_edit" disabled={Object.keys(draft).length === 0 || save.isPending}>
              {t("consumables.prices.save")}
            </button>
          )}
        </form>
      )}
    </section>
  );
}

function RequestRow({ r, all, onOpen }: { r: RestockRequest; all: readonly KitItem[]; onOpen: () => void }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const lang = useLanguage();
  return (
    <tr>
      <th scope="row" dir="auto">
        {r.vehicle_label}
        {r.essential && <span className="pill tone-red">{t("consumables.state.essential_short")}</span>}
      </th>
      <td dir="auto">{r.unit_name}</td>
      <td dir="auto">{sumItems(r.items, all, lang, (n) => fmt.number(n))}</td>
      <td>{fmt.dateTime(r.opened_at)}</td>
      <td>
        <button type="button" className="btn btn--small" onClick={onOpen}>
          {t("consumables.open")}
        </button>
      </td>
    </tr>
  );
}

function DaysTag({ expiresOn, days }: { expiresOn: string; days: number | null }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const gone = days != null && days < 0;
  return (
    <span>
      {fmt.date(expiresOn)}{" "}
      {days != null && (
        <span className={`pill tone-${gone ? "red" : "amber"}`}>
          {gone ? t("consumables.expired") : t("consumables.inDays", { n: fmt.number(days) })}
        </span>
      )}
    </span>
  );
}

function Usage({ usage, all }: { usage: { incident_category: string; item_key: string; qty: number }[]; all: readonly KitItem[] }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const lang = useLanguage();
  if (usage.length === 0) return <p className="muted">{t("consumables.usage.empty")}</p>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th scope="col">{t("consumables.usage.category")}</th>
            <th scope="col">{t("consumables.field.item")}</th>
            <th scope="col">{t("consumables.field.qty")}</th>
          </tr>
        </thead>
        <tbody>
          {usage.map((u) => (
            <tr key={`${u.incident_category}-${u.item_key}`}>
              <td>{t(`category.${u.incident_category}`, { defaultValue: u.incident_category })}</td>
              <td dir="auto">{itemName(all, u.item_key, lang)}</td>
              <td className="num">
                {fmt.number(u.qty)} {itemUnit(all, u.item_key, lang)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------------------------------------------------------------- the standard kit

function StandardSection() {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const fmt = useFormat();
  const qc = useQueryClient();
  const catId = useId();
  const items = useKitItems();
  const catalogue = useQuery({ queryKey: inventoryKeys.catalogue, queryFn: ({ signal }) => api.inventoryCatalogue(signal) });
  const vehicleTypes = useMemo(() => (catalogue.data?.items ?? []).filter((c) => c.kind === "vehicle"), [catalogue.data]);
  const [category, setCategory] = useState<string>("");
  const [draft, setDraft] = useState<StandardRow[] | null>(null);
  const [adding, setAdding] = useState("");
  const save = useMutation({
    mutationFn: (rows: StandardRow[]) => api.saveKitStandard(category, rows),
    onSuccess: () => {
      setDraft(null);
      void qc.invalidateQueries({ queryKey: kitKeys.all });
    },
  });
  if (!items.data) return null;
  const all = items.data.items;
  const canEdit = items.data.can_edit_standard;
  const chosen = category || items.data.standards[0]?.category_key || "";
  const std = items.data.standards.find((s) => s.category_key === chosen);
  const rows = draft ?? std?.rows ?? [];
  const valid = rows.every((r) => r.full_qty >= 1 && r.min_qty >= 0 && r.min_qty <= r.full_qty);
  const edit = (i: number, patch: Partial<StandardRow>) => setDraft(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const free = all.filter((i) => !rows.some((r) => r.item_key === i.key));
  return (
    <section className="card" aria-labelledby="kit-standard">
      <div className="card__head">
        <h2 id="kit-standard">
          {t("consumables.standard.title")} {std?.simulated && <SimTag />}
        </h2>
        <div className="field">
          <label htmlFor={catId}>{t("inventory.field.type")}</label>
          <select
            id={catId}
            value={chosen}
            onChange={(e) => {
              setCategory(e.target.value);
              setDraft(null);
            }}
          >
            {vehicleTypes.map((c) => (
              <option key={c.key} value={c.key}>
                {categoryName(c, lang)}
              </option>
            ))}
          </select>
        </div>
      </div>
      {rows.length === 0 ? (
        <p className="muted">{t("consumables.standard.empty")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("consumables.field.item")}</th>
                <th scope="col">{t("consumables.field.min")}</th>
                <th scope="col">{t("consumables.field.full")}</th>
                <th scope="col">{t("consumables.field.essential")}</th>
                {canEdit && (
                  <th scope="col">
                    <span className="visually-hidden">{t("inventory.actions")}</span>
                  </th>
                )}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={r.item_key}>
                  <th scope="row" dir="auto">
                    {itemName(all, r.item_key, lang)}
                    <span className="muted inventory-sub">{itemUnit(all, r.item_key, lang)}</span>
                  </th>
                  {canEdit ? (
                    <>
                      <td>
                        <input
                          type="number"
                          dir="ltr"
                          min={0}
                          aria-label={`${t("consumables.field.min")} — ${itemName(all, r.item_key, lang)}`}
                          value={r.min_qty}
                          onChange={(e) => edit(i, { min_qty: Number(e.target.value) })}
                        />
                      </td>
                      <td>
                        <input
                          type="number"
                          dir="ltr"
                          min={1}
                          aria-label={`${t("consumables.field.full")} — ${itemName(all, r.item_key, lang)}`}
                          value={r.full_qty}
                          onChange={(e) => edit(i, { full_qty: Number(e.target.value) })}
                        />
                      </td>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`${t("consumables.field.essential")} — ${itemName(all, r.item_key, lang)}`}
                          checked={r.essential}
                          onChange={(e) => edit(i, { essential: e.target.checked })}
                        />
                      </td>
                      <td>
                        <button type="button" className="btn btn--small btn--ghost" onClick={() => setDraft(rows.filter((_, j) => j !== i))}>
                          {t("consumables.standard.remove")}
                        </button>
                      </td>
                    </>
                  ) : (
                    <>
                      <td className="num">{fmt.number(r.min_qty)}</td>
                      <td className="num">{fmt.number(r.full_qty)}</td>
                      <td>{r.essential ? <span className="pill tone-red">{t("consumables.field.essential")}</span> : "—"}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {canEdit && chosen && (
        <div className="filters__row">
          <div className="field">
            <label htmlFor={`${catId}-add`}>{t("consumables.standard.add")}</label>
            <select id={`${catId}-add`} value={adding} onChange={(e) => setAdding(e.target.value)}>
              <option value="">—</option>
              {free.map((i) => (
                <option key={i.key} value={i.key}>
                  {itemName(all, i.key, lang)}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            className="btn btn--small"
            disabled={!adding}
            onClick={() => {
              setDraft([...rows, { item_key: adding, min_qty: 1, full_qty: 1, essential: false }]);
              setAdding("");
            }}
          >
            {t("consumables.standard.addButton")}
          </button>
          <button
            type="button"
            className="btn btn--primary"
            disabled={!draft || !valid || save.isPending}
            onClick={() => save.mutate(rows)}
          >
            {t("consumables.standard.save")}
          </button>
          {draft && (
            <button type="button" className="btn btn--ghost" onClick={() => setDraft(null)}>
              {t("inventory.cancel")}
            </button>
          )}
        </div>
      )}
      {draft && !valid && <p className="alert alert--error">{t("consumables.standard.invalid")}</p>}
      {save.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(save.error))}
        </p>
      )}
    </section>
  );
}

// ---------------------------------------------------------------- the panel of a vehicle

type LotAction = { kind: "add"; item?: string } | { kind: "correct"; lot: KitLot; item: string } | { kind: "remove"; lot: KitLot; item: string };

/** «المحتوى والصلاحية» of one vehicle: each item against its standard, its lots, the movements and the restock
 * request; whoever manages the kit adds, corrects or removes a lot (always with a reason when it changes a lot). */
export function VehicleKitPanel({ vehicleId, onClose }: { vehicleId: string; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const lang = useLanguage();
  const items = useKitItems();
  const [action, setAction] = useState<LotAction | null>(null);
  const q = useQuery({ queryKey: kitKeys.vehicle(vehicleId), queryFn: ({ signal }) => api.vehicleKit(vehicleId, signal) });
  const all = items.data?.items;
  const title = q.data ? t("consumables.panel.title", { label: q.data.label }) : t("consumables.panel.loading");
  return (
    <InlineDialog title={title} onClose={onClose}>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && (
        <div className="kit-panel">
          <p>
            <KitPill state={q.data.state} />{" "}
            {q.data.request && (
              <span className="muted">
                {t("consumables.panel.request", {
                  items: sumItems(q.data.request.items, all, lang, (n) => fmt.number(n)),
                  when: fmt.dateTime(q.data.request.opened_at),
                })}
              </span>
            )}
          </p>
          {q.data.items.length === 0 ? (
            <p className="muted">{t("consumables.panel.noStandard")}</p>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">{t("consumables.field.item")}</th>
                    <th scope="col">{t("consumables.field.qty")}</th>
                    <th scope="col">{t("consumables.field.minFull")}</th>
                    <th scope="col">{t("consumables.field.lots")}</th>
                    <th scope="col">{t("inventory.field.state")}</th>
                  </tr>
                </thead>
                <tbody>
                  {q.data.items.map((line) => (
                    <Line
                      key={line.item_key}
                      line={line}
                      all={all}
                      canManage={q.data.can_manage}
                      onAction={(a) => setAction(a)}
                    />
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {q.data.can_manage && action === null && (
            <button data-feature="consumables.add" type="button" className="btn btn--primary" onClick={() => setAction({ kind: "add" })}>
              {t("consumables.lot.add")}
            </button>
          )}
          {action && all && (
            <LotForm
              vehicleId={vehicleId}
              action={action}
              all={all}
              lines={q.data.items}
              onDone={() => setAction(null)}
            />
          )}
          <h3>{t("consumables.panel.events")}</h3>
          <Events events={q.data.events} all={all} />
        </div>
      )}
    </InlineDialog>
  );
}

function Line({
  line,
  all,
  canManage,
  onAction,
}: {
  line: KitLine;
  all: readonly KitItem[] | undefined;
  canManage: boolean;
  onAction: (a: LotAction) => void;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const lang = useLanguage();
  const unit = itemUnit(all, line.item_key, lang);
  return (
    <tr>
      <th scope="row" dir="auto">
        {itemName(all, line.item_key, lang)}
        {line.essential && <span className="muted inventory-sub">{t("consumables.field.essential")}</span>}
      </th>
      <td className="num">
        {fmt.number(line.qty)} {unit}
        {line.expired > 0 && (
          <span className="muted inventory-sub">{t("consumables.expiredQty", { n: fmt.number(line.expired) })}</span>
        )}
      </td>
      <td className="num">
        {fmt.number(line.min_qty)} / {fmt.number(line.full_qty)}
      </td>
      <td>
        {line.lots.length === 0 ? (
          "—"
        ) : (
          <ul className="kit-lots">
            {line.lots.map((l) => (
              <li key={l.id}>
                <span className="num">{fmt.number(l.qty)}</span>
                {l.batch && (
                  <>
                    {" · "}
                    <bdi dir="ltr">{l.batch}</bdi>
                  </>
                )}
                {l.expires_on && (
                  <>
                    {" · "}
                    <DaysTag expiresOn={l.expires_on} days={l.days} />
                  </>
                )}
                {canManage && (
                  <>
                    {" "}
                    <button data-feature="consumables.edit" type="button" className="btn btn--small btn--ghost" onClick={() => onAction({ kind: "correct", lot: l, item: line.item_key })}>
                      {t("consumables.lot.correct")}
                    </button>
                    <button data-feature="consumables.delete" type="button" className="btn btn--small btn--ghost" onClick={() => onAction({ kind: "remove", lot: l, item: line.item_key })}>
                      {t("consumables.lot.remove")}
                    </button>
                  </>
                )}
              </li>
            ))}
          </ul>
        )}
        {canManage && (
          <button data-feature="consumables.add" type="button" className="btn btn--small" onClick={() => onAction({ kind: "add", item: line.item_key })}>
            {t("consumables.lot.restock")}
          </button>
        )}
      </td>
      <td>
        <span className={`pill tone-${ITEM_TONE[line.state]}`}>{t(`consumables.item.${line.state}`)}</span>
      </td>
    </tr>
  );
}

function LotForm({
  vehicleId,
  action,
  all,
  lines,
  onDone,
}: {
  vehicleId: string;
  action: LotAction;
  all: readonly KitItem[];
  lines: readonly KitLine[];
  onDone: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const qc = useQueryClient();
  const id = useId();
  const [item, setItem] = useState(action.kind === "add" ? (action.item ?? lines[0]?.item_key ?? "") : action.item);
  const [qty, setQty] = useState(action.kind === "correct" ? String(action.lot.qty) : "");
  const [batch, setBatch] = useState("");
  const [expires, setExpires] = useState("");
  const [reason, setReason] = useState("");
  const [tried, setTried] = useState(false);
  const def = all.find((i) => i.key === item);
  const n = Number(qty);
  const missing =
    (action.kind === "add" && (!item || !Number.isInteger(n) || n < 1 || (def?.expires && !expires))) ||
    (action.kind === "correct" && (!Number.isInteger(n) || n < 0 || reason.trim().length < MIN_REASON.min)) ||
    (action.kind === "remove" && reason.trim().length < MIN_REASON.min);
  const mutation = useMutation({
    mutationFn: () => {
      if (action.kind === "add")
        return api.addKitLot(vehicleId, {
          item_key: item,
          qty: n,
          batch: batch.trim() || null,
          expires_on: expires || null,
          note: reason.trim() || null,
        });
      if (action.kind === "correct") return api.correctKitLot(action.lot.id, n, reason.trim());
      return api.removeKitLot(action.lot.id, reason.trim());
    },
    onSuccess: (data) => {
      qc.setQueryData(kitKeys.vehicle(vehicleId), data);
      void qc.invalidateQueries({ queryKey: kitKeys.all });
      onDone();
    },
  });
  const title = t(`consumables.lot.${action.kind}Title`, { item: itemName(all, item, lang) });
  return (
    <form
      className="card form-card"
      aria-label={title}
      onSubmit={(e) => {
        e.preventDefault();
        setTried(true);
        if (!missing) mutation.mutate();
      }}
    >
      <h3>{title}</h3>
      <div className="form-grid">
        {action.kind === "add" && (
          <div className="field">
            <label htmlFor={`${id}-item`}>{t("consumables.field.item")}</label>
            <select id={`${id}-item`} value={item} onChange={(e) => setItem(e.target.value)}>
              {lines.map((l) => (
                <option key={l.item_key} value={l.item_key}>
                  {itemName(all, l.item_key, lang)}
                </option>
              ))}
            </select>
          </div>
        )}
        {action.kind !== "remove" && (
          <div className="field">
            <label htmlFor={`${id}-qty`}>
              {t("consumables.field.qty")} ({itemUnit(all, item, lang)})
            </label>
            <input
              id={`${id}-qty`}
              type="number"
              dir="ltr"
              min={action.kind === "add" ? 1 : 0}
              aria-required="true"
              value={qty}
              onChange={(e) => setQty(e.target.value)}
            />
          </div>
        )}
        {action.kind === "add" && (
          <>
            <div className="field">
              <label htmlFor={`${id}-batch`}>{t("consumables.field.batch")}</label>
              <input id={`${id}-batch`} dir="ltr" maxLength={40} value={batch} onChange={(e) => setBatch(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor={`${id}-exp`}>{t("consumables.field.expiresOn")}</label>
              <input
                id={`${id}-exp`}
                type="date"
                dir="ltr"
                aria-required={def?.expires ? "true" : undefined}
                value={expires}
                onChange={(e) => setExpires(e.target.value)}
              />
            </div>
          </>
        )}
      </div>
      {action.kind === "remove" && (
        <p className="muted">
          {t("consumables.lot.removeWhat", {
            n: action.lot.qty,
            batch: action.lot.batch ?? "—",
          })}
        </p>
      )}
      {action.kind === "add" ? (
        <div className="field">
          <label htmlFor={`${id}-note`}>{t("fleet.field.note")}</label>
          <input id={`${id}-note`} dir="auto" maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
        </div>
      ) : (
        <ReasonField label={t("consumables.lot.reason")} value={reason} onChange={setReason} range={MIN_REASON} showError={tried} />
      )}
      {tried && missing && <p className="alert alert--error">{t("inventory.form.missing")}</p>}
      {mutation.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(mutation.error))}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn--primary" disabled={mutation.isPending}>
          {t("fleet.confirm")}
        </button>
        <button type="button" className="btn btn--ghost" onClick={onDone}>
          {t("inventory.cancel")}
        </button>
      </div>
    </form>
  );
}

function Events({ events, all }: { events: KitEvent[]; all: readonly KitItem[] | undefined }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const lang = useLanguage();
  if (events.length === 0) return <p className="muted">{t("consumables.panel.noEvents")}</p>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th scope="col">{t("fleet.field.when")}</th>
            <th scope="col">{t("fleet.field.change")}</th>
            <th scope="col">{t("fleet.field.what")}</th>
            <th scope="col">{t("fleet.field.by")}</th>
          </tr>
        </thead>
        <tbody>
          {events.map((e) => (
            <tr key={e.id}>
              <td>{fmt.dateTime(e.created_at)}</td>
              <td>{t(`consumables.event.${e.kind}`)}</td>
              <td dir="auto">
                {e.item_key && `${itemName(all, e.item_key, lang)} `}
                {e.qty !== 0 && <span className="num">{fmt.signed(e.qty)}</span>}
                {e.gap > 0 && <span className="pill tone-amber">{t("consumables.gap", { n: fmt.number(e.gap) })}</span>}
                {e.incident_category && (
                  <span className="muted inventory-sub">
                    {t(`category.${e.incident_category}`, { defaultValue: e.incident_category })}
                  </span>
                )}
                {e.reason && <span className="muted inventory-sub">{e.reason}</span>}
              </td>
              <td dir="auto">{e.created_by_name ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
