import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { BodyAccountQueue, BodyAccounts, useDecide } from "../components/BodyAccounts";
import { BodyModeSwitch } from "../components/BodyModeSwitch";
import { ExportButtons } from "../components/ExportButtons";
import { ErrorBox, Loading } from "../components/Feedback";
import { Icon, IconTile, Pill } from "../components/Icon";
import {
  ContactForm,
  COUNTRY,
  CountryFields,
} from "../components/LiaisonContactForm";
import { ExchangeLog, Inbox } from "../components/LiaisonInbox";
import { AgreementBox } from "../components/LiaisonLink";
import { PageTitle } from "../components/PageTitle";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { oneSheet, type ExportTable } from "../lib/exports";
import { allowed, useCan, useMyFeatures } from "../lib/features";
import { useDebounced, useFormat, useGouvernorats } from "../lib/hooks";
import { DEFAULT_ORG_FILTERS } from "../lib/orgs";
import {
  BODY_COLOURS,
  CALL_RESULTS,
  LIAISON_CATEGORIES,
  RESULT_TONE,
  categoryLook,
  liaisonKeys,
  type BodyColour,
  type CallResult,
  type ContactBody,
  type HistoryRow,
  type LiaisonCall,
  type LiaisonCategory,
  type Official,
} from "../lib/liaison";
import { canManageIncidents } from "../lib/roles";

type Tab = "contacts" | "history" | "calls" | "followUps" | "inbox" | "exchange" | "accounts";
const TABS: readonly Tab[] = ["contacts", "history", "calls", "followUps", "inbox", "exchange", "accounts"];

/**
 * The contact system (OS20, docs/phase-os20/design-os20.md): central and regional, every body, ministry or structure
 * with its officials, phones, email, place, duty hours and last update. A regional room sees its gouvernorat and the
 * national bodies and keeps its own; the central room sees every body and keeps the national ones. With the history
 * of the reports and the bodies informed, the log of the calls and the reminders to call back.
 */
export function LiaisonPage() {
  const { t } = useTranslation();
  const [tab, setTab] = useState<Tab>("contacts");
  // OS20-1: the inbox and the exchange log are tabs of the catalogue (hidden with the automatic link).
  const shown: Record<Tab, boolean> = {
    contacts: true,
    history: true,
    calls: true,
    followUps: true,
    inbox: useCan("liaison.inbox", true),
    exchange: useCan("liaison.exchange_log", true),
    // Phase 3 (0150): the system administrator decides the bodies' accounts.
    accounts: useDecide(),
  };
  return (
    <div className="page">
      <PageTitle print icon="call" tone="teal">
        {t("liaison.title")}
      </PageTitle>
      <p className="muted">{t("liaison.intro")}</p>
      <div className="aw-tabs" role="group" aria-label={t("liaison.title")}>
        {TABS.filter((k) => shown[k]).map((k) => (
          <button
            key={k}
            type="button"
            aria-pressed={tab === k}
            onClick={() => setTab(k)}
          >
            {t(`liaison.tab.${k}`)}
          </button>
        ))}
      </div>
      {tab === "contacts" && <Contacts />}
      {tab === "history" && <History />}
      {tab === "calls" && <Calls />}
      {tab === "followUps" && <FollowUps />}
      {tab === "inbox" && shown.inbox && <Inbox />}
      {tab === "exchange" && shown.exchange && <ExchangeLog />}
      {tab === "accounts" && shown.accounts && <BodyAccountQueue />}
    </div>
  );
}

