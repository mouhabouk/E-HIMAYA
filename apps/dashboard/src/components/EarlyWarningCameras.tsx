import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { NavLink } from "react-router";
import { useServices } from "../context/services";
import { useFormat } from "../lib/hooks";
import {
  streamKeys,
  type CameraLicense,
  type CameraLicenseState,
  type CameraRequest,
} from "../lib/streamsApi";
import { ErrorBox, Loading } from "./Feedback";
import { Pill, type Tone } from "./Icon";
import { PAYMENT_TONE } from "./PaymentAuditPanel";

export const CAMERA_STATE_TONE: Record<CameraLicenseState, Tone> = {
  active: "green",
  trial: "amber",
  inactive: "slate",
  cp: "navy",
};

const LICENSE_TONE: Record<CameraLicense["state"], Tone> = {
  issued: "amber",
  active: "green",
  ended: "slate",
  revoked: "red",
  lapsed: "slate",
};

/**
 * One pending request: a written letter, or an electronic form already paid online. Approve with the receipt's number
 * (a paid form holds its own: nothing to type) or reject with a reason (a paid form is then refunded).
 */
function RequestRow({ request, canIssue }: { request: CameraRequest; canIssue: boolean }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const [mode, setMode] = useState<"approve" | "reject" | null>(null);
  const [text, setText] = useState("");
  const done = () => {
    setMode(null);
    setText("");
    void qc.invalidateQueries({ queryKey: streamKeys.cameraLicensesAll });
  };
  const decide = useMutation({
    mutationFn: async (): Promise<unknown> =>
      mode === "approve"
        ? api.approveCameraRequest(request.id, text.trim())
        : api.rejectCameraRequest(request.id, text.trim()),
    onSuccess: done,
  });
  const paidOnline = request.payment_ref !== null;
  const needed = mode === "reject" ? 2 : paidOnline ? 0 : 1;
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    if (text.trim().length >= needed) decide.mutate();
  };
  return (
    <li className="card" data-testid={`camera-request-${request.id}`}>
      <p>
        <strong>{request.org_name ?? "—"}</strong> ·{" "}
        {request.channel === "online"
          ? t("cameras.ew.online", { amount: request.amount_millimes === null ? "—" : fmt.dinars(request.amount_millimes) })
          : t("cameras.ew.letter", {
              reference: request.reference ?? "—",
              date: request.letter_date ? fmt.date(request.letter_date) : "—",
            })}{" "}
        {request.payment && (
          <Pill tone={PAYMENT_TONE[request.payment.state]}>{t(`cameras.audit.payment.${request.payment.state}`)}</Pill>
        )}
      </p>
      <ul>
        {request.bridge && <li>{t("cameras.ew.bridge")}</li>}
        {request.lines.map((line, i) => (
          <li key={i}>
            {t("cameras.ew.line", {
              devices: fmt.number(line.count),
              months: fmt.number(line.months),
            })}
            {line.serials.length > 0 && (
              <>
                {" — "}
                <span className="muted" dir="ltr">
                  {line.serials.join(" · ")}
                </span>
              </>
            )}
          </li>
        ))}
      </ul>
      {paidOnline && (
        <p className="muted">
          {t("cameras.ew.receipt")} <span dir="ltr">{request.payment_ref}</span>
        </p>
      )}
      {request.note && <p className="muted">{request.note}</p>}
      {canIssue && mode === null && (
        <div className="form-row">
          <button type="button" className="btn btn--primary btn--small" onClick={() => setMode("approve")}>
            {t("cameras.ew.approve")}
          </button>
          <button type="button" className="btn btn--small" onClick={() => setMode("reject")}>
            {t("cameras.ew.reject")}
          </button>
        </div>
      )}
      {mode && (
        <form className="form-row" onSubmit={submit}>
          <div className="field">
            <label htmlFor={`${id}-text`}>
              {mode === "approve" ? t("cameras.ew.paymentRef") : t("cameras.ew.reason")}{" "}
              {needed > 0 && <span className="required">*</span>}
            </label>
            <input
              id={`${id}-text`}
              value={text}
              maxLength={mode === "approve" ? 60 : 300}
              required={needed > 0}
              onChange={(e) => setText(e.target.value)}
            />
            {mode === "approve" && (
              <p className="muted">{paidOnline ? t("cameras.ew.approvePaidHelp") : t("cameras.ew.approveHelp")}</p>
            )}
          </div>
          <button
            type="submit"
            className="btn btn--primary btn--small"
            disabled={decide.isPending || text.trim().length < needed}
          >
            {mode === "approve" ? t("cameras.ew.issue") : t("cameras.ew.reject")}
          </button>
          <button type="button" className="btn btn--small" onClick={() => setMode(null)}>
            {t("common.cancel")}
          </button>
        </form>
      )}
      {decide.isError && <ErrorBox error={decide.error} />}
    </li>
  );
}

