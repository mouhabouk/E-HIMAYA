// OS26 (Yamen 2026-11-19, additions/41-field-map): the shared intervention field map, a section of the incident file
// (integration first: no page of its own). The field commander and the head of the regional room draw; whoever sees the
// intervention watches. Built on what exists: the vehicles and the roll-call teams are the field layers of the
// interactive map (same source, same rights), the hot-zone alert names the roll call (OS7), the dangerous addresses are
// the OS8 warnings, the coverage card reads the live coverage (OS3). Frozen with the intervention.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import {
  anchorOf,
  areaM2,
  bearingDeg,
  compass,
  distanceM,
  fieldDrawingKeys,
  geometryOf,
  newUid,
  pathM,
  replayAt,
  symbolName,
  walkMinutes,
  type FieldDrawing,
  type FieldMap,
  type FieldSymbol,
  type Position,
} from "../lib/fieldDrawing";
import type { BBox } from "../lib/filters";
import { awKeys } from "../lib/addressWarnings";
import { fleetKeys } from "../lib/fleet";
import { useFormat, useLanguage } from "../lib/hooks";
import { canReadCoverage } from "../lib/roles";
import { useAuth } from "../context/auth";
import type { CanvasShape } from "./FieldMapCanvas";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { Icon } from "./Icon";
import { Stepper } from "./Stepper";

const LazyCanvas = lazy(() => import("./FieldMapCanvas").then((m) => ({ default: m.FieldMapCanvas })));

const SOFT = new Set(["warm_zone", "perimeter"]);
const ALERT = "#b91c1c";
const VEHICLE = "#1f3fa0";
const TEAM = "#7838a0";
const WARNING = "#b06f00";

type Mode = { kind: "idle" } | { kind: "draw"; symbol: FieldSymbol; vertices: Position[] } | { kind: "measure"; points: Position[] };

function boundsOf(map: FieldMap): BBox | null {
  const pts: Position[] = [];
  const c = map.incident.centroid;
  if (c) pts.push([c.lon, c.lat]);
  for (const d of map.drawings) {
    const g = d.geometry;
    if (g.type === "Point") pts.push(g.coordinates);
    else if (g.type === "LineString") pts.push(...g.coordinates);
    else pts.push(...(g.coordinates[0] ?? []));
  }
  if (pts.length === 0) return null;
  const lons = pts.map((p) => p[0]);
  const lats = pts.map((p) => p[1]);
  const pad = 0.003;
  return [Math.min(...lons) - pad, Math.min(...lats) - pad, Math.max(...lons) + pad, Math.max(...lats) + pad];
}