function Contacts() {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const gouvernorats = useGouvernorats();
  const base = useId();
  const access = useMyFeatures();
  const fmt = useFormat();
  // Adding, editing, archiving and restoring: one button of the permissions catalogue (`liaison.contacts`).
  const canWrite = allowed(
    access,
    "liaison.contacts",
    canManageIncidents(user?.identity.roles ?? []),
  );
  const central = Boolean(user?.identity.national);
  const own = user?.identity.gouvernoratCode ?? null;
  const [gov, setGov] = useState<number | null>(null);
  const [category, setCategory] = useState<LiaisonCategory | "">("");
  const [query, setQuery] = useState("");
  const [archived, setArchived] = useState(false);
  const [adding, setAdding] = useState(false);
  const q = useDebounced(query, 250);
  const filter = { gouvernorat: central ? gov : null, category, q, archived };
  const list = useQuery({
    queryKey: liaisonKeys.bodies(filter),
    queryFn: ({ signal }) => api.liaisonBodies(filter, signal),
  });
  const exportRows = (): ExportTable =>
    contactsTable(list.data ?? [], archived, {
      t,
      gov: (code) => gouvernorats.nameOf(code) ?? "",
      at: (iso) => fmt.dateTime(iso),
    });
  return (
    <>
      <div className="liaison-filters">
        {central ? (
          <select
            aria-label={t("liaison.picker.gouvernorat")}
            value={gov ?? ""}
            onChange={(e) =>
              setGov(e.target.value ? Number(e.target.value) : null)
            }
          >
            <option value="">{t("liaison.allGouvernorats")}</option>
            {gouvernorats.list.map((g) => (
              <option key={g.code} value={g.code}>
                {gouvernorats.nameOf(g.code)}
              </option>
            ))}
          </select>
        ) : (
          <Pill tone="navy">
            <Icon name="lockOpen" size={14} />{" "}
            {t("liaison.scope.regional", {
              gov: gouvernorats.nameOf(own) ?? "",
            })}
          </Pill>
        )}
        <select
          aria-label={t("liaison.form.category")}
          value={category}
          onChange={(e) => setCategory(e.target.value as LiaisonCategory | "")}
        >
          <option value="">{t("liaison.allCategories")}</option>
          {LIAISON_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {t(`liaison.category.${c}`)}
            </option>
          ))}
        </select>
        <input
          id={`${base}-q`}
          type="search"
          aria-label={t("liaison.picker.search")}
          placeholder={t("liaison.picker.search")}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button
          type="button"
          className="btn"
          aria-pressed={archived}
          title={t("liaison.archive.hint")}
          onClick={() => {
            setArchived((v) => !v);
            setAdding(false);
          }}
        >
          <Icon name="inventory2" size={18} />{" "}
          {t(archived ? "liaison.archive.back" : "liaison.archive.show")}
        </button>
        {canWrite && !adding && !archived && (
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => setAdding(true)}
          >
            <Icon name="addLocationAlt" size={18} /> {t("liaison.addBody")}
          </button>
        )}
        <ExportButtons
          label={t("liaison.export.contacts")}
          table={exportRows}
          disabled={!list.data || list.data.length === 0}
        />
      </div>
      <p className="muted">
        {archived
          ? t("liaison.archive.hint")
          : t(
              central
                ? "liaison.scope.centralRule"
                : "liaison.scope.regionalRule",
            )}
      </p>
      {adding && (
        <section className="card">
          <ContactForm
            onCancel={() => setAdding(false)}
            onSaved={() => setAdding(false)}
          />
        </section>
      )}
      {list.isLoading && <Loading />}
      {list.isError && (
        <ErrorBox error={list.error} onRetry={() => void list.refetch()} />
      )}
      {list.data && list.data.length === 0 && (
        <p className="muted">
          {t(archived ? "liaison.archive.none" : "liaison.picker.none")}
        </p>
      )}
      <div className="liaison-bodies">
        {list.data?.map((b) => (
          <BodyCard key={b.id} body={b} canWrite={canWrite} />
        ))}
      </div>
    </>
  );
}

