// The thresholds that turn a forecast into a suggested weather alert (PUT /weather/rules), on the page of the suggestions
// they produce. The national rules hold the four metrics; a room may give its gouvernorat its own rules, which override
// the national ones there, or return to them. Held by the `weather.rules` key (قاعدة الأزرار).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { useFormat, useGouvernorats } from "../lib/hooks";
import { canEditWeatherRules } from "../lib/roles";
import { RULE_METRICS, RULE_SEVERITIES, rulesKeys, type RuleIn, type RuleMetric, type WeatherRule } from "../lib/weatherRules";

const FIRE_CLASSES = ["low", "moderate", "high", "very_high", "extreme"] as const;
const METRIC_LABEL: Record<RuleMetric, string> = {
  fire_danger: "weather.metric.fire_danger",
  wind_gust: "weather.metric.wind_gust_kmh",
  rain_24h: "weather.metric.rain_24h_mm",
  rain_1h: "weather.metric.rain_1h_mm",
};

/** The rules in force for a scope: its own when it has any, else the national ones. */
function draftOf(rules: WeatherRule[], code: number | null): RuleIn[] {
  const own = rules.filter((r) => r.gouvernorat_code === code);
  const base = own.length > 0 ? own : rules.filter((r) => r.gouvernorat_code === null);
  return RULE_METRICS.map((metric) => {
    const r = base.find((x) => x.metric === metric);
    return { metric, threshold: r?.threshold ?? 0, severity: r?.severity ?? "medium", enabled: r?.enabled ?? false };
  });
}

export function WeatherRulesCard() {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const qc = useQueryClient();
  const fmt = useFormat();
  const geo = useGouvernorats();
  const id = useId();
  const own = user?.identity.gouvernoratCode ?? null;
  const editor = useCan("weather.rules", canEditWeatherRules(user?.identity.roles ?? []));
  const q = useQuery({ queryKey: rulesKeys.all, queryFn: ({ signal }) => api.weatherRules(signal) });
  const [draft, setDraft] = useState<RuleIn[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: (rules: RuleIn[]) => api.setWeatherRules({ gouvernorat_code: own, rules }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: rulesKeys.all });
      setDraft(null);
    },
    onError: (e) => setError(t(errorMessageKey(e))),
  });
  if (!q.data) return null;
  const rules = q.data;
  const hasOwn = own !== null && rules.some((r) => r.gouvernorat_code === own);
  const shown = draft ?? draftOf(rules, own);
  const scope = own === null ? t("weather.rules.national") : t("weather.rules.own", { name: geo.nameOf(own) });
  const set = (i: number, patch: Partial<RuleIn>) => setDraft(shown.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    setError(null);
    save.mutate(shown);
  };
  const value = (r: RuleIn) =>
    r.metric === "fire_danger" ? t(`weather.fireDanger.${FIRE_CLASSES[r.threshold] ?? "low"}`) : fmt.decimal(r.threshold);
  return (
    <section className="card weather-rules" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{t("weather.rules.title")}</h2>
      <p className="muted">
        {t("weather.rules.intro")} {scope}
        {own !== null && !hasOwn && <> · {t("weather.rules.followsNational")}</>}
      </p>
      {draft === null ? (
        <>
          <div className="table-wrap">
            <table className="table table--compact">
              <caption className="visually-hidden">{t("weather.rules.title")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("weather.suggestions.metric")}</th>
                  <th scope="col">{t("weather.suggestions.threshold")}</th>
                  <th scope="col">{t("weather.rules.severity")}</th>
                  <th scope="col">{t("weather.rules.enabled")}</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.metric}>
                    <th scope="row">{t(METRIC_LABEL[r.metric])}</th>
                    <td dir="auto">{value(r)}</td>
                    <td>{t(`weather.rules.sev.${r.severity}`)}</td>
                    <td>{r.enabled ? t("weather.rules.on") : t("weather.rules.off")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {editor && (
            <div className="actions">
              <button type="button" className="btn btn--small" data-feature="weather.rules" onClick={() => setDraft(shown)}>
                {t("sensors.edit")}
              </button>
              {hasOwn && (
                <button
                  type="button"
                  className="btn btn--small btn--ghost"
                  data-feature="weather.rules"
                  disabled={save.isPending}
                  onClick={() => {
                    if (window.confirm(t("weather.rules.confirmNational"))) save.mutate([]);
                  }}
                >
                  {t("weather.rules.backToNational")}
                </button>
              )}
            </div>
          )}
        </>
      ) : (
        <form noValidate onSubmit={submit} data-feature="weather.rules">
          {shown.map((r, i) => (
            <fieldset key={r.metric} className="weather-rules__row">
              <legend>{t(METRIC_LABEL[r.metric])}</legend>
              <div className="field">
                <label htmlFor={`${id}-${r.metric}-t`}>{t("weather.suggestions.threshold")}</label>
                {r.metric === "fire_danger" ? (
                  <select
                    id={`${id}-${r.metric}-t`}
                    value={r.threshold}
                    onChange={(e) => set(i, { threshold: Number(e.target.value) })}
                  >
                    {FIRE_CLASSES.map((c, rank) => (
                      <option key={c} value={rank}>
                        {t(`weather.fireDanger.${c}`)}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    id={`${id}-${r.metric}-t`}
                    type="number"
                    min={0}
                    max={1000}
                    step="any"
                    dir="ltr"
                    value={r.threshold}
                    onChange={(e) => set(i, { threshold: Math.max(0, Math.min(1000, Number(e.target.value) || 0)) })}
                  />
                )}
              </div>
              <div className="field">
                <label htmlFor={`${id}-${r.metric}-s`}>{t("weather.rules.severity")}</label>
                <select
                  id={`${id}-${r.metric}-s`}
                  value={r.severity}
                  onChange={(e) => set(i, { severity: e.target.value as RuleIn["severity"] })}
                >
                  {RULE_SEVERITIES.map((s) => (
                    <option key={s} value={s}>
                      {t(`weather.rules.sev.${s}`)}
                    </option>
                  ))}
                </select>
              </div>
              <label className="checkbox">
                <input type="checkbox" checked={r.enabled} onChange={(e) => set(i, { enabled: e.target.checked })} />{" "}
                {t("weather.rules.enabled")}
              </label>
            </fieldset>
          ))}
          {error && (
            <p className="alert alert--error" role="alert">
              {error}
            </p>
          )}
          <div className="actions">
            <button type="submit" className="btn btn--primary" disabled={save.isPending}>
              {t("weather.rules.save")}
            </button>
            <button type="button" className="btn" onClick={() => setDraft(null)}>
              {t("common.cancel")}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
