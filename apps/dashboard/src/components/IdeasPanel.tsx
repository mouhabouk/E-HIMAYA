// The axes of the system on the permissions page (Yamen 2026-11-15/16: «كل محور أو فكرة يمكن لمدير النظام أن
// يكشفها أو يحجبها»). Every delivered idea is one axis: hidden for a role or an account, its screens close for them
// only; stopped for everyone, the whole axis stops, its map layers, its background work and its notifications too.
// What never stops (the SOS, the report, the permissions, the audit) is listed below it, locked.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import type { FeatureRule, Idea } from "../lib/features";
import { useLanguage } from "../lib/hooks";
import { localized } from "../lib/localized";
import { reasonValid } from "../lib/phase9";
import { ErrorBox, Loading } from "./Feedback";
import { ReasonField } from "./Phase9Bits";
import {
  NEW_TARGET,
  RuleLine,
  TargetFields,
  targetBody,
  type Target,
} from "./RuleTarget";

const KEY = ["features", "ideas"] as const;
const GROUPS = ["os", "map", "core", "field", "org", "citizen"] as const;
type Filter = "all" | Idea["state"];

function StateTag({ state }: { state: Idea["state"] }) {
  const { t } = useTranslation();
  const tone =
    state === "off"
      ? "tag--level"
      : state === "hidden"
        ? "tag--tip"
        : "tag--ready";
  return (
    <span className={`tag ${tone}`} data-state={state}>
      {t(`ideas.state.${state}`)}
    </span>
  );
}

/** What stopping the axis for everyone stops: its windows, its layers, its loops and the rest. */
function Reach({ idea }: { idea: Idea }) {
  const { t } = useTranslation();
  const lang = useLanguage();
  return (
    <div className="ideas__reach">
      <h4>{t("ideas.reach")}</h4>
      <ul>
        {idea.parts.map((p) => (
          <li key={p.key}>
            {localized(p.names, lang)}{" "}
            <span className="muted">
              · {t(`ideas.surface.${surface(p.group)}`)}
            </span>
          </li>
        ))}
        {idea.layers.map((l) => (
          <li key={`layer-${l}`}>
            {t("ideas.layer", {
              name: t(`ideas.layers.${l}`, { defaultValue: l }),
            })}
          </li>
        ))}
        {idea.loops.map((l) => (
          <li key={`loop-${l}`}>{t("ideas.loop", { name: l })}</li>
        ))}
        {idea.also.map((a) => (
          <li key={a.en}>{localized(a, lang)}</li>
        ))}
      </ul>
      <p className="muted">{t("ideas.keeps")}</p>
    </div>
  );
}

function surface(
  group: string | null,
): "field" | "citizen" | "portal" | "dashboard" {
  if (group === "field_app") return "field";
  if (group === "citizen_app") return "citizen";
  if (group === "portal") return "portal";
  return "dashboard";
}

function IdeaForm({ idea }: { idea: Idea }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const [target, setTarget] = useState<Target>(NEW_TARGET);
  const [until, setUntil] = useState("");
  const [reason, setReason] = useState("");
  const save = useMutation({
    mutationFn: () =>
      api.createFeatureRule({
        feature_key: idea.feature_key,
        effect: "hide",
        ...targetBody(target),
        reason: reason.trim(),
        ends_at: until ? new Date(until).toISOString() : null,
      }),
    onSuccess: () => {
      setReason("");
      void qc.invalidateQueries({ queryKey: ["features"] });
    },
  });
  const ready =
    reasonValid(reason) &&
    (target.kind !== "user" || target.account.trim().length > 0);
  const everyone = target.kind === "everyone";
  return (
    <form
      className="perm-form"
      onSubmit={(e) => {
        e.preventDefault();
        if (ready) save.mutate();
      }}
    >
      {everyone && <Reach idea={idea} />}
      <TargetFields value={target} onChange={setTarget} everyone />
      <div className="field">
        <label htmlFor={`${id}-until`}>{t("systems.until")}</label>
        <input
          id={`${id}-until`}
          type="datetime-local"
          value={until}
          onChange={(e) => setUntil(e.target.value)}
        />
      </div>
      <ReasonField
        label={t("systems.reason")}
        value={reason}
        onChange={setReason}
      />
      <button
        type="submit"
        className={`btn ${everyone ? "btn--danger" : "btn--primary"}`}
        data-feature="permissions.add"
        disabled={!ready || save.isPending}
      >
        {t(everyone ? "ideas.stop" : "ideas.hide")}
      </button>
      {save.isError && (
        <p role="alert" className="field__error">
          {t(errorMessageKey(save.error))}
        </p>
      )}
      {save.isSuccess && <p role="status">{t("systems.applied")}</p>}
    </form>
  );
}

