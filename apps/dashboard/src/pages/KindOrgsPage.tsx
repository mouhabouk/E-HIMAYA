import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useParams, useSearchParams } from "react-router";
import { ErrorBox, Loading } from "../components/Feedback";
import { Pill } from "../components/Icon";
import { MapLayerLink } from "../components/MapLayerLink";
import { PageTitle } from "../components/PageTitle";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { hospitalKeys, type AccountRequest, type AccountState, type ActivateInput } from "../lib/hospitals";
import { kindListLabel, useMenuKinds } from "../lib/kindMenu";
import { canReadOrgs } from "../lib/roles";
import { ORG_KINDS, type OrgKind } from "../lib/types";
import { OrgsPage } from "./OrgsPage";

type Tab = "list" | "accounts" | "proposals";

/**
 * A kind of institution the system administrator singled out in the main menu (Yamen 2026-11-17): the page
 * «المؤسسات» itself, kept on that kind, with the kind's own tabs. For the health institutions: their accounts and
 * nominative lists, and what the portal sends to the field survey. The institutions stay in «المؤسسات» too.
 */
export function KindOrgsPage() {
  const { kind = "" } = useParams();
  const { t } = useTranslation();
  const lang = useLanguage();
  const { user } = useAuth();
  const roles = user?.identity.roles ?? [];
  const menuKinds = useMenuKinds(true);
  const [params, setParams] = useSearchParams();
  const health = kind === "health";
  const accountsOpen = useCan("orgs.hospitals", roles.includes("sysadmin")) && health;
  const listOpen = canReadOrgs(roles);
  const tabs = ([listOpen && "list", accountsOpen && "accounts", accountsOpen && "proposals"] as const).filter(
    (x): x is Tab => typeof x === "string",
  );
  const asked = params.get("tab") as Tab | null;
  const tab: Tab | undefined = asked && tabs.includes(asked) ? asked : tabs[0];

  if (!(ORG_KINDS as readonly string[]).includes(kind)) return <Navigate to="/orgs" replace />;
  const item = menuKinds.find((k) => k.kind === kind) ?? { kind, label_ar: null, label_fr: null, label_en: null };
  return (
    <div className="page">
      <div className="page__head">
        <PageTitle icon={health ? "medicalServices" : "apartment"} tone={health ? "red" : "navy"}>
          {kindListLabel(item, t, lang)}
        </PageTitle>
        {health && <MapLayerLink layer="hospital-capacity" />}
      </div>
      <p className="muted">{t("orgs.kindPage.intro", { kind: t(`orgs.kind.${kind}`) })}</p>
      {tabs.length > 1 && (
        <div role="tablist" className="ops-tabs" aria-label={kindListLabel(item, t, lang)}>
          {tabs.map((k) => (
            <button
              key={k}
              type="button"
              role="tab"
              aria-selected={tab === k}
              className="ops-tab"
              onClick={() => setParams(k === tabs[0] ? {} : { tab: k }, { replace: true })}
            >
              {t(`orgs.kindPage.tab.${k}`)}
            </button>
          ))}
        </div>
      )}
      {tab === "list" && <OrgsPage lockedKind={kind as OrgKind} />}
      {tab === "accounts" && <HospitalAccounts />}
      {tab === "proposals" && <SurveyProposals />}
      {!tab && <p className="card empty">{t("orgs.kindPage.nothing")}</p>}
    </div>
  );
}

const STATES: AccountState[] = ["pending", "active", "suspended", "refused"];

