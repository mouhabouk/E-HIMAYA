import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../../context/services";
import { errorMessageKey } from "../../lib/api";
import {
  BUILDING_COLOURS,
  buildingNo,
  criterionLabel,
  type BuildingColour,
  type BuildingFlag,
  type BuildingGrid,
  type BuildingPriority,
  type BuildingsState,
} from "../../lib/buildings";
import { crisisKeys, type Axis } from "../../lib/crisis";
import { useFormat } from "../../lib/hooks";
import { ErrorBox, Loading } from "../Feedback";
import { Kpi, SimBadge } from "./CrisisBits";

/**
 * OS15 (docs/phase-os15/design-os15.md): the rapid building damage cards of the axis, in the axis's own tab
 * «المباني المتضررة». The teams fill the cards on their phone; the room reads the colours, the people without a
 * night, the shelter gap and its helpers (the order of visit, the estimate of what is not visited yet, the quality
 * questions and the brief for the situation report), opens a building's file and confirms the «building at risk of
 * collapse» address warning. The same buildings are a layer of the axis map and of the disasters map.
 */

const TONE: Record<BuildingColour, string> = { red: "red", yellow: "amber", green: "green" };

export function ColourPill({ colour }: { colour: BuildingColour }) {
  const { t } = useTranslation();
  return <span className={`pill tone-${TONE[colour]} bld-pill`}>{t(`crisis.buildings.colour.${colour}`)}</span>;
}

export function BuildingsPanel({ axis, selected, onSelect }: { axis: Axis; selected: number | null; onSelect: (n: number | null) => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const q = useQuery({
    queryKey: crisisKeys.buildings(axis.id),
    queryFn: ({ signal }) => api.axisBuildings(axis.id, signal),
    refetchInterval: 30_000,
  });
  const grid = useQuery({
    queryKey: crisisKeys.buildingGrid(axis.kind),
    queryFn: ({ signal }) => api.buildingGrid(axis.kind, signal),
    staleTime: Infinity,
    enabled: axis.kind !== "health",
  });
  if (axis.kind === "health") return <p className="ops-empty">{t("crisis.buildings.notForKind")}</p>;
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const s = q.data;
  return (
    <div className="bld">
      <Summary s={s} />
      {s.buildings.length === 0 ? (
        <p className="ops-empty">{t("crisis.buildings.none")}</p>
      ) : (
        <div className="bld__grid">
          <section aria-labelledby="bld-help" className="bld__help">
            <h3 id="bld-help">
              {t("crisis.buildings.helpers")} <span className="pill tone-slate">{t("crisis.buildings.advisory")}</span>
            </h3>
            <Brief text={s.brief} />
            <Priorities items={s.priorities} />
            <Estimate s={s} />
            <Flags items={s.flags} onSelect={onSelect} />
          </section>
          <section aria-labelledby="bld-list" className="bld__list">
            <BuildingsTable s={s} selected={selected} onSelect={onSelect} />
            {selected !== null && <BuildingFileView axisId={axis.id} number={selected} grid={grid.data} onClose={() => onSelect(null)} />}
          </section>
          <section aria-labelledby="bld-sectors" className="bld__sectors">
            <Sectors axisId={axis.id} s={s} />
          </section>
        </div>
      )}
      {s.buildings.length === 0 && s.can_manage && <Sectors axisId={axis.id} s={s} />}
      <p className="muted bld__small">
        <SimBadge /> {t("crisis.buildings.gridSim")}
      </p>
    </div>
  );
}

function Summary({ s }: { s: BuildingsState }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const n = (v: number) => fmt.number(v);
  const total = s.counts.red + s.counts.yellow + s.counts.green;
  return (
    <div className="kpi-row">
      <Kpi label={t("crisis.buildings.red")} value={n(s.counts.red)} tone="red" hint={t("crisis.buildings.redHint")} />
      <Kpi label={t("crisis.buildings.yellow")} value={n(s.counts.yellow)} tone="amber" hint={t("crisis.buildings.yellowHint")} />
      <Kpi label={t("crisis.buildings.green")} value={n(s.counts.green)} tone="green" hint={t("crisis.buildings.cardsHint", { n: s.cards, b: total })} />
      <Kpi
        label={t("crisis.buildings.peopleOut")}
        value={`≈ ${n(s.people_out)}`}
        tone="purple"
        hint={
          s.shelter_free === null
            ? t("crisis.buildings.noShelter")
            : s.shelter_gap > 0
              ? t("crisis.buildings.gap", { n: n(s.shelter_gap), free: n(s.shelter_free) })
              : t("crisis.buildings.noGap", { free: n(s.shelter_free) })
        }
      />
    </div>
  );
}

function Brief({ text }: { text: string }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard.writeText(text).then(() => setCopied(true));
  };
  return (
    <div className="bld__block">
      <h4>{t("crisis.buildings.brief")}</h4>
      <p className="bld__brief" dir="rtl" lang="ar">
        {text}
      </p>
      <button type="button" className="btn btn--small btn--ghost" onClick={copy}>
        {copied ? t("crisis.buildings.copied") : t("crisis.buildings.copy")}
      </button>
    </div>
  );
}

