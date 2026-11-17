import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { Badge } from "./Badges";
import { ErrorBox, Notice } from "./Feedback";
import { chosenKind } from "./KindPicker";
import { useServices } from "../context/services";
import { useFormat } from "../lib/hooks";
import { queryKeys } from "../lib/portalApi";
import type { HospitalAccountRequest } from "../lib/types";

const TONE = { pending: "info", active: "ok", refused: "danger", suspended: "warn" } as const;

/** «أمثّل مؤسسة استشفائية» (OS5), a section of «مؤسساتي»: the same account as the app, activated by the system
 * administrator for the people the institution's general manager named on the nominative list. Shown when the
 * health kind was chosen at sign-in or a request already exists. */
export function HospitalAccountSection() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const client = useQueryClient();
  const mine = useQuery({ queryKey: queryKeys.myHospitalAccount, queryFn: ({ signal }) => api.myHospitalAccount(signal) });
  const [form, setForm] = useState({ full_name: "", phone: "", title: "", org_name: "" });
  const send = useMutation({
    mutationFn: () => api.requestHospitalAccount({ ...form, source: "portal" }),
    onSuccess: () => void client.invalidateQueries({ queryKey: queryKeys.myHospitalAccount }),
  });

  function submit(e: SubmitEvent) {
    e.preventDefault();
    send.mutate();
  }

  if (!mine.data) return null;
  if (mine.data.requests.length === 0 && chosenKind() !== "health") return null;
  const pending = mine.data.requests.some((r) => r.status === "pending");
  const active = mine.data.requests.filter((r) => r.status === "active");
  const first = active[0];
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  return (
    <section className="card" id="hospital-account" aria-labelledby="ha-section">
      <h2 id="ha-section">{t("hospitalAccount.title")}</h2>
      <div>
        <p>{t("hospitalAccount.lead")}</p>
        <ul className="hero__points">
          <li>{t("hospitalAccount.rule1")}</li>
          <li>{t("hospitalAccount.rule2")}</li>
          <li>{t("hospitalAccount.rule3")}</li>
        </ul>
      </div>
      {first && (
        <Notice tone="ok">
          <p>{t("hospitalAccount.active", { org: first.org_name ?? "" })}</p>
          <Link className="btn btn--primary" to={`/orgs/${encodeURIComponent(first.org_id ?? "")}/hospitals`}>
            {t("hospitalAccount.openSpace")}
          </Link>
        </Notice>
      )}
      {!pending && active.length === 0 && (
        <div>
          <h3 id="ha-form">{t("hospitalAccount.formTitle")}</h3>
          <form className="form" onSubmit={submit}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="ha-name">{t("hospitalAccount.fullName")} *</label>
                <input id="ha-name" required minLength={2} value={form.full_name} onChange={set("full_name")} />
              </div>
              <div className="field">
                <label htmlFor="ha-phone">{t("hospitalAccount.phone")} *</label>
                <input id="ha-phone" required dir="ltr" inputMode="tel" value={form.phone} onChange={set("phone")} />
              </div>
              <div className="field">
                <label htmlFor="ha-title">{t("hospitalAccount.jobTitle")} *</label>
                <input id="ha-title" required minLength={2} value={form.title} onChange={set("title")} />
              </div>
              <div className="field">
                <label htmlFor="ha-org">{t("hospitalAccount.orgName")} *</label>
                <input id="ha-org" required minLength={3} value={form.org_name} onChange={set("org_name")} />
              </div>
            </div>
            <p className="muted">{t("hospitalAccount.sameAccount")}</p>
            {send.isError && <ErrorBox error={send.error} />}
            <div className="actions actions--end">
              <button type="submit" className="btn btn--primary" disabled={send.isPending}>
                {t("hospitalAccount.send")}
              </button>
            </div>
          </form>
        </div>
      )}
      {mine.data.requests.length > 0 && (
        <div>
          <h3 id="ha-mine">{t("hospitalAccount.mine")}</h3>
          <ul className="plain-list">
            {mine.data.requests.map((r: HospitalAccountRequest) => (
              <li key={r.id} className="row-item">
                <div>
                  <strong>{r.org_name ?? "—"}</strong>
                  <p className="muted">
                    {r.title} · {fmt.dateTime(r.created_at)}
                  </p>
                  {r.reason && <p className="muted">{r.reason}</p>}
                </div>
                <Badge tone={TONE[r.status]}>{t(`hospitalAccount.status.${r.status}`)}</Badge>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