/** The accounts of the health institutions: activated by the system administrator only, for the nominative list. */
function HospitalAccounts() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const [state, setState] = useState<AccountState>("pending");
  const canDecide = useCan("orgs.hospitals_decide", true);
  const list = useQuery({ queryKey: hospitalKeys.accounts(state), queryFn: ({ signal }) => api.hospitalAccounts(state, signal) });
  const orgs = useQuery({ queryKey: hospitalKeys.healthOrgs, queryFn: ({ signal }) => api.healthOrgs(signal) });
  return (
    <div className="kind-orgs">
      <section className="card" aria-labelledby="ha-requests">
        <h2 id="ha-requests">{t("orgs.hospitals.requests")}</h2>
        <p className="muted">{t("orgs.hospitals.requestsHelp")}</p>
        <fieldset className="segmented">
          <legend className="visually-hidden">{t("orgs.hospitals.state")}</legend>
          {STATES.map((s) => (
            <label key={s}>
              <input type="radio" name="ha-state" checked={state === s} onChange={() => setState(s)} />
              <span>{t(`orgs.hospitals.states.${s}`)}</span>
            </label>
          ))}
        </fieldset>
        {list.isPending && <Loading />}
        {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
        {list.data?.length === 0 && <p className="muted">{t("orgs.hospitals.none")}</p>}
        <ul className="plain-list ha-list">
          {(list.data ?? []).map((r) => (
            <li key={r.id} className="card ha-item">
              <div>
                <strong dir="auto">{r.full_name}</strong> · {r.title}
                {r.phone && (
                  <span className="muted" dir="ltr">
                    {" "}
                    {r.phone}
                  </span>
                )}
                <p className="muted">
                  {r.org_name ?? "—"} · {t(`orgs.hospitals.source.${r.source}`)} · {fmt.dateTime(r.created_at)}
                </p>
                {r.on_list !== null && (
                  <Pill tone={r.on_list ? "green" : "amber"}>{t(r.on_list ? "orgs.hospitals.onList" : "orgs.hospitals.notOnList")}</Pill>
                )}
                {r.status === "active" && (
                  <p className="muted">
                    {t(`orgs.hospitals.roles.${r.role ?? "editor"}`)} ·{" "}
                    {(["can_card", "can_capacity", "can_delete"] as const)
                      .filter((g) => r[g])
                      .map((g) => t(`orgs.hospitals.grants.${g}`))
                      .join("، ")}
                  </p>
                )}
                {r.reason && <p className="muted">{r.reason}</p>}
              </div>
              {canDecide && <Decide request={r} orgs={orgs.data ?? []} />}
            </li>
          ))}
        </ul>
      </section>
      <HealthOrgsLists />
    </div>
  );
}

function Decide({ request, orgs }: { request: AccountRequest; orgs: { id: string; name: string }[] }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const [form, setForm] = useState<ActivateInput>({
    org_id: request.org_id ?? "",
    role: "editor",
    can_card: true,
    can_capacity: true,
    can_delete: false,
  });
  const [reason, setReason] = useState("");
  const done = () => void qc.invalidateQueries({ queryKey: hospitalKeys.accountsAll });
  const activate = useMutation({ mutationFn: () => api.activateAccount(request.id, form), onSuccess: done });
  const refuse = useMutation({ mutationFn: () => api.refuseAccount(request.id, reason.trim()), onSuccess: done });
  const suspend = useMutation({ mutationFn: () => api.suspendAccount(request.id, reason.trim()), onSuccess: done });
  const error = activate.error ?? refuse.error ?? suspend.error;
  if (request.status !== "pending" && request.status !== "active") return null;
  return (
    <div className="ha-decide">
      {request.status === "pending" && (
        <div className="inline-form">
          <select aria-label={t("orgs.hospitals.org")} value={form.org_id} onChange={(e) => setForm({ ...form, org_id: e.target.value })}>
            <option value="">{t("orgs.hospitals.org")}</option>
            {orgs.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
          <select
            aria-label={t("orgs.hospitals.role")}
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value as ActivateInput["role"] })}
          >
            {(["admin", "editor", "viewer"] as const).map((r) => (
              <option key={r} value={r}>
                {t(`orgs.hospitals.roles.${r}`)}
              </option>
            ))}
          </select>
          {(["can_card", "can_capacity", "can_delete"] as const).map((g) => (
            <label key={g} className="checkbox">
              <input type="checkbox" checked={form[g]} onChange={(e) => setForm({ ...form, [g]: e.target.checked })} />
              {t(`orgs.hospitals.grants.${g}`)}
            </label>
          ))}
          <button type="button" className="btn btn--primary" disabled={!form.org_id || activate.isPending} onClick={() => activate.mutate()}>
            {t("orgs.hospitals.activate")}
          </button>
        </div>
      )}
      <div className="inline-form">
        <input aria-label={t("orgs.hospitals.reason")} placeholder={t("orgs.hospitals.reason")} value={reason} onChange={(e) => setReason(e.target.value)} />
        {request.status === "pending" ? (
          <button type="button" className="btn" disabled={reason.trim().length < 3 || refuse.isPending} onClick={() => refuse.mutate()}>
            {t("orgs.hospitals.refuse")}
          </button>
        ) : (
          <button type="button" className="btn btn--danger" disabled={reason.trim().length < 3 || suspend.isPending} onClick={() => suspend.mutate()}>
            {t("orgs.hospitals.suspend")}
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="alert alert--error">
          {t(errorMessageKey(error))}
        </p>
      )}
    </div>
  );
}

