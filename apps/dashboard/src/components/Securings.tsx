// covers: OS21 (docs/phase-os21/design-os21.md, additions/39-event-coverage): the tab «التأمينات» of the programmes,
// its two halves (running, closed with the archive map), the central room's view, the special types, and the tab of an
// institution's card. Every part is withheld by the system administrator from the permissions page (feature
// «securings» and its tabs and buttons; each type is an item of the list «securing_type»).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Suspense, useId, useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { useAuth } from "../context/auth";
import { directionOf } from "../i18n";
import { useServices } from "../context/services";
import { errorMessageKey, isApiError } from "../lib/api";
import { useCan } from "../lib/features";
import { useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { initialBoundsFor } from "../lib/mapStyle";
import { saveDownload } from "../lib/layersApi";
import {
  COLOURS,
  LESSON_KINDS,
  LEVEL_REASONS,
  pendingRecommendations,
  securingKeys,
  type Candidate,
  type LessonKind,
  type LevelReason,
  type SecuringBase,
  type SecuringBody,
  type SecuringDetail,
  type SecuringSummary,
  type SecuringType,
} from "../lib/securings";
import { ErrorBox, Loading } from "./Feedback";
import { Pill, type Tone } from "./Icon";
import { LazyMapView } from "./LazyMap";
import { Stepper } from "./Stepper";
import { SimBadge } from "./crisis/CrisisBits";
import { ListSearch, matches } from "./ListSearch";

type Half = "current" | "closed" | "central";

const TONE: Record<string, Tone> = {
  teal: "teal",
  amber: "amber",
  violet: "purple",
  purple: "purple",
  slate: "slate",
  navy: "navy",
  red: "red",
  green: "green",
  sky: "sky",
  orange: "orange",
  pink: "pink",
};
const STATUS_TONE: Record<string, Tone> = { planned: "sky", running: "green", closed: "slate", cancelled: "amber" };
const REPORT_TONE: Record<string, Tone> = { draft: "slate", signed: "sky", returned: "amber", approved: "green" };

function useErr() {
  const { t } = useTranslation();
  return (e: unknown) => t(errorMessageKey(e));
}

function localIso(value: string): string {
  return value ? new Date(value).toISOString() : "";
}

function TypePill({ s }: { s: Pick<SecuringSummary, "label" | "color"> }) {
  return <Pill tone={TONE[s.color] ?? "teal"}>{s.label}</Pill>;
}

function Section({ title, children, actions }: { title: string; children: ReactNode; actions?: ReactNode }) {
  const id = useId();
  return (
    <section className="card securing-section" aria-labelledby={id}>
      <div className="card__head">
        <h3 id={id}>{title}</h3>
        {actions}
      </div>
      {children}
    </section>
  );
}

// ---------------------------------------------------------------- new securing

function NewSecuring({
  types,
  onDone,
  orgId,
  defaultType,
}: {
  types: SecuringType[];
  onDone: (id: string | null) => void;
  orgId?: string;
  defaultType?: string;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const qc = useQueryClient();
  const id = useId();
  const err = useErr();
  const usable = types.filter((x) => x.active);
  const national = Boolean(user?.identity.national);
  const gouvernorats = useGouvernorats();
  const [form, setForm] = useState<SecuringBody>({
    type_key: defaultType ?? usable[0]?.key ?? "presence",
    title: "",
    description: "",
    place_name: "",
    starts_at: "",
    ends_at: "",
    attendance: null,
    case_threshold: 5,
    org_id: orgId ?? null,
    fields: {},
  });
  const [tried, setTried] = useState(false);
  const type = usable.find((x) => x.key === form.type_key);
  const set = (patch: Partial<SecuringBody>) => setForm((f) => ({ ...f, ...patch }));
  const ok =
    form.title.trim().length >= 3 &&
    Boolean(form.starts_at && form.ends_at && form.starts_at < form.ends_at) &&
    (!national || Boolean(form.gouvernorat_code));
  const create = useMutation({
    mutationFn: () =>
      api.createSecuring({
        ...form,
        title: form.title.trim(),
        starts_at: localIso(form.starts_at),
        ends_at: localIso(form.ends_at),
      }),
    onSuccess: (d) => {
      void qc.invalidateQueries({ queryKey: securingKeys.all });
      onDone(d.id);
    },
  });
  return (
    <form
      className="card programme-form"
      aria-labelledby={`${id}-t`}
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        setTried(true);
        if (ok) create.mutate();
      }}
    >
      <h2 id={`${id}-t`}>{t("securings.new.title")}</h2>
      <fieldset className="chips">
        <legend>{t("securings.field.type")}</legend>
        {usable.map((x) => (
          <label key={x.key} className="chip-toggle">
            <input
              type="radio"
              name={`${id}-type`}
              checked={form.type_key === x.key}
              onChange={() => set({ type_key: x.key, fields: {} })}
            />
            <span>{x.names[0]}</span>
          </label>
        ))}
      </fieldset>
      <div className="form-grid">
        <div className="field">
          <label htmlFor={`${id}-title`}>
            {t("securings.field.title")} <span className="req">*</span>
          </label>
          <input
            id={`${id}-title`}
            dir="auto"
            value={form.title}
            aria-invalid={(tried && form.title.trim().length < 3) || undefined}
            onChange={(e) => set({ title: e.target.value })}
          />
        </div>
        <div className="field">
          <label htmlFor={`${id}-place`}>{t("securings.field.place")}</label>
          <input id={`${id}-place`} dir="auto" value={form.place_name} onChange={(e) => set({ place_name: e.target.value })} />
        </div>
        {national && (
          <div className="field">
            <label htmlFor={`${id}-g`}>
              {t("securings.field.gouvernorat")} <span className="req">*</span>
            </label>
            <select
              id={`${id}-g`}
              value={form.gouvernorat_code ?? ""}
              onChange={(e) => set({ gouvernorat_code: e.target.value ? Number(e.target.value) : null })}
            >
              <option value="">—</option>
              {gouvernorats.list.map((g) => (
                <option key={g.code} value={g.code}>
                  {gouvernorats.nameOf(g.code)}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="field">
          <label htmlFor={`${id}-from`}>
            {t("securings.field.starts")} <span className="req">*</span>
          </label>
          <input id={`${id}-from`} type="datetime-local" value={form.starts_at} onChange={(e) => set({ starts_at: e.target.value })} />
        </div>
        <div className="field">
          <label htmlFor={`${id}-to`}>
            {t("securings.field.ends")} <span className="req">*</span>
          </label>
          <input id={`${id}-to`} type="datetime-local" value={form.ends_at} onChange={(e) => set({ ends_at: e.target.value })} />
        </div>
        <div className="field">
          <span className="label" id={`${id}-att`}>
            {t("securings.field.attendance")}
          </span>
          <Stepper labelledBy={`${id}-att`} value={form.attendance ?? null} step={500} min={0} max={500000} onChange={(n) => set({ attendance: n })} />
        </div>
        <div className="field">
          <span className="label" id={`${id}-thr`}>
            {t("securings.field.threshold")} <SimBadge />
          </span>
          <Stepper labelledBy={`${id}-thr`} value={form.case_threshold ?? 5} min={1} max={500} onChange={(n) => set({ case_threshold: n })} />
        </div>
        <div className="field">
          <label htmlFor={`${id}-lat`}>{t("securings.field.lat")}</label>
          <input id={`${id}-lat`} type="number" step="0.0001" dir="ltr" value={form.lat ?? ""} onChange={(e) => set({ lat: e.target.value ? Number(e.target.value) : null })} />
        </div>
        <div className="field">
          <label htmlFor={`${id}-lon`}>{t("securings.field.lon")}</label>
          <input id={`${id}-lon`} type="number" step="0.0001" dir="ltr" value={form.lon ?? ""} onChange={(e) => set({ lon: e.target.value ? Number(e.target.value) : null })} />
        </div>
      </div>
      <div className="field">
        <label htmlFor={`${id}-desc`}>{t("securings.field.description")}</label>
        <textarea id={`${id}-desc`} dir="auto" rows={4} value={form.description} onChange={(e) => set({ description: e.target.value })} />
        <p className="muted">{t("securings.new.descriptionHelp")}</p>
      </div>
      {type?.fields.map((f) => (
        <div className="field" key={f.key}>
          <label htmlFor={`${id}-f-${f.key}`}>{f.label}</label>
          <input
            id={`${id}-f-${f.key}`}
            dir="auto"
            value={typeof form.fields?.[f.key] === "string" ? (form.fields[f.key] as string) : ""}
            onChange={(e) => set({ fields: { ...form.fields, [f.key]: e.target.value } })}
          />
        </div>
      ))}
      {create.isError && <p className="field__error">{err(create.error)}</p>}
      <div className="actions">
        <button type="submit" className="btn btn--primary" disabled={create.isPending}>
          {t("securings.new.save")}
        </button>
        <button type="button" className="btn" onClick={() => onDone(null)}>
          {t("securings.cancel")}
        </button>
      </div>
    </form>
  );
}

// ---------------------------------------------------------------- one securing

function Resources({ s }: { s: SecuringDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const err = useErr();
  const fmt = useFormat();
  const edit = useCan("securings.edit", s.can.edit);
  const [open, setOpen] = useState(false);
  const [post, setPost] = useState("");
  const [override, setOverride] = useState("");
  const cands = useQuery({
    queryKey: securingKeys.candidates(s.id),
    enabled: open,
    queryFn: ({ signal }) => api.securingCandidates(s.id, signal),
  });
  const done = (d: SecuringDetail) => {
    qc.setQueryData(securingKeys.one(s.id), d);
    void qc.invalidateQueries({ queryKey: securingKeys.candidates(s.id) });
  };
  const link = useMutation({
    mutationFn: (c: Candidate) =>
      api.linkSecuringResource(s.id, {
        kind: c.kind,
        id: c.id,
        post,
        ...(override.trim().length >= 5 ? { override_reason: override.trim() } : {}),
      }),
    onSuccess: done,
  });
  const unlink = useMutation({ mutationFn: (linkId: string) => api.unlinkSecuringResource(s.id, linkId), onSuccess: done });
  const posts = useMemo(() => {
    const m = new Map<string, SecuringDetail["resource_list"]>();
    for (const r of s.resource_list) m.set(r.post || "—", [...(m.get(r.post || "—") ?? []), r]);
    return [...m.entries()];
  }, [s.resource_list]);
  return (
    <Section
      title={`${t("securings.resources.title")} (${fmt.number(s.resource_list.length)})`}
      actions={
        edit && (
          <button type="button" className="btn btn--small" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
            {t("securings.resources.add")}
          </button>
        )
      }
    >
      {posts.length === 0 && <p className="muted">{t("securings.resources.empty")}</p>}
      {posts.map(([name, rs]) => (
        <div key={name} className="securing-post">
          <h4 dir="auto">{name}</h4>
          <ul className="plain-list">
            {rs.map((r) => (
              <li key={r.id}>
                <Pill tone={r.kind === "agent" ? "navy" : "red"}>{t(`securings.resources.kind.${r.kind}`)}</Pill>{" "}
                <strong dir="auto">{r.label}</strong>
                <span className="muted">
                  {" · "}
                  {r.arrived_at ? t("securings.resources.arrived", { at: fmt.dateTime(r.arrived_at) }) : t("securings.resources.notArrived")}
                  {r.away && ` · ${t("securings.resources.away")}`}
                </span>
                {edit && (
                  <button data-feature="securings.delete" type="button" className="btn btn--small btn--ghost" onClick={() => unlink.mutate(r.id)}>
                    {t("securings.resources.unlink")}
                  </button>
                )}
              </li>
            ))}
          </ul>
        </div>
      ))}
      {open && (
        <div className="securing-candidates">
          <div className="form-grid">
            <div className="field">
              <label htmlFor={`post-${s.id}`}>{t("securings.resources.post")}</label>
              <input id={`post-${s.id}`} dir="auto" value={post} onChange={(e) => setPost(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor={`ovr-${s.id}`}>{t("securings.resources.override")}</label>
              <input id={`ovr-${s.id}`} dir="auto" value={override} onChange={(e) => setOverride(e.target.value)} />
            </div>
          </div>
          {cands.isLoading && <Loading />}
          {link.isError && <p className="field__error">{err(link.error)}</p>}
          <div className="table-wrap">
            <table className="table">
              <caption>{t("securings.resources.candidates")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("securings.resources.resource")}</th>
                  <th scope="col">{t("securings.resources.state")}</th>
                  <th scope="col" />
                </tr>
              </thead>
              <tbody>
                {(cands.data ?? []).map((c) => (
                  <tr key={`${c.kind}-${c.id}`}>
                    <th scope="row">
                      <Pill tone={c.kind === "agent" ? "navy" : "red"}>{t(`securings.resources.kind.${c.kind}`)}</Pill>{" "}
                      <span dir="auto">{c.label}</span>
                      <div className="muted" dir="auto">
                        {c.detail}
                      </div>
                    </th>
                    <td>
                      {c.linked ? (
                        <Pill tone="green">{t("securings.resources.linked")}</Pill>
                      ) : c.conflicts.length === 0 ? (
                        <Pill tone="green">{t("securings.resources.free")}</Pill>
                      ) : (
                        c.conflicts.map((x, i) => (
                          <div key={i}>
                            <Pill tone="amber">{t(`securings.conflict.${x.reason}`)}</Pill>{" "}
                            <span className="muted" dir="auto">
                              {x.detail}
                            </span>
                          </div>
                        ))
                      )}
                    </td>
                    <td>
                      {!c.linked && (
                        <button
                          type="button"
                          className="btn btn--small btn--primary"
                          disabled={link.isPending || c.conflicts.some((x) => x.reason !== "securing")}
                          onClick={() => link.mutate(c)}
                        >
                          {t("securings.resources.link")}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </Section>
  );
}

function Documents({ s }: { s: SecuringDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const err = useErr();
  const id = useId();
  const edit = useCan("securings.edit", s.can.edit);
  const [visibility, setVisibility] = useState<"room" | "commander">("commander");
  const add = useMutation({
    mutationFn: (file: File) => api.addSecuringDocument(s.id, file, visibility),
    onSuccess: (d) => qc.setQueryData(securingKeys.one(s.id), d),
  });
  const remove = useMutation({
    mutationFn: (docId: string) => api.deleteSecuringDocument(s.id, docId),
    onSuccess: (d) => qc.setQueryData(securingKeys.one(s.id), d),
  });
  const open = async (docId: string) => {
    const { url } = await api.securingDocumentUrl(s.id, docId);
    window.open(url, "_blank", "noopener");
  };
  return (
    <Section title={t("securings.documents.title")}>
      {s.description && (
        <p dir="auto" className="securing-description">
          {s.description}
        </p>
      )}
      {Object.keys(s.fields).length > 0 && (
        <dl className="securing-fields">
          {Object.entries(s.fields).map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd dir="auto">{String(v)}</dd>
            </div>
          ))}
        </dl>
      )}
      <ul className="plain-list">
        {s.documents.map((d) => (
          <li key={d.id}>
            <button type="button" className="btn btn--small btn--ghost" onClick={() => void open(d.id)}>
              {d.name}
            </button>{" "}
            <Pill tone={d.visibility === "commander" ? "sky" : "slate"}>{t(`securings.documents.visibility.${d.visibility}`)}</Pill>
            {edit && (
              <button data-feature="securings.delete" type="button" className="btn btn--small btn--ghost" onClick={() => remove.mutate(d.id)}>
                {t("securings.documents.delete")}
              </button>
            )}
          </li>
        ))}
      </ul>
      {s.documents.length === 0 && <p className="muted">{t("securings.documents.empty")}</p>}
      {edit && (
        <div className="form-grid">
          <fieldset className="chips">
            <legend>{t("securings.documents.who")}</legend>
            {(["commander", "room"] as const).map((v) => (
              <label key={v} className="chip-toggle">
                <input type="radio" name={`${id}-vis`} checked={visibility === v} onChange={() => setVisibility(v)} />
                <span>{t(`securings.documents.visibility.${v}`)}</span>
              </label>
            ))}
          </fieldset>
          <div className="field">
            <label htmlFor={`${id}-file`}>{t("securings.documents.add")}</label>
            <input
              id={`${id}-file`}
              type="file"
              accept="application/pdf,image/jpeg,image/png,image/webp"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) add.mutate(file);
                e.target.value = "";
              }}
            />
          </div>
        </div>
      )}
      {add.isError && <p className="field__error">{err(add.error)}</p>}
    </Section>
  );
}

function SuggestionCard({ s }: { s: SecuringDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const allowed = useCan("securings.ai", true);
  const q = useQuery({
    queryKey: securingKeys.suggestion(s.id),
    enabled: allowed,
    queryFn: ({ signal }) => api.securingSuggestion(s.id, signal),
  });
  if (!allowed || !q.data) return null;
  const x = q.data;
  return (
    <Section title={t("securings.suggestion.title")} actions={<SimBadge />}>
      <ul className="kpi-inline">
        <li>{t("securings.suggestion.agents", { n: fmt.number(x.agents) })}</li>
        <li>{t("securings.suggestion.ambulances", { n: fmt.number(x.ambulances) })}</li>
        <li>{t("securings.suggestion.fire", { n: fmt.number(x.fire_vehicles) })}</li>
        <li>{t("securings.suggestion.posts", { n: fmt.number(x.first_aid_posts) })}</li>
      </ul>
      <p className="muted" dir="auto">
        {x.basis}
      </p>
      {x.similar_lessons.length > 0 && (
        <>
          <h4>{t("securings.suggestion.lessons")}</h4>
          <ul className="plain-list">
            {x.similar_lessons.map((l) => (
              <li key={l.id} dir="auto">
                {l.text}
              </li>
            ))}
          </ul>
        </>
      )}
      <p className="muted">{t("securings.suggestion.note")}</p>
    </Section>
  );
}

function Cases({ s }: { s: SecuringDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const err = useErr();
  const convertAllowed = useCan("securings.convert", s.can.edit);
  const convert = useMutation({
    mutationFn: (caseId: string) => api.convertSecuringCase(s.id, caseId),
    onSuccess: () => void qc.invalidateQueries({ queryKey: securingKeys.one(s.id) }),
  });
  const total = s.case_list.reduce((n, c) => n + c.count, 0);
  return (
    <Section title={`${t("securings.cases.title")} (${fmt.number(total)})`} actions={<span className="muted">{t("securings.cases.threshold", { n: s.case_threshold })}</span>}>
      {s.case_list.length === 0 ? (
        <p className="muted">{t("securings.cases.empty")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">{t("securings.cases.title")}</caption>
            <thead>
              <tr>
                <th scope="col">{t("securings.cases.at")}</th>
                <th scope="col">{t("securings.cases.kind")}</th>
                <th scope="col">{t("securings.cases.count")}</th>
                <th scope="col">{t("securings.cases.post")}</th>
                <th scope="col">{t("securings.cases.outcome")}</th>
                <th scope="col" />
              </tr>
            </thead>
            <tbody>
              {s.case_list.map((c) => (
                <tr key={c.id}>
                  <td>{fmt.dateTime(c.at)}</td>
                  <td>
                    {t(`securings.caseKind.${c.kind}`)} · {t("securings.cases.severity", { n: c.severity })}
                  </td>
                  <td>{fmt.number(c.count)}</td>
                  <td dir="auto">{c.post || "—"}</td>
                  <td>
                    {c.incident_id ? (
                      <Link to={`/incidents/${c.incident_id}`}>{t("securings.cases.intervention")}</Link>
                    ) : (
                      t(`securings.outcome.${c.outcome}`)
                    )}
                  </td>
                  <td>
                    {!c.incident_id && convertAllowed && (
                      <button type="button" className="btn btn--small" disabled={convert.isPending} onClick={() => convert.mutate(c.id)}>
                        {t("securings.cases.convert")}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {convert.isError && <p className="field__error">{err(convert.error)}</p>}
      {convert.data && (
        <p role="status">
          <Link to={`/incidents/${convert.data.incident_id}`}>{t("securings.cases.converted")}</Link>
        </p>
      )}
    </Section>
  );
}

function Timeline({ s }: { s: SecuringDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const id = useId();
  const edit = useCan("securings.edit", s.can.edit);
  const [text, setText] = useState("");
  const note = useMutation({
    mutationFn: () => api.securingNote(s.id, text.trim()),
    onSuccess: (d) => {
      setText("");
      qc.setQueryData(securingKeys.one(s.id), d);
    },
  });
  return (
    <Section title={t("securings.log.title")}>
      <ol className="securing-log">
        {s.log.map((g) => (
          <li key={g.id} className={g.kind === "alert" ? "securing-log__alert" : undefined}>
            <time dateTime={g.at}>{fmt.dateTime(g.at)}</time> <Pill tone={g.kind === "alert" ? "red" : "slate"}>{t(`securings.logKind.${g.kind}`)}</Pill>{" "}
            <span dir="auto">
              {[g.text, g.figure !== null ? fmt.number(g.figure) : null].filter(Boolean).join(" · ")}
            </span>
            <span className="muted"> · {g.author_name ?? t(`securings.source.${g.source}`)}</span>
          </li>
        ))}
      </ol>
      {s.log.length === 0 && <p className="muted">{t("securings.log.empty")}</p>}
      {edit && (
        <form
          className="inline-form"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim()) note.mutate();
          }}
        >
          <label htmlFor={`${id}-note`} className="visually-hidden">
            {t("securings.log.note")}
          </label>
          <input id={`${id}-note`} dir="auto" placeholder={t("securings.log.note")} value={text} onChange={(e) => setText(e.target.value)} />
          <button type="submit" className="btn btn--small">
            {t("securings.log.add")}
          </button>
        </form>
      )}
    </Section>
  );
}

function ReportCard({ s }: { s: SecuringDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const err = useErr();
  const review = useCan("securings.review", s.can.review);
  const [note, setNote] = useState("");
  const done = (d: SecuringDetail) => qc.setQueryData(securingKeys.one(s.id), d);
  const approve = useMutation({ mutationFn: () => api.approveSecuringReport(s.id), onSuccess: done });
  const back = useMutation({ mutationFn: () => api.returnSecuringReport(s.id, note.trim()), onSuccess: done });
  const r = s.report;
  if (!s.commander_name && !r) return null;
  return (
    <Section
      title={t("securings.report.title")}
      actions={r ? <Pill tone={REPORT_TONE[r.state] ?? "slate"}>{t(`securings.report.state.${r.state}`)}</Pill> : <Pill tone="slate">{t("securings.report.none")}</Pill>}
    >
      {r && (
        <>
          <p dir="auto">
            <strong>{t("securings.report.narrative")}:</strong> {r.narrative || "—"}
          </p>
          <p dir="auto">
            <strong>{t("securings.report.difficulties")}:</strong> {r.difficulties || "—"}
          </p>
          <p dir="auto">
            <strong>{t("securings.report.recommendations")}:</strong> {r.recommendations || "—"}
          </p>
          <p className="muted">
            {r.signed_at && t("securings.report.signed", { name: r.signed_by_name ?? "—", at: fmt.dateTime(r.signed_at) })}
            {r.photos > 0 && ` · ${t("securings.report.photos", { n: r.photos })}`}
            {r.returned_note && ` · ${t("securings.report.returnedNote", { note: r.returned_note })}`}
          </p>
          {r.digest && (
            <p className="digest" dir="ltr">
              SHA-256 {r.digest}
            </p>
          )}
          {review && r.state === "signed" && (
            <div className="actions">
              <button type="button" className="btn btn--primary" onClick={() => approve.mutate()} disabled={approve.isPending}>
                {t("securings.report.approve")}
              </button>
              <label className="visually-hidden" htmlFor={`ret-${s.id}`}>
                {t("securings.report.returnNote")}
              </label>
              <input id={`ret-${s.id}`} dir="auto" placeholder={t("securings.report.returnNote")} value={note} onChange={(e) => setNote(e.target.value)} />
              <button type="button" className="btn" disabled={note.trim().length < 5 || back.isPending} onClick={() => back.mutate()}>
                {t("securings.report.return")}
              </button>
            </div>
          )}
          {(approve.isError || back.isError) && <p className="field__error">{err(approve.error ?? back.error)}</p>}
        </>
      )}
      {!r && <p className="muted">{t("securings.report.waiting")}</p>}
    </Section>
  );
}

function Lessons({ s }: { s: SecuringDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const err = useErr();
  const id = useId();
  const allowed = useCan("securings.lessons", s.can.lessons);
  const [kind, setKind] = useState<LessonKind>(s.base === "drill" ? "worked" : "recommendation");
  const [text, setText] = useState("");
  const [owner, setOwner] = useState("");
  const [due, setDue] = useState("");
  const done = (d: SecuringDetail) => qc.setQueryData(securingKeys.one(s.id), d);
  const add = useMutation({
    mutationFn: () =>
      api.addSecuringLesson(s.id, {
        kind,
        text: text.trim(),
        owner: owner.trim() || null,
        due_on: kind === "recommendation" && due ? due : null,
      }),
    onSuccess: (d) => {
      setText("");
      setOwner("");
      setDue("");
      done(d);
    },
  });
  const status = useMutation({
    mutationFn: (v: { id: string; status: "in_progress" | "done"; proof?: string }) =>
      api.patchSecuringLesson(s.id, v.id, { status: v.status, ...(v.proof ? { proof: v.proof } : {}) }),
    onSuccess: done,
  });
  return (
    <Section title={t("securings.lessons.title")}>
      <ul className="plain-list">
        {s.lessons.map((l) => (
          <li key={l.id}>
            <Pill tone={l.kind === "recommendation" ? "orange" : "teal"}>{t(`securings.lessonKind.${l.kind}`)}</Pill>{" "}
            <span dir="auto">{l.text}</span>
            {l.kind === "recommendation" && (
              <span className="muted">
                {" · "}
                {l.owner ?? "—"}
                {l.due_on && ` · ${fmt.date(l.due_on)}`} · {t(`securings.lessonStatus.${l.status}`)}
                {l.overdue && (
                  <>
                    {" "}
                    <Pill tone="red">{t("securings.lessons.overdue")}</Pill>
                  </>
                )}
              </span>
            )}
            {allowed && l.kind === "recommendation" && l.status !== "done" && (
              <button
                type="button"
                className="btn btn--small btn--ghost"
                onClick={() => {
                  const proof = window.prompt(t("securings.lessons.proof")) ?? "";
                  if (proof.trim()) status.mutate({ id: l.id, status: "done", proof: proof.trim() });
                }}
              >
                {t("securings.lessons.done")}
              </button>
            )}
          </li>
        ))}
      </ul>
      {s.lessons.length === 0 && <p className="muted">{t("securings.lessons.empty")}</p>}
      {allowed && (
        <form
          className="form-grid"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim().length >= 3) add.mutate();
          }}
        >
          <fieldset className="chips">
            <legend>{t("securings.lessons.kind")}</legend>
            {LESSON_KINDS.map((k) => (
              <label key={k} className="chip-toggle">
                <input type="radio" name={`${id}-k`} checked={kind === k} onChange={() => setKind(k)} />
                <span>{t(`securings.lessonKind.${k}`)}</span>
              </label>
            ))}
          </fieldset>
          <div className="field">
            <label htmlFor={`${id}-text`}>{t("securings.lessons.text")}</label>
            <textarea id={`${id}-text`} dir="auto" rows={2} value={text} onChange={(e) => setText(e.target.value)} />
          </div>
          {kind === "recommendation" && (
            <>
              <div className="field">
                <label htmlFor={`${id}-owner`}>{t("securings.lessons.owner")}</label>
                <input id={`${id}-owner`} dir="auto" value={owner} onChange={(e) => setOwner(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor={`${id}-due`}>{t("securings.lessons.due")}</label>
                <input id={`${id}-due`} type="date" value={due} onChange={(e) => setDue(e.target.value)} />
              </div>
            </>
          )}
          <div className="actions">
            <button type="submit" className="btn btn--small btn--primary" disabled={add.isPending}>
              {t("securings.lessons.add")}
            </button>
          </div>
        </form>
      )}
      {(add.isError || status.isError) && <p className="field__error">{err(add.error ?? status.error)}</p>}
    </Section>
  );
}

function Head({ s }: { s: SecuringDetail }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const err = useErr();
  const id = useId();
  const gouvernorats = useGouvernorats();
  const edit = useCan("securings.edit", s.can.edit);
  const upgrade = useCan("securings.upgrade", s.can.upgrade);
  const closeAllowed = useCan("securings.close", s.can.close);
  const pdfAllowed = useCan("securings.closed", true);
  const [panel, setPanel] = useState<"level" | "close" | "cancel" | "commander" | null>(null);
  const [reasons, setReasons] = useState<LevelReason[]>([]);
  const [text, setText] = useState("");
  const [pendingReason, setPendingReason] = useState("");
  const pending = s.status === "closed" || s.status === "cancelled" ? [] : pendingRecommendations(s.lessons);
  const closeReady = text.trim().length >= 10 && (pending.length === 0 || pendingReason.trim().length >= 10);
  const done = (d: SecuringDetail) => {
    qc.setQueryData(securingKeys.one(s.id), d);
    void qc.invalidateQueries({ queryKey: securingKeys.all });
    setPanel(null);
    setText("");
    setPendingReason("");
  };
  const level = useMutation({
    mutationFn: () => api.setSecuringLevel(s.id, { level: s.level === "major" ? "normal" : "major", reasons, note: text.trim() }),
    onSuccess: done,
  });
  const start = useMutation({ mutationFn: () => api.startSecuring(s.id), onSuccess: done });
  const cancel = useMutation({ mutationFn: () => api.cancelSecuring(s.id, text.trim()), onSuccess: done });
  const close = useMutation({ mutationFn: () => api.closeSecuring(s.id, text.trim(), pending.length > 0 ? pendingReason.trim() : ""),
    onSuccess: done, });
  const commanders = useQuery({
    queryKey: securingKeys.commanders(s.id),
    enabled: panel === "commander",
    queryFn: ({ signal }) => api.securingCommanders(s.id, signal),
  });
  const setCommander = useMutation({
    mutationFn: (c: { subject: string; name: string | null }) =>
      api.patchSecuring(s.id, { commander_subject: c.subject, commander_name: c.name }),
    onSuccess: done,
  });
  const pdf = useMutation({ mutationFn: () => api.securingClosure(s.id, s.ref), onSuccess: saveDownload });
  const failure = level.error ?? start.error ?? cancel.error ?? close.error ?? setCommander.error ?? pdf.error;
  return (
    <section className="card securing-head" aria-labelledby={`${id}-h`}>
      <div className="card__head">
        <h2 id={`${id}-h`} dir="auto">
          {s.title}
        </h2>
        <div className="pills">
          <TypePill s={s} /> <Pill tone={STATUS_TONE[s.status] ?? "slate"}>{t(`securings.status.${s.status}`)}</Pill>
        </div>
      </div>
      <p className="muted">
        <span dir="ltr">{s.ref}</span> · {gouvernorats.nameOf(s.gouvernorat_code)}
        {s.extra_gouvernorats.length > 0 && ` + ${s.extra_gouvernorats.map((c) => gouvernorats.nameOf(c)).join("، ")}`} · {fmt.dateTime(s.starts_at)} – {fmt.dateTime(s.ends_at)}
        {s.place_name && ` · ${s.place_name}`}
        {s.org && (
          <>
            {" · "}
            <Link to={`/orgs/${s.org.id}`}>{s.org.name}</Link>
          </>
        )}
        {s.attendance !== null && ` · ${t("securings.attendance", { n: fmt.number(s.attendance) })}`}
        {` · ${t("securings.commander")}: ${s.commander_name ?? "—"}`}
      </p>
      {s.level === "major" && s.level_reasons.length > 0 && (
        <p className="muted">
          {t("securings.level.because")}: {s.level_reasons.map((r) => t(`securings.levelReason.${r}`)).join("، ")}
          {s.level_note && ` · ${s.level_note}`}
        </p>
      )}
      <div className="actions">
        {edit && s.status === "planned" && (
          <button type="button" className="btn" onClick={() => start.mutate()}>
            {t("securings.start")}
          </button>
        )}
        {edit && s.status !== "closed" && s.status !== "cancelled" && (
          <button type="button" className="btn" onClick={() => setPanel("commander")}>
            {t("securings.chooseCommander")}
          </button>
        )}
        {upgrade && (
          <button type="button" className="btn" onClick={() => setPanel("level")}>
            {s.level === "major" ? t("securings.level.down") : t("securings.level.up")}
          </button>
        )}
        {closeAllowed && (
          <button type="button" className="btn btn--primary" onClick={() => setPanel("close")}>
            {t("securings.close.open")}
          </button>
        )}
        {edit && s.status === "planned" && (
          <button data-feature="securings.delete" type="button" className="btn btn--ghost" onClick={() => setPanel("cancel")}>
            {t("securings.cancelSecuring")}
          </button>
        )}
        {s.status === "closed" && pdfAllowed && (
          <button type="button" className="btn btn--primary" onClick={() => pdf.mutate()}>
            {t("securings.closure.pdf")}
          </button>
        )}
      </div>
      {s.status === "closed" && s.closed_at && (
        <p className="muted" data-testid="securing-closed-by">
          {t("securings.close.closedBy", {
            name: s.closed_by_name ?? "—",
            number: s.closed_by_number ?? "—",
            at: fmt.dateTime(s.closed_at),
          })}
        </p>
      )}
      {s.status === "closed" && s.pending_count > 0 && (
        <p className="muted" dir="auto">
          {t("securings.close.pendingClosed", { n: fmt.number(s.pending_count), reason: s.pending_reason ?? "—" })}
        </p>
      )}
      {/* Self-audit item 10: the securing is its activity in the programme, never a second one. */}
      {(s.activity || s.family !== "special") && (
        <p className="muted" data-testid="securing-activity">
          {t("securings.activity.label")}:{" "}
          {s.activity ? (
            <Link to="/schedule">{t("securings.activity.open", { date: fmt.date(s.activity.on_date) })}</Link>
          ) : (
            t("securings.activity.none")
          )}
        </p>
      )}
      {s.closure_digest && (
        <p className="digest" dir="ltr">
          SHA-256 {s.closure_digest}
        </p>
      )}
      {panel === "commander" && (
        <div className="securing-panel">
          {commanders.isLoading && <Loading />}
          {commanders.data?.length === 0 && <p className="muted">{t("securings.noCommanders")}</p>}
          <ul className="plain-list">
            {commanders.data?.map((c) => (
              <li key={c.subject}>
                <button type="button" className="btn btn--small" onClick={() => setCommander.mutate(c)}>
                  {c.name ?? c.subject}
                </button>{" "}
                <span className="muted">{c.vehicle}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {panel === "level" && (
        <form
          className="securing-panel"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim().length >= 5) level.mutate();
          }}
        >
          {s.level === "normal" && (
            <fieldset className="chips">
              <legend>{t("securings.level.reasons")}</legend>
              {LEVEL_REASONS.map((r) => (
                <label key={r} className="chip-toggle">
                  <input
                    type="checkbox"
                    checked={reasons.includes(r)}
                    onChange={(e) => setReasons((xs) => (e.target.checked ? [...xs, r] : xs.filter((x) => x !== r)))}
                  />
                  <span>{t(`securings.levelReason.${r}`)}</span>
                </label>
              ))}
            </fieldset>
          )}
          <div className="field">
            <label htmlFor={`${id}-ln`}>{t("securings.reason")}</label>
            <input id={`${id}-ln`} dir="auto" value={text} onChange={(e) => setText(e.target.value)} />
          </div>
          <button type="submit" className="btn btn--primary">
            {s.level === "major" ? t("securings.level.down") : t("securings.level.up")}
          </button>
        </form>
      )}
      {(panel === "close" || panel === "cancel") && (
        <form
          className="securing-panel"
          onSubmit={(e) => {
            e.preventDefault();
            if (panel === "close" && closeReady) close.mutate();
            if (panel === "cancel" && text.trim().length >= 5) cancel.mutate();
          }}
        >
          <div className="field">
            <label htmlFor={`${id}-sum`}>{panel === "close" ? t("securings.close.summary") : t("securings.reason")}</label>
            <textarea id={`${id}-sum`} dir="auto" rows={3} value={text} onChange={(e) => setText(e.target.value)} />
            {panel === "close" && <p className="muted">{t("securings.close.help")}</p>}
          </div>
          {panel === "close" && pending.length > 0 && (
            <div className="securing-pending" role="group" aria-labelledby={`${id}-pend`}>
              <h3 id={`${id}-pend`}>{t("securings.close.pendingTitle", { n: pending.length })}</h3>
              <p className="muted">{t("securings.close.pendingHelp")}</p>
              <ul className="plain-list">
                {pending.map((r) => (
                  <li key={r.id} dir="auto">
                    {r.text}
                    <span className="muted">
                      {" · "}
                      {r.owner ?? "—"}
                      {r.due_on && ` · ${fmt.date(r.due_on)}`} · {t(`securings.lessonStatus.${r.status}`)}
                    </span>
                    {r.overdue && (
                      <>
                        {" "}
                        <Pill tone="amber">{t("securings.lessons.overdue")}</Pill>
                      </>
                    )}
                  </li>
                ))}
              </ul>
              <div className="field">
                <label htmlFor={`${id}-pr`}>{t("securings.close.pendingReason")}</label>
                <textarea id={`${id}-pr`} dir="auto" rows={2} value={pendingReason} onChange={(e) => setPendingReason(e.target.value)} />
              </div>
            </div>
          )}
          <button type="submit" className="btn btn--primary" disabled={panel === "close" && !closeReady}>
            {panel === "close" ? t("securings.close.confirm") : t("securings.cancelSecuring")}
          </button>
        </form>
      )}
      {failure && <p className="field__error">{err(failure)}</p>}
    </section>
  );
}

export function SecuringPanel({ id, onClose }: { id: string; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const q = useQuery({ queryKey: securingKeys.one(id), queryFn: ({ signal }) => api.securing(id, signal) });
  if (q.isLoading) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const s = q.data;
  if (!s) return null;
  return (
    <div className="securing-detail">
      <div className="actions">
        <button type="button" className="btn btn--ghost" onClick={onClose}>
          {t("securings.back")}
        </button>
      </div>
      <Head s={s} />
      <div className="grid-2">
        <div>
          <Resources s={s} />
          <Documents s={s} />
          {s.status !== "closed" && <SuggestionCard s={s} />}
        </div>
        <div>
          <Cases s={s} />
          <ReportCard s={s} />
          <Timeline s={s} />
          <Lessons s={s} />
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- the lists

function SecuringTable({
  items,
  onOpen,
  caption,
  closer = false,
}: {
  items: SecuringSummary[];
  onOpen: (id: string) => void;
  caption: string;
  closer?: boolean;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const gouvernorats = useGouvernorats();
  const rows = items;
  const [listQ, setListQ] = useState("");
  const rowsShown = rows.filter((x) => matches(listQ, x.title, x.ref, x.place_name, gouvernorats.nameOf(x.gouvernorat_code)));
  return (
    <>
    <ListSearch feature="securings.search" value={listQ} onChange={setListQ} />
    <div className="table-wrap">
      <table className="table">
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">{t("securings.field.title")}</th>
            <th scope="col">{t("securings.field.type")}</th>
            <th scope="col">{t("securings.dates")}</th>
            <th scope="col">{t("securings.field.status")}</th>
            <th scope="col">{t("securings.resources.title")}</th>
            <th scope="col">{t("securings.cases.title")}</th>
            <th scope="col">{t("securings.report.title")}</th>
            {closer && <th scope="col">{t("securings.close.closedByCol")}</th>}
          </tr>
        </thead>
        <tbody>
          {items.length === 0 && (
            <tr>
              <td colSpan={closer ? 8 : 7} className="muted">
                {t("securings.empty")}
              </td>
            </tr>
          )}
          {rowsShown.map((x) => (
            <tr key={x.id}>
              <th scope="row">
                <button type="button" className="link-button" onClick={() => onOpen(x.id)} dir="auto">
                  {x.title}
                </button>
                <div className="muted">
                  <span dir="ltr">{x.ref}</span> · {gouvernorats.nameOf(x.gouvernorat_code)}
                  {x.place_name && ` · ${x.place_name}`}
                </div>
              </th>
              <td>
                <TypePill s={x} />
              </td>
              <td>
                {fmt.dateTime(x.starts_at)} – {fmt.dateTime(x.ends_at)}
              </td>
              <td>
                <Pill tone={STATUS_TONE[x.status] ?? "slate"}>{t(`securings.status.${x.status}`)}</Pill>
              </td>
              <td>{fmt.number(x.resources)}</td>
              <td>{fmt.number(x.cases)}</td>
              <td>{x.report_state ? <Pill tone={REPORT_TONE[x.report_state] ?? "slate"}>{t(`securings.report.state.${x.report_state}`)}</Pill> : "—"}</td>
              {closer && (
                <td>
                  {x.closed_by_name ?? "—"}
                  {x.closed_by_number && (
                    <div className="muted" dir="ltr">
                      {x.closed_by_number}
                    </div>
                  )}
                  {x.closed_at && <div className="muted">{fmt.dateTime(x.closed_at)}</div>}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
    </>
  );
}

function ClosedArchive({ onOpen }: { onOpen: (id: string) => void }) {
  const { t } = useTranslation();
  const { api, mapStyleUrl } = useServices();
  const { user } = useAuth();
  const lang = useLanguage();
  const q = useQuery({ queryKey: securingKeys.closed, queryFn: ({ signal }) => api.closedSecurings(signal) });
  const pois = useMemo(
    () =>
      (q.data ?? [])
        .filter((x) => x.lat !== null && x.lon !== null)
        .map((x) => ({
          id: `closed-${x.id}`,
          lat: x.lat as number,
          lon: x.lon as number,
          kind: "place" as const,
          title: x.title,
          subtitle: x.label,
          href: x.id,
          colour: COLOURS[x.color] ?? COLOURS.slate,
        })),
    [q.data],
  );
  if (q.isLoading) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  return (
    <>
      <section className="card" aria-label={t("securings.closed.map")}>
        <h3>{t("securings.closed.map")}</h3>
        <p className="muted">{t("securings.closed.mapNote")}</p>
        <Suspense fallback={<Loading />}>
          <LazyMapView
            className="map map--mini"
            markers={[]}
            pois={pois}
            bounds={initialBoundsFor(user?.identity.gouvernoratCode ?? null)}
            ariaLabel={t("securings.closed.map")}
            styleUrl={mapStyleUrl}
            dir={directionOf(lang)}
            poiOpenLabel={t("securings.closed.openReport")}
            onOpenPoi={onOpen}
          />
        </Suspense>
      </section>
      <SecuringTable items={q.data ?? []} onOpen={onOpen} caption={t("securings.closed.caption")} closer />
    </>
  );
}

function CentralRoom() {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const gouvernorats = useGouvernorats();
  const [undo, setUndo] = useState<number[] | null | undefined>(undefined);
  const q = useQuery({ queryKey: securingKeys.national, queryFn: ({ signal }) => api.securingsNational(signal) });
  const scope = useMutation({
    mutationFn: (codes: number[] | null) => api.setSecuringScope(codes),
    onSuccess: () => void qc.invalidateQueries({ queryKey: securingKeys.all }),
  });
  if (q.isLoading) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const v = q.data;
  if (!v) return null;
  const chosen = v.scope.gouvernorats;
  const all = gouvernorats.list.map((g) => g.code);
  const toggle = (code: number) => {
    const current = chosen ?? all;
    setUndo(chosen);
    const next = current.includes(code) ? current.filter((c) => c !== code) : [...current, code].sort((a, b) => a - b);
    if (next.length > 0) scope.mutate(next.length === all.length ? null : next);
  };
  const pct = (n: number | null) => (n === null ? "—" : fmt.percent(n / 100));
  return (
    <div className="securing-central">
      <section className="card">
        <h3>{t("securings.central.scope")}</h3>
        <div className="chips">
          <button type="button" className={`chip${chosen === null ? " chip--on" : ""}`} aria-pressed={chosen === null} onClick={() => { setUndo(chosen); scope.mutate(null); }}>
            {t("securings.central.all", { n: all.length })}
          </button>
          {all.map((code) => {
            const on = chosen === null || chosen.includes(code);
            return (
              <button key={code} type="button" className={`chip${on && chosen !== null ? " chip--on" : ""}`} aria-pressed={on} onClick={() => toggle(code)}>
                {gouvernorats.nameOf(code)}
              </button>
            );
          })}
        </div>
        {undo !== undefined && (
          <div className="undo-bar" role="status">
            {t("securings.central.changed")}
            <button type="button" className="btn btn--small" onClick={() => { scope.mutate(undo); setUndo(undefined); }}>
              {t("securings.central.undo")}
            </button>
          </div>
        )}
        <p className="muted">{t("securings.central.note")}</p>
      </section>
      <div className="kpis">
        <div className="card kpi">
          <div className="kpi__value">{fmt.number(v.major_running.length)}</div>
          <div className="kpi__label">{t("securings.central.major")}</div>
        </div>
        <div className="card kpi">
          <div className="kpi__value">{fmt.number(v.running)}</div>
          <div className="kpi__label">{t("securings.central.running")}</div>
        </div>
        <div className="card kpi">
          <div className="kpi__value">{fmt.number(v.planned)}</div>
          <div className="kpi__label">{t("securings.central.planned")}</div>
        </div>
      </div>
      <SecuringTable items={v.major_running} onOpen={() => undefined} caption={t("securings.central.major")} />
      <div className="table-wrap">
        <table className="table">
          <caption>
            {t("securings.central.compliance")} <SimBadge />
          </caption>
          <thead>
            <tr>
              <th scope="col">{t("securings.field.gouvernorat")}</th>
              <th scope="col">{t("securings.central.securings")}</th>
              <th scope="col">{t("securings.central.onPost")}</th>
              <th scope="col">{t("securings.central.onTime")}</th>
              <th scope="col">{t("securings.central.staying")}</th>
              <th scope="col">{t("securings.central.reports")}</th>
              <th scope="col">{t("securings.logKind.par")}</th>
            </tr>
          </thead>
          <tbody>
            {v.compliance.map((c) => (
              <tr key={c.gouvernorat_code}>
                <th scope="row">{gouvernorats.nameOf(c.gouvernorat_code)}</th>
                <td>
                  {fmt.number(c.securings)} ({fmt.number(c.major)})
                </td>
                <td>
                  {fmt.number(c.on_post)}/{fmt.number(c.resources)}
                </td>
                <td>{pct(c.on_time_pct)}</td>
                <td>{pct(c.staying_pct)}</td>
                <td>{pct(c.reports_on_time_pct)}</td>
                <td>{fmt.number(c.par_checks)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">{t("securings.central.how")}</p>
    </div>
  );
}

function TypesPanel({ types, onClose }: { types: SecuringType[]; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const err = useErr();
  const id = useId();
  const [key, setKey] = useState("");
  const [name, setName] = useState("");
  const [base, setBase] = useState<SecuringBase>("presence");
  const [secret, setSecret] = useState(false);
  const [fields, setFields] = useState("");
  const done = () => void qc.invalidateQueries({ queryKey: securingKeys.all });
  const create = useMutation({
    mutationFn: () =>
      api.createSecuringType({
        key,
        base,
        name_ar: name.trim(),
        secret,
        color: "slate",
        icon: "shield",
        fields: fields
          .split(/[،,]/)
          .map((x) => x.trim())
          .filter(Boolean)
          .slice(0, 12)
          .map((label, i) => ({ key: `f${i + 1}`, label, kind: "text" as const })),
      }),
    onSuccess: () => {
      setKey("");
      setName("");
      setFields("");
      done();
    },
  });
  const toggle = useMutation({ mutationFn: (x: SecuringType) => api.patchSecuringType(x.id, { active: !x.active }), onSuccess: done });
  return (
    <section className="card" aria-labelledby={`${id}-h`}>
      <h2 id={`${id}-h`}>{t("securings.types.title")}</h2>
      <ul className="plain-list">
        {types.map((x) => (
          <li key={x.id}>
            <Pill tone={TONE[x.color] ?? "slate"}>{x.names[0]}</Pill>{" "}
            <span className="muted">
              {x.builtin ? t("securings.types.builtin") : t("securings.types.special", { base: t(`securings.base.${x.base}`) })}
              {x.secret && ` · ${t("securings.types.secret")}`}
              {!x.active && ` · ${t("securings.types.inactive")}`}
            </span>
            {!x.builtin && (
              <button type="button" className="btn btn--small btn--ghost" onClick={() => toggle.mutate(x)}>
                {x.active ? t("securings.types.withdraw") : t("securings.types.restore")}
              </button>
            )}
          </li>
        ))}
      </ul>
      <p className="muted">{t("securings.types.hideNote")}</p>
      <form
        className="form-grid"
        onSubmit={(e) => {
          e.preventDefault();
          if (/^[a-z][a-z0-9_]{1,40}$/.test(key) && name.trim().length >= 2) create.mutate();
        }}
      >
        <div className="field">
          <label htmlFor={`${id}-name`}>{t("securings.types.name")}</label>
          <input id={`${id}-name`} dir="auto" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor={`${id}-key`}>{t("securings.types.key")}</label>
          <input id={`${id}-key`} dir="ltr" value={key} onChange={(e) => setKey(e.target.value.toLowerCase())} />
        </div>
        <fieldset className="chips">
          <legend>{t("securings.types.base")}</legend>
          {(["presence", "drill", "seminar"] as const).map((b) => (
            <label key={b} className="chip-toggle">
              <input type="radio" name={`${id}-b`} checked={base === b} onChange={() => setBase(b)} />
              <span>{t(`securings.base.${b}`)}</span>
            </label>
          ))}
        </fieldset>
        <div className="field">
          <label htmlFor={`${id}-fields`}>{t("securings.types.fields")}</label>
          <input id={`${id}-fields`} dir="auto" value={fields} onChange={(e) => setFields(e.target.value)} />
        </div>
        <label className="switch">
          <input type="checkbox" checked={secret} onChange={(e) => setSecret(e.target.checked)} />
          <span>{t("securings.types.secretHelp")}</span>
        </label>
        <div className="actions">
          <button type="submit" className="btn btn--primary" disabled={create.isPending}>
            {t("securings.types.create")}
          </button>
          <button type="button" className="btn" onClick={onClose}>
            {t("securings.cancel")}
          </button>
        </div>
      </form>
      {(create.isError || toggle.isError) && <p className="field__error">{err(create.error ?? toggle.error)}</p>}
    </section>
  );
}

/** The tab «التأمينات» of the programmes. */
export function SecuringsTab({ half: initial }: { half: "current" | "closed" }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const national = Boolean(user?.identity.national);
  const centralAllowed = useCan("securings.national", national);
  const closedAllowed = useCan("securings.closed", true);
  const [half, setHalf] = useState<Half>(initial);
  const [open, setOpen] = useState<"new" | "types" | null>(null);
  const list = useQuery({
    queryKey: securingKeys.list("current"),
    queryFn: ({ signal }) => api.securings("current", signal),
  });
  const createAllowed = useCan("securings.add", Boolean(list.data?.can_create));
  const typesAllowed = useCan("securings.types", Boolean(list.data?.can_types));
  const opened = params.get("open");
  const openOne = (id: string | null) => {
    const next = new URLSearchParams(params);
    if (id) next.set("open", id);
    else next.delete("open");
    setParams(next);
  };
  const halves: Half[] = ["current", ...(closedAllowed ? (["closed"] as Half[]) : []), ...(centralAllowed ? (["central"] as Half[]) : [])];
  if (opened) return <SecuringPanel id={opened} onClose={() => openOne(null)} />;
  return (
    <div className="securings-tab">
      <div role="tablist" aria-label={t("securings.halves")} className="tabs tabs--sub">
        {halves.map((h) => (
          <button key={h} type="button" role="tab" aria-selected={half === h} className={`tabs__tab${half === h ? " tabs__tab--active" : ""}`} onClick={() => setHalf(h)}>
            {t(`securings.half.${h}`)}
          </button>
        ))}
      </div>
      {half === "current" && (
        <>
          <div className="actions">
            {createAllowed && (
              <button type="button" className="btn btn--primary" onClick={() => setOpen("new")}>
                {t("securings.new.open")}
              </button>
            )}
            {typesAllowed && (
              <button type="button" className="btn" onClick={() => setOpen("types")}>
                {t("securings.types.open")}
              </button>
            )}
          </div>
          {open === "new" && list.data && (
            <NewSecuring
              types={list.data.types}
              onDone={(id) => {
                setOpen(null);
                if (id) openOne(id);
              }}
            />
          )}
          {open === "types" && list.data && <TypesPanel types={list.data.types} onClose={() => setOpen(null)} />}
          {list.isLoading && <Loading />}
          {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
          {list.data && <SecuringTable items={list.data.items} onOpen={openOne} caption={t("securings.current.caption")} />}
        </>
      )}
      {half === "closed" && <ClosedArchive onOpen={openOne} />}
      {half === "central" && <CentralRoom />}
    </div>
  );
}

/** The tab «العمليات البيضاء والتأمينات» of an institution's card. */
export function OrgSecuringsSection({ orgId }: { orgId: string }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const allowed = useCan("orgs.securings", true);
  const createAllowed = useCan("securings.add", Boolean(user && !user.identity.national));
  const [creating, setCreating] = useState(false);
  const q = useQuery({ queryKey: securingKeys.org(orgId), enabled: allowed, queryFn: ({ signal }) => api.orgSecurings(orgId, signal) });
  const types = useQuery({
    queryKey: securingKeys.list("current"),
    enabled: allowed && creating,
    queryFn: ({ signal }) => api.securings("current", signal),
  });
  if (!allowed) return null;
  return (
    <section className="card" aria-labelledby="sec-org-securings">
      <h2 id="sec-org-securings">{t("securings.org.title")}</h2>
      {q.isLoading && <Loading />}
      {q.isError && (isApiError(q.error) && q.error.status === 403 ? null : <ErrorBox error={q.error} onRetry={() => void q.refetch()} />)}
      {q.data && (
        <>
          <ul className="plain-list">
            {q.data.items.map((x) => (
              <li key={x.id}>
                <TypePill s={x} />{" "}
                <Link to={`/programmes/securings?open=${x.id}`} dir="auto">
                  {x.title}
                </Link>
                <span className="muted">
                  {" · "}
                  {fmt.date(x.starts_at)} · {t(`securings.status.${x.status}`)}
                </span>
              </li>
            ))}
          </ul>
          {q.data.items.length === 0 && <p className="muted">{t("securings.org.empty")}</p>}
          {q.data.open_recommendations.length > 0 && (
            <>
              <h3>{t("securings.org.recommendations")}</h3>
              <ul className="plain-list">
                {q.data.open_recommendations.map((l) => (
                  <li key={l.id}>
                    <span dir="auto">{l.text}</span>
                    <span className="muted">
                      {" · "}
                      {l.owner ?? "—"}
                      {l.due_on && ` · ${fmt.date(l.due_on)}`}
                    </span>
                    {l.overdue && (
                      <>
                        {" "}
                        <Pill tone="red">{t("securings.lessons.overdue")}</Pill>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
      {createAllowed && !creating && (
        <div className="actions">
          <button type="button" className="btn" onClick={() => setCreating(true)}>
            {t("securings.org.newDrill")}
          </button>
        </div>
      )}
      {creating && types.data && (
        <NewSecuring types={types.data.types} orgId={orgId} defaultType="drill" onDone={() => setCreating(false)} />
      )}
    </section>
  );
}