function RevokeButton({ license }: { license: CameraLicense }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const revoke = useMutation({
    mutationFn: () => api.revokeCameraLicense(license.id, reason.trim()),
    onSuccess: () => {
      setOpen(false);
      void qc.invalidateQueries({ queryKey: streamKeys.cameraLicensesAll });
    },
  });
  if (!open) {
    return (
      <button type="button" className="btn btn--small" onClick={() => setOpen(true)}>
        {t("cameras.ew.revoke")}
      </button>
    );
  }
  return (
    <form
      className="form-row"
      onSubmit={(e) => {
        e.preventDefault();
        if (reason.trim().length >= 2) revoke.mutate();
      }}
    >
      <label className="visually-hidden" htmlFor={`${id}-r`}>
        {t("cameras.ew.reason")}
      </label>
      <input
        id={`${id}-r`}
        value={reason}
        maxLength={300}
        placeholder={t("cameras.ew.reason")}
        onChange={(e) => setReason(e.target.value)}
      />
      <button type="submit" className="btn btn--danger btn--small" disabled={revoke.isPending || reason.trim().length < 2}>
        {t("cameras.ew.revoke")}
      </button>
      {revoke.isError && <ErrorBox error={revoke.error} />}
    </form>
  );
}

/**
 * Early-warning cameras (Yamen 2026-11-14), on the institutions' cameras screen: the inventory of every institution's
 * camera in scope with its activation, the written requests to decide and the licences with their codes' last four
 * characters. Approving generates and mails the codes; only the roles the system administrator named issuers decide.
 */