/** The health institutions and the nominative list each general manager sent. */
function HealthOrgsLists() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const { nameOf } = useGouvernorats();
  const orgs = useQuery({ queryKey: hospitalKeys.healthOrgs, queryFn: ({ signal }) => api.healthOrgs(signal) });
  const [open, setOpen] = useState<string | null>(null);
  const list = useQuery({
    queryKey: hospitalKeys.nominalList(open ?? ""),
    queryFn: ({ signal }) => api.nominalList(open ?? "", signal),
    enabled: open !== null,
  });
  return (
    <section className="card" aria-labelledby="ha-lists">
      <h2 id="ha-lists">{t("orgs.hospitals.lists")}</h2>
      {orgs.isPending && <Loading />}
      {orgs.isError && <ErrorBox error={orgs.error} />}
      {orgs.data && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("orgs.columns.name")}</th>
                <th scope="col">{t("orgs.columns.gouvernorat")}</th>
                <th scope="col" className="num">
                  {t("orgs.hospitals.hospitals")}
                </th>
                <th scope="col" className="num">
                  {t("orgs.hospitals.members")}
                </th>
                <th scope="col">{t("orgs.hospitals.list")}</th>
              </tr>
            </thead>
            <tbody>
              {orgs.data.map((o) => (
                <tr key={o.id}>
                  <th scope="row" dir="auto">
                    {o.name}
                  </th>
                  <td>{nameOf(o.gouvernorat_code) ?? "—"}</td>
                  <td className="num">{fmt.number(o.hospitals)}</td>
                  <td className="num">{fmt.number(o.members)}</td>
                  <td>
                    {o.has_list ? (
                      <button type="button" className="btn btn--small" onClick={() => setOpen(open === o.id ? null : o.id)}>
                        {t("orgs.hospitals.showList")}
                      </button>
                    ) : (
                      <Pill tone="amber">{t("orgs.hospitals.noList")}</Pill>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {open && list.data && (
        <div className="ha-nominal">
          <p>{t("orgs.hospitals.listSent", { director: list.data.director_name, date: fmt.date(list.data.sent_on) })}</p>
          <ul className="plain-list">
            {list.data.entries.map((e) => (
              <li key={`${e.name}-${e.phone ?? ""}`}>
                <strong dir="auto">{e.name}</strong> · {e.title} {e.phone && <span dir="ltr">{e.phone}</span>}{" "}
                <Pill tone={e.account === "active" ? "green" : e.account === "pending" ? "amber" : "slate"}>
                  {t(`orgs.hospitals.states.${e.account === "none" ? "none" : e.account}`)}
                </Pill>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

/** What the portal sent to the field survey (new hospitals, wrong locations, deletions, card updates). */
function SurveyProposals() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const canDecide = useCan("orgs.hospitals_proposals", true);
  const list = useQuery({ queryKey: hospitalKeys.proposals("open"), queryFn: ({ signal }) => api.hospitalProposals("open", signal) });
  const specialties = useQuery({ queryKey: hospitalKeys.specialties, queryFn: ({ signal }) => api.hospitalSpecialties(signal) });
  const decide = useMutation({
    mutationFn: ({ id, accept }: { id: string; accept: boolean }) => api.decideProposal(id, accept),
    onSuccess: () => void qc.invalidateQueries({ queryKey: hospitalKeys.proposalsAll }),
  });
  const [merging, setMerging] = useState<Record<string, string>>({});
  const merge = useMutation({
    mutationFn: ({ id, into }: { id: string; into: string }) => api.mergeSpecialty(id, into),
    onSuccess: () => void qc.invalidateQueries({ queryKey: hospitalKeys.specialties }),
  });
  return (
    <div className="kind-orgs">
      <section className="card" aria-labelledby="hp-title">
        <h2 id="hp-title">{t("orgs.hospitals.proposals")}</h2>
        <p className="muted">{t("orgs.hospitals.proposalsHelp")}</p>
        {list.isPending && <Loading />}
        {list.isError && <ErrorBox error={list.error} />}
        {list.data?.length === 0 && <p className="muted">{t("orgs.hospitals.noProposals")}</p>}
        <ul className="plain-list ha-list">
          {(list.data ?? []).map((p) => (
            <li key={p.id} className="card ha-item">
              <div>
                <strong>{t(`orgs.hospitals.proposalKind.${p.kind}`)}</strong> · <span dir="auto">{p.hospital_name ?? p.name}</span>
                <p className="muted">
                  {p.org_name} · {fmt.dateTime(p.created_at)}
                  {p.note && ` · ${p.note}`}
                </p>
              </div>
              {canDecide && (
                <div className="actions">
                  <button type="button" className="btn btn--primary" disabled={decide.isPending} onClick={() => decide.mutate({ id: p.id, accept: true })}>
                    {t("orgs.hospitals.accept")}
                  </button>
                  <button type="button" className="btn" disabled={decide.isPending} onClick={() => decide.mutate({ id: p.id, accept: false })}>
                    {t("orgs.hospitals.refuse")}
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
        {decide.isError && (
          <p role="alert" className="alert alert--error">
            {t(errorMessageKey(decide.error))}
          </p>
        )}
      </section>
      <section className="card" aria-labelledby="hs-title">
        <h2 id="hs-title">{t("orgs.hospitals.specialties")}</h2>
        <p className="muted">{t("orgs.hospitals.specialtiesHelp")}</p>
        <ul className="plain-list">
          {(specialties.data ?? []).map((s) => (
            <li key={s.id} className="inline-form">
              <span dir="auto">{s.name}</span>
              <span className="muted">{t("orgs.hospitals.usedBy", { n: s.hospitals })}</span>
              {canDecide && (
                <>
                  <select
                    aria-label={t("orgs.hospitals.mergeInto", { name: s.name })}
                    value={merging[s.id] ?? ""}
                    onChange={(e) => setMerging({ ...merging, [s.id]: e.target.value })}
                  >
                    <option value="">{t("orgs.hospitals.mergeInto", { name: s.name })}</option>
                    {(specialties.data ?? [])
                      .filter((o) => o.id !== s.id)
                      .map((o) => (
                        <option key={o.id} value={o.id}>
                          {o.name}
                        </option>
                      ))}
                  </select>
                  <button
                    type="button"
                    className="btn btn--small"
                    disabled={!merging[s.id] || merge.isPending}
                    onClick={() => merge.mutate({ id: s.id, into: merging[s.id] ?? "" })}
                  >
                    {t("orgs.hospitals.merge")}
                  </button>
                </>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
