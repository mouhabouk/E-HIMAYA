import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { isApiError } from "../lib/api";
import { useFormat } from "../lib/hooks";
import { saveDownload } from "../lib/layersApi";
import {
  streamKeys,
  type CameraPayment,
  type CameraPrices,
  type PaymentAuditFilters,
  type PaymentAuditRow,
} from "../lib/streamsApi";
import { ErrorBox, Loading } from "./Feedback";
import { Pill, type Tone } from "./Icon";

export const PAYMENT_TONE: Record<CameraPayment["state"], Tone> = {
  created: "amber",
  paid: "green",
  failed: "red",
  cancelled: "slate",
  refund_due: "red",
  refunded: "slate",
};

const STATES: CameraPayment["state"][] = ["created", "paid", "failed", "cancelled", "refund_due", "refunded"];

function isoDay(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function defaultFilters(): PaymentAuditFilters {
  const to = new Date();
  const from = new Date(to.getTime() - 30 * 86_400_000);
  return { from: isoDay(from), to: isoDay(to), state: "" };
}

/** The price list as lines: "2 devices, one year: 90 TND", then the extra device. */
export function PriceLines({ prices }: { prices: unknown }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const grid = prices as Partial<CameraPrices> | null;
  if (!grid || !Array.isArray(grid.tiers)) return <span className="muted">—</span>;
  return (
    <>
      {grid.tiers.map((tier) => (
        <span key={tier.devices}>
          {t("cameras.audit.tier", {
            devices: fmt.number(tier.devices),
            price: fmt.dinars(tier.year_tnd * 1000),
          })}
          {" · "}
        </span>
      ))}
      <span>
        {t("cameras.audit.extra", {
          price: fmt.dinars((grid.extra_device_year_tnd ?? 0) * 1000),
        })}
      </span>
      {grid.bridge_tnd !== undefined && (
        <span>
          {" · "}
          {t("cameras.audit.bridgePrice", { price: fmt.dinars(grid.bridge_tnd * 1000) })}
        </span>
      )}
    </>
  );
}

function RefundButton({ row }: { row: PaymentAuditRow }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const done = useMutation({
    mutationFn: () => api.markPaymentRefunded(row.id, reason.trim()),
    onSuccess: () => {
      setOpen(false);
      void qc.invalidateQueries({ queryKey: streamKeys.cameraLicensesAll });
    },
  });
  if (!open) {
    return (
      <button type="button" className="btn btn--small" onClick={() => setOpen(true)}>
        {t("cameras.audit.refunded")}
      </button>
    );
  }
  return (
    <form
      className="form-row"
      onSubmit={(e) => {
        e.preventDefault();
        if (reason.trim().length >= 2) done.mutate();
      }}
    >
      <label className="visually-hidden" htmlFor={`${id}-r`}>
        {t("cameras.audit.refundRef")}
      </label>
      <input
        id={`${id}-r`}
        value={reason}
        maxLength={300}
        placeholder={t("cameras.audit.refundRef")}
        onChange={(e) => setReason(e.target.value)}
      />
      <button
        type="submit"
        className="btn btn--primary btn--small"
        disabled={done.isPending || reason.trim().length < 2}
      >
        {t("cameras.audit.record")}
      </button>
      {done.isError && <ErrorBox error={done.error} />}
    </form>
  );
}

/**
 * The auditor's panel of the online payments (Yamen 2026-11-15), on the institutions' cameras screen: the payments
 * of a period with the checks made on each, the totals, the price list in force and every change of it, exported to
 * Excel or PDF. Shown only to the roles the system administrator names (`orgs.payment_auditors`): for anyone else
 * the API answers 403 and the panel stays away.
 */
export function PaymentAuditPanel({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const id = useId();
  const [filters, setFilters] = useState<PaymentAuditFilters>(defaultFilters);
  const [exporting, setExporting] = useState<"xlsx" | "pdf" | null>(null);
  const [exportError, setExportError] = useState<unknown>(null);
  const query = useQuery({
    queryKey: streamKeys.paymentAudit(filters, gouvernorat),
    queryFn: ({ signal }) => api.paymentAudit(filters, gouvernorat, signal),
    retry: (count, error) => !(isApiError(error) && error.status === 403) && count < 2,
    placeholderData: keepPreviousData,
  });
  // Nothing until the API says this person is an auditor: the other roles never see an empty card flash.
  if (query.isPending) return null;
  if (query.isError && isApiError(query.error) && query.error.status === 403) return null;

  const download = async (format: "xlsx" | "pdf") => {
    setExporting(format);
    setExportError(null);
    try {
      saveDownload(await api.paymentAuditExport(format, filters, gouvernorat));
    } catch (e) {
      setExportError(e);
    } finally {
      setExporting(null);
    }
  };
  const set = (patch: Partial<PaymentAuditFilters>) => setFilters((f) => ({ ...f, ...patch }));

  return (
    <section className="card" aria-labelledby="sec-payment-audit" data-testid="payment-audit">
      <h2 id="sec-payment-audit">{t("cameras.audit.title")}</h2>
      <p className="muted">{t("cameras.audit.help")}</p>
      <div className="form-row">
        <div className="field">
          <label htmlFor={`${id}-from`}>{t("cameras.audit.from")}</label>
          <input
            id={`${id}-from`}
            type="date"
            value={filters.from}
            max={filters.to}
            onChange={(e) => set({ from: e.target.value })}
          />
        </div>
        <div className="field">
          <label htmlFor={`${id}-to`}>{t("cameras.audit.to")}</label>
          <input
            id={`${id}-to`}
            type="date"
            value={filters.to}
            min={filters.from}
            onChange={(e) => set({ to: e.target.value })}
          />
        </div>
        <div className="field">
          <label htmlFor={`${id}-state`}>{t("cameras.audit.state")}</label>
          <select
            id={`${id}-state`}
            value={filters.state}
            onChange={(e) => set({ state: e.target.value as PaymentAuditFilters["state"] })}
          >
            <option value="">{t("cameras.audit.allStates")}</option>
            {STATES.map((s) => (
              <option key={s} value={s}>
                {t(`cameras.audit.payment.${s}`)}
              </option>
            ))}
          </select>
        </div>
        <button
          type="button"
          className="btn btn--small"
          disabled={exporting !== null}
          onClick={() => void download("xlsx")}
        >
          {t("cameras.audit.excel")}
        </button>
        <button
          type="button"
          className="btn btn--small"
          disabled={exporting !== null}
          onClick={() => void download("pdf")}
        >
          {t("cameras.audit.pdf")}
        </button>
      </div>
      {exportError !== null && <ErrorBox error={exportError} />}
      {query.isFetching && query.isPlaceholderData && <Loading />}
      {query.isError && <ErrorBox error={query.error} onRetry={() => void query.refetch()} />}
      {query.isSuccess && (
        <>
          <p role="status">
            {STATES.filter((s) => query.data.totals[s].count).map((s) => (
              <span key={s}>
                <Pill tone={PAYMENT_TONE[s]}>
                  {t(`cameras.audit.payment.${s}`)} · {fmt.number(query.data.totals[s].count)} ·{" "}
                  {fmt.dinars(query.data.totals[s].millimes)}
                </Pill>{" "}
              </span>
            ))}
            {query.data.flagged > 0 && (
              <Pill tone="amber">{t("cameras.audit.flagged", { count: query.data.flagged })}</Pill>
            )}
          </p>

          <h3>{t("cameras.audit.prices")}</h3>
          <p>
            <PriceLines prices={query.data.prices} />
          </p>
          <p className="muted">
            {query.data.prices_updated_at
              ? t("cameras.audit.pricesBy", {
                  name: query.data.prices_updated_by ?? "—",
                  date: fmt.dateTime(query.data.prices_updated_at),
                })
              : t("cameras.audit.pricesDefault")}
          </p>
          {query.data.price_changes.length > 0 && (
            <details>
              <summary>
                {t("cameras.audit.changes", {
                  count: query.data.price_changes.length,
                })}
              </summary>
              <ul>
                {query.data.price_changes.map((c) => (
                  <li key={c.at}>
                    {fmt.dateTime(c.at)} · {c.actor}
                    {c.reason && <span className="muted"> · {c.reason}</span>}
                    <div className="muted">
                      <PriceLines prices={c.before} /> → <PriceLines prices={c.after} />
                    </div>
                  </li>
                ))}
              </ul>
            </details>
          )}

          <h3>{t("cameras.audit.payments", { count: query.data.items.length })}</h3>
          {query.data.truncated && <p className="alert alert--info">{t("cameras.audit.truncated")}</p>}
          {query.data.items.length === 0 ? (
            <p className="muted">{t("cameras.audit.none")}</p>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <caption className="visually-hidden">{t("cameras.audit.title")}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t("cameras.audit.opened")}</th>
                    <th scope="col">{t("cameras.org")}</th>
                    <th scope="col">{t("cameras.ew.devices")}</th>
                    <th scope="col">{t("cameras.audit.provider")}</th>
                    <th scope="col">{t("cameras.audit.amount")}</th>
                    <th scope="col">{t("cameras.audit.state")}</th>
                    <th scope="col">{t("cameras.audit.checks")}</th>
                  </tr>
                </thead>
                <tbody>
                  {query.data.items.map((r) => (
                    <tr key={r.id} data-testid={`payment-audit-${r.id}`}>
                      <td>
                        {fmt.dateTime(r.created_at)}
                        {r.paid_at && (
                          <div className="muted">
                            {t("cameras.audit.paidAt", {
                              date: fmt.dateTime(r.paid_at),
                            })}
                          </div>
                        )}
                      </td>
                      <td>
                        {r.org_name}
                        <div className="muted" dir="ltr">
                          {r.org_identifier}
                        </div>
                        {r.gouvernorat_name && <div className="muted">{r.gouvernorat_name}</div>}
                      </td>
                      <td>
                        {t("cameras.ew.line", {
                          devices: fmt.number(r.devices),
                          months: r.months.map((m) => fmt.number(m)).join("، "),
                        })}
                        {r.bridge && <div className="muted">{t("cameras.audit.withBridge")}</div>}
                      </td>
                      <td>
                        {t(`cameras.audit.providerName.${r.provider}`)}
                        {r.provider_ref && (
                          <div className="muted" dir="ltr">
                            {r.provider_ref}
                          </div>
                        )}
                      </td>
                      <td>{fmt.dinars(r.amount_millimes)}</td>
                      <td>
                        <Pill tone={PAYMENT_TONE[r.state]}>{t(`cameras.audit.payment.${r.state}`)}</Pill>
                      </td>
                      <td>
                        {r.flags.length === 0 ? (
                          <span className="muted">{t("cameras.audit.ok")}</span>
                        ) : (
                          <ul>
                            {r.flags.map((f) => (
                              <li key={f}>{t(`cameras.audit.flag.${f}`)}</li>
                            ))}
                          </ul>
                        )}
                        {r.state === "refund_due" && <RefundButton row={r} />}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}
