import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { useFormat } from "../lib/hooks";
import {
  BODY_ACCOUNT_STATUSES,
  liaisonKeys,
  type BodyAccount,
  type BodyAccountStatus,
  type ContactBody,
} from "../lib/liaison";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { Pill, type Tone } from "./Icon";
import { ListSearch } from "./ListSearch";

const TONE: Record<BodyAccountStatus, Tone> = {
  pending: "amber",
  active: "green",
  suspended: "slate",
  refused: "red",
};
const LABEL = {
  full_name: "name",
  username: "username",
  phone: "phone",
  email: "email",
  title: "jobTitle",
  sub_unit: "subUnit",
} as const;
const USERNAME = /^[A-Za-z0-9][A-Za-z0-9._-]{2,59}$/;

/** The system administrator decides the bodies' accounts (a national sysadmin, unless the key says otherwise). */
export function useDecide(): boolean {
  const { user } = useAuth();
  const roles = user?.identity.roles ?? [];
  return useCan(
    "liaison.body_accounts_decide",
    roles.includes("sysadmin") && (user?.identity.national ?? false),
  );
}

/** The system administrator names the body's accounts manager and its cap (phase 3c). */
export function useNameManager(): boolean {
  const { user } = useAuth();
  const roles = user?.identity.roles ?? [];
  return useCan(
    "liaison.body_accounts_manager",
    roles.includes("sysadmin") && (user?.identity.national ?? false),
  );
}

/** One account with the administrator's actions: accept (the temporary password is shown once), refuse, suspend
 * (the archive: kept, never deleted) and activate again. */
function AccountRow({
  row,
  showBody,
}: {
  row: BodyAccount;
  showBody: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const decide = useDecide();
  const [password, setPassword] = useState<string | null>(null);
  const done = () =>
    void qc.invalidateQueries({ queryKey: ["liaison", "body-accounts"] });
  const approve = useMutation({
    mutationFn: () => api.liaisonApproveBodyAccount(row.id),
    onSuccess: (r) => {
      setPassword(r.temporary_password);
      done();
    },
  });
  const act = useMutation({
    mutationFn: (v: {
      kind: "refuse" | "suspend" | "reactivate";
      reason?: string;
    }) =>
      v.kind === "refuse"
        ? api.liaisonRefuseBodyAccount(row.id, v.reason ?? "")
        : v.kind === "suspend"
          ? api.liaisonSuspendBodyAccount(row.id, v.reason ?? "")
          : api.liaisonReactivateBodyAccount(row.id),
    onSuccess: done,
  });
  const ask = (kind: "refuse" | "suspend") => {
    const reason = (window.prompt(t("liaison.accounts.reason")) ?? "").trim();
    if (reason) act.mutate({ kind, reason });
  };
  const failed = approve.error ?? act.error;
  return (
    <tr>
      {showBody && <td>{row.body_name}</td>}
      <td>
        {row.full_name}
        {row.title && <span className="muted"> · {row.title}</span>}
        {row.manager && (
          <>
            {" "}
            <Pill tone="navy">{t("liaison.accounts.manager")}</Pill>
          </>
        )}
        {row.requested_via === "manager" && (
          <div className="muted">{t("liaison.accounts.viaManager")}</div>
        )}
      </td>
      <td className="mono" dir="ltr">
        {row.username}
      </td>
      <td>{row.sub_unit ?? "—"}</td>
      <td>
        <Pill tone={TONE[row.status]}>
          {t(`liaison.accounts.status.${row.status}`)}
        </Pill>
        {row.reason && <div className="muted">{row.reason}</div>}
      </td>
      <td>{fmt.dateTime(row.requested_at)}</td>
      {decide && (
        <td className="row-actions" data-feature="liaison.body_accounts_decide">
          {row.status === "pending" && (
            <>
              <button
                type="button"
                className="btn btn--small btn--primary"
                disabled={approve.isPending || row.body_mode !== "inside"}
                title={
                  row.body_mode !== "inside"
                    ? t("liaison.accounts.notInside")
                    : undefined
                }
                onClick={() => approve.mutate()}
              >
                {t("liaison.accounts.approve")}
              </button>
              <button
                type="button"
                className="btn btn--small btn--ghost"
                onClick={() => ask("refuse")}
              >
                {t("liaison.accounts.refuse")}
              </button>
            </>
          )}
          {row.status === "active" && (
            <button
              type="button"
              className="btn btn--small btn--ghost"
              onClick={() => ask("suspend")}
            >
              {t("liaison.accounts.suspend")}
            </button>
          )}
          {row.status === "suspended" && (
            <button
              type="button"
              className="btn btn--small btn--ghost"
              disabled={act.isPending || row.body_mode !== "inside"}
              onClick={() => act.mutate({ kind: "reactivate" })}
            >
              {t("liaison.accounts.reactivate")}
            </button>
          )}
          {password && (
            <p className="body-accounts__password" role="status">
              {t("liaison.accounts.password")}{" "}
              <span className="mono" dir="ltr">
                {password}
              </span>
              <br />
              <span className="muted">
                {t("liaison.accounts.passwordHint")}
              </span>
            </p>
          )}
          {failed && (
            <p className="field__error">{t(errorMessageKey(failed))}</p>
          )}
        </td>
      )}
    </tr>
  );
}

function AccountsTable({
  rows,
  showBody,
}: {
  rows: BodyAccount[];
  showBody: boolean;
}) {
  const { t } = useTranslation();
  const decide = useDecide();
  if (rows.length === 0)
    return <p className="muted">{t("liaison.accounts.empty")}</p>;
  return (
    <table className="table body-accounts__table">
      <thead>
        <tr>
          {showBody && <th>{t("liaison.accounts.body")}</th>}
          <th>{t("liaison.accounts.name")}</th>
          <th>{t("liaison.accounts.username")}</th>
          <th>{t("liaison.accounts.subUnit")}</th>
          <th>{t("liaison.accounts.statusLabel")}</th>
          <th>{t("liaison.accounts.requestedAt")}</th>
          {decide && <th aria-label={t("liaison.actions")} />}
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <AccountRow key={r.id} row={r} showBody={showBody} />
        ))}
      </tbody>
    </table>
  );
}