/** The measure of a drawing as words (metres, square metres, the position of a point). */
function useMeasure() {
  const { t } = useTranslation();
  const fmt = useFormat();
  return (d: Pick<FieldDrawing, "geometry" | "length_m" | "area_m2" | "perimeter_m">): string => {
    if (d.length_m !== null) return t("fieldDrawing.measure.length", { m: fmt.number(Math.round(d.length_m)) });
    if (d.area_m2 !== null)
      return t("fieldDrawing.measure.area", {
        m2: fmt.number(Math.round(d.area_m2)),
        m: fmt.number(Math.round(d.perimeter_m ?? 0)),
      });
    const [lon, lat] = anchorOf(d.geometry);
    return `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
  };
}

export function FieldMapPanel({ incidentId, styleUrl, dir }: { incidentId: string; styleUrl: string | null; dir: "rtl" | "ltr" }) {
  const { t } = useTranslation();
  const lang = useLanguage();
  const fmt = useFormat();
  const measure = useMeasure();
  const { api } = useServices();
  const { user } = useAuth();
  const qc = useQueryClient();
  const headingId = useId();
  const textId = useId();
  const countId = useId();
  const replayId = useId();
  const [mode, setMode] = useState<Mode>({ kind: "idle" });
  const [text, setText] = useState("");
  const [count, setCount] = useState(1);
  const [selected, setSelected] = useState<string | null>(null);
  const [replay, setReplay] = useState<number | null>(null);
  const [editing, setEditing] = useState<{ id: string; text: string; version: number } | null>(null);
  const [proposing, setProposing] = useState<{ id: string; category: string; description: string } | null>(null);
  const canAdd = useCan("field_drawing.add", true);
  const canEdit = useCan("field_drawing.edit", true);
  const canDelete = useCan("field_drawing.delete", true);
  const canPropose = useCan("field_drawing.propose", true);
  const canHistory = useCan("field_drawing.history", true);
  const roles = user?.identity.roles ?? [];

  const query = useQuery({
    queryKey: fieldDrawingKeys.map(incidentId),
    queryFn: ({ signal }) => api.fieldDrawingMap(incidentId, signal),
    // The phones and the board poll it, as the roll call does; the live channel reloads it at once.
    refetchInterval: 20_000,
  });
  const map = query.data;
  const history = useQuery({
    queryKey: fieldDrawingKeys.history(incidentId),
    queryFn: ({ signal }) => api.fieldDrawingHistory(incidentId, signal),
    enabled: replay !== null && canHistory,
  });
  const coverage = useQuery({
    queryKey: fleetKeys.coverage(map?.incident.gouvernorat_code ?? null),
    queryFn: ({ signal }) => api.coverage(map?.incident.gouvernorat_code ?? null, signal),
    enabled: Boolean(map && map.incident.gouvernorat_code && !map.incident.frozen && canReadCoverage(roles)),
    staleTime: 60_000,
  });
  const awCategories = useQuery({
    queryKey: awKeys.categories,
    queryFn: ({ signal }) => api.awCategories(signal),
    enabled: proposing !== null,
  });

  const done = () => void qc.invalidateQueries({ queryKey: fieldDrawingKeys.all });
  const add = useMutation({
    mutationFn: (body: Parameters<typeof api.addFieldDrawing>[1]) => api.addFieldDrawing(incidentId, body),
    onSuccess: () => {
      setMode({ kind: "idle" });
      setText("");
      setCount(1);
      done();
    },
  });
  const edit = useMutation({
    mutationFn: (e: { id: string; text: string; version: number }) =>
      api.editFieldDrawing(e.id, { text: e.text, version: e.version }),
    onSuccess: () => {
      setEditing(null);
      done();
    },
  });
  const remove = useMutation({ mutationFn: (id: string) => api.deleteFieldDrawing(id), onSuccess: done });
  const propose = useMutation({
    mutationFn: (p: { id: string; category: string; description: string }) =>
      api.proposeFieldWarning(p.id, { category: p.category, description: p.description }),
    onSuccess: () => {
      setProposing(null);
      done();
    },
  });

  const symbols = useMemo(() => new Map((map?.symbols ?? []).map((s) => [s.key, s])), [map?.symbols]);
  const bounds = map ? boundsOf(map) : null;

  const shapes = useMemo<CanvasShape[]>(() => {
    if (!map) return [];
    const out: CanvasShape[] = [];
    if (replay !== null && history.data) {
      for (const e of replayAt(history.data, replay).values()) {
        if (!e.geometry) continue;
        out.push({ id: e.drawing_id, geometry: e.geometry, colour: symbols.get(e.symbol)?.colour ?? "#5b6478", dashed: SOFT.has(e.symbol) });
      }
      return out;
    }
    for (const d of map.drawings) {
      out.push({
        id: d.id,
        geometry: d.geometry,
        colour: symbols.get(d.symbol)?.colour ?? "#5b6478",
        dashed: SOFT.has(d.symbol),
        selected: d.id === selected,
      });
    }
    for (const v of map.vehicles ?? [])
      out.push({ id: `v-${v.id}`, geometry: { type: "Point", coordinates: [v.location.lon, v.location.lat] }, colour: VEHICLE, role: "vehicle" });
    for (const tm of map.teams ?? [])
      if (tm.location)
        out.push({ id: `t-${tm.id}`, geometry: { type: "Point", coordinates: [tm.location.lon, tm.location.lat] }, colour: TEAM, role: "team" });
    for (const w of map.warnings)
      out.push({ id: `w-${w.marker_id}`, geometry: { type: "Point", coordinates: [w.location.lon, w.location.lat] }, colour: WARNING, role: "warning" });
    for (const a of map.alerts)
      out.push({ id: `a-${a.assignment_id}`, geometry: { type: "Point", coordinates: [a.location.lon, a.location.lat] }, colour: ALERT, role: "alert" });
    if (mode.kind === "draw" && mode.vertices.length > 0) {
      const g =
        mode.symbol.shape === "point" || mode.vertices.length === 1
          ? ({ type: "Point", coordinates: mode.vertices[0] as Position } as const)
          : { type: "LineString" as const, coordinates: [...mode.vertices, ...(mode.symbol.shape === "area" && mode.vertices.length > 2 ? [mode.vertices[0] as Position] : [])] };
      out.push({ id: "draft", geometry: g, colour: mode.symbol.colour, role: "draft", dashed: true });
    }
    if (mode.kind === "measure" && mode.points.length > 0)
      out.push({
        id: "measure",
        geometry: mode.points.length === 1 ? { type: "Point", coordinates: mode.points[0] as Position } : { type: "LineString", coordinates: mode.points },
        colour: "#111827",
        role: "measure",
        dashed: true,
      });
    return out;
  }, [map, symbols, selected, mode, replay, history.data]);

  if (query.isPending) return <section className="card"><Loading /></section>;
  if (query.isError || !map?.incident)
    return (
      <section className="card">
        <ErrorBox error={query.error} onRetry={() => void query.refetch()} />
      </section>
    );

  const frozen = map.incident.frozen;
  const drawing = canAdd && map.can_draw && !frozen;
  const pick =
    mode.kind === "draw"
      ? (lon: number, lat: number) =>
          setMode((m) =>
            m.kind !== "draw" ? m : { ...m, vertices: m.symbol.shape === "point" ? [[lon, lat]] : [...m.vertices, [lon, lat]] },
          )
      : mode.kind === "measure"
        ? (lon: number, lat: number) => setMode((m) => (m.kind !== "measure" ? m : { kind: "measure", points: [...m.points, [lon, lat]] }))
        : undefined;
  const draft = mode.kind === "draw" ? geometryOf(mode.symbol.shape, mode.vertices) : null;
  const save = () => {
    if (mode.kind !== "draw" || !draft) return;
    add.mutate({
      client_uid: newUid(),
      symbol: mode.symbol.key,
      geometry: draft,
      text: text.trim() || null,
      count: mode.symbol.counted ? count : null,
    });
  };
  const measured =
    mode.kind === "measure" && mode.points.length >= 2
      ? (() => {
          const a = mode.points[0] as Position;
          const b = mode.points[mode.points.length - 1] as Position;
          const total = pathM(mode.points);
          const bearing = bearingDeg(a, b);
          return {
            metres: Math.round(total),
            straight: Math.round(distanceM(a, b)),
            bearing: Math.round(bearing),
            compass: t(`fieldDrawing.compass.${compass(bearing)}`),
            walk: walkMinutes(total),
            area: mode.points.length >= 3 ? Math.round(areaM2(mode.points)) : null,
          };
        })()
      : null;
  const events = history.data ?? [];
  const first = events[0] ? new Date(events[0].at).getTime() : null;
  const last = events.length ? new Date((events[events.length - 1] as (typeof events)[number]).at).getTime() : null;
  const coverageAlerts = coverage.data?.alerts ?? [];
  const committed = new Set((map.vehicles ?? []).map((v) => v.id));
  const suggestions = (coverage.data?.suggestions ?? []).slice(0, 3);

  return (
    <section className="card field-map" aria-labelledby={headingId} id="field-map">
      <div className="card__head">
        <h2 id={headingId}>
          <Icon name="map" /> {t("fieldDrawing.title")}
        </h2>
        {frozen && (
          <span className="chip chip--closed" title={t("fieldDrawing.frozenHint")}>
            {t("fieldDrawing.frozen")}
          </span>
        )}
      </div>
      {frozen && <p className="muted">{t("fieldDrawing.frozenHint")}</p>}

      {map.alerts.length > 0 && (
        <div className="alert alert--error" role="alert">
          <strong>{t("fieldDrawing.alert.title")}</strong>
          <ul>
            {map.alerts.map((a) => (
              <li key={a.assignment_id}>
                {t("fieldDrawing.alert.line", { team: a.label, zone: a.zone_text ?? t("fieldDrawing.alert.hotZone"), at: fmt.time(a.at) })}
              </li>
            ))}
          </ul>
          <Link to={`/par?incident=${encodeURIComponent(incidentId)}`}>{t("fieldDrawing.alert.open")}</Link>
        </div>
      )}

      {drawing && (
        <div className="field-map__tools" role="group" aria-label={t("fieldDrawing.tools")}>
          <fieldset className="chips">
            <legend>{t("fieldDrawing.symbols")}</legend>
            {map.symbols
              .filter((s) => s.active)
              .map((s) => (
                <label key={s.key} className="chip-toggle" data-feature="field_drawing.add">
                  <input
                    type="radio"
                    name={`${headingId}-tool`}
                    checked={mode.kind === "draw" && mode.symbol.key === s.key}
                    onChange={() => setMode({ kind: "draw", symbol: s, vertices: [] })}
                  />
                  <span>
                    <span className="swatch" style={{ background: s.colour }} aria-hidden="true" /> {symbolName(s, lang)}
                  </span>
                </label>
              ))}
            <label className="chip-toggle">
              <input
                type="radio"
                name={`${headingId}-tool`}
                checked={mode.kind === "measure"}
                onChange={() => setMode({ kind: "measure", points: [] })}
              />
              <span>
                {t("fieldDrawing.measureTool")}
              </span>
            </label>
          </fieldset>
          {mode.kind === "draw" && (
            <div className="field-map__draft">
              <p className="muted">{t(`fieldDrawing.hint.${mode.symbol.shape}`)}</p>
              <label htmlFor={textId}>{mode.symbol.key === "sector" ? t("fieldDrawing.sectorLeader") : t("fieldDrawing.text")}</label>
              <input id={textId} value={text} maxLength={300} dir="auto" onChange={(e) => setText(e.target.value)} />
              {mode.symbol.counted && (
                <>
                  <label htmlFor={countId}>{t("fieldDrawing.count")}</label>
                  <Stepper id={countId} value={count} min={1} max={999} label={t("fieldDrawing.count")} onChange={setCount} />
                </>
              )}
              <div className="actions">
                <button data-feature="field_drawing.add" type="button" className="btn btn--primary btn--small" disabled={!draft || add.isPending} onClick={save}>
                  {t("fieldDrawing.save")}
                </button>
                <button
                  type="button"
                  className="btn btn--small"
                  disabled={mode.vertices.length === 0}
                  onClick={() => setMode({ ...mode, vertices: mode.vertices.slice(0, -1) })}
                >
                  {t("fieldDrawing.undo")}
                </button>
                <button type="button" className="btn btn--small" onClick={() => setMode({ kind: "idle" })}>
                  {t("common.cancel")}
                </button>
              </div>
              {add.isError && <ErrorBox error={add.error} />}
            </div>
          )}
        </div>
      )}
      {!drawing && !frozen && (
        <button
          type="button"
          className="btn btn--small"
          aria-pressed={mode.kind === "measure"}
          onClick={() => setMode(mode.kind === "measure" ? { kind: "idle" } : { kind: "measure", points: [] })}
        >
          {t("fieldDrawing.measureTool")}
        </button>
      )}
      {measured && (
        <p className="field-map__measure" aria-live="polite">
          {t("fieldDrawing.measure.result", {
            m: fmt.number(measured.metres),
            straight: fmt.number(measured.straight),
            bearing: measured.bearing,
            compass: measured.compass,
            walk: measured.walk,
          })}
          {measured.area !== null && ` · ${t("fieldDrawing.measure.areaOnly", { m2: fmt.number(measured.area) })}`}
        </p>
      )}

      {bounds ? (
        <Suspense fallback={<Loading />}>
          <LazyCanvas
            shapes={shapes}
            bounds={bounds}
            ariaLabel={t("fieldDrawing.mapLabel")}
            styleUrl={styleUrl}
            onPick={pick}
            frozen={frozen}
          />
        </Suspense>
      ) : (
        <p className="muted">{t("common.notAvailable")}</p>
      )}
      <p className="muted field-map__legend" dir={dir}>
        <span className="swatch" style={{ background: VEHICLE }} aria-hidden="true" /> {t("fieldDrawing.legend.vehicles")}{" "}
        <span className="swatch" style={{ background: TEAM }} aria-hidden="true" /> {t("fieldDrawing.legend.teams")}{" "}
        <span className="swatch" style={{ background: WARNING }} aria-hidden="true" /> {t("fieldDrawing.legend.warnings")}{" "}
        <span className="swatch" style={{ background: ALERT }} aria-hidden="true" /> {t("fieldDrawing.legend.alerts")}
      </p>

      {canHistory && (
        <div className="field-map__replay">
          <button type="button" className="btn btn--small" aria-pressed={replay !== null} onClick={() => setReplay(replay === null ? Date.now() : null)}>
            <Icon name="playArrow" /> {replay === null ? t("fieldDrawing.replay") : t("fieldDrawing.replayStop")}
          </button>
          {replay !== null && first !== null && last !== null && (
            <>
              <label htmlFor={replayId}>{t("fieldDrawing.replayAt", { at: fmt.dateTime(new Date(replay).toISOString()) })}</label>
              <input id={replayId} type="range" min={first} max={last} step={1000} value={Math.min(Math.max(replay, first), last)} onChange={(e) => setReplay(Number(e.target.value))} />
            </>
          )}
        </div>
      )}

      <div className="field-map__head">
        <h3>{t("fieldDrawing.elements", { count: map.drawings.length })}</h3>
        <ExportButtons label={t("fieldDrawing.elementsExport")} file={(format) => api.exportFieldDrawings(incidentId, format)} />
      </div>
      {map.drawings.length === 0 ? (
        <p className="muted">{t("fieldDrawing.empty")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">{t("fieldDrawing.col.symbol")}</th>
                <th scope="col">{t("fieldDrawing.col.text")}</th>
                <th scope="col">{t("fieldDrawing.col.measure")}</th>
                <th scope="col">{t("fieldDrawing.col.by")}</th>
                <th scope="col">{t("fieldDrawing.col.at")}</th>
                <th scope="col">
                  <span className="visually-hidden">{t("fieldDrawing.actions")}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {map.drawings.map((d) => {
                const s = symbols.get(d.symbol);
                return (
                  <tr key={d.id} aria-selected={d.id === selected} onClick={() => setSelected(d.id === selected ? null : d.id)}>
                    <td>
                      <span className="swatch" style={{ background: s?.colour }} aria-hidden="true" /> {symbolName(s, lang) || d.symbol}
                      {d.count !== null && ` (${fmt.number(d.count)})`}
                      {d.late && <span className="chip chip--severity-medium">{t("fieldDrawing.late")}</span>}
                      {d.aw_marker_id && <span className="chip chip--closed">{t("fieldDrawing.proposed")}</span>}
                    </td>
                    <td dir="auto">
                      {editing?.id === d.id ? (
                        <input
                          aria-label={t("fieldDrawing.text")}
                          value={editing.text}
                          maxLength={300}
                          dir="auto"
                          onChange={(e) => setEditing({ ...editing, text: e.target.value })}
                        />
                      ) : (
                        d.text
                      )}
                    </td>
                    <td>{measure(d)}</td>
                    <td>
                      {d.by_name ?? ""} · {t(`fieldDrawing.by.${d.by_kind}`)}
                    </td>
                    <td>{fmt.time(d.drawn_at)}</td>
                    <td className="actions">
                      {!frozen && canEdit && map.can_draw && (
                        editing?.id === d.id ? (
                          <button data-feature="field_drawing.edit" type="button" className="btn btn--small" disabled={edit.isPending} onClick={() => edit.mutate(editing)}>
                            {t("fieldDrawing.saveText")}
                          </button>
                        ) : (
                          <button data-feature="field_drawing.edit" type="button" className="btn btn--small" onClick={() => setEditing({ id: d.id, text: d.text ?? "", version: d.version })}>
                            <Icon name="edit" /> {t("fieldDrawing.edit")}
                          </button>
                        )
                      )}
                      {!frozen && canDelete && map.can_draw && (
                        <button data-feature="field_drawing.delete" type="button" className="btn btn--small btn--danger" disabled={remove.isPending} onClick={() => remove.mutate(d.id)}>
                          <Icon name="delete" /> {t("fieldDrawing.delete")}
                        </button>
                      )}
                      {!frozen && canPropose && map.can_propose && s?.shape === "area" && !d.aw_marker_id && (
                        <button
                          data-feature="field_drawing.propose"
                          type="button"
                          className="btn btn--small"
                          onClick={() => setProposing({ id: d.id, category: "", description: d.text ?? "" })}
                        >
                          {t("fieldDrawing.propose")}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {(edit.isError || remove.isError) && <ErrorBox error={edit.error ?? remove.error} />}

      {proposing && (
        <form
          className="field-map__propose"
          onSubmit={(e) => {
            e.preventDefault();
            propose.mutate(proposing);
          }}
        >
          <h3>{t("fieldDrawing.proposeTitle")}</h3>
          <label>
            {t("fieldDrawing.proposeCategory")}
            <select required value={proposing.category} onChange={(e) => setProposing({ ...proposing, category: e.target.value })}>
              <option value="">—</option>
              {(awCategories.data ?? [])
                .filter((c) => !c.personal)
                .map((c) => (
                  <option key={c.key} value={c.key}>
                    {c.name}
                  </option>
                ))}
            </select>
          </label>
          <label>
            {t("fieldDrawing.proposeDescription")}
            <textarea required minLength={3} maxLength={500} dir="auto" value={proposing.description} onChange={(e) => setProposing({ ...proposing, description: e.target.value })} />
          </label>
          <div className="actions">
            <button data-feature="field_drawing.propose" type="submit" className="btn btn--primary btn--small" disabled={propose.isPending}>
              {t("fieldDrawing.proposeSend")}
            </button>
            <button type="button" className="btn btn--small" onClick={() => setProposing(null)}>
              {t("common.cancel")}
            </button>
          </div>
          {propose.isError && <ErrorBox error={propose.error} />}
        </form>
      )}

      {map.warnings.length > 0 && (
        <>
          <h3>{t("fieldDrawing.warnings")}</h3>
          <ul className="list">
            {map.warnings.map((w) => (
              <li key={w.marker_id}>
                <strong>{w.category_name}</strong> · <span dir="auto">{w.address}</span> · {t("fieldDrawing.distance", { m: fmt.number(w.distance_m) })}
                {w.inside && (
                  <span className="chip chip--severity-medium">
                    {t("fieldDrawing.insideZone", { zone: symbolName(symbols.get(map.drawings.find((d) => d.id === w.inside)?.symbol ?? ""), lang) })}
                  </span>
                )}
                {w.critical && <span className="chip chip--severity-high">{t("fieldDrawing.critical")}</span>}
              </li>
            ))}
          </ul>
        </>
      )}

      {coverage.data && (
        <div className="field-map__coverage">
          <h3>{t("fieldDrawing.coverage.title")}</h3>
          <p>
            {t("fieldDrawing.coverage.committed", { count: committed.size })} ·{" "}
            {coverageAlerts.length === 0
              ? t("fieldDrawing.coverage.ok")
              : t("fieldDrawing.coverage.gaps", {
                  count: coverageAlerts.length,
                  population: fmt.number(coverageAlerts.reduce((s, a) => s + a.population, 0)),
                })}
          </p>
          {suggestions.length > 0 && (
            <ul className="list">
              {suggestions.map((s) => (
                <li key={`${s.vehicle_id}-${s.to_unit_id}`}>
                  {t("fieldDrawing.coverage.suggestion", { vehicle: s.label, from: s.from_unit, to: s.to_unit, population: fmt.number(s.gain_population) })}
                </li>
              ))}
            </ul>
          )}
          <Link to="/coverage">{t("fieldDrawing.coverage.open")}</Link>
        </div>
      )}
    </section>
  );
}
