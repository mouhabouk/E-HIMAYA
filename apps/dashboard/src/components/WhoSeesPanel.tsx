// «Who sees what» (Yamen 2026-11-17, additions/34-visibility-audiences): the two questions of the administrator.
// Who sees this element (every role, group, account and gouvernorat a rule names, with the rule that decides), and
// what this agent sees (what its own rules and groups change from its roles, and why).
import { useQuery } from "@tanstack/react-query";
import { useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import type { Feature, Why } from "../lib/features";
import { useDebounced, useGouvernorats, useLanguage } from "../lib/hooks";
import { ErrorBox, Loading } from "./Feedback";

function useName(features: Feature[]) {
  const lang = useLanguage();
  const byKey = useMemo(() => new Map(features.map((f) => [f.key, f])), [features]);
  return (key: string | null) => {
    if (!key) return "";
    const f = byKey.get(key);
    if (!f) return key;
    const parent = f.parent ? byKey.get(f.parent) : undefined;
    const own = f.names[lang] || f.names.ar;
    return parent ? `${parent.names[lang] || parent.names.ar} › ${own}` : own;
  };
}

/** The reason of one answer, in a sentence: the step of the ladder, the rule's effect and where it sits. */
function Reason({ why, name }: { why: Why; name: (k: string | null) => string }) {
  const { t } = useTranslation();
  const where = why.on && why.on !== why.key ? ` (${name(why.on)})` : "";
  const text =
    why.cause === "rule"
      ? t("who.cause.rule", {
          level: t(`who.level.${why.level ?? "everyone"}`),
          effect: t(`permissions.effects.${why.effect === "grant" ? "grant" : "hide"}`),
        })
      : t(`who.cause.${why.cause}`);
  return (
    <span className="muted">
      {text}
      {where}
      {why.conflict ? ` · ${t("who.conflict")}` : ""}
    </span>
  );
}

function Seen({ visible }: { visible: boolean }) {
  const { t } = useTranslation();
  return (
    <span className={`tag ${visible ? "tag--effect-grant" : "tag--effect-hide"}`}>
      {t(visible ? "who.visible" : "who.hidden")}
    </span>
  );
}

function ByElement({ features }: { features: Feature[] }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const gouvernorats = useGouvernorats();
  const name = useName(features);
  const id = useId();
  const [key, setKey] = useState("");
  const q = useQuery({
    queryKey: ["features", "explain", key],
    queryFn: ({ signal }) => api.featureExplain(key, signal),
    enabled: key !== "",
  });
  const choices = features.filter((f) => f.kind !== "system" && f.kind !== "idea");
  const seeing = q.data?.rows.filter((r) => r.why.visible).length ?? 0;
  return (
    <div className="perm-form">
      <h3>{t("who.byElement")}</h3>
      <div className="field">
        <label htmlFor={id}>{t("who.element")}</label>
        <select id={id} value={key} onChange={(e) => setKey(e.target.value)}>
          <option value="">{t("permissions.choose")}</option>
          {choices.map((f) => (
            <option key={f.key} value={f.key}>
              {t(`permissions.kind.${f.kind}`)}: {name(f.key)}
            </option>
          ))}
        </select>
      </div>
      {q.isFetching && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.isSuccess && (
        <>
          <p className="muted">{t("who.summary", { seeing, total: q.data.rows.length })}</p>
          <ul className="perm-preview">
            {q.data.rows.map((r) => (
              <li key={`${r.kind}-${r.target}-${r.gouvernorat_code ?? ""}`}>
                <span>
                  <strong dir="auto">
                    {r.kind === "role"
                      ? r.target === "*"
                        ? t("permissions.targets.everyone")
                        : t(`roles.${r.target}`)
                      : (r.name ?? r.target)}
                  </strong>{" "}
                  <span className="tag">{t(`who.kind.${r.kind}`)}</span>
                  {r.gouvernorat_code ? ` · ${gouvernorats.nameOf(r.gouvernorat_code)}` : ""}
                  {r.count !== null ? ` · ${t("audiences.count", { count: r.count })}` : ""}
                  <br />
                  <Reason why={r.why} name={name} />
                </span>
                <Seen visible={r.why.visible} />
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function ByAgent({ features }: { features: Feature[] }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const name = useName(features);
  const id = useId();
  const [q, setQ] = useState("");
  const [account, setAccount] = useState<{ id: string; name: string } | null>(null);
  const [all, setAll] = useState(false);
  const search = useDebounced(q.trim(), 300);
  const found = useQuery({
    queryKey: ["accounts", "who-search", search],
    queryFn: ({ signal }) => api.accounts({ q: search }, { signal }),
    enabled: search.length >= 2 && account === null,
  });
  const sees = useQuery({
    queryKey: ["features", "sees", account?.id ?? ""],
    queryFn: ({ signal }) => api.featureSees({ account: account?.id }, signal),
    enabled: account !== null,
  });
  const kinds = useMemo(() => new Map(features.map((f) => [f.key, f.kind])), [features]);
  const rows = (sees.data ?? []).filter((r) => {
    const kind = kinds.get(r.key);
    return kind !== "system" && kind !== "idea" && (all || r.differs);
  });
  return (
    <div className="perm-form">
      <h3>{t("who.byAgent")}</h3>
      {account ? (
        <p>
          <strong dir="auto">{account.name}</strong>{" "}
          <button type="button" className="btn btn--small" onClick={() => setAccount(null)}>
            {t("who.change")}
          </button>
        </p>
      ) : (
        <div className="field">
          <label htmlFor={id}>{t("who.agent")}</label>
          <input id={id} value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("audiences.searchHint")} />
          {found.isSuccess && (
            <ul className="perm-tree">
              {found.data.items.slice(0, 8).map((a) => {
                const label = [a.first_name, a.last_name].filter(Boolean).join(" ") || a.username;
                return (
                  <li key={a.id}>
                    <button type="button" className="btn btn--small" onClick={() => setAccount({ id: a.id, name: label })}>
                      {label}
                    </button>{" "}
                    <span className="muted">{a.roles.map((r) => t(`roles.${r}`)).join("، ")}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
      {account && (
        <label className="checkbox">
          <input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> {t("who.showAll")}
        </label>
      )}
      {sees.isFetching && <Loading />}
      {sees.isError && <ErrorBox error={sees.error} onRetry={() => void sees.refetch()} />}
      {sees.isSuccess && rows.length === 0 && <p className="muted">{t("who.sameAsRole")}</p>}
      {sees.isSuccess && rows.length > 0 && (
        <ul className="perm-preview">
          {rows.map((r) => (
            <li key={r.key}>
              <span>
                <strong>{name(r.key)}</strong>{" "}
                <span className="tag">{t(`permissions.kind.${kinds.get(r.key) ?? "page"}`)}</span>
                <br />
                <Reason why={r} name={name} />
              </span>
              <Seen visible={r.visible} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function WhoSeesPanel({ features }: { features: Feature[] }) {
  const { t } = useTranslation();
  return (
    <section className="card" aria-labelledby="perm-who">
      <h2 id="perm-who">{t("who.title")}</h2>
      <p className="muted">{t("who.ladder")}</p>
      <ByElement features={features} />
      <ByAgent features={features} />
    </section>
  );
}