export function EarlyWarningCameras({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const inventory = useQuery({
    queryKey: streamKeys.cameraInventory(gouvernorat),
    queryFn: ({ signal }) => api.cameraInventory(gouvernorat, signal),
  });
  const requests = useQuery({
    queryKey: streamKeys.cameraRequests("pending", gouvernorat),
    queryFn: ({ signal }) => api.cameraRequests("pending", gouvernorat, signal),
  });
  const licenses = useQuery({
    queryKey: streamKeys.cameraLicenses(gouvernorat),
    queryFn: ({ signal }) => api.cameraLicenses(gouvernorat, signal),
  });
  const canIssue = (requests.data?.can_issue ?? false) || (licenses.data?.can_issue ?? false);
  return (
    <>
      <section className="card" aria-labelledby="sec-ew-inventory">
        <h2 id="sec-ew-inventory">{t("cameras.ew.inventory")}</h2>
        <p className="muted">{t("cameras.ew.inventoryHelp")}</p>
        {inventory.isPending && <Loading />}
        {inventory.isError && <ErrorBox error={inventory.error} onRetry={() => void inventory.refetch()} />}
        {inventory.isSuccess && (
          <>
            <p role="status">
              {(["active", "trial", "inactive", "cp"] as const).map((s) => (
                <span key={s}>
                  <Pill tone={CAMERA_STATE_TONE[s]}>
                    {t(`cameras.ew.state.${s}`)} · {fmt.number(inventory.data.counts[s])}
                  </Pill>{" "}
                </span>
              ))}
              <NavLink to="/map?layers=orgcameras">{t("cameras.ew.onMap")}</NavLink>
            </p>
            {inventory.data.items.length === 0 ? (
              <p className="muted">{t("cameras.ew.noCamera")}</p>
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <caption className="visually-hidden">{t("cameras.ew.inventory")}</caption>
                  <thead>
                    <tr>
                      <th scope="col">{t("cameras.org")}</th>
                      <th scope="col">{t("cameras.label")}</th>
                      <th scope="col">{t("cameras.ew.serial")}</th>
                      <th scope="col">{t("cameras.state")}</th>
                      <th scope="col">{t("cameras.ew.until")}</th>
                      <th scope="col">{t("cameras.ew.bridgeSeen")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {inventory.data.items.map((c) => (
                      <tr key={c.id} data-testid={`org-camera-${c.id}`}>
                        <td>{c.org_name}</td>
                        <td>
                          <NavLink to={`/streams/${encodeURIComponent(c.id)}`}>{c.label ?? "—"}</NavLink>
                        </td>
                        <td dir="ltr">{c.serial_number ?? "—"}</td>
                        <td>
                          <Pill tone={CAMERA_STATE_TONE[c.state]}>{t(`cameras.ew.state.${c.state}`)}</Pill>
                        </td>
                        <td>{c.until ? fmt.date(c.until) : "—"}</td>
                        <td>{c.bridge_seen_at ? fmt.dateTime(c.bridge_seen_at) : t("cameras.ew.neverSeen")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </section>

      <section className="card" aria-labelledby="sec-ew-requests">
        <h2 id="sec-ew-requests">{t("cameras.ew.requests")}</h2>
        <p className="muted">{canIssue ? t("cameras.ew.requestsHelp") : t("cameras.ew.readOnly")}</p>
        {requests.isPending && <Loading />}
        {requests.isError && <ErrorBox error={requests.error} onRetry={() => void requests.refetch()} />}
        {requests.isSuccess && requests.data.items.length === 0 && <p className="muted">{t("cameras.ew.noRequest")}</p>}
        {requests.isSuccess && requests.data.items.length > 0 && (
          <ul className="aw-list">
            {requests.data.items.map((r) => (
              <RequestRow key={r.id} request={r} canIssue={requests.data.can_issue} />
            ))}
          </ul>
        )}
      </section>

      <section className="card" aria-labelledby="sec-ew-licenses">
        <h2 id="sec-ew-licenses">{t("cameras.ew.licenses")}</h2>
        {licenses.isPending && <Loading />}
        {licenses.isError && <ErrorBox error={licenses.error} onRetry={() => void licenses.refetch()} />}
        {licenses.isSuccess && licenses.data.items.length === 0 && <p className="muted">{t("cameras.ew.noLicense")}</p>}
        {licenses.isSuccess && licenses.data.items.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <caption className="visually-hidden">{t("cameras.ew.licenses")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("cameras.org")}</th>
                  <th scope="col">{t("cameras.ew.code")}</th>
                  <th scope="col">{t("cameras.ew.devices")}</th>
                  <th scope="col">{t("cameras.state")}</th>
                  <th scope="col">{t("cameras.ew.period")}</th>
                  <th scope="col">
                    <span className="visually-hidden">{t("cameras.ew.actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {licenses.data.items.map((l) => (
                  <tr key={l.id} data-testid={`camera-license-${l.id}`}>
                    <td>
                      {l.org_name ?? "—"}
                      {l.reference && <div className="muted">{l.reference}</div>}
                    </td>
                    <td dir="ltr">EH-…-{l.code_hint}</td>
                    <td>
                      {t("cameras.ew.line", { devices: fmt.number(l.devices), months: fmt.number(l.months) })}
                      <div className="muted" dir="ltr">
                        {l.serials.join(" · ")}
                      </div>
                    </td>
                    <td>
                      <Pill tone={LICENSE_TONE[l.state]}>{t(`cameras.ew.licenseState.${l.state}`)}</Pill>
                      {l.revoke_reason && <div className="muted">{l.revoke_reason}</div>}
                    </td>
                    <td>
                      {l.starts_at && l.ends_at
                        ? `${fmt.date(l.starts_at)} → ${fmt.date(l.ends_at)}`
                        : t("cameras.ew.codeUntil", { date: fmt.date(l.code_expires_at) })}
                    </td>
                    <td>
                      {licenses.data.can_issue && (l.state === "active" || l.state === "issued") && (
                        <RevokeButton license={l} />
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
  );
}