function BodyCard({
  body,
  canWrite,
}: {
  body: ContactBody;
  canWrite: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const gouvernorats = useGouvernorats();
  const fmt = useFormat();
  const qc = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editingOfficial, setEditingOfficial] = useState<string | null>(null);
  const refresh = () =>
    void qc.invalidateQueries({ queryKey: liaisonKeys.all });
  const archive = useMutation({
    mutationFn: () => api.liaisonArchiveBody(body.id),
    onSuccess: refresh,
  });
  const restore = useMutation({
    mutationFn: () => api.liaisonRestoreBody(body.id),
    onSuccess: refresh,
  });
  const drop = useMutation({
    mutationFn: (id: string) => api.liaisonArchiveOfficial(id),
    onSuccess: refresh,
  });
  const bringBack = useMutation({
    mutationFn: (id: string) => api.liaisonRestoreOfficial(id),
    onSuccess: refresh,
  });
  const look = categoryLook(body.category);
  const active = body.status === "active";
  // The keeping room edits an active body; an archived one is read only until it is restored.
  const keep = canWrite && body.editable && active;
  const shelved = body.archived_officials ?? [];
  const failed =
    archive.error ?? restore.error ?? drop.error ?? bringBack.error;
  return (
    <article
      className={
        active
          ? "card liaison-body"
          : "card liaison-body liaison-body--archived"
      }
    >
      <header className="liaison-body__head">
        <IconTile name={look.icon} tone={look.tone} />
        <div className="liaison-body__title">
          <strong dir="auto">{body.name}</strong>
          <span className="muted" dir="auto">
            {[body.domain, body.address].filter(Boolean).join(" · ")}
          </span>
        </div>
        <Pill tone={look.tone}>{t(`liaison.category.${body.category}`)}</Pill>
        {body.colour && (
          <Pill tone={body.colour}>
            {t(`liaison.colour.${body.colour}`)}
          </Pill>
        )}
        {body.country && (
          <Pill tone="sky">
            <bdi className="mono">{body.country}</bdi>
            {body.diplomatic_contact ? ` · ${body.diplomatic_contact}` : ""}
          </Pill>
        )}
        <Pill tone={body.gouvernorat_code ? "navy" : "red"}>
          {body.gouvernorat_code
            ? gouvernorats.nameOf(body.gouvernorat_code)
            : t("liaison.national")}
        </Pill>
        {body.kind === "internal" && (
          <Pill tone="red">{t("liaison.internal")}</Pill>
        )}
        {!active && (
          <Pill tone="slate">
            <Icon name="inventory2" size={14} /> {t("liaison.archive.badge")}
          </Pill>
        )}
        {body.org_id && body.org_name && (
          <Link to={`/orgs/${body.org_id}`}>
            <Pill tone="teal">
              <Icon name="apartment" size={14} /> {body.org_name}
            </Pill>
          </Link>
        )}
        <BodyModeSwitch body={body} />
      </header>
      {editing ? (
        <BodyEditForm body={body} onDone={() => setEditing(false)} />
      ) : (
        body.public_phone && (
          <p className="liaison-body__public">
            {t("liaison.publicPhone")}:{" "}
            <span className="mono" dir="ltr">
              {body.public_phone}
            </span>
          </p>
        )
      )}
      {body.officials.length === 0 ? (
        <p className="muted">{t("liaison.noOfficials")}</p>
      ) : (
        <table className="table liaison-officials">
          <thead>
            <tr>
              <th>{t("liaison.form.person")}</th>
              <th>{t("liaison.form.role")}</th>
              <th>{t("liaison.form.phone")}</th>
              <th>{t("liaison.form.email")}</th>
              <th>{t("liaison.form.duty")}</th>
              {keep && <th aria-label={t("liaison.actions")} />}
            </tr>
          </thead>
          <tbody>
            {body.officials.map((o) =>
              editingOfficial === o.id ? (
                <OfficialEditRow
                  key={o.id}
                  official={o}
                  onDone={() => setEditingOfficial(null)}
                />
              ) : (
                <tr key={o.id}>
                  <td dir="auto">{o.name}</td>
                  <td dir="auto">{o.role ?? "—"}</td>
                  <td className="mono" dir="ltr">
                    {o.phones.join(" · ")}
                  </td>
                  <td dir="ltr">{o.email ?? "—"}</td>
                  <td dir="auto">{o.duty ?? "—"}</td>
                  {keep && (
                    <td>
                      <span className="actions">
                        <button
                          type="button"
                          className="btn btn--smallall"
                          onClick={() => setEditingOfficial(o.id)}
                        >
                          <Icon name="edit" size={16} /> {t("liaison.edit")}
                        </button>
                        <button
                          type="button"
                          className="btn btn--smallall btn--ghost"
                          title={t("liaison.archive.officialHint")}
                          disabled={drop.isPending}
                          onClick={() => drop.mutate(o.id)}
                        >
                          <Icon name="inventory2" size={16} />{" "}
                          {t("liaison.archiveOfficial")}
                        </button>
                      </span>
                    </td>
                  )}
                </tr>
              ),
            )}
          </tbody>
        </table>
      )}
      {shelved.length > 0 && (
        <details className="liaison-shelved">
          <summary>
            {t("liaison.archive.officials", { n: shelved.length })}
          </summary>
          <ul>
            {shelved.map((o) => (
              <li key={o.id}>
                <span dir="auto">
                  {o.name}
                  {o.role ? ` · ${o.role}` : ""}
                </span>{" "}
                <span className="mono muted" dir="ltr">
                  {o.phones.join(" · ")}
                </span>
                {keep && (
                  <button
                    type="button"
                    className="btn btn--smallall"
                    disabled={bringBack.isPending}
                    onClick={() => bringBack.mutate(o.id)}
                  >
                    <Icon name="sync" size={16} />{" "}
                    {t("liaison.archive.restore")}
                  </button>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
      <footer className="liaison-body__foot">
        <span className="muted">
          {t("liaison.updated", {
            date: fmt.dateTime(body.updated_at),
            name: body.updated_by_name ?? "—",
          })}
        </span>
        {keep ? (
          <span className="actions">
            <button
              type="button"
              className="btn btn--smallall"
              aria-pressed={editing}
              onClick={() => setEditing((v) => !v)}
            >
              <Icon name="edit" size={16} /> {t("liaison.editBody")}
            </button>
            <button
              type="button"
              className="btn btn--smallall"
              onClick={() => setAdding((v) => !v)}
            >
              {t("liaison.addOfficial")}
            </button>
            {body.kind !== "internal" && (
              <button
                type="button"
                className="btn btn--smallall btn--ghost"
                title={t("liaison.archive.bodyHint")}
                disabled={archive.isPending}
                onClick={() => archive.mutate()}
              >
                <Icon name="inventory2" size={16} /> {t("liaison.archiveBody")}
              </button>
            )}
          </span>
        ) : !active && canWrite && body.editable ? (
          <button
            type="button"
            className="btn btn--smallall btn--primary"
            disabled={restore.isPending}
            onClick={() => restore.mutate()}
          >
            <Icon name="sync" size={16} /> {t("liaison.archive.restoreBody")}
          </button>
        ) : (
          <Pill tone="slate">{t("liaison.readOnly")}</Pill>
        )}
      </footer>
      {active && <AgreementBox body={body} />}
      <BodyAccounts body={body} canWrite={canWrite && body.editable} />
      {failed && <ErrorBox error={failed} />}
      {adding && (
        <ContactForm
          existing={[body]}
          onCancel={() => setAdding(false)}
          onSaved={() => setAdding(false)}
        />
      )}
    </article>
  );
}

const PHONE = /^[0-9+ ]{3,20}$/;

/** A body's card fields, guarded by its version: another room's edit in the meantime answers `version_conflict`. */
function BodyEditForm({
  body,
  onDone,
}: {
  body: ContactBody;
  onDone: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const base = useId();
  const [category, setCategory] = useState<LiaisonCategory>(body.category);
  const [name, setName] = useState(body.name);
  const [domain, setDomain] = useState(body.domain ?? "");
  const [address, setAddress] = useState(body.address ?? "");
  const [publicPhone, setPublicPhone] = useState(body.public_phone ?? "");
  // Report 15 (ح4): an international body names its country and its diplomatic contact.
  const [country, setCountry] = useState(body.country ?? "");
  const [diplomatic, setDiplomatic] = useState(body.diplomatic_contact ?? "");
  const abroad = category === "international";
  const [colour, setColour] = useState<BodyColour | "">(body.colour ?? "");
  // Self-audit item 9: the institution this body is (its address and phone then follow the institution).
  const [org, setOrg] = useState<{ id: string; name: string } | null>(
    body.org_id ? { id: body.org_id, name: body.org_name ?? "" } : null,
  );
  const linked = org !== null;
  const save = useMutation({
    mutationFn: () =>
      api.liaisonPatchBody(body.id, {
        category,
        name: name.trim(),
        domain: domain.trim() || null,
        ...(linked
          ? {}
          : { address: address.trim() || null, public_phone: publicPhone.trim() || null }),
        ...((org?.id ?? null) !== (body.org_id ?? null) ? { org_id: org?.id ?? null } : {}),
        ...(abroad
          ? { country: country.trim().toUpperCase(), diplomatic_contact: diplomatic.trim() || null }
          : {}),
        ...((colour || null) !== (body.colour ?? null) ? { colour: colour || null } : {}),
        version: body.version,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: liaisonKeys.all });
      onDone();
    },
  });
  const valid =
    name.trim().length >= 2 &&
    (!abroad || COUNTRY.test(country.trim().toUpperCase())) &&
    (!publicPhone.trim() || PHONE.test(publicPhone.trim()));
  return (
    <form
      className="liaison-form"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) save.mutate();
      }}
    >
      <h4>{t("liaison.editBody")}</h4>
      <div className="liaison-form__grid">
        <div className="field">
          <label htmlFor={`${base}-name`}>
            {t("liaison.form.name")} <span className="required">*</span>
          </label>
          <input
            id={`${base}-name`}
            value={name}
            maxLength={160}
            onChange={(e) => setName(e.target.value)}
            dir="auto"
          />
        </div>
        <div className="field">
          <label htmlFor={`${base}-cat`}>{t("liaison.form.category")}</label>
          <select
            id={`${base}-cat`}
            value={category}
            onChange={(e) => setCategory(e.target.value as LiaisonCategory)}
          >
            {LIAISON_CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {t(`liaison.category.${c}`)}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={`${base}-dom`}>{t("liaison.form.domain")}</label>
          <input
            id={`${base}-dom`}
            value={domain}
            maxLength={200}
            onChange={(e) => setDomain(e.target.value)}
            dir="auto"
          />
        </div>
        <div className="field">
          <label htmlFor={`${base}-addr`}>{t("liaison.form.address")}</label>
          <input
            id={`${base}-addr`}
            value={address}
            maxLength={200}
            readOnly={linked}
            onChange={(e) => setAddress(e.target.value)}
            dir="auto"
          />
        </div>
        <div className="field">
          <label htmlFor={`${base}-pub`}>{t("liaison.form.publicPhone")}</label>
          <input
            id={`${base}-pub`}
            className="mono"
            dir="ltr"
            inputMode="tel"
            value={publicPhone}
            maxLength={20}
            readOnly={linked}
            aria-invalid={
              Boolean(publicPhone.trim()) && !PHONE.test(publicPhone.trim())
            }
            onChange={(e) => setPublicPhone(e.target.value)}
          />
        </div>
        {abroad && (
          <CountryFields
            country={country}
            diplomatic={diplomatic}
            onCountry={setCountry}
            onDiplomatic={setDiplomatic}
          />
        )}
        <div className="field">
          <label htmlFor={`${base}-colour`}>{t("liaison.colour.label")}</label>
          <select
            id={`${base}-colour`}
            value={colour}
            onChange={(e) => setColour(e.target.value as BodyColour | "")}
          >
            <option value="">{t("liaison.colour.none")}</option>
            {BODY_COLOURS.map((c) => (
              <option key={c} value={c}>
                {t(`liaison.colour.${c}`)}
              </option>
            ))}
          </select>
        </div>
        <BodyOrgPicker value={org} onChange={setOrg} />
      </div>
      {linked && <p className="muted">{t("liaison.org.follows")}</p>}
      {save.isError && <ErrorBox error={save.error} />}
      <div className="actions">
        <button type="button" className="btn" onClick={onDone}>
          {t("common.cancel")}
        </button>
        <button
          type="submit"
          className="btn btn--primary"
          disabled={!valid || save.isPending}
        >
          {t("liaison.saveEdit")}
        </button>
      </div>
    </form>
  );
}

/** Self-audit item 9: the institution a body is, picked from the register of institutions (one place, two uses). */
function BodyOrgPicker({
  value,
  onChange,
}: {
  value: { id: string; name: string } | null;
  onChange: (next: { id: string; name: string } | null) => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const [q, setQ] = useState("");
  const term = useDebounced(q.trim(), 300);
  const found = useQuery({
    queryKey: ["orgs", "body-picker", term],
    queryFn: ({ signal }) =>
      api.orgs({ ...DEFAULT_ORG_FILTERS, status: "active", q: term }, { limit: 10, signal }),
    enabled: value === null && term.length >= 2,
  });
  return (
    <div className="field">
      <label htmlFor={id}>{t("liaison.org.label")}</label>
      {value ? (
        <div className="actions">
          <Pill tone="teal">
            <Icon name="apartment" size={14} /> {value.name}
          </Pill>
          <button type="button" className="btn btn--small" onClick={() => onChange(null)}>
            {t("liaison.org.unlink")}
          </button>
        </div>
      ) : (
        <>
          <input
            id={id}
            type="search"
            value={q}
            maxLength={100}
            placeholder={t("liaison.org.search")}
            onChange={(e) => setQ(e.target.value)}
            dir="auto"
          />
          {(found.data?.items ?? []).length > 0 && (
            <ul className="plain-list">
              {(found.data?.items ?? []).map((o) => (
                <li key={o.id}>
                  <button
                    type="button"
                    className="btn btn--small"
                    onClick={() => onChange({ id: o.id, name: o.name })}
                  >
                    {o.name}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

/** An official edited in place, guarded by the last update the screen read. Phones: separated by a comma. */
function OfficialEditRow({
  official,
  onDone,
}: {
  official: Official;
  onDone: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const [name, setName] = useState(official.name);
  const [role, setRole] = useState(official.role ?? "");
  const [phones, setPhones] = useState(official.phones.join(", "));
  const [email, setEmail] = useState(official.email ?? "");
  const [duty, setDuty] = useState(official.duty ?? "");
  const list = phones
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);
  const valid =
    name.trim().length >= 2 &&
    list.length >= 1 &&
    list.length <= 4 &&
    list.every((p) => PHONE.test(p));
  const save = useMutation({
    mutationFn: () =>
      api.liaisonPatchOfficial(official.id, {
        name: name.trim(),
        role: role.trim() || null,
        phones: list,
        email: email.trim() || null,
        duty: duty.trim() || null,
        updated_at: official.updated_at,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: liaisonKeys.all });
      onDone();
    },
  });
  return (
    <tr className="liaison-official--editing">
      <td>
        <input
          aria-label={t("liaison.form.person")}
          value={name}
          maxLength={120}
          onChange={(e) => setName(e.target.value)}
          dir="auto"
        />
      </td>
      <td>
        <input
          aria-label={t("liaison.form.role")}
          value={role}
          maxLength={120}
          onChange={(e) => setRole(e.target.value)}
          dir="auto"
        />
      </td>
      <td>
        <input
          aria-label={t("liaison.form.phones")}
          title={t("liaison.form.phonesHint")}
          className="mono"
          dir="ltr"
          inputMode="tel"
          value={phones}
          aria-invalid={!valid && list.length > 0}
          onChange={(e) => setPhones(e.target.value)}
        />
      </td>
      <td>
        <input
          aria-label={t("liaison.form.email")}
          type="email"
          dir="ltr"
          value={email}
          maxLength={200}
          onChange={(e) => setEmail(e.target.value)}
        />
      </td>
      <td>
        <input
          aria-label={t("liaison.form.duty")}
          value={duty}
          maxLength={120}
          onChange={(e) => setDuty(e.target.value)}
          dir="auto"
        />
      </td>
      <td>
        <span className="actions">
          <button
            type="button"
            className="btn btn--smallall btn--primary"
            disabled={!valid || save.isPending}
            onClick={() => save.mutate()}
          >
            {t("liaison.saveEdit")}
          </button>
          <button type="button" className="btn btn--smallall" onClick={onDone}>
            {t("common.cancel")}
          </button>
        </span>
        {save.isError && <ErrorBox error={save.error} />}
      </td>
    </tr>
  );
}

type TableText = {
  t: TFunction;
  gov: (code: number | null) => string;
  at: (iso: string) => string;
};

/** The contact list as one sheet: a line per official (a body without official keeps one line). */
function contactsTable(
  bodies: ContactBody[],
  archived: boolean,
  { t, gov, at }: TableText,
): ExportTable {
  const rows = bodies.flatMap((b) => {
    const head = [
      b.name,
      t(`liaison.category.${b.category}`),
      b.gouvernorat_code ? gov(b.gouvernorat_code) : t("liaison.national"),
      b.domain ?? "",
      b.address ?? "",
      b.public_phone ?? "",
    ];
    const tail = [at(b.updated_at), b.updated_by_name ?? ""];
    if (b.officials.length === 0)
      return [[...head, "", "", "", "", "", ...tail]];
    return b.officials.map((o) => [
      ...head,
      o.name,
      o.role ?? "",
      o.phones.join(" · "),
      o.email ?? "",
      o.duty ?? "",
      ...tail,
    ]);
  });
  return oneSheet(
    archived ? "liaison-contacts-archive" : "liaison-contacts",
    t(archived ? "liaison.export.contactsArchive" : "liaison.export.contacts"),
    [
      t("liaison.form.name"),
      t("liaison.form.category"),
      t("liaison.form.gouvernorat"),
      t("liaison.form.domain"),
      t("liaison.form.address"),
      t("liaison.form.publicPhone"),
      t("liaison.form.person"),
      t("liaison.form.role"),
      t("liaison.form.phone"),
      t("liaison.form.email"),
      t("liaison.form.duty"),
      t("liaison.export.updatedAt"),
      t("liaison.export.updatedBy"),
    ],
    rows,
  );
}

function historyTable(
  rows: HistoryRow[],
  { t, gov, at }: TableText,
): ExportTable {
  return oneSheet(
    "liaison-history",
    t("liaison.export.history"),
    [
      t("liaison.history.report"),
      t("liaison.export.category"),
      t("liaison.form.gouvernorat"),
      t("liaison.export.openedAt"),
      t("liaison.level.legend"),
      t("liaison.history.parties"),
    ],
    rows.map((h) => [
      h.title || t(`category.${h.category}`),
      t(`category.${h.category}`),
      gov(h.gouvernorat_code),
      at(h.opened_at),
      h.level ? t(`liaison.level.short${h.level}`) : "",
      h.parties.length === 0
        ? t("liaison.history.roomOnly")
        : h.parties
            .map(
              (p) =>
                `${p.body_name}${p.official_name ? ` · ${p.official_name}` : ""} (${
                  p.last_result
                    ? t(`liaison.result.${p.last_result}`)
                    : t("liaison.party.notCalled")
                })`,
            )
            .join("، "),
    ]),
  );
}

function callsTable(rows: LiaisonCall[], { t, at }: TableText): ExportTable {
  return oneSheet(
    "liaison-calls",
    t("liaison.export.calls"),
    [
      t("liaison.calls.at"),
      t("liaison.history.report"),
      t("liaison.form.body"),
      t("liaison.form.person"),
      t("liaison.form.phone"),
      t("liaison.call.result"),
      t("liaison.export.via"),
      t("liaison.export.by"),
      t("liaison.call.promised"),
      t("liaison.export.eta"),
      t("liaison.call.asked"),
      t("liaison.export.note"),
    ],
    rows.map((c) => [
      at(c.at),
      c.incident_title ||
        (c.incident_category ? t(`category.${c.incident_category}`) : ""),
      c.body_name,
      c.official_name ?? "",
      c.number,
      t(`liaison.result.${c.result}`),
      t(`liaison.via.${c.via}`),
      c.by_name ?? "",
      c.promised ?? "",
      c.eta_min,
      c.asked ?? "",
      c.note ?? "",
    ]),
  );
}

function History() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const gouvernorats = useGouvernorats();
  const [level, setLevel] = useState<1 | 2 | "">("");
  const q = useQuery({
    queryKey: liaisonKeys.history(level),
    queryFn: ({ signal }) => api.liaisonHistory(level, signal),
  });
  const text: TableText = {
    t,
    gov: (code) => gouvernorats.nameOf(code) ?? "",
    at: (iso) => fmt.dateTime(iso),
  };
  return (
    <>
      <div className="liaison-filters">
        <select
          aria-label={t("liaison.level.legend")}
          value={level}
          onChange={(e) =>
            setLevel(e.target.value ? (Number(e.target.value) as 1 | 2) : "")
          }
        >
          <option value="">{t("liaison.allLevels")}</option>
          <option value="1">{t("liaison.level.short1")}</option>
          <option value="2">{t("liaison.level.short2")}</option>
        </select>
        <ExportButtons
          label={t("liaison.export.history")}
          table={() => historyTable(q.data ?? [], text)}
          disabled={!q.data || q.data.length === 0}
        />
      </div>
      {q.isLoading && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {q.data && q.data.length === 0 && (
        <p className="muted">{t("liaison.history.none")}</p>
      )}
      {q.data && q.data.length > 0 && (
        <table className="table liaison-history">
          <thead>
            <tr>
              <th>{t("liaison.history.report")}</th>
              <th>{t("liaison.level.legend")}</th>
              <th>{t("liaison.history.parties")}</th>
            </tr>
          </thead>
          <tbody>
            {q.data.map((h) => (
              <tr key={h.incident_id}>
                <td>
                  <Link to={`/incidents/${h.incident_id}`}>
                    {h.title || t(`category.${h.category}`)}
                  </Link>
                  <div className="muted">
                    {t(`category.${h.category}`)} ·{" "}
                    {gouvernorats.nameOf(h.gouvernorat_code) ?? "—"} ·{" "}
                    {fmt.dateTime(h.opened_at)}
                  </div>
                </td>
                <td>
                  {h.level ? (
                    <Pill tone={h.level === 1 ? "slate" : "teal"}>
                      {t(`liaison.level.short${h.level}`)}
                    </Pill>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {h.parties.length === 0 ? (
                    <span className="muted">
                      {t("liaison.history.roomOnly")}
                    </span>
                  ) : (
                    <ul className="liaison-history__parties">
                      {h.parties.map((p) => (
                        <li key={`${p.body_id}:${p.official_id ?? ""}`}>
                          <strong dir="auto">{p.body_name}</strong>
                          {p.official_name && (
                            <span dir="auto">
                              {" "}
                              · {p.official_name}
                              {p.official_role ? ` (${p.official_role})` : ""}
                            </span>
                          )}{" "}
                          {p.last_result ? (
                            <Pill tone={RESULT_TONE[p.last_result]}>
                              {t(`liaison.result.${p.last_result}`)}
                              {p.calls > 1
                                ? ` · ${t("liaison.history.calls", { n: p.calls })}`
                                : ""}
                            </Pill>
                          ) : (
                            <Pill tone="slate">
                              {t("liaison.party.notCalled")}
                            </Pill>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

function Calls() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const gouvernorats = useGouvernorats();
  const [result, setResult] = useState<CallResult | "">("");
  const q = useQuery({
    queryKey: liaisonKeys.calls(result),
    queryFn: ({ signal }) => api.liaisonCalls(result, signal),
  });
  const text: TableText = {
    t,
    gov: (code) => gouvernorats.nameOf(code) ?? "",
    at: (iso) => fmt.dateTime(iso),
  };
  return (
    <>
      <div className="liaison-filters">
        <select
          aria-label={t("liaison.call.result")}
          value={result}
          onChange={(e) => setResult(e.target.value as CallResult | "")}
        >
          <option value="">{t("liaison.allResults")}</option>
          {CALL_RESULTS.map((r) => (
            <option key={r} value={r}>
              {t(`liaison.result.${r}`)}
            </option>
          ))}
        </select>
        <ExportButtons
          label={t("liaison.export.calls")}
          table={() => callsTable(q.data ?? [], text)}
          disabled={!q.data || q.data.length === 0}
        />
      </div>
      {q.isLoading && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {q.data && q.data.length === 0 && (
        <p className="muted">{t("liaison.calls.none")}</p>
      )}
      {q.data && q.data.length > 0 && (
        <table className="table liaison-log">
          <thead>
            <tr>
              <th>{t("liaison.calls.at")}</th>
              <th>{t("liaison.history.report")}</th>
              <th>{t("liaison.calls.who")}</th>
              <th>{t("liaison.call.result")}</th>
              <th>{t("liaison.calls.detail")}</th>
            </tr>
          </thead>
          <tbody>
            {q.data.map((c) => (
              <tr key={c.id}>
                <td className="mono">{fmt.dateTime(c.at)}</td>
                <td>
                  <Link to={`/incidents/${c.incident_id}`}>
                    {c.incident_title ||
                      (c.incident_category
                        ? t(`category.${c.incident_category}`)
                        : "—")}
                  </Link>
                </td>
                <td dir="auto">
                  <strong>{c.body_name}</strong>
                  {c.official_name ? ` · ${c.official_name}` : ""}
                  <div className="mono muted" dir="ltr">
                    {c.number}
                  </div>
                </td>
                <td>
                  <Pill tone={RESULT_TONE[c.result]}>
                    {t(`liaison.result.${c.result}`)}
                  </Pill>
                  <div className="muted">
                    {t(`liaison.via.${c.via}`)} · {c.by_name ?? "—"}
                  </div>
                </td>
                <td dir="auto">
                  {c.promised && (
                    <div>
                      {t("liaison.call.promised")}: {c.promised}
                      {c.eta_min !== null &&
                        ` · ${t("liaison.call.etaShort", { n: c.eta_min })}`}
                    </div>
                  )}
                  {c.asked && (
                    <div className="muted">
                      {t("liaison.call.asked")}: {c.asked}
                    </div>
                  )}
                  {c.note && <div className="muted">{c.note}</div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

function FollowUps() {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const qc = useQueryClient();
  const access = useMyFeatures();
  const canWrite = allowed(
    access,
    "liaison.inform",
    canManageIncidents(user?.identity.roles ?? []),
  );
  const q = useQuery({
    queryKey: liaisonKeys.followUps(),
    queryFn: ({ signal }) => api.liaisonFollowUps(undefined, signal),
    refetchInterval: 30_000,
  });
  const done = useMutation({
    mutationFn: (id: string) => api.liaisonFollowUpDone(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: liaisonKeys.all }),
  });
  return (
    <>
      {q.isLoading && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {done.isError && <ErrorBox error={done.error} />}
      {q.data && q.data.length === 0 && (
        <p className="muted">{t("liaison.followUps.none")}</p>
      )}
      <ul className="liaison-due">
        {q.data?.map((c) => (
          <li
            key={c.id}
            className={
              c.follow_up_due
                ? "liaison-due__item liaison-due__item--now"
                : "liaison-due__item"
            }
          >
            <Icon name="schedule" size={18} />
            <span>
              <strong dir="auto">{c.body_name}</strong>
              {c.official_name ? ` · ${c.official_name}` : ""} ·{" "}
              <Link to={`/incidents/${c.incident_id}`}>
                {c.incident_title ||
                  (c.incident_category
                    ? t(`category.${c.incident_category}`)
                    : "—")}
              </Link>
              <span className="muted">
                {" "}
                · {c.follow_up_at ? fmt.time(c.follow_up_at) : ""}
              </span>
            </span>
            {c.follow_up_due && (
              <Pill tone="red">{t("liaison.followUps.dueNow")}</Pill>
            )}
            {canWrite && (
              <button
                type="button"
                className="btn btn--smallall"
                disabled={done.isPending}
                onClick={() => done.mutate(c.id)}
              >
                {t("liaison.followUps.done")}
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