function IdeaRow({ idea, rules }: { idea: Idea; rules: FeatureRule[] }) {
  const { t } = useTranslation();
  const lang = useLanguage();
  const [open, setOpen] = useState(false);
  const counts = {
    screens: idea.parts.length,
    layers: idea.layers.length,
    loops: idea.loops.length,
  };
  return (
    <li
      className={`ideas__row ideas__row--${idea.state}`}
      data-testid={`idea-${idea.key}`}
    >
      <div className="ideas__line">
        <span className="ideas__codes">
          {idea.codes.join(t("common.listSeparator"))}
        </span>
        <strong className="ideas__name">{localized(idea.names, lang)}</strong>
        <span className="muted ideas__counts">
          {t("ideas.counts.screens", { count: counts.screens })}
          {counts.layers > 0 &&
            ` · ${t("ideas.counts.layers", { count: counts.layers })}`}
          {counts.loops > 0 &&
            ` · ${t("ideas.counts.loops", { count: counts.loops })}`}
        </span>
        <StateTag state={idea.state} />
        <button
          type="button"
          className="btn btn--small"
          data-feature="permissions.add"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {t("ideas.act")}
        </button>
      </div>
      {rules.length > 0 && (
        <ul className="system-card__rules">
          {rules.map((r) => (
            <RuleLine key={r.id} rule={r} />
          ))}
        </ul>
      )}
      {open && <IdeaForm idea={idea} />}
    </li>
  );
}

export function IdeasPanel() {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const q = useQuery({
    queryKey: KEY,
    queryFn: ({ signal }) => api.featureIdeas(signal),
  });
  const rules = useQuery({
    queryKey: ["features", "rules", false],
    queryFn: ({ signal }) => api.featureRules(false, signal),
  });
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const id = useId();
  const shown = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return (q.data?.ideas ?? []).filter(
      (i) =>
        (filter === "all" || i.state === filter) &&
        (!needle ||
          i.codes.some((c) => c.toLowerCase().includes(needle)) ||
          localized(i.names, lang).toLowerCase().includes(needle) ||
          i.parts.some((p) =>
            localized(p.names, lang).toLowerCase().includes(needle),
          )),
    );
  }, [q.data, filter, search, lang]);
  const count = (s: Filter) =>
    (q.data?.ideas ?? []).filter((i) => s === "all" || i.state === s).length;
  return (
    <section
      className="card ideas"
      aria-labelledby={`${id}-title`}
      data-testid="ideas-panel"
    >
      <h2 id={`${id}-title`}>{t("ideas.title")}</h2>
      <p className="alert alert--info">{t("ideas.intro")}</p>
      {q.isPending && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {q.data && (
        <>
          <div className="form-row ideas__filters">
            <input
              type="search"
              aria-label={t("ideas.search")}
              placeholder={t("ideas.search")}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <fieldset className="segmented">
              <legend className="visually-hidden">{t("ideas.filter")}</legend>
              {(["all", "shown", "hidden", "off"] as const).map((f) => (
                <label key={f} className="segmented__item">
                  <input
                    type="radio"
                    name={`${id}-filter`}
                    checked={filter === f}
                    onChange={() => setFilter(f)}
                  />
                  <span>{t(`ideas.filters.${f}`, { count: count(f) })}</span>
                </label>
              ))}
            </fieldset>
          </div>
          {GROUPS.map((g) => {
            const items = shown.filter((i) => i.group === g);
            if (items.length === 0) return null;
            return (
              <div key={g} className="ideas__group">
                <h3>{t(`ideas.groups.${g}`)}</h3>
                <ul className="ideas__list">
                  {items.map((i) => (
                    <IdeaRow
                      key={i.key}
                      idea={i}
                      rules={(rules.data ?? []).filter(
                        (r) => r.feature_key === i.feature_key,
                      )}
                    />
                  ))}
                </ul>
              </div>
            );
          })}
          <details className="ideas__core">
            <summary>
              {t("ideas.core", { count: q.data.core_codes.length })}
            </summary>
            <p className="muted">{t("ideas.coreIntro")}</p>
            <ul>
              {q.data.core_codes.map((c) => (
                <li key={c.key}>
                  <strong>{c.key}</strong> · {c.reason}
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
    </section>
  );
}
