import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { ErrorBox, Loading } from "../components/Feedback";
import { PageTitle } from "../components/PageTitle";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import {
  AUDITOR_TABS,
  TAB_FEATURE,
  auditorKeys,
  canOpenAuditor,
  type AuditAccount,
  type AuditChangeFilters,
  type AuditNote,
  type AuditorTab,
  type NoteKind,
  type RuleRow,
} from "../lib/auditor";
import { useMyFeatures, allowed } from "../lib/features";
import { useDebounced, useFormat, useGouvernorats } from "../lib/hooks";
import { saveDownload } from "../lib/layersApi";
import { valueText, type ChangeEntry, type ChangeOp } from "../lib/systemApi";

const OPS: ChangeOp[] = ["D", "U", "I"];
const OP_TONE: Record<ChangeOp, string> = { D: "red", U: "amber", I: "green" };
const EFFECT_TONE: Record<string, string> = { grant: "green", hide: "red", suspend: "amber" };

/** The key of a journaled row; a long identifier (a UUID) is cut to its first 8 characters, whole in the tooltip. */
const keyText = (key: Record<string, unknown>) => Object.values(key).map(valueText).join(" ");
const shortKey = (key: Record<string, unknown>) =>
  Object.values(key)
    .map((v) => {
      const text = valueText(v);
      return text.length > 12 ? `${text.slice(0, 8)}…` : text;
    })
    .join(" ");

function OpPill({ op }: { op: ChangeOp }) {
  const { t } = useTranslation();
  return <span className={`pill tone-${OP_TONE[op]}`}>{t(`changes.ops.${op}`)}</span>;
}

function useGovName() {
  const { list } = useGouvernorats();
  return (code: number | null | undefined) =>
    code == null ? null : (list.find((g) => g.code === code)?.name ?? String(code));
}

/**
 * The auditor's window (AU1, docs/phase-au/design-au.md): read-only, granted by the system administrator tab by tab.
 * Every tab reads what the platform already keeps (the change journal, the audit log, the accounts, the permission
 * rules, the shifts and resources); the only write is a note or a recommendation whose opening is recorded.
 */
export function AuditorPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const access = useMyFeatures();
  const [params, setParams] = useSearchParams();
  const byRole = !!user && canOpenAuditor(user.identity.roles);
  const tabs = AUDITOR_TABS.filter((k) => allowed(access, TAB_FEATURE[k], byRole));
  const wanted = params.get("tab") as AuditorTab | null;
  const tab: AuditorTab = wanted && tabs.includes(wanted) ? wanted : (tabs[0] ?? "summary");
  const canExport = allowed(access, "auditor.export", byRole);
  const canSend = allowed(access, "auditor.notes_send", byRole);
  const national = user?.identity.national ?? false;
  const go = (k: AuditorTab, extra: Record<string, string> = {}) => setParams({ tab: k, ...extra });

  return (
    <div className="page auditor-page">
      <div className="page__head">
        <PageTitle icon="verified" tone="navy">
          {t("auditor.title")}
        </PageTitle>
        <span className="pill tone-slate">{t("auditor.readOnly")}</span>
      </div>
      <p className="muted">{t("auditor.intro")}</p>
      <p className="auditor-scope" role="note">
        {national ? t("auditor.scopeNational") : t("auditor.scopeRegional")} · {t("auditor.logged")}
      </p>
      <div role="tablist" aria-label={t("auditor.tabsLabel")} className="tabs">
        {tabs.map((k) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={tab === k}
            className={`tabs__tab${tab === k ? " tabs__tab--active" : ""}`}
            onClick={() => go(k)}
          >
            {t(`auditor.tabs.${k}`)}
          </button>
        ))}
      </div>
      <div role="tabpanel" className="auditor-panel">
        {tab === "summary" && <SummaryTab go={go} />}
        {tab === "changes" && <ChangesTab canExport={canExport} canSend={canSend} />}
        {tab === "accounts" && <AccountsTab />}
        {tab === "permissions" && <PermissionsTab />}
        {tab === "readiness" && <ReadinessTab />}
        {tab === "log" && <LogTab />}
        {tab === "notes" && <NotesTab canSend={canSend} />}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- summary

