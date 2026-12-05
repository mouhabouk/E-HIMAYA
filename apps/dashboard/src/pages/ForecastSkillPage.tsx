// covers: report 20 (ط3, ط4), a tab of the weather suggestions: the forecasts issued kept and compared with what was
// observed (probability of detection, false alarms, lead time) per gouvernorat and hazard, what followed each
// suggestion, and whether each weather incident was warned of.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { ExportButtons } from "../components/ExportButtons";
import { ErrorBox, Loading } from "../components/Feedback";
import { PageTitle } from "../components/PageTitle";
import { SimulationBand } from "../components/StreamBits";
import { useServices } from "../context/services";
import { useFormat, useGouvernorats } from "../lib/hooks";
import { p7Keys } from "../lib/phase7Api";
import { WeatherTabs } from "./FireReadinessPage";

function thisMonth(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

export function ForecastSkillPage() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const geo = useGouvernorats();
  const [month, setMonth] = useState(thisMonth);
  const q = useQuery({
    queryKey: p7Keys.weatherSkill(month),
    queryFn: ({ signal }) => api.weatherSkill(month, signal),
  });
  const pct = (v: number | null) => (v === null ? "—" : fmt.percent(v));
  const data = q.data;
  const simulated =
    !!data &&
    (data.scores.some((s) => s.simulated) ||
      data.suggestions.some((s) => s.simulated));
  const warned = data ? data.incidents.filter((i) => i.warned).length : 0;
  return (
    <div className="page">
      <div className="page__head">
        <PageTitle icon="partlyCloudyDay" tone="sky">
          {t("weather.skill.title")}
        </PageTitle>
      </div>
      <WeatherTabs />
      <p className="muted">{t("weather.skill.intro")}</p>
      <div className="filters__row">
        <div className="field">
          <label htmlFor="skill-month">{t("weather.skill.month")}</label>
          <input
            id="skill-month"
            type="month"
            value={month}
            onChange={(e) => e.target.value && setMonth(e.target.value)}
          />
        </div>
        <ExportButtons
          label={t("weather.skill.export")}
          disabled={!data}
          file={(format) => api.weatherSkillExport(month, format)}
        />
      </div>
      {simulated && <SimulationBand note={t("weather.simBand")} />}
      {q.isPending && <Loading />}
      {q.isError && (
        <ErrorBox error={q.error} onRetry={() => void q.refetch()} />
      )}
      {data && (
        <>
          <section className="card" aria-labelledby="skill-scores">
            <h2 id="skill-scores">{t("weather.skill.scores")}</h2>
            {data.scores.length === 0 ? (
              <p className="muted">{t("weather.skill.noScores")}</p>
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("filters.gouvernorat")}</th>
                      <th scope="col">{t("weather.skill.metric")}</th>
                      <th scope="col">{t("weather.skill.days")}</th>
                      <th scope="col">{t("weather.skill.hits")}</th>
                      <th scope="col">{t("weather.skill.misses")}</th>
                      <th scope="col">{t("weather.skill.falseAlarms")}</th>
                      <th scope="col">{t("weather.skill.pod")}</th>
                      <th scope="col">{t("weather.skill.far")}</th>
                      <th scope="col">{t("weather.skill.lead")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.scores.map((s) => (
                      <tr key={`${s.gouvernorat_code}-${s.metric}`}>
                        <th scope="row">{geo.nameOf(s.gouvernorat_code)}</th>
                        <td>
                          {t(`weather.skill.metricName.${s.metric}`, {
                            defaultValue: s.metric,
                          })}
                        </td>
                        <td>{fmt.number(s.days)}</td>
                        <td>{fmt.number(s.hits)}</td>
                        <td>{fmt.number(s.misses)}</td>
                        <td>{fmt.number(s.false_alarms)}</td>
                        <td>{pct(s.pod)}</td>
                        <td>{pct(s.far)}</td>
                        <td>
                          {s.lead_days === null
                            ? "—"
                            : fmt.decimal(s.lead_days)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
          <section className="card" aria-labelledby="skill-suggestions">
            <h2 id="skill-suggestions">{t("weather.skill.suggestions")}</h2>
            {data.suggestions.length === 0 ? (
              <p className="muted">{t("weather.skill.noSuggestions")}</p>
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("weather.skill.at")}</th>
                      <th scope="col">{t("weather.skill.metric")}</th>
                      <th scope="col">{t("filters.gouvernorat")}</th>
                      <th scope="col">{t("weather.skill.status")}</th>
                      <th scope="col">{t("weather.skill.after")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.suggestions.map((s) => (
                      <tr key={s.id}>
                        <th scope="row">{fmt.dateTime(s.created_at)}</th>
                        <td>
                          {t(`weather.skill.metricName.${s.metric}`, {
                            defaultValue: s.metric,
                          })}
                        </td>
                        <td>
                          {s.gouvernorat_codes
                            .map((c) => geo.nameOf(c))
                            .join("، ")}
                        </td>
                        <td>
                          {t(`weather.skill.state.${s.status}`, {
                            defaultValue: s.status,
                          })}
                        </td>
                        <td>
                          {!s.measured
                            ? t("weather.skill.notMeasured")
                            : s.incidents === 0
                              ? t("weather.skill.nothingAfter")
                              : t("weather.skill.incidentsAfter", {
                                  count: s.incidents,
                                  hours: fmt.decimal(s.first_after_h ?? 0),
                                })}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
          <section className="card" aria-labelledby="skill-incidents">
            <h2 id="skill-incidents">{t("weather.skill.incidents")}</h2>
            <p>
              {t("weather.skill.incidentsSummary", {
                warned,
                total: data.incidents.length,
              })}
            </p>
            {data.incidents.length > 0 && (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{t("weather.skill.at")}</th>
                      <th scope="col">{t("weather.skill.category")}</th>
                      <th scope="col">{t("filters.gouvernorat")}</th>
                      <th scope="col">{t("weather.skill.warned")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.incidents.map((i) => (
                      <tr key={i.incident_id}>
                        <th scope="row">
                          <Link
                            to={`/incidents/${encodeURIComponent(i.incident_id)}`}
                          >
                            {fmt.dateTime(i.opened_at)}
                          </Link>
                        </th>
                        <td>
                          {t(`category.${i.category}`, {
                            defaultValue: i.category,
                          })}
                        </td>
                        <td>{geo.nameOf(i.gouvernorat_code)}</td>
                        <td>
                          {i.warned ? (
                            <span className="tag tag--level-ok">
                              {t("weather.skill.warnedBefore", {
                                hours: fmt.decimal(i.lead_h ?? 0),
                              })}
                            </span>
                          ) : (
                            <span className="tag tag--level-warn">
                              {t("weather.skill.unwarned")}
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
