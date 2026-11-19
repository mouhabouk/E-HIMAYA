// covers: OS25, the life of a report («حياة البلاغ», Yamen 2026-11-19), on the incident page: the report's line from the
// call to the closing, the line of every unit sent and of every body informed, how long each stage took, and the
// stages log in CSV, Excel and PDF. Read only: a time is corrected in the mission record; closed, the line is frozen.
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import { durations, lifeKeys, toStages, type IncidentLife, type LifeLine } from "../lib/life";
import { useNow } from "../lib/phase9";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { IconTile, Pill, type Tone } from "./Icon";
import { StageTrack } from "./StageTrack";

const STAGE_TONE: Record<string, Tone> = {
  received: "amber",
  dispatched: "navy",
  en_route: "navy",
  on_scene: "teal",
  controlled: "green",
  closed: "slate",
};

/** The pill of the stage a report reached (the incidents list and the panel). */
export function LifeStagePill({ line }: { line: LifeLine }) {
  const { t } = useTranslation();
  const stage = line.stage ?? "received";
  return <Pill tone={STAGE_TONE[stage] ?? "slate"}>{t(`life.stage.${stage}`)}</Pill>;
}

/** The report's line, one row: the incidents list and the large screen's preview. */
export function LifeLineTrack({ line, compact = true }: { line: LifeLine; compact?: boolean }) {
  const { t } = useTranslation();
  const now = useNow(30_000);
  return <StageTrack steps={toStages(line.steps, t, now)} label={t("life.title")} compact={compact} />;
}

function Minutes({ label, value, warn }: { label: string; value: number | null; warn?: boolean }) {
  const { t } = useTranslation();
  return (
    <div className={`life-kpi${warn ? " life-kpi--warn" : ""}`}>
      <span className="life-kpi__label">{label}</span>
      <span className="life-kpi__value">{value == null ? "—" : t("life.minutes", { count: value })}</span>
    </div>
  );
}

export function ReportLifePanel({ incidentId }: { incidentId: string }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const now = useNow(30_000);
  const canExport = useCan("incidents.life_export", true);
  const q = useQuery({
    queryKey: lifeKeys.incident(incidentId),
    queryFn: ({ signal }) => api.incidentLife(incidentId, signal),
    refetchInterval: 30_000,
  });
  const life: IncidentLife | undefined = q.data;
  const d = life ? durations(life.steps, now) : null;
  return (
    <section className="card life-panel" aria-labelledby="sec-life">
      <div className="life-panel__head">
        <h2 id="sec-life">
          <IconTile name="monitoring" tone="navy" size="sm" /> {t("life.title")}
        </h2>
        {life && <LifeStagePill line={life} />}
        {life?.closed && <Pill tone="slate">{t("life.readOnly")}</Pill>}
        {life && canExport && (
          <ExportButtons label={t("life.export")} file={(format) => api.exportLife(incidentId, format)} />
        )}
      </div>
      <p className="muted life-panel__intro">{t(life?.closed ? "life.closedIntro" : "life.intro")}</p>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {life && d && (
        <>
          <StageTrack steps={toStages(life.steps, t, now)} label={t("life.title")} />
          <div className="life-kpis">
            <Minutes label={t("life.kpi.toDispatch")} value={d.toDispatch} warn={!life.closed && d.toDispatch == null} />
            <Minutes label={t("life.kpi.response")} value={d.response} />
            <Minutes label={t("life.kpi.toControl")} value={d.toControl} />
            <Minutes label={t("life.kpi.total")} value={d.total} />
          </div>
          <h3 className="life-panel__sub">
            {t("life.units")} <Pill tone="navy">{life.units.length}</Pill>
          </h3>
          {life.units.length === 0 ? (
            <p className="muted">{t("life.noUnits")}</p>
          ) : (
            <ul className="life-lines">
              {life.units.map((u) => (
                <li key={u.assignment_id} className={`life-line${u.status === "cancelled" ? " life-line--off" : ""}`}>
                  <div className="life-line__head">
                    <IconTile name={u.resource_kind === "ambulance" ? "medicalServices" : "localShipping"} tone="red" size="sm" />
                    <span className="life-line__name">
                      <b>{u.label ?? t(`life.kind.${u.kind}`)}</b>
                      {u.unit_name && <span className="muted"> · {u.unit_name}</span>}
                    </span>
                    {u.status === "cancelled" && <Pill tone="slate">{t("life.cancelled")}</Pill>}
                  </div>
                  <StageTrack steps={toStages(u.steps, t, now, { line: "unit" })} label={u.label ?? undefined} />
                </li>
              ))}
            </ul>
          )}
          {life.partners && life.partners.length > 0 && (
            <>
              <h3 className="life-panel__sub">
                {t("life.partners")} <Pill tone="green">{life.partners.length}</Pill>
              </h3>
              <ul className="life-lines">
                {life.partners.map((p) => (
                  <li key={p.party_id} className="life-line">
                    <div className="life-line__head">
                      <IconTile name="call" tone="green" size="sm" />
                      <span className="life-line__name">
                        <b dir="auto">{p.body_name}</b>
                        {p.official_role && <span className="muted"> · {p.official_role}</span>}
                      </span>
                    </div>
                    <StageTrack steps={toStages(p.steps, t, now, { line: "partner" })} label={p.body_name} />
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </section>
  );
}