function reasonText(t: (k: string, o?: Record<string, unknown>) => string, p: BuildingPriority): string {
  const parts = p.reason.split(":");
  if (parts[0] === "not_visited") return t("crisis.buildings.reasonNotVisited", { n: parts[1] });
  return t("crisis.buildings.reasonLeft", { n: parts[1], of: parts[3], red: parts[5] });
}

function Priorities({ items }: { items: BuildingPriority[] }) {
  const { t } = useTranslation();
  return (
    <div className="bld__block">
      <h4>{t("crisis.buildings.next")}</h4>
      {items.length === 0 ? (
        <p className="muted bld__small">{t("crisis.buildings.nextNone")}</p>
      ) : (
        <ol className="bld__ranks">
          {items.slice(0, 5).map((p) => (
            <li key={p.sector}>
              <strong dir="auto">{p.sector}</strong>
              <span className="muted bld__small">{reasonText(t, p)}</span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function Estimate({ s }: { s: BuildingsState }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const e = s.estimate;
  const r = (x: { low: number; high: number }) => `${fmt.number(x.low)} – ${fmt.number(x.high)}`;
  return (
    <div className="bld__block">
      <h4>{t("crisis.buildings.estimate")}</h4>
      {!e ? (
        <p className="muted bld__small">{t("crisis.buildings.estimateNone")}</p>
      ) : (
        <>
          <p className="bld__small">{t("crisis.buildings.estimateSeen", { seen: e.seen_buildings, of: e.expected_buildings })}</p>
          <ul className="bld__ranges">
            <li>
              <ColourPill colour="red" /> <bdi dir="ltr">{r(e.red)}</bdi>
            </li>
            <li>
              <ColourPill colour="yellow" /> <bdi dir="ltr">{r(e.yellow)}</bdi>
            </li>
            <li>
              {t("crisis.buildings.peopleOut")} <bdi dir="ltr">{r(e.people_out)}</bdi>
            </li>
          </ul>
          {e.sectors_without_estimate.length > 0 && (
            <p className="muted bld__small">{t("crisis.buildings.noEstimateFor", { names: e.sectors_without_estimate.join("، ") })}</p>
          )}
          <p className="muted bld__small">{t("crisis.buildings.estimateMethod")}</p>
        </>
      )}
    </div>
  );
}

function flagText(t: (k: string, o?: Record<string, unknown>) => string, f: BuildingFlag): string {
  const nos = f.buildings.map(buildingNo).join("، ");
  if (f.kind === "lighter_often") {
    const [name, lighter, all] = f.detail.split(":");
    return t("crisis.buildings.flag.lighter_often", { name, n: lighter, of: all });
  }
  return t(`crisis.buildings.flag.${f.kind}`, { nos, n: f.buildings.length });
}

function Flags({ items, onSelect }: { items: BuildingFlag[]; onSelect: (n: number) => void }) {
  const { t } = useTranslation();
  return (
    <div className="bld__block">
      <h4>{t("crisis.buildings.quality")}</h4>
      {items.length === 0 ? (
        <p className="muted bld__small">{t("crisis.buildings.qualityNone")}</p>
      ) : (
        <ul className="bld__flags">
          {items.map((f, k) => {
            const first = f.buildings[0];
            return (
              <li key={`${f.kind}-${k}`} className={`bld__flag bld__flag--${f.kind}`}>
                <span>{flagText(t, f)}</span>
                {first !== undefined && (
                  <button type="button" className="btn btn--small btn--ghost" onClick={() => onSelect(first)}>
                    {t("crisis.buildings.open", { no: buildingNo(first) })}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function BuildingsTable({ s, selected, onSelect }: { s: BuildingsState; selected: number | null; onSelect: (n: number) => void }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const [only, setOnly] = useState<BuildingColour | "all">("all");
  const rows = s.buildings.filter((b) => only === "all" || b.colour === only).sort((a, b) => rank(b.colour) - rank(a.colour) || a.number - b.number);
  return (
    <>
      <div className="bld__bar">
        <h3 id="bld-list">{t("crisis.buildings.list", { n: s.buildings.length })}</h3>
        <div className="segmented" role="radiogroup" aria-label={t("crisis.buildings.filter")}>
          {(["all", ...BUILDING_COLOURS] as const).map((c) => (
            <label key={c} className="segmented__item">
              <input type="radio" name="bld-filter" checked={only === c} onChange={() => setOnly(c)} />
              <span>{c === "all" ? t("crisis.buildings.all") : t(`crisis.buildings.colour.${c}`)}</span>
            </label>
          ))}
        </div>
      </div>
      <div className="bld__scroll">
        <table className="table table--compact">
          <thead>
            <tr>
              <th scope="col">{t("crisis.buildings.no")}</th>
              <th scope="col">{t("crisis.buildings.address")}</th>
              <th scope="col">{t("crisis.buildings.use")}</th>
              <th scope="col">{t("crisis.buildings.state")}</th>
              <th scope="col">{t("crisis.buildings.dwellings")}</th>
              <th scope="col">{t("crisis.buildings.last")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((b) => (
              <tr key={b.id} aria-selected={selected === b.number} className={selected === b.number ? "is-selected" : undefined}>
                <th scope="row">
                  <button type="button" className="link-button" onClick={() => onSelect(b.number)}>
                    <bdi dir="ltr">{buildingNo(b.number)}</bdi>
                  </button>
                </th>
                <td dir="auto">
                  {b.address}
                  {b.sector && <div className="muted bld__small">{b.sector}</div>}
                </td>
                <td>{t(`crisis.buildings.uses.${b.use}`, { defaultValue: b.use })}</td>
                <td>
                  <ColourPill colour={b.colour} />
                  {b.colour === "yellow" && !b.habitable && <div className="muted bld__small">{t("crisis.buildings.noNight")}</div>}
                  {b.warning_id && <div className="muted bld__small">{t("crisis.buildings.warned")}</div>}
                </td>
                <td>{fmt.number(b.dwellings)}</td>
                <td>
                  {fmt.time(b.last_at)}
                  {b.cards > 1 && <div className="muted bld__small">{t("crisis.buildings.cardsN", { n: b.cards })}</div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {s.sensitive.length > 0 && (
        <p className="alert alert--warning bld__small">
          {t("crisis.buildings.sensitive", {
            list: s.sensitive.map((x) => `${t(`crisis.buildings.uses.${x.use}`, { defaultValue: x.use })} ${x.address}`).join("، "),
          })}
        </p>
      )}
    </>
  );
}

function rank(c: BuildingColour): number {
  return c === "red" ? 2 : c === "yellow" ? 1 : 0;
}

export function BuildingFileView({ axisId, number, grid, onClose }: { axisId: string; number: number; grid: BuildingGrid | undefined; onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: crisisKeys.building(axisId, number), queryFn: ({ signal }) => api.axisBuilding(axisId, number, signal) });
  const warn = useMutation({
    mutationFn: () => api.buildingWarning(axisId, number),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: crisisKeys.buildings(axisId) });
    },
  });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const f = q.data;
  const b = f.building;
  const label = (k: string) => criterionLabel(grid, k, i18n.language);
  return (
    <article className="bld-file card" aria-labelledby="bld-file-title">
      <header className="bld-file__head">
        <h3 id="bld-file-title">
          <bdi dir="ltr">{buildingNo(b.number)}</bdi> · <span dir="auto">{b.address}</span>
        </h3>
        <ColourPill colour={b.colour} />
        <button type="button" className="btn btn--small btn--ghost" onClick={onClose}>
          {t("crisis.buildings.close")}
        </button>
      </header>
      <p className="muted bld__small">
        {t(`crisis.buildings.uses.${b.use}`, { defaultValue: b.use })}
        {b.sector ? ` · ${b.sector}` : ""} · {t("crisis.buildings.people", { n: f.people, d: b.dwellings })}
      </p>
      {f.can_manage && b.colour === "red" && (
        <p>
          {b.warning_id || warn.isSuccess ? (
            <span className="pill tone-red">{t("crisis.buildings.warned")}</span>
          ) : (
            <button type="button" className="btn btn--small btn--danger" onClick={() => warn.mutate()} disabled={warn.isPending}>
              {t("crisis.buildings.warn")}
            </button>
          )}
        </p>
      )}
      {warn.isError && <p className="alert alert--error">{t(errorMessageKey(warn.error))}</p>}
      <h4>{t("crisis.buildings.history", { n: f.history.length })}</h4>
      <ol className="bld-file__history">
        {[...f.history].reverse().map((c) => (
          <li key={c.client_id}>
            <p className="bld-file__line">
              <ColourPill colour={c.colour} />
              <span>{fmt.dateTime(c.device_at)}</span>
              <span className="muted">
                {c.team ?? "—"}
                {c.leader_name ? ` · ${c.leader_name}` : ""}
              </span>
              {c.trapped && <span className="pill tone-red">{t("crisis.buildings.trapped")}</span>}
              {c.spoken && <span className="pill tone-slate">{t("crisis.buildings.spoken")}</span>}
              {c.pinned && <span className="pill tone-slate">{t("crisis.buildings.pinned")}</span>}
            </p>
            {c.colour !== c.suggested && (
              <p className="bld__small">
                {t("crisis.buildings.suggested", { colour: t(`crisis.buildings.colour.${c.suggested}`) })}
                {c.reason ? ` · ${t("crisis.buildings.reason", { reason: c.reason })}` : ""}
              </p>
            )}
            {c.seen.length > 0 && (
              <ul className="bld-file__seen">
                {c.seen.map((k) => (
                  <li key={k} className={c.because.includes(k) ? "is-because" : undefined}>
                    {label(k)}
                  </li>
                ))}
              </ul>
            )}
            {c.restriction && <p className="bld__small">{t("crisis.buildings.restriction", { text: c.restriction })}</p>}
            {c.note && (
              <p className="bld__small muted" dir="auto">
                {c.note}
              </p>
            )}
            {c.photos.length > 0 && (
              <ul className="bld-file__photos">
                {c.photos.map((p) => (
                  <li key={p.id}>
                    {p.url ? (
                      <a href={p.url} target="_blank" rel="noreferrer">
                        <img src={p.url} alt={t("crisis.buildings.photo", { no: buildingNo(b.number) })} loading="lazy" />
                      </a>
                    ) : (
                      <span className="bld-file__nophoto">{t("crisis.buildings.photoPending")}</span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ol>
    </article>
  );
}

function Sectors({ axisId, s }: { axisId: string; s: BuildingsState }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [rows, setRows] = useState<{ name: string; estimated: string }[]>([]);
  const save = useMutation({
    mutationFn: () =>
      api.buildingSectors(
        axisId,
        rows.filter((r) => r.name.trim() && Number(r.estimated) > 0).map((r) => ({ name: r.name.trim(), estimated: Number(r.estimated) })),
      ),
    onSuccess: (state) => {
      qc.setQueryData(crisisKeys.buildings(axisId), state);
      setEditing(false);
    },
  });
  const start = () => {
    setRows(s.sectors.map((x) => ({ name: x.name === "—" ? "" : x.name, estimated: x.estimated ? String(x.estimated) : "" })));
    setEditing(true);
  };
  return (
    <>
      <div className="bld__bar">
        <h3 id="bld-sectors">{t("crisis.buildings.sectors")}</h3>
        {s.can_manage && !editing && (
          <button type="button" className="btn btn--small btn--ghost" onClick={start}>
            {t("crisis.buildings.editSectors")}
          </button>
        )}
      </div>
      {!editing ? (
        s.sectors.length === 0 ? (
          <p className="muted bld__small">{t("crisis.buildings.noSectors")}</p>
        ) : (
          <ul className="bld__sector-list">
            {s.sectors.map((x) => (
              <li key={x.name}>
                <span dir="auto">{x.name}</span>
                <span className="meter" aria-hidden="true">
                  <span style={{ inlineSize: `${x.estimated ? Math.min(100, (x.done / x.estimated) * 100) : 0}%` }} />
                </span>
                <span className="bld__small">
                  <bdi dir="ltr">{x.estimated ? t("crisis.buildings.doneOf", { n: fmt.number(x.done), of: fmt.number(x.estimated) }) : fmt.number(x.done)}</bdi>
                </span>
                <span className="bld__small muted">
                  {t("crisis.buildings.rgy", { r: x.red, y: x.yellow, g: x.green })}
                </span>
              </li>
            ))}
          </ul>
        )
      ) : (
        <form
          className="bld__sector-form"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          {rows.map((r, k) => (
            <div key={k} className="bld__sector-row">
              <input
                className="input"
                aria-label={t("crisis.buildings.sectorName")}
                value={r.name}
                maxLength={80}
                onChange={(e) => setRows(rows.map((x, i) => (i === k ? { ...x, name: e.target.value } : x)))}
              />
              <input
                className="input"
                type="number"
                min={1}
                max={100000}
                aria-label={t("crisis.buildings.sectorEstimated")}
                value={r.estimated}
                onChange={(e) => setRows(rows.map((x, i) => (i === k ? { ...x, estimated: e.target.value } : x)))}
              />
              <button type="button" className="btn btn--small btn--ghost" onClick={() => setRows(rows.filter((_, i) => i !== k))}>
                {t("crisis.buildings.remove")}
              </button>
            </div>
          ))}
          <div className="bld__bar">
            <button type="button" className="btn btn--small btn--ghost" onClick={() => setRows([...rows, { name: "", estimated: "" }])}>
              {t("crisis.buildings.addSector")}
            </button>
            <button type="submit" className="btn btn--small btn--primary" disabled={save.isPending}>
              {t("crisis.buildings.saveSectors")}
            </button>
            <button type="button" className="btn btn--small btn--ghost" onClick={() => setEditing(false)}>
              {t("crisis.buildings.cancel")}
            </button>
          </div>
          {save.isError && <p className="alert alert--error">{t(errorMessageKey(save.error))}</p>}
          <p className="muted bld__small">{t("crisis.buildings.sectorsHelp")}</p>
        </form>
      )}
    </>
  );
}