function SummaryTab({ go }: { go: (k: AuditorTab, extra?: Record<string, string>) => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const q = useQuery({ queryKey: auditorKeys.summary(24), queryFn: ({ signal }) => api.auditSummary(24, signal) });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const s = q.data;
  const count = (op: string) => s.by_op.find((c) => c.key === op)?.count ?? 0;
  const max = Math.max(1, ...s.by_schema.map((c) => c.count));
  return (
    <>
      <ul className="kpis" role="list">
        <li className="card kpi kpi--analysis">
          <span className="kpi__label">{t("auditor.kpi.changes")}</span>
          <p className="kpi__value">{fmt.number(s.changes)}</p>
          <span className="muted">
            {OPS.map((op) => `${t(`changes.ops.${op}`)} ${fmt.number(count(op))}`).join(" · ")}
          </span>
        </li>
        <li className="card kpi">
          <span className="kpi__label">{t("auditor.kpi.accounts")}</span>
          <p className="kpi__value">{fmt.number(s.accounts_changed)}</p>
          <span className="muted">{t("auditor.kpi.week")}</span>
        </li>
        <li className="card kpi">
          <span className="kpi__label">{t("auditor.kpi.permissions")}</span>
          <p className="kpi__value">{fmt.number(s.permissions_changed)}</p>
          <span className="muted">{t("auditor.kpi.week")}</span>
        </li>
        <li className="card kpi">
          <span className="kpi__label">{t("auditor.kpi.teams")}</span>
          <p className="kpi__value" dir="ltr">
            {fmt.number(s.teams_ready)} / {fmt.number(s.teams_on_duty)}
          </p>
          <span className="muted">
            {t("auditor.kpi.resources", { n: fmt.number(s.resources_available), total: fmt.number(s.resources_total) })}
          </span>
        </li>
      </ul>
      <div className="auditor-grid">
        <section className="card" aria-labelledby="aud-signals">
          <h2 id="aud-signals">{t("auditor.signals.title")}</h2>
          {s.signals.length === 0 ? (
            <p className="muted">{t("auditor.signals.none")}</p>
          ) : (
            <ul className="auditor-signals" role="list">
              {s.signals.map((g, i) => (
                <li key={i} className={`auditor-signal auditor-signal--${g.kind}`}>
                  <div>
                    <b>{t(`auditor.signals.${g.kind}`)}</b> · {g.title}
                    <div className="muted">
                      {g.detail}
                      {g.at && <> · {fmt.dateTime(g.at)}</>}
                    </div>
                  </div>
                  <button type="button" className="btn btn--small" onClick={() => go(g.tab, g.params)}>
                    {t("auditor.details")}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="muted small">{t("auditor.signals.rules")}</p>
        </section>
        <div className="auditor-stack">
          <section className="card" aria-labelledby="aud-axes">
            <h2 id="aud-axes">{t("auditor.bySchema")}</h2>
            {s.by_schema.map((c) => (
              <div key={c.key} className="auditor-bar">
                <span>{t(`changes.schemas.${c.key}`, { defaultValue: c.key })}</span>
                <span className="auditor-bar__track">
                  <span style={{ inlineSize: `${(c.count * 100) / max}%` }} />
                </span>
                <span className="auditor-bar__value">{fmt.number(c.count)}</span>
              </div>
            ))}
          </section>
          <section className="card" aria-labelledby="aud-deletes">
            <h2 id="aud-deletes">{t("auditor.lastDeletes")}</h2>
            {s.deletes.length === 0 ? (
              <p className="muted">{t("auditor.noDeletes")}</p>
            ) : (
              <div className="table-wrap">
                <table className="table table--compact">
                  <thead>
                    <tr>
                      <th>{t("auditor.col.at")}</th>
                      <th>{t("auditor.col.table")}</th>
                      <th>{t("auditor.col.row")}</th>
                      <th>{t("auditor.col.by")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {s.deletes.map((d) => (
                      <tr key={d.id}>
                        <td>{fmt.time(d.at)}</td>
                        <td className="code" dir="ltr">
                          {d.table}
                        </td>
                        <td className="code" dir="ltr">
                          <span title={keyText(d.row_key)}>{shortKey(d.row_key)}</span>
                        </td>
                        <td>{d.actor_name ?? d.actor}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- deletions and updates

function Values({ entry }: { entry: ChangeEntry }) {
  const { t } = useTranslation();
  const hidden = new Set(entry.hidden);
  const columns = entry.columns.length ? entry.columns : Object.keys(entry.old_values ?? entry.new_values ?? {});
  return (
    <dl className="auditor-values">
      {columns.map((c) => (
        <div key={c}>
          <dt className="code" dir="ltr">
            {c}
          </dt>
          <dd>
            {hidden.has(c) ? (
              <span className="muted">{t("changes.hidden")}</span>
            ) : (
              <span className="code" dir="ltr">
                {entry.op !== "I" && <del>{valueText(entry.old_values?.[c])}</del>}
                {entry.op === "U" && " → "}
                {entry.op !== "D" && <ins>{valueText(entry.new_values?.[c])}</ins>}
              </span>
            )}
          </dd>
        </div>
      ))}
      {[...hidden]
        .filter((c) => !columns.includes(c))
        .map((c) => (
          <div key={c}>
            <dt className="code" dir="ltr">
              {c}
            </dt>
            <dd className="muted">{t("changes.hidden")}</dd>
          </div>
        ))}
    </dl>
  );
}

function ChangesTab({ canExport, canSend }: { canExport: boolean; canSend: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const base = useId();
  const [params] = useSearchParams();
  const [filters, setFilters] = useState<AuditChangeFilters>({
    op: (params.get("op") as ChangeOp | null) ?? "",
    table: params.get("table") ?? "",
    actor_kind: "",
    row: "",
    request_id: "",
    from: "",
    to: "",
  });
  const [selected, setSelected] = useState<ChangeEntry | null>(null);
  const [noteFor, setNoteFor] = useState<ChangeEntry | null>(null);
  const row = useDebounced(filters.row ?? "", 400);
  const effective = { ...filters, row };
  const query = useInfiniteQuery({
    queryKey: auditorKeys.changes(effective),
    initialPageParam: null as string | null,
    queryFn: ({ pageParam, signal }) => api.auditChanges(effective, { cursor: pageParam, signal }),
    getNextPageParam: (last) => last.next_cursor,
  });
  const exporter = useMutation({ mutationFn: () => api.auditExport(effective), onSuccess: saveDownload });
  const items = query.data?.pages.flatMap((p) => p.items) ?? [];
  const set = (k: keyof AuditChangeFilters, v: string) => setFilters((f) => ({ ...f, [k]: v }));
  return (
    <>
      <div className="filters__row">
        <div className="segmented" role="radiogroup" aria-label={t("changes.op")}>
          {(["", ...OPS] as const).map((op) => (
            <label key={op || "all"} className="segmented__item">
              <input type="radio" name={`${base}-op`} checked={filters.op === op} onChange={() => set("op", op)} />
              <span>{op ? t(`changes.ops.${op}`) : t("changes.all")}</span>
            </label>
          ))}
        </div>
        <div className="field">
          <label htmlFor={`${base}-table`}>{t("changes.table")}</label>
          <input id={`${base}-table`} dir="ltr" value={filters.table} onChange={(e) => set("table", e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={`${base}-kind`}>{t("changes.actor")}</label>
          <select id={`${base}-kind`} value={filters.actor_kind} onChange={(e) => set("actor_kind", e.target.value)}>
            <option value="">{t("changes.all")}</option>
            {(["staff", "public", "system", "database"] as const).map((k) => (
              <option key={k} value={k}>
                {t(`changes.actorKinds.${k}`)}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={`${base}-row`}>{t("changes.row")}</label>
          <input id={`${base}-row`} dir="ltr" value={filters.row} onChange={(e) => set("row", e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={`${base}-from`}>{t("register.search.from")}</label>
          <input id={`${base}-from`} type="date" value={filters.from} onChange={(e) => set("from", e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={`${base}-to`}>{t("register.search.to")}</label>
          <input id={`${base}-to`} type="date" value={filters.to} onChange={(e) => set("to", e.target.value)} />
        </div>
        {canExport && (
          <button type="button" className="btn" disabled={exporter.isPending} onClick={() => exporter.mutate()}>
            {t("auditor.export")}
          </button>
        )}
      </div>
      {exporter.isError && <ErrorBox error={exporter.error} />}
      {noteFor && (
        <NoteForm
          change={noteFor}
          onDone={() => setNoteFor(null)}
          subject={`${noteFor.schema_name}.${noteFor.table_name} · ${t(`changes.ops.${noteFor.op}`)}`}
        />
      )}
      <div className="auditor-grid">
        <section className="card">
          {query.isPending && <Loading />}
          {query.isError && <ErrorBox error={query.error} onRetry={() => void query.refetch()} />}
          {query.isSuccess && items.length === 0 && <p className="muted">{t("changes.empty")}</p>}
          {items.length > 0 && (
            <div className="table-wrap">
              <table className="table table--compact">
                <thead>
                  <tr>
                    <th>{t("auditor.col.at")}</th>
                    <th>{t("changes.op")}</th>
                    <th>{t("auditor.col.table")}</th>
                    <th>{t("auditor.col.row")}</th>
                    <th>{t("auditor.col.by")}</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((c) => (
                    <tr
                      key={c.id}
                      className={selected?.id === c.id ? "is-selected" : undefined}
                      onClick={() => setSelected(c)}
                    >
                      <td>{fmt.dateTime(c.at)}</td>
                      <td>
                        <OpPill op={c.op} />
                      </td>
                      <td>
                        <b>{t(`changes.schemas.${c.schema_name}`, { defaultValue: c.schema_name })}</b>
                        <div className="muted code" dir="ltr">
                          {c.schema_name}.{c.table_name}
                        </div>
                      </td>
                      <td className="code" dir="ltr">
                        <button type="button" className="link-button" title={keyText(c.row_key)} onClick={() => setSelected(c)}>
                          {shortKey(c.row_key)}
                        </button>
                      </td>
                      <td>
                        {c.actor_kind === "staff" ? (c.actor_name ?? t("common.notAvailable")) : t(`changes.actorKinds.${c.actor_kind}`)}
                        {c.actor_kind === "public" && (
                          <div className="muted code" dir="ltr">
                            {c.actor}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {query.hasNextPage && (
            <button type="button" className="btn" disabled={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>
              {t("auditor.more")}
            </button>
          )}
          <p className="muted small">{t("auditor.sameJournal")}</p>
        </section>
        <section className="card" aria-live="polite">
          {!selected ? (
            <p className="muted">{t("auditor.pickChange")}</p>
          ) : (
            <>
              <h2>
                <OpPill op={selected.op} />{" "}
                <span className="code" dir="ltr">
                  {selected.schema_name}.{selected.table_name}
                </span>
              </h2>
              <dl className="auditor-kv">
                <dt>{t("auditor.col.at")}</dt>
                <dd>{fmt.dateTime(selected.at)}</dd>
                <dt>{t("auditor.col.by")}</dt>
                <dd>{selected.actor_name ?? t(`changes.actorKinds.${selected.actor_kind}`)}</dd>
                {selected.request_id && (
                  <>
                    <dt>{t("auditor.request")}</dt>
                    <dd className="code" dir="ltr">
                      {selected.request_id}
                    </dd>
                  </>
                )}
              </dl>
              <h3>{selected.op === "D" ? t("auditor.valuesBefore") : t("auditor.values")}</h3>
              <Values entry={selected} />
              <div className="actions">
                {selected.request_id && (
                  <button type="button" className="btn btn--small" onClick={() => setFilters((f) => ({ ...f, op: "", request_id: selected.request_id ?? "" }))}>
                    {t("auditor.sameRequest")}
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn--small"
                  onClick={() => setFilters((f) => ({ ...f, op: "", table: selected.table_name, row: valueText(Object.values(selected.row_key)[0]) }))}
                >
                  {t("auditor.rowHistory")}
                </button>
                {canSend && (
                  <button type="button" className="btn btn--small btn--primary" onClick={() => setNoteFor(selected)}>
                    {t("auditor.noteAbout")}
                  </button>
                )}
              </div>
              <p className="muted small">{t("auditor.noRestore")}</p>
            </>
          )}
        </section>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- accounts

function AccountsTab() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const gov = useGovName();
  const base = useId();
  const [params] = useSearchParams();
  const [q, setQ] = useState("");
  const [enabled, setEnabled] = useState<"" | "true" | "false">("");
  const [open, setOpen] = useState<string | null>(params.get("account"));
  const text = useDebounced(q, 400);
  const filter = { q: text, enabled: enabled === "" ? null : enabled === "true" };
  const list = useQuery({
    queryKey: auditorKeys.accounts(filter),
    queryFn: ({ signal }) => api.auditAccounts(filter, signal),
  });
  const history = useQuery({
    queryKey: auditorKeys.account(open ?? ""),
    queryFn: ({ signal }) => api.auditAccountHistory(open ?? "", signal),
    enabled: !!open,
  });
  return (
    <div className="auditor-grid">
      <section className="card">
        <div className="filters__row">
          <div className="field field--search">
            <label htmlFor={`${base}-q`}>{t("auditor.searchAccount")}</label>
            <input id={`${base}-q`} type="search" dir="auto" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor={`${base}-e`}>{t("auditor.state")}</label>
            <select id={`${base}-e`} value={enabled} onChange={(e) => setEnabled(e.target.value as typeof enabled)}>
              <option value="">{t("changes.all")}</option>
              <option value="true">{t("auditor.enabled")}</option>
              <option value="false">{t("auditor.disabled")}</option>
            </select>
          </div>
        </div>
        {list.isPending && <Loading />}
        {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
        {list.data && (
          <div className="table-wrap">
            <table className="table table--compact">
              <thead>
                <tr>
                  <th>{t("auditor.col.account")}</th>
                  <th>{t("auditor.col.roles")}</th>
                  <th>{t("auditor.col.gouvernorat")}</th>
                  <th>{t("auditor.state")}</th>
                  <th>{t("auditor.col.lastChange")}</th>
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((a: AuditAccount) => (
                  <tr key={a.id} className={open === a.id ? "is-selected" : undefined}>
                    <td>
                      <button type="button" className="link-button" onClick={() => setOpen(a.id)}>
                        <b>{a.name}</b>
                      </button>
                      <div className="muted code" dir="ltr">
                        {a.username}
                      </div>
                    </td>
                    <td>{a.roles.map((r) => t(`roles.${r}`, { defaultValue: r })).join(t("common.listSeparator"))}</td>
                    <td>{a.scope_level === "national" ? t("auditor.national") : gov(a.gouvernorat_code)}</td>
                    <td>
                      <span className={`pill tone-${a.enabled ? "green" : "red"}`}>
                        {a.enabled ? t("auditor.enabled") : t("auditor.disabled")}
                      </span>
                    </td>
                    <td>
                      {a.last_change_at ? (
                        <>
                          {t(`auditor.accountAction.${a.last_change}`, { defaultValue: a.last_change ?? "" })}
                          <div className="muted">{fmt.dateTime(a.last_change_at)}</div>
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="muted small">{t("auditor.noContact")}</p>
      </section>
      <section className="card" aria-live="polite">
        {!open && <p className="muted">{t("auditor.pickAccount")}</p>}
        {open && history.isPending && <Loading />}
        {open && history.isError && <ErrorBox error={history.error} />}
        {history.data && (
          <>
            <h2>
              {t("auditor.accountHistory")} · {history.data.account.name}
            </h2>
            <ol className="auditor-timeline">
              {history.data.events.map((e, i) => (
                <li key={i}>
                  <b>{fmt.dateTime(e.at)}</b> · {t(`auditor.accountAction.${e.action}`, { defaultValue: e.action })}
                  {Object.keys(e.details).length > 0 && (
                    <span className="muted code" dir="ltr">
                      {" "}
                      {JSON.stringify(e.details)}
                    </span>
                  )}
                  {e.by && <div className="muted">{e.by}</div>}
                </li>
              ))}
            </ol>
            {history.data.rules.length > 0 && (
              <>
                <h3>{t("auditor.rulesToday")}</h3>
                <ul className="chips" role="list">
                  {history.data.rules.map((r) => (
                    <li key={r.id} className={`pill tone-${EFFECT_TONE[r.effect] ?? "slate"}`}>
                      {t(`auditor.effect.${r.effect}`)} · {r.feature}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </>
        )}
      </section>
    </div>
  );
}

// ---------------------------------------------------------------- permissions

function RuleTarget({ r }: { r: RuleRow }) {
  const { t } = useTranslation();
  const gov = useGovName();
  const who =
    r.target_kind === "everyone"
      ? t("auditor.everyone")
      : r.target_kind === "role"
        ? t(`roles.${r.target}`, { defaultValue: r.target })
        : (r.target_name ?? r.target);
  return (
    <>
      {t(`auditor.targetKind.${r.target_kind}`, { defaultValue: r.target_kind })} · {who}
      {r.gouvernorat_code != null && <div className="muted">{gov(r.gouvernorat_code)}</div>}
    </>
  );
}

function PermissionsTab() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const [days, setDays] = useState(30);
  const q = useQuery({ queryKey: auditorKeys.permissions(days), queryFn: ({ signal }) => api.auditPermissions(days, signal) });
  return (
    <div className="auditor-grid">
      <section className="card">
        <div className="segmented" role="radiogroup" aria-label={t("auditor.period")}>
          {[7, 30, 90, 365].map((d) => (
            <label key={d} className="segmented__item">
              <input type="radio" name="aud-days" checked={days === d} onChange={() => setDays(d)} />
              <span>{t("auditor.days", { n: d })}</span>
            </label>
          ))}
        </div>
        {q.isPending && <Loading />}
        {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
        {q.data && q.data.rules.length === 0 && <p className="muted">{t("auditor.noRules")}</p>}
        {q.data && q.data.rules.length > 0 && (
          <div className="table-wrap">
            <table className="table table--compact">
              <thead>
                <tr>
                  <th>{t("auditor.col.at")}</th>
                  <th>{t("auditor.col.effect")}</th>
                  <th>{t("auditor.col.feature")}</th>
                  <th>{t("auditor.col.to")}</th>
                  <th>{t("auditor.col.until")}</th>
                  <th>{t("auditor.col.by")}</th>
                </tr>
              </thead>
              <tbody>
                {q.data.rules.map((r) => (
                  <tr key={r.id}>
                    <td>{fmt.dateTime(r.created_at)}</td>
                    <td>
                      <span className={`pill tone-${EFFECT_TONE[r.effect] ?? "slate"}`}>{t(`auditor.effect.${r.effect}`)}</span>
                      {r.state !== "in_force" && <div className="muted">{t(`auditor.ruleState.${r.state}`)}</div>}
                    </td>
                    <td>
                      <b>{r.feature}</b>
                      <div className="muted small">{r.reason}</div>
                    </td>
                    <td>
                      <RuleTarget r={r} />
                    </td>
                    <td>{r.ends_at ? fmt.date(r.ends_at) : "—"}</td>
                    <td>
                      {r.created_by_name ?? "—"}
                      {r.revoked_at && (
                        <div className="muted">
                          {t("auditor.revokedBy", { name: r.revoked_by_name ?? "—", at: fmt.dateTime(r.revoked_at) })}
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="card">
        <h2>{t("auditor.stopped")}</h2>
        {q.data && q.data.stopped.length === 0 && <p className="muted">{t("auditor.noneStopped")}</p>}
        <ul className="auditor-timeline">
          {q.data?.stopped.map((r) => (
            <li key={r.id}>
              <b>{r.feature}</b>
              <div className="muted">
                {fmt.dateTime(r.created_at)} · {r.created_by_name ?? "—"} · {r.reason}
              </div>
            </li>
          ))}
        </ul>
        <p className="muted small">{t("auditor.permissionsNote")}</p>
      </section>
    </div>
  );
}

// ---------------------------------------------------------------- ready teams and resources

function ReadinessTab() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const q = useQuery({ queryKey: auditorKeys.readiness, queryFn: ({ signal }) => api.auditReadiness(signal), refetchInterval: 60_000 });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const r = q.data;
  return (
    <div className="auditor-grid">
      <section className="card">
        <h2>{t("auditor.byGouvernorat")}</h2>
        <div className="table-wrap">
          <table className="table table--compact">
            <thead>
              <tr>
                <th>{t("auditor.col.gouvernorat")}</th>
                <th className="num">{t("auditor.col.teams")}</th>
                <th className="num">{t("auditor.col.ready")}</th>
                <th className="num">{t("auditor.col.engaged")}</th>
                <th className="num">{t("auditor.col.available")}</th>
                <th className="num">{t("auditor.col.outOfService")}</th>
              </tr>
            </thead>
            <tbody>
              {r.gouvernorats.map((g) => (
                <tr key={g.code}>
                  <td>
                    <b>{g.name}</b>
                  </td>
                  <td className="num">{fmt.number(g.teams_on_duty)}</td>
                  <td className="num">
                    <span className={`pill tone-${g.teams_ready ? "green" : "red"}`}>{fmt.number(g.teams_ready)}</span>
                  </td>
                  <td className="num">{fmt.number(g.teams_engaged)}</td>
                  <td className="num" dir="ltr">
                    {fmt.number(g.resources_available)} / {fmt.number(g.resources_total)}
                  </td>
                  <td className="num">{fmt.number(g.resources_out_of_service)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted small">{t("auditor.readinessNote")}</p>
      </section>
      <div className="auditor-stack">
        <section className="card">
          <h2>{t("auditor.byKind")}</h2>
          <table className="table table--compact">
            <thead>
              <tr>
                <th>{t("auditor.col.kind")}</th>
                <th className="num">{t("auditor.col.available")}</th>
                <th className="num">{t("auditor.col.engaged")}</th>
                <th className="num">{t("auditor.col.outOfService")}</th>
              </tr>
            </thead>
            <tbody>
              {r.kinds.map((k) => (
                <tr key={k.kind}>
                  <td>{t(`resources.kind.${k.kind}`, { defaultValue: k.kind })}</td>
                  <td className="num">{fmt.number(k.available)}</td>
                  <td className="num">{fmt.number(k.assigned)}</td>
                  <td className="num">{fmt.number(k.out_of_service)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section className="card">
          <h2>{t("auditor.readinessChanges")}</h2>
          {r.changes.length === 0 && <p className="muted">{t("auditor.noReadinessChanges")}</p>}
          <ol className="auditor-timeline">
            {r.changes.map((c) => (
              <li key={c.id}>
                <b>{fmt.time(c.at)}</b> · {c.label ?? "—"}:{" "}
                {t(`auditor.status.${c.old}`, { defaultValue: c.old ?? "" })} →{" "}
                {t(`auditor.status.${c.new}`, { defaultValue: c.new ?? "" })}
                <div className="muted">{c.actor_name ?? t(`changes.actorKinds.${c.actor_kind}`)}</div>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- the action log

function LogTab() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const base = useId();
  const [action, setAction] = useState("");
  const debounced = useDebounced(action, 400);
  const q = useInfiniteQuery({
    queryKey: auditorKeys.log(debounced),
    initialPageParam: null as string | null,
    queryFn: ({ pageParam, signal }) => api.auditLog(debounced, pageParam, signal),
    getNextPageParam: (last) => last.next_cursor,
  });
  const items = q.data?.pages.flatMap((p) => p.items) ?? [];
  return (
    <section className="card">
      <div className="field">
        <label htmlFor={`${base}-a`}>{t("auditor.action")}</label>
        <input id={`${base}-a`} dir="ltr" value={action} onChange={(e) => setAction(e.target.value)} placeholder="account." />
      </div>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      <div className="table-wrap">
        <table className="table table--compact">
          <thead>
            <tr>
              <th>{t("auditor.col.at")}</th>
              <th>{t("auditor.action")}</th>
              <th>{t("auditor.col.by")}</th>
              <th>{t("auditor.col.details")}</th>
            </tr>
          </thead>
          <tbody>
            {items.map((e) => (
              <tr key={e.seq}>
                <td>{fmt.dateTime(e.at)}</td>
                <td className="code" dir="ltr">
                  {e.action}
                </td>
                <td>{e.actor_name ?? "—"}</td>
                <td className="code muted" dir="ltr">
                  {Object.keys(e.details).length ? JSON.stringify(e.details) : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {q.hasNextPage && (
        <button type="button" className="btn" disabled={q.isFetchingNextPage} onClick={() => void q.fetchNextPage()}>
          {t("auditor.more")}
        </button>
      )}
      <p className="muted small">{t("auditor.logNote")}</p>
    </section>
  );
}

// ---------------------------------------------------------------- notes and recommendations

function Receipts({ note }: { note: AuditNote }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const gov = useGovName();
  return (
    <table className="table table--compact auditor-receipts">
      <thead>
        <tr>
          <th>{t("auditor.col.recipient")}</th>
          <th>{t("auditor.col.delivered")}</th>
          <th>{t("auditor.col.opened")}</th>
        </tr>
      </thead>
      <tbody>
        {note.recipients.map((r) => (
          <tr key={r.account_id}>
            <td>
              <b>{r.name ?? r.account_id}</b>
              <div className="muted">
                {(r.roles ?? "")
                  .split(",")
                  .filter(Boolean)
                  .map((x) => t(`roles.${x}`, { defaultValue: x }))
                  .join(t("common.listSeparator"))}
                {r.gouvernorat_code != null && <> · {gov(r.gouvernorat_code)}</>}
              </div>
            </td>
            <td>{fmt.dateTime(r.delivered_at)}</td>
            <td>
              {r.opened_at ? (
                <>
                  <span className="pill tone-green">{t("auditor.openedAt", { at: fmt.dateTime(r.opened_at) })}</span>
                  {r.opens > 1 && <div className="muted">{t("auditor.opens", { n: r.opens })}</div>}
                </>
              ) : (
                <span className="pill tone-amber">{t("auditor.notOpened")}</span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function RecipientPicker({ chosen, onChange }: { chosen: AuditAccount[]; onChange: (a: AuditAccount[]) => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const gov = useGovName();
  const base = useId();
  const [q, setQ] = useState("");
  const [role, setRole] = useState("ops_manager");
  const text = useDebounced(q, 400);
  const filter = { q: text, role, enabled: true };
  const found = useQuery({ queryKey: auditorKeys.accounts(filter), queryFn: ({ signal }) => api.auditAccounts(filter, signal) });
  const ids = new Set(chosen.map((a) => a.id));
  return (
    <fieldset className="auditor-recipients">
      <legend>{t("auditor.recipients")}</legend>
      <div className="filters__row">
        <div className="field">
          <label htmlFor={`${base}-r`}>{t("auditor.col.roles")}</label>
          <select id={`${base}-r`} value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="ops_manager">{t("auditor.headOfRoom")}</option>
            <option value="">{t("changes.all")}</option>
            {["local_committee", "central_committee", "field_commander", "maintenance_officer", "personnel_officer", "operator"].map((r) => (
              <option key={r} value={r}>
                {t(`roles.${r}`)}
              </option>
            ))}
          </select>
        </div>
        <div className="field field--search">
          <label htmlFor={`${base}-q`}>{t("auditor.searchAccount")}</label>
          <input id={`${base}-q`} type="search" dir="auto" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
      </div>
      {chosen.length > 0 && (
        <ul className="chips" role="list" aria-label={t("auditor.chosen")}>
          {chosen.map((a) => (
            <li key={a.id}>
              <button type="button" className="pill tone-navy" onClick={() => onChange(chosen.filter((x) => x.id !== a.id))}>
                {a.name} ✕
              </button>
            </li>
          ))}
        </ul>
      )}
      <ul className="auditor-pick" role="list">
        {found.data?.items
          .filter((a) => !ids.has(a.id))
          .slice(0, 12)
          .map((a) => (
            <li key={a.id}>
              <button type="button" className="btn btn--small" onClick={() => onChange([...chosen, a])}>
                + {a.name}
              </button>{" "}
              <span className="muted">
                {a.scope_level === "national" ? t("auditor.national") : gov(a.gouvernorat_code)}
              </span>
            </li>
          ))}
      </ul>
    </fieldset>
  );
}

function NoteForm({ change, subject, onDone }: { change?: ChangeEntry; subject?: string; onDone: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const base = useId();
  const [kind, setKind] = useState<NoteKind>("recommendation");
  const [title, setTitle] = useState(subject ?? "");
  const [body, setBody] = useState("");
  const [to, setTo] = useState<AuditAccount[]>([]);
  const send = useMutation({
    mutationFn: () =>
      api.sendAuditNote({
        kind,
        subject: title.trim(),
        body: body.trim(),
        change_id: change?.id ?? null,
        recipients: to.map((a) => a.id),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: auditorKeys.all });
      onDone();
    },
  });
  const ready = title.trim().length >= 3 && body.trim().length > 0 && to.length > 0;
  return (
    <form
      className="card auditor-note-form"
      onSubmit={(e) => {
        e.preventDefault();
        if (ready) send.mutate();
      }}
    >
      <h2>{t("auditor.newNote")}</h2>
      <div className="segmented" role="radiogroup" aria-label={t("auditor.noteKind")}>
        {(["recommendation", "note"] as const).map((k) => (
          <label key={k} className="segmented__item">
            <input type="radio" name={`${base}-k`} checked={kind === k} onChange={() => setKind(k)} />
            <span>{t(`auditor.kind.${k}`)}</span>
          </label>
        ))}
      </div>
      <div className="field">
        <label htmlFor={`${base}-s`}>
          {t("auditor.subject")} <span className="required">*</span>
        </label>
        <input id={`${base}-s`} dir="auto" maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={`${base}-b`}>
          {t("auditor.body")} <span className="required">*</span>
        </label>
        <textarea id={`${base}-b`} dir="auto" rows={4} maxLength={5000} value={body} onChange={(e) => setBody(e.target.value)} />
      </div>
      <RecipientPicker chosen={to} onChange={setTo} />
      {send.isError && <ErrorBox error={send.error} />}
      <div className="actions">
        <button type="submit" className="btn btn--primary" disabled={!ready || send.isPending}>
          {t("auditor.send", { n: to.length })}
        </button>
        <button type="button" className="btn" onClick={onDone}>
          {t("common.cancel")}
        </button>
      </div>
      <p className="muted small">{t("auditor.receiptNote")}</p>
    </form>
  );
}

function NotesTab({ canSend }: { canSend: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const [unopened, setUnopened] = useState(false);
  const [compose, setCompose] = useState(false);
  const q = useQuery({
    queryKey: auditorKeys.notes(unopened),
    queryFn: ({ signal }) => api.auditNotes(unopened, signal),
    refetchInterval: 30_000,
  });
  return (
    <>
      <div className="filters__row">
        <div className="segmented" role="radiogroup" aria-label={t("auditor.tabs.notes")}>
          <label className="segmented__item">
            <input type="radio" name="aud-unopened" checked={!unopened} onChange={() => setUnopened(false)} />
            <span>{t("changes.all")}</span>
          </label>
          <label className="segmented__item">
            <input type="radio" name="aud-unopened" checked={unopened} onChange={() => setUnopened(true)} />
            <span>{t("auditor.withUnopened")}</span>
          </label>
        </div>
        {canSend && !compose && (
          <button type="button" className="btn btn--primary" onClick={() => setCompose(true)}>
            {t("auditor.newNote")}
          </button>
        )}
      </div>
      {compose && <NoteForm onDone={() => setCompose(false)} />}
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && q.data.items.length === 0 && <p className="card muted">{t("auditor.noNotes")}</p>}
      <ol className="hits">
        {q.data?.items.map((n) => (
          <li key={n.id} className="card auditor-note">
            <div className="auditor-note__head">
              <span className={`pill tone-${n.kind === "recommendation" ? "purple" : "navy"}`}>{t(`auditor.kind.${n.kind}`)}</span>
              <h3>{n.subject}</h3>
              <span className={`pill tone-${n.opened === n.total ? "green" : "amber"}`}>
                {t("auditor.openedOf", { opened: n.opened, total: n.total })}
              </span>
            </div>
            <p className="muted">
              {fmt.dateTime(n.created_at)} · {n.created_by_name ?? "—"}
              {n.change_id != null && <> · {t("auditor.aboutChange", { id: n.change_id })}</>}
            </p>
            <p className="auditor-note__body">{n.body}</p>
            <Receipts note={n} />
          </li>
        ))}
      </ol>
    </>
  );
}
