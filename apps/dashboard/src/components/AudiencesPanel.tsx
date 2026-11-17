// The groups of agents a rule of the administrator reaches (Yamen 2026-11-17, additions/34-visibility-audiences): a
// centre, a team or a named list. A team named by its shift label also takes in, as they come and go, the field agents
// of its gouvernorat on that shift. Step 2 to 4 of the ladder: an account's own rule wins over its lists, a list over
// its team, a team over its centre, a centre over its role.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import type { Audience, AudienceKind, AudienceMember } from "../lib/features";
import { useDebounced, useGouvernorats } from "../lib/hooks";
import { ErrorBox, Loading } from "./Feedback";

export const AUDIENCE_KINDS: readonly AudienceKind[] = ["centre", "team", "list"];
const KEY = ["features", "audiences"] as const;

export function useAudiences() {
  const { api } = useServices();
  return useQuery({ queryKey: KEY, queryFn: ({ signal }) => api.featureAudiences(signal) });
}

/** The groups of one kind, to pick the one a rule reaches. */
export function AudienceSelect({
  kind,
  value,
  onChange,
  invalid,
}: {
  kind: AudienceKind;
  value: string;
  onChange: (id: string, name: string) => void;
  invalid?: boolean;
}) {
  const { t } = useTranslation();
  const id = useId();
  const q = useAudiences();
  const list = (q.data ?? []).filter((a) => a.kind === kind);
  return (
    <div className="field">
      <label htmlFor={id}>{t(`audiences.kind.${kind}`)}</label>
      <select
        id={id}
        value={value}
        aria-invalid={invalid}
        onChange={(e) => onChange(e.target.value, list.find((a) => a.id === e.target.value)?.name ?? "")}
      >
        <option value="">{t("permissions.choose")}</option>
        {list.map((a) => (
          <option key={a.id} value={a.id}>
            {a.name} ({t("audiences.count", { count: a.members.length + a.roster_count })})
          </option>
        ))}
      </select>
      {q.isSuccess && list.length === 0 && <p className="field__hint">{t("audiences.noneOfKind")}</p>}
    </div>
  );
}