/** The accounts of one body, on its card: the room enters the list the body's manager sent. */
export function BodyAccounts({
  body,
  canWrite,
}: {
  body: ContactBody;
  canWrite: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const shown = useCan("liaison.body_accounts", true);
  const canRequest =
    useCan("liaison.body_accounts_request", canWrite) &&
    body.status === "active";
  const [open, setOpen] = useState(false);
  const list = useQuery({
    queryKey: liaisonKeys.bodyAccounts(body.id),
    queryFn: ({ signal }) => api.liaisonBodyAccounts(body.id, signal),
    enabled: shown && open,
  });
  if (!shown) return null;
  return (
    <section className="body-accounts" data-feature="liaison.body_accounts">
      <button
        type="button"
        className="btn btn--small btn--ghost"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        {t("liaison.accounts.title")}
      </button>
      {open && (
        <>
          {list.isLoading && <Loading />}
          {list.isError && <ErrorBox error={list.error} />}
          {list.data && <AccountsTable rows={list.data} showBody={false} />}
          {list.data && <ManagerPanel body={body} rows={list.data} />}
          {canRequest && list.data && !list.data.some((a) => a.manager) && (
            <RequestForm bodyId={body.id} />
          )}
        </>
      )}
    </section>
  );
}

/** Phase 3c: the body's accounts manager (proposed by its head) keeps its list from the staff app, within the cap; the
 * room no longer enters it. The system administrator names it, changes the cap, or withdraws it. */
function ManagerPanel({
  body,
  rows,
}: {
  body: ContactBody;
  rows: BodyAccount[];
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const canName = useNameManager();
  const manager = rows.find((a) => a.manager);
  const active = rows.filter((a) => a.status === "active");
  const used = rows.filter(
    (a) => a.status === "pending" || a.status === "active",
  ).length;
  const [f, setF] = useState({ account_id: "", cap: "", proposed_by: "" });
  const done = () => {
    setF({ account_id: "", cap: "", proposed_by: "" });
    void qc.invalidateQueries({ queryKey: ["liaison"] });
  };
  const name = useMutation({
    mutationFn: () =>
      api.liaisonNameAccountsManager(body.id, {
        account_id: f.account_id || manager?.id || "",
        cap: Number(f.cap || body.accounts_cap || 0),
        proposed_by: f.proposed_by.trim() || manager?.manager_proposed_by || "",
      }),
    onSuccess: done,
  });
  const withdraw = useMutation({
    mutationFn: () => api.liaisonWithdrawAccountsManager(body.id),
    onSuccess: done,
  });
  const cap = Number(f.cap || body.accounts_cap || 0);
  const who = f.account_id || manager?.id || "";
  const proposer = f.proposed_by.trim() || manager?.manager_proposed_by || "";
  const valid =
    who !== "" &&
    Number.isInteger(cap) &&
    cap >= Math.max(1, used) &&
    cap <= 500 &&
    proposer.length >= 2;
  const failed = name.error ?? withdraw.error;
  return (
    <div
      className="body-accounts__manager"
      data-feature="liaison.body_accounts_manager"
    >
      <p>
        <strong>{t("liaison.accounts.manager")}: </strong>
        {manager ? (
          <>
            {manager.full_name}
            {manager.manager_proposed_by && (
              <span className="muted">
                {" "}
                ·{" "}
                {t("liaison.accounts.proposedBy", {
                  name: manager.manager_proposed_by,
                })}
              </span>
            )}
          </>
        ) : (
          <span className="muted">{t("liaison.accounts.noManager")}</span>
        )}
        {" · "}
        {body.accounts_cap
          ? t("liaison.accounts.capUsed", { used, cap: body.accounts_cap })
          : t("liaison.accounts.noCap", { used })}
      </p>
      {manager && <p className="muted">{t("liaison.accounts.managerHint")}</p>}
      {canName && body.mode === "inside" && body.status === "active" && (
        <form
          className="form-grid"
          onSubmit={(e) => {
            e.preventDefault();
            if (valid) name.mutate();
          }}
        >
          <div className="field">
            <label htmlFor={`${id}-who`}>
              {t("liaison.accounts.manager")}
              <span className="required">*</span>
            </label>
            <select
              id={`${id}-who`}
              value={who}
              onChange={(e) => setF({ ...f, account_id: e.target.value })}
            >
              <option value="">—</option>
              {active.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.full_name} ({a.username})
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={`${id}-cap`}>
              {t("liaison.accounts.cap")}
              <span className="required">*</span>
            </label>
            <input
              id={`${id}-cap`}
              type="number"
              min={Math.max(1, used)}
              max={500}
              dir="ltr"
              value={f.cap || (body.accounts_cap ?? "")}
              onChange={(e) => setF({ ...f, cap: e.target.value })}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}-by`}>
              {t("liaison.accounts.proposedByLabel")}
              <span className="required">*</span>
            </label>
            <input
              id={`${id}-by`}
              value={f.proposed_by || (manager?.manager_proposed_by ?? "")}
              onChange={(e) => setF({ ...f, proposed_by: e.target.value })}
            />
          </div>
          <div className="actions">
            <button
              type="submit"
              className="btn btn--small btn--primary"
              disabled={!valid || name.isPending}
            >
              {manager
                ? t("liaison.accounts.updateManager")
                : t("liaison.accounts.nameManager")}
            </button>
            {manager && (
              <button
                type="button"
                className="btn btn--small btn--ghost"
                disabled={withdraw.isPending}
                onClick={() => {
                  if (window.confirm(t("liaison.accounts.withdrawConfirm")))
                    withdraw.mutate();
                }}
              >
                {t("liaison.accounts.withdrawManager")}
              </button>
            )}
          </div>
        </form>
      )}
      {failed && <p className="field__error">{t(errorMessageKey(failed))}</p>}
    </div>
  );
}

function RequestForm({ bodyId }: { bodyId: string }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const blank = {
    full_name: "",
    username: "",
    phone: "",
    email: "",
    title: "",
    sub_unit: "",
  };
  const [f, setF] = useState(blank);
  const valid =
    f.full_name.trim().length >= 2 && USERNAME.test(f.username.trim());
  const send = useMutation({
    mutationFn: () =>
      api.liaisonRequestBodyAccount(bodyId, {
        full_name: f.full_name.trim(),
        username: f.username.trim(),
        phone: f.phone.trim() || null,
        email: f.email.trim() || null,
        title: f.title.trim() || null,
        sub_unit: f.sub_unit.trim() || null,
      }),
    onSuccess: () => {
      setF(blank);
      void qc.invalidateQueries({ queryKey: ["liaison", "body-accounts"] });
    },
  });
  const field = (k: keyof typeof blank, ltr = false, required = false) => (
    <div className="field">
      <label htmlFor={`${id}-${k}`}>
        {t(`liaison.accounts.${LABEL[k]}`)}
        {required && <span className="required">*</span>}
      </label>
      <input
        id={`${id}-${k}`}
        dir={ltr ? "ltr" : "auto"}
        value={f[k]}
        onChange={(e) => setF({ ...f, [k]: e.target.value })}
      />
    </div>
  );
  return (
    <form
      className="form-grid body-accounts__form"
      data-feature="liaison.body_accounts_request"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) send.mutate();
      }}
    >
      <p className="muted">{t("liaison.accounts.requestHint")}</p>
      {field("full_name", false, true)}
      {field("username", true, true)}
      {field("phone", true)}
      {field("email", true)}
      {field("title")}
      {field("sub_unit")}
      <div className="actions">
        <button
          type="submit"
          className="btn btn--small btn--primary"
          disabled={!valid || send.isPending}
        >
          {t("liaison.accounts.request")}
        </button>
      </div>
      {send.isError && (
        <p className="field__error">{t(errorMessageKey(send.error))}</p>
      )}
    </form>
  );
}

/** The system administrator's tab: every body's accounts, the requests waiting first. */
export function BodyAccountQueue() {
  const { t } = useTranslation();
  const { api } = useServices();
  const [status, setStatus] = useState<BodyAccountStatus | "">("pending");
  const [q, setQ] = useState("");
  const list = useQuery({
    queryKey: liaisonKeys.bodyAccountQueue(status, q.trim()),
    queryFn: ({ signal }) =>
      api.liaisonBodyAccountQueue(status, q.trim(), signal),
  });
  return (
    <section className="body-accounts-queue">
      <p className="muted">{t("liaison.accounts.queueIntro")}</p>
      <ListSearch
        feature="liaison.body_accounts_decide"
        value={q}
        onChange={setQ}
      />
      <div className="actions">
        <label>
          {t("liaison.accounts.statusLabel")}{" "}
          <select
            value={status}
            onChange={(e) =>
              setStatus(e.target.value as BodyAccountStatus | "")
            }
          >
            <option value="">{t("liaison.accounts.all")}</option>
            {BODY_ACCOUNT_STATUSES.map((s) => (
              <option key={s} value={s}>
                {t(`liaison.accounts.status.${s}`)}
              </option>
            ))}
          </select>
        </label>
        <ExportButtons
          label={t("liaison.accounts.title")}
          file={(format) =>
            api.liaisonExportBodyAccounts(status, q.trim(), format)
          }
        />
      </div>
      {list.isLoading && <Loading />}
      {list.isError && <ErrorBox error={list.error} />}
      {list.data && <AccountsTable rows={list.data} showBody />}
    </section>
  );
}