/** Search the staff accounts by name and add one to a group. */
function MemberPicker({ onPick }: { onPick: (m: AudienceMember) => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const [q, setQ] = useState("");
  const search = useDebounced(q.trim(), 300);
  const found = useQuery({
    queryKey: ["accounts", "audience-search", search],
    queryFn: ({ signal }) => api.accounts({ q: search }, { signal }),
    enabled: search.length >= 2,
  });
  return (
    <div className="field">
      <label htmlFor={id}>{t("audiences.addMember")}</label>
      <input id={id} value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("audiences.searchHint")} />
      {found.isSuccess && (
        <ul className="perm-tree">
          {found.data.items.slice(0, 8).map((a) => {
            const name = [a.first_name, a.last_name].filter(Boolean).join(" ") || a.username;
            return (
              <li key={a.id}>
                <button
                  type="button"
                  className="btn btn--small"
                  onClick={() => {
                    onPick({ subject: a.id, name });
                    setQ("");
                  }}
                >
                  + {name}
                </button>{" "}
                <span className="muted">{a.roles.map((r) => t(`roles.${r}`)).join("، ")}</span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function AudienceForm({ initial, onDone }: { initial: Audience | null; onDone: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const gouvernorats = useGouvernorats();
  const id = useId();
  const [kind, setKind] = useState<AudienceKind>(initial?.kind ?? "list");
  const [name, setName] = useState(initial?.name ?? "");
  const [gouvernorat, setGouvernorat] = useState(initial?.gouvernorat_code ? String(initial.gouvernorat_code) : "");
  const [teamLabel, setTeamLabel] = useState(initial?.team_label ?? "");
  const [members, setMembers] = useState<AudienceMember[]>(initial?.members ?? []);
  const [tried, setTried] = useState(false);
  const save = useMutation({
    mutationFn: (archived: boolean) => {
      const body = {
        kind,
        name: name.trim(),
        gouvernorat_code: gouvernorat ? Number(gouvernorat) : null,
        team_label: kind === "team" && teamLabel.trim() ? teamLabel.trim() : null,
        members,
        archived,
      };
      return initial ? api.updateAudience(initial.id, body) : api.createAudience(body);
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["features"] });
      onDone();
    },
  });
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    setTried(true);
    if (name.trim().length < 2) return;
    save.mutate(false);
  };
  return (
    <form className="perm-form" noValidate onSubmit={submit}>
      <fieldset className="perm-form__row" disabled={initial !== null}>
        <legend>{t("audiences.kindLabel")}</legend>
        {AUDIENCE_KINDS.map((k) => (
          <label key={k} className="radio">
            <input type="radio" name={`${id}-kind`} checked={kind === k} onChange={() => setKind(k)} />{" "}
            {t(`audiences.kind.${k}`)}
          </label>
        ))}
      </fieldset>
      <div className="perm-form__row">
        <div className="field">
          <label htmlFor={`${id}-name`}>
            {t("audiences.name")} <span className="required">*</span>
          </label>
          <input
            id={`${id}-name`}
            value={name}
            onChange={(e) => setName(e.target.value)}
            aria-invalid={tried && name.trim().length < 2}
          />
        </div>
        <div className="field">
          <label htmlFor={`${id}-gov`}>{t("permissions.gouvernorat")}</label>
          <select id={`${id}-gov`} value={gouvernorat} onChange={(e) => setGouvernorat(e.target.value)}>
            <option value="">{t("permissions.everyGouvernorat")}</option>
            {gouvernorats.list.map((g) => (
              <option key={g.code} value={g.code}>
                {gouvernorats.nameOf(g.code)}
              </option>
            ))}
          </select>
        </div>
        {kind === "team" && (
          <div className="field">
            <label htmlFor={`${id}-team`}>{t("audiences.teamLabel")}</label>
            <input id={`${id}-team`} value={teamLabel} onChange={(e) => setTeamLabel(e.target.value)} />
            <p className="field__hint">{t("audiences.teamLabelHint")}</p>
          </div>
        )}
      </div>
      <MemberPicker onPick={(m) => setMembers((list) => (list.some((x) => x.subject === m.subject) ? list : [...list, m]))} />
      {members.length > 0 && (
        <ul className="chips" aria-label={t("audiences.members")}>
          {members.map((m) => (
            <li key={m.subject} className="tag">
              {m.name ?? m.subject}{" "}
              <button
                type="button"
                className="btn btn--ghost btn--small"
                aria-label={t("audiences.removeMember", { name: m.name ?? m.subject })}
                onClick={() => setMembers((list) => list.filter((x) => x.subject !== m.subject))}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="perm-form__row">
        <button type="submit" className="btn btn--primary" disabled={save.isPending}>
          {t("audiences.save")}
        </button>
        {initial && (
          <button type="button" className="btn btn--danger" disabled={save.isPending} onClick={() => save.mutate(true)}>
            {t("audiences.archive")}
          </button>
        )}
        <button type="button" className="btn" onClick={onDone}>
          {t("common.cancel")}
        </button>
      </div>
      {save.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(save.error))}
        </p>
      )}
    </form>
  );
}

export function AudiencesPanel() {
  const { t } = useTranslation();
  const gouvernorats = useGouvernorats();
  const q = useAudiences();
  const [editing, setEditing] = useState<Audience | "new" | null>(null);
  return (
    <section className="card" aria-labelledby="perm-audiences">
      <div className="page__head">
        <h2 id="perm-audiences">{t("audiences.title")}</h2>
        {editing === null && (
          <button type="button" className="btn btn--primary btn--small" onClick={() => setEditing("new")}>
            {t("audiences.new")}
          </button>
        )}
      </div>
      <p className="muted">{t("audiences.intro")}</p>
      {editing !== null && (
        <AudienceForm
          key={editing === "new" ? "new" : editing.id}
          initial={editing === "new" ? null : editing}
          onDone={() => setEditing(null)}
        />
      )}
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.isSuccess && q.data.length === 0 && <p className="muted">{t("audiences.none")}</p>}
      {q.isSuccess && q.data.length > 0 && (
        <ul className="perm-rules">
          {q.data.map((a) => (
            <li key={a.id} className="perm-rule">
              <p>
                <span className="tag">{t(`audiences.kind.${a.kind}`)}</span> <strong dir="auto">{a.name}</strong>
                {a.gouvernorat_code ? ` · ${gouvernorats.nameOf(a.gouvernorat_code)}` : ""}
                {a.team_label ? ` · ${t("audiences.shift", { label: a.team_label })}` : ""}
              </p>
              <p className="muted">
                {t("audiences.count", { count: a.members.length + a.roster_count })}
                {a.roster_count > 0 ? ` (${t("audiences.roster", { count: a.roster_count })})` : ""} ·{" "}
                {t("audiences.rules", { count: a.rules })}
              </p>
              {a.members.length > 0 && (
                <p className="muted" dir="auto">
                  {a.members.map((m) => m.name ?? m.subject).join("، ")}
                </p>
              )}
              <button type="button" className="btn btn--small" onClick={() => setEditing(a)}>
                {t("audiences.edit")}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
