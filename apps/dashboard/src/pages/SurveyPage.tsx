// covers: FS1 (Yamen 2026-11-16, additions/29-field-survey, docs/phase-fs/design-fs.md): the field survey, the system
// administrator's screen. The layers and their kinds (merge distance, card fields), a layer of the map called up, who
// surveys each layer and the mapping team it is lent to, the survey map with the merge circles, the conflicts and
// duplicates with their buttons (both right, move to a layer, delete, two points, merge, split), the proposal and the
// card of each point, points added by hand or from a file read against the map, the integrity check, registering on
// the interactive map (shown or kept hidden) and deleting. Every delete asks for a confirmation.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExportButtons } from "../components/ExportButtons";
import type { ExportFormat } from "../lib/exports";
import { Suspense, useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ErrorBox, Loading } from "../components/Feedback";
import { Icon, Pill } from "../components/Icon";
import { LazyMapView } from "../components/LazyMap";
import type { MapPoi, MapPolygon } from "../components/MapView";
import { PageTitle } from "../components/PageTitle";
import { useServices } from "../context/services";
import { directionOf } from "../i18n";
import { errorMessageKey, isApiError } from "../lib/api";
import type { BBox } from "../lib/filters";
import { useGouvernorats, useLanguage } from "../lib/hooks";
import { saveDownload } from "../lib/layersApi";
import { iconPathOf } from "../components/MapDataLayers";
import {
  ACTIONS,
  AUDIENCES,
  DESTRUCTIVE,
  FIELD_TYPES,
  KIND_TONE,
  LAYER_ICONS,
  PALETTE,
  PROPOSAL_TONE,
  circle,
  coords,
  keyFrom,
  parsePoints,
  surveyKeys,
  type Action,
  type Assignee,
  type Audience,
  type Conflict,
  type FieldDef,
  type Overview,
  type PointIn,
  type SurveyLayer,
  type SurveyPoint,
  text,
} from "../lib/survey";

const TABS = [
  "layers",
  "assign",
  "map",
  "conflicts",
  "proposal",
  "publish",
] as const;
type Tab = (typeof TABS)[number];
const TUNISIA: BBox = [7.5, 30.2, 11.6, 37.6];

function useSurvey() {
  return useServices().api.survey;
}

/** The message of a refusal: the survey's own codes first, then the common ones. */
function useErr() {
  const { t } = useTranslation();
  return (e: unknown): string => {
    const detail = isApiError(e) ? e.detail : null;
    const code =
      typeof detail === "string"
        ? detail
        : (detail as { code?: string } | null)?.code;
    return code
      ? t(`survey.errors.${code}`, { defaultValue: t(errorMessageKey(e)) })
      : t(errorMessageKey(e));
  };
}

/** A confirmation before a step that removes or changes something for good (Yamen 2026-11-16: every delete). */
function Confirm({
  title,
  children,
  confirmLabel,
  danger = false,
  disabled = false,
  onConfirm,
  onCancel,
}: {
  title: string;
  children?: ReactNode;
  confirmLabel: string;
  danger?: boolean;
  disabled?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="survey-confirm" role="alertdialog" aria-label={title}>
      <p className="survey-confirm__title">
        <Icon name="warning" size={18} /> {title}
      </p>
      {children}
      <div className="form-actions">
        <button
          type="button"
          className={`btn ${danger ? "btn--danger" : "btn--primary"}`}
          disabled={disabled}
          onClick={onConfirm}
        >
          {confirmLabel}
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          {t("survey.cancel")}
        </button>
      </div>
    </div>
  );
}

function Coord({ lat, lon }: { lat: number; lon: number }) {
  return (
    <span className="survey-coord" dir="ltr">
      {coords(lat, lon)}
    </span>
  );
}

export function SurveyPage() {
  const { t } = useTranslation();
  const sv = useSurvey();
  const overview = useQuery({
    queryKey: surveyKeys.overview,
    queryFn: ({ signal }) => sv.overview(signal),
  });
  const [tab, setTab] = useState<Tab>("layers");
  const [layerId, setLayerId] = useState<string>("");
  if (overview.isLoading) return <Loading />;
  if (overview.error)
    return (
      <ErrorBox
        error={overview.error}
        onRetry={() => void overview.refetch()}
      />
    );
  const data = overview.data as Overview;
  const layer = data.layers.find((l) => l.id === layerId) ?? data.layers[0];
  const tabs = data.can_manage
    ? TABS
    : TABS.filter((k) => k !== "layers" && k !== "assign");
  const current = (tabs as readonly Tab[]).includes(tab) ? tab : tabs[0];
  return (
    <div className="page survey-page">
      <div className="page__head">
        <PageTitle icon="addLocationAlt" tone="teal">
          {t("survey.title")}
        </PageTitle>
      </div>
      <p className="muted">
        {data.can_manage ? t("survey.intro") : t("survey.introTeam")}
      </p>
      {data.layers.length > 0 && (
        <label className="field survey-layer-pick">
          <span>{t("survey.layer")}</span>
          <select
            value={layer?.id ?? ""}
            onChange={(e) => setLayerId(e.target.value)}
          >
            {data.layers.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name} · {l.radius_m} {t("survey.m")}
              </option>
            ))}
          </select>
        </label>
      )}
      <div role="tablist" aria-label={t("survey.tabs.label")} className="tabs">
        {tabs.map((k) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={current === k}
            className={`tabs__tab${current === k ? " tabs__tab--active" : ""}`}
            onClick={() => setTab(k)}
          >
            {t(`survey.tabs.${k}`)}
          </button>
        ))}
      </div>
      {current === "layers" && (
        <LayersTab data={data} onPick={(id) => setLayerId(id)} />
      )}
      {!layer && current !== "layers" && (
        <p className="muted">{t("survey.noLayer")}</p>
      )}
      {layer && current === "assign" && <AssignTab layer={layer} data={data} />}
      {layer && current === "map" && <MapTab layer={layer} />}
      {layer && current === "conflicts" && (
        <ConflictsTab layer={layer} layers={data.layers} />
      )}
      {layer && current === "proposal" && <ProposalTab layer={layer} />}
      {layer && current === "publish" && <PublishTab layer={layer} />}
    </div>
  );
}

// ---------------------------------------------------------------- layers, kinds, fields, calling up, deleting

function LayersTab({
  data,
  onPick,
}: {
  data: Overview;
  onPick: (id: string) => void;
}) {
  const { t } = useTranslation();
  const { nameOf } = useGouvernorats();
  return (
    <>
      <section className="card">
        <h2>{t("survey.layers.title")}</h2>
        {data.layers.length === 0 ? (
          <p className="muted">{t("survey.noLayer")}</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>{t("survey.layers.name")}</th>
                  <th>{t("survey.layers.radius")}</th>
                  <th>{t("survey.layers.area")}</th>
                  <th>{t("survey.layers.points")}</th>
                  <th>{t("survey.layers.map")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {data.layers.map((l) => (
                  <tr key={l.id}>
                    <td>
                      <span
                        className="survey-dot"
                        style={{ background: l.colour }}
                        aria-hidden="true"
                      />{" "}
                      <b>{l.name}</b>
                      {l.source_layer_key && (
                        <div className="muted small">
                          {t("survey.layers.from", { key: l.source_layer_key })}
                        </div>
                      )}
                    </td>
                    <td>
                      {l.radius_m} {t("survey.m")}
                    </td>
                    <td>
                      {l.area.length
                        ? l.area
                            .map((c) => nameOf(c))
                            .join(t("common.listSeparator"))
                        : t("survey.layers.national")}
                    </td>
                    <td>
                      {t("survey.layers.counts", {
                        approved: l.counts.approved,
                        proposed: l.counts.proposed,
                        conflicts: l.counts.conflicts,
                      })}
                    </td>
                    <td>
                      <Pill
                        tone={
                          l.map_status === "published"
                            ? "green"
                            : l.map_status
                              ? "slate"
                              : "navy"
                        }
                      >
                        {t(`survey.mapStatus.${l.map_status ?? "none"}`, {
                          version: l.published_version,
                        })}
                      </Pill>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn--small"
                        onClick={() => onPick(l.id)}
                      >
                        {t("survey.layers.open")}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <div className="survey-grid">
        <NewLayerForm data={data} />
        <CallUpForm />
      </div>
      <KindsCard data={data} />
      {data.layers.map((l) => (
        <LayerSettings key={l.id} layer={l} />
      ))}
    </>
  );
}

function NewLayerForm({ data }: { data: Overview }) {
  const { t } = useTranslation();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const { list } = useGouvernorats();
  const [kind, setKind] = useState(data.presets[0]?.key ?? "");
  const preset = data.presets.find((p) => p.key === kind);
  const [name, setName] = useState("");
  const [one, setOne] = useState("");
  const [radius, setRadius] = useState<number | "">("");
  const [accuracy, setAccuracy] = useState(30);
  const [colour, setColour] = useState<string>(PALETTE[4]);
  const [icon, setIcon] = useState<string>("pin");
  const [area, setArea] = useState<number[]>([]);
  const [campaign, setCampaign] = useState("");
  const create = useMutation({
    mutationFn: () =>
      sv.createLayer({
        key: keyFrom(name),
        name: name.trim(),
        one: one.trim(),
        template: kind || null,
        radius_m: radius === "" ? null : radius,
        accuracy_m: accuracy,
        colour,
        icon,
        area,
        campaign,
      }),
    onSuccess: () => {
      setName("");
      setOne("");
      void qc.invalidateQueries({ queryKey: surveyKeys.all });
    },
  });
  return (
    <section className="card">
      <h2>{t("survey.create.title")}</h2>
      <form data-feature="field_survey.add"
        className="form-grid"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim() && one.trim()) create.mutate();
        }}
      >
        <label className="field">
          <span>{t("survey.create.kind")}</span>
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            {data.presets.map((p) => (
              <option key={p.key} value={p.key}>
                {p.name} · {p.radius_m} {t("survey.m")}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>{t("survey.create.name")} *</span>
          <input
            value={name}
            maxLength={120}
            required
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <label className="field">
          <span>{t("survey.create.one")} *</span>
          <input
            value={one}
            maxLength={60}
            required
            onChange={(e) => setOne(e.target.value)}
          />
        </label>
        <label className="field">
          <span>
            {t("survey.create.radius", { value: preset?.radius_m ?? 50 })}
          </span>
          <input
            type="number"
            min={5}
            max={500}
            value={radius}
            onChange={(e) =>
              setRadius(e.target.value ? Number(e.target.value) : "")
            }
          />
        </label>
        <label className="field">
          <span>{t("survey.create.accuracy")}</span>
          <input
            type="number"
            min={5}
            max={200}
            value={accuracy}
            onChange={(e) => setAccuracy(Number(e.target.value))}
          />
        </label>
        <label className="field">
          <span>{t("survey.create.campaign")}</span>
          <input
            value={campaign}
            maxLength={120}
            onChange={(e) => setCampaign(e.target.value)}
          />
        </label>
        <fieldset className="field">
          <legend>{t("survey.create.colour")}</legend>
          <div className="survey-swatches">
            {PALETTE.map((c) => (
              <button
                key={c}
                type="button"
                className={`survey-swatch${c === colour ? " survey-swatch--on" : ""}`}
                style={{ background: c }}
                aria-pressed={c === colour}
                aria-label={c}
                onClick={() => setColour(c)}
              />
            ))}
          </div>
        </fieldset>
        <label className="field">
          <span>{t("survey.create.icon")}</span>
          <select value={icon} onChange={(e) => setIcon(e.target.value)}>
            {LAYER_ICONS.map((i) => (
              <option key={i} value={i}>
                {t(`layers.icons.${i}`, { defaultValue: i })}
              </option>
            ))}
          </select>
        </label>
        <fieldset className="field survey-area">
          <legend>{t("survey.create.area")}</legend>
          <div className="survey-area__list">
            {list.map((g) => (
              <label key={g.code} className="check">
                <input
                  type="checkbox"
                  checked={area.includes(g.code)}
                  onChange={(e) =>
                    setArea(
                      e.target.checked
                        ? [...area, g.code]
                        : area.filter((c) => c !== g.code),
                    )
                  }
                />
                {g.name_ar}
              </label>
            ))}
          </div>
        </fieldset>
        {create.error && <p className="form-error">{err(create.error)}</p>}
        <div className="form-actions">
          <button
            type="submit"
            className="btn btn--primary"
            disabled={create.isPending}
          >
            <Icon name="layers" size={18} /> {t("survey.create.submit")}
          </button>
        </div>
      </form>
    </section>
  );
}

function CallUpForm() {
  const { t } = useTranslation();
  const lang = useLanguage();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const existing = useQuery({
    queryKey: surveyKeys.existing,
    queryFn: ({ signal }) => sv.existing(signal),
  });
  const [key, setKey] = useState("");
  const [one, setOne] = useState("");
  const [radius, setRadius] = useState(50);
  const callUp = useMutation({
    mutationFn: () =>
      sv.callUp({
        layer_key: key,
        key: keyFrom(`${key}_survey`),
        one: one.trim(),
        radius_m: radius,
        accuracy_m: 30,
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: surveyKeys.all }),
  });
  const rows = existing.data ?? [];
  return (
    <section className="card">
      <h2>{t("survey.callUp.title")}</h2>
      <p className="muted">{t("survey.callUp.intro")}</p>
      {existing.error && <ErrorBox error={existing.error} />}
      <label className="field">
        <span>{t("survey.callUp.layer")}</span>
        <select value={key} onChange={(e) => setKey(e.target.value)}>
          <option value="">—</option>
          {rows.map((l) => (
            <option
              key={l.key}
              value={l.key}
              disabled={!l.points || Boolean(l.surveyed_by)}
            >
              {l.name[lang] ?? l.name.ar ?? l.key} · {l.features}
              {!l.points
                ? ` · ${t("survey.callUp.shapes")}`
                : l.surveyed_by
                  ? ` · ${t("survey.callUp.taken", { name: l.surveyed_by })}`
                  : ""}
            </option>
          ))}
        </select>
      </label>
      <div className="form-grid">
        <label className="field">
          <span>{t("survey.create.one")} *</span>
          <input
            value={one}
            maxLength={60}
            onChange={(e) => setOne(e.target.value)}
          />
        </label>
        <label className="field">
          <span>{t("survey.layers.radius")}</span>
          <input
            type="number"
            min={5}
            max={500}
            value={radius}
            onChange={(e) => setRadius(Number(e.target.value))}
          />
        </label>
      </div>
      {callUp.error && <p className="form-error">{err(callUp.error)}</p>}
      <div className="form-actions">
        <button
          type="button"
          className="btn btn--primary"
          disabled={!key || !one.trim() || callUp.isPending}
          onClick={() => callUp.mutate()}
        >
          {t("survey.callUp.submit")}
        </button>
      </div>
    </section>
  );
}

function KindsCard({ data }: { data: Overview }) {
  const { t } = useTranslation();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [radius, setRadius] = useState(50);
  const [edit, setEdit] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const done = () =>
    void qc.invalidateQueries({ queryKey: surveyKeys.overview });
  const save = useMutation({
    mutationFn: (p: { key: string; name: string; radius_m: number }) =>
      sv.putPreset(p.key, { name: p.name, radius_m: p.radius_m }),
    onSuccess: () => {
      setName("");
      setEdit(null);
      done();
    },
  });
  const remove = useMutation({ mutationFn: (key: string) => sv.deletePreset(key), onSuccess: () => {
    setRemoving(null);
    done();
  } }); // prettier-ignore
  return (
    <section className="card">
      <h2>{t("survey.kinds.title")}</h2>
      <p className="muted">{t("survey.kinds.intro")}</p>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>{t("survey.kinds.name")}</th>
              <th>{t("survey.layers.radius")}</th>
              <th>{t("survey.kinds.fields")}</th>
              <th>{t("survey.kinds.source")}</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {data.presets.map((p) => (
              <tr key={p.key}>
                <td>
                  <b>{p.name}</b>
                </td>
                <td>
                  {edit === p.key ? (
                    <input
                      type="number"
                      min={5}
                      max={500}
                      defaultValue={p.radius_m}
                      aria-label={t("survey.layers.radius")}
                      onBlur={(e) =>
                        save.mutate({
                          key: p.key,
                          name: p.name,
                          radius_m: Number(e.target.value),
                        })
                      }
                    />
                  ) : (
                    <Pill tone="navy">
                      {p.radius_m} {t("survey.m")}
                    </Pill>
                  )}
                </td>
                <td>{t("survey.kinds.count", { count: p.fields.length })}</td>
                <td className="muted small">
                  {p.builtin
                    ? t("survey.kinds.builtin")
                    : (p.updated_by_name ?? "")}
                </td>
                <td>
                  <button data-feature="field_survey.edit"
                    type="button"
                    className="btn btn--small"
                    onClick={() => setEdit(edit === p.key ? null : p.key)}
                  >
                    <Icon name="edit" size={16} /> {t("survey.edit")}
                  </button>{" "}
                  {!p.builtin && (
                    <button data-feature="field_survey.edit"
                      type="button"
                      className="btn btn--small btn--danger"
                      onClick={() => setRemoving(p.key)}
                    >
                      <Icon name="delete" size={16} /> {t("survey.delete")}
                    </button>
                  )}
                  {removing === p.key && (
                    <Confirm
                      title={t("survey.kinds.confirmDelete", { name: p.name })}
                      confirmLabel={t("survey.delete")}
                      danger
                      onConfirm={() => remove.mutate(p.key)}
                      onCancel={() => setRemoving(null)}
                    />
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <form
        className="survey-inline"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim())
            save.mutate({
              key: keyFrom(name),
              name: name.trim(),
              radius_m: radius,
            });
        }}
      >
        <label className="field">
          <span>{t("survey.kinds.name")}</span>
          <input
            value={name}
            maxLength={120}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <label className="field">
          <span>{t("survey.layers.radius")}</span>
          <input
            type="number"
            min={5}
            max={500}
            value={radius}
            onChange={(e) => setRadius(Number(e.target.value))}
          />
        </label>
        <button
          type="submit"
          className="btn btn--primary"
          disabled={save.isPending}
        >
          {t("survey.kinds.add")}
        </button>
      </form>
      {(save.error ?? remove.error) && (
        <p className="form-error">{err(save.error ?? remove.error)}</p>
      )}
    </section>
  );
}

const EMPTY_FIELD: FieldDef = {
  key: "",
  label: "",
  type: "text",
  options: [],
  min: null,
  max: null,
  required: false,
  agent: true,
  card: true,
};

function LayerSettings({ layer }: { layer: SurveyLayer }) {
  const { t } = useTranslation();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [fields, setFields] = useState<FieldDef[]>(layer.fields);
  const [radius, setRadius] = useState(layer.radius_m);
  const [closing, setClosing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [confirmName, setConfirmName] = useState("");
  const [withMap, setWithMap] = useState(false);
  const done = () => void qc.invalidateQueries({ queryKey: surveyKeys.all });
  const save = useMutation({
    mutationFn: () => sv.updateLayer(layer.id, { fields, radius_m: radius }),
    onSuccess: done,
  });
  const status = useMutation({
    mutationFn: () =>
      sv.updateLayer(layer.id, {
        status: layer.status === "open" ? "closed" : "open",
      }),
    onSuccess: () => {
      setClosing(false);
      done();
    },
  });
  const remove = useMutation({
    mutationFn: () => sv.deleteLayer(layer.id, confirmName, withMap),
    onSuccess: done,
  });
  const set = (i: number, patch: Partial<FieldDef>) =>
    setFields(fields.map((f, j) => (j === i ? { ...f, ...patch } : f)));
  return (
    <section className="card">
      <h2>
        <span
          className="survey-dot"
          style={{ background: layer.colour }}
          aria-hidden="true"
        />{" "}
        {layer.name}{" "}
        <Pill tone={layer.status === "open" ? "amber" : "slate"}>
          {t(`survey.status.${layer.status}`)}
        </Pill>
      </h2>
      <div className="form-actions">
        <button data-feature="field_survey.edit"
          type="button"
          className="btn btn--small"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          <Icon name="edit" size={16} /> {t("survey.fields.title")}
        </button>
        <button data-feature="field_survey.edit"
          type="button"
          className="btn btn--small"
          onClick={() => setClosing(true)}
        >
          {layer.status === "open"
            ? t("survey.status.close")
            : t("survey.status.reopen")}
        </button>
        {layer.can_delete && (
          <button data-feature="field_survey.delete"
            type="button"
            className="btn btn--small btn--danger"
            onClick={() => setRemoving(true)}
          >
            <Icon name="delete" size={16} /> {t("survey.deleteMap.button")}
          </button>
        )}
      </div>
      {closing && (
        <Confirm
          title={
            layer.status === "open"
              ? t("survey.status.confirmClose")
              : t("survey.status.confirmReopen")
          }
          confirmLabel={t("survey.confirm")}
          onConfirm={() => status.mutate()}
          onCancel={() => setClosing(false)}
        />
      )}
      {removing && (
        <Confirm
          title={t("survey.deleteMap.title", { name: layer.name })}
          confirmLabel={t("survey.delete")}
          danger
          disabled={confirmName.trim() !== layer.name || remove.isPending}
          onConfirm={() => remove.mutate()}
          onCancel={() => setRemoving(false)}
        >
          <label className="check">
            <input
              type="radio"
              checked={!withMap}
              onChange={() => setWithMap(false)}
            />{" "}
            {t("survey.deleteMap.surveyOnly")}
          </label>
          {layer.can_manage && layer.target_layer_key && (
            <label className="check">
              <input
                type="radio"
                checked={withMap}
                onChange={() => setWithMap(true)}
              />{" "}
              {t("survey.deleteMap.withMap")}
            </label>
          )}
          <label className="field">
            <span>{t("survey.deleteMap.type")}</span>
            <input
              value={confirmName}
              onChange={(e) => setConfirmName(e.target.value)}
            />
          </label>
          {remove.error && <p className="form-error">{err(remove.error)}</p>}
        </Confirm>
      )}
      {open && (
        <>
          <label className="field">
            <span>{t("survey.layers.radius")}</span>
            <input
              type="number"
              min={5}
              max={500}
              value={radius}
              onChange={(e) => setRadius(Number(e.target.value))}
            />
          </label>
          <p className="muted small">{t("survey.fields.radiusNote")}</p>
          <div className="table-wrap">
            <table className="table survey-fields">
              <thead>
                <tr>
                  <th>{t("survey.fields.label")}</th>
                  <th>{t("survey.fields.key")}</th>
                  <th>{t("survey.fields.type")}</th>
                  <th>{t("survey.fields.options")}</th>
                  <th>{t("survey.fields.required")}</th>
                  <th>{t("survey.fields.agent")}</th>
                  <th>{t("survey.fields.card")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {fields.map((f, i) => (
                  <tr key={i}>
                    <td>
                      <input
                        value={f.label}
                        aria-label={t("survey.fields.label")}
                        maxLength={80}
                        onChange={(e) => set(i, { label: e.target.value })}
                      />
                    </td>
                    <td>
                      <input
                        value={f.key}
                        dir="ltr"
                        aria-label={t("survey.fields.key")}
                        maxLength={40}
                        onChange={(e) => set(i, { key: e.target.value })}
                      />
                    </td>
                    <td>
                      <select
                        value={f.type}
                        aria-label={t("survey.fields.type")}
                        onChange={(e) =>
                          set(i, { type: e.target.value as FieldDef["type"] })
                        }
                      >
                        {FIELD_TYPES.map((k) => (
                          <option key={k} value={k}>
                            {t(`survey.fieldTypes.${k}`)}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      {f.type === "list" ? (
                        <input
                          value={f.options.join("، ")}
                          aria-label={t("survey.fields.options")}
                          onChange={(e) =>
                            set(i, {
                              options: e.target.value
                                .split(/[،,]/)
                                .map((x) => x.trim())
                                .filter(Boolean),
                            })
                          }
                        />
                      ) : f.type === "number" || f.type === "stars" ? (
                        <span className="survey-minmax">
                          <input
                            type="number"
                            value={f.min ?? ""}
                            aria-label={t("survey.fields.min")}
                            onChange={(e) =>
                              set(i, {
                                min:
                                  e.target.value === ""
                                    ? null
                                    : Number(e.target.value),
                              })
                            }
                          />
                          <input
                            type="number"
                            value={f.max ?? ""}
                            aria-label={t("survey.fields.max")}
                            onChange={(e) =>
                              set(i, {
                                max:
                                  e.target.value === ""
                                    ? null
                                    : Number(e.target.value),
                              })
                            }
                          />
                        </span>
                      ) : null}
                    </td>
                    {(["required", "agent", "card"] as const).map((k) => (
                      <td key={k}>
                        <input
                          type="checkbox"
                          checked={f[k]}
                          aria-label={t(`survey.fields.${k}`)}
                          onChange={(e) => set(i, { [k]: e.target.checked })}
                        />
                      </td>
                    ))}
                    <td>
                      <button
                        type="button"
                        className="btn btn--small"
                        aria-label={t("survey.delete")}
                        onClick={() =>
                          setFields(fields.filter((_, j) => j !== i))
                        }
                      >
                        <Icon name="close" size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {save.error && <p className="form-error">{err(save.error)}</p>}
          <div className="form-actions">
            <button
              type="button"
              className="btn btn--small"
              onClick={() =>
                setFields([
                  ...fields,
                  { ...EMPTY_FIELD, key: `field_${fields.length + 1}` },
                ])
              }
            >
              {t("survey.fields.add")}
            </button>
            <button
              type="button"
              className="btn btn--primary"
              disabled={save.isPending}
              onClick={() => save.mutate()}
            >
              {t("survey.save")}
            </button>
          </div>
        </>
      )}
    </section>
  );
}

// ---------------------------------------------------------------- who surveys, the mapping team

function AssignTab({ layer, data }: { layer: SurveyLayer; data: Overview }) {
  const { t } = useTranslation();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const { list, nameOf } = useGouvernorats();
  const current = useQuery({
    queryKey: surveyKeys.assignees(layer.id),
    queryFn: ({ signal }) => sv.assignees(layer.id, signal),
  });
  const [q, setQ] = useState("");
  const hits = useQuery({
    queryKey: ["survey", "agents", q],
    queryFn: ({ signal }) => sv.findAgents(q, signal),
    enabled: q.trim().length >= 2,
  });
  const [members, setMembers] = useState(layer.team);
  const [canDelete, setCanDelete] = useState(layer.team_can_delete);
  const [subject, setSubject] = useState("");
  const [memberName, setMemberName] = useState("");
  const [groupName, setGroupName] = useState("");
  const [groupAgents, setGroupAgents] = useState<
    { id: string; name: string }[]
  >([]);
  const [removing, setRemoving] = useState<number | null>(null);
  const rows = current.data ?? [];
  const put = useMutation({
    mutationFn: (next: Assignee[]) => sv.setAssignees(layer.id, next),
    onSuccess: () => {
      setRemoving(null);
      void qc.invalidateQueries({ queryKey: surveyKeys.assignees(layer.id) });
    },
  });
  const team = useMutation({
    mutationFn: () => sv.setTeam(layer.id, members, canDelete),
    onSuccess: () =>
      void qc.invalidateQueries({ queryKey: surveyKeys.overview }),
  });
  const group = useMutation({
    mutationFn: () =>
      sv.createGroup(
        groupName.trim(),
        groupAgents.map((a) => a.id),
      ),
    onSuccess: () => {
      setGroupName("");
      setGroupAgents([]);
      void qc.invalidateQueries({ queryKey: surveyKeys.overview });
    },
  });
  const add = (a: Assignee) => put.mutate([...rows, a]);
  return (
    <div className="survey-grid">
      <section className="card">
        <h2>{t("survey.assign.title", { name: layer.name })}</h2>
        <p className="muted">{t("survey.assign.intro")}</p>
        {current.isLoading && <Loading />}
        <ul className="survey-list">
          {rows.map((a, i) => (
            <li key={a.id ?? i}>
              <Pill tone={a.kind === "agent" ? "navy" : "purple"}>
                {t(`survey.assign.kinds.${a.kind}`)}
              </Pill>{" "}
              {a.label}
              <button
                type="button"
                className="btn btn--small btn--danger"
                onClick={() => setRemoving(i)}
              >
                <Icon name="delete" size={16} /> {t("survey.delete")}
              </button>
              {removing === i && (
                <Confirm
                  title={t("survey.assign.confirmRemove", { name: a.label })}
                  confirmLabel={t("survey.delete")}
                  danger
                  onConfirm={() => put.mutate(rows.filter((_, j) => j !== i))}
                  onCancel={() => setRemoving(null)}
                />
              )}
            </li>
          ))}
        </ul>
        <label className="field">
          <span>{t("survey.assign.agent")}</span>
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={t("survey.assign.search")}
          />
        </label>
        <ul className="survey-list">
          {(hits.data ?? []).map((h) => (
            <li key={h.id}>
              {h.full_name} · {h.matricule}
              <button
                type="button"
                className="btn btn--small"
                onClick={() => add({ kind: "agent", agent_id: h.id })}
              >
                {t("survey.assign.add")}
              </button>
              {h.unit_id && (
                <button
                  type="button"
                  className="btn btn--small"
                  onClick={() => add({ kind: "unit", unit_id: h.unit_id })}
                >
                  {t("survey.assign.addUnit")}
                </button>
              )}
              <button
                type="button"
                className="btn btn--small"
                onClick={() =>
                  setGroupAgents([
                    ...groupAgents.filter((x) => x.id !== h.id),
                    { id: h.id, name: h.full_name },
                  ])
                }
              >
                {t("survey.assign.toGroup")}
              </button>
            </li>
          ))}
        </ul>
        <div className="survey-inline">
          <label className="field">
            <span>{t("survey.assign.gouvernorat")}</span>
            <select
              defaultValue=""
              onChange={(e) =>
                e.target.value &&
                add({
                  kind: "gouvernorat",
                  gouvernorat_code: Number(e.target.value),
                })
              }
            >
              <option value="">—</option>
              {list.map((g) => (
                <option key={g.code} value={g.code}>
                  {nameOf(g.code)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>{t("survey.assign.group")}</span>
            <select
              defaultValue=""
              onChange={(e) =>
                e.target.value &&
                add({ kind: "group", group_id: e.target.value })
              }
            >
              <option value="">—</option>
              {data.groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name} ({g.agent_ids.length})
                </option>
              ))}
            </select>
          </label>
        </div>
        {put.error && <p className="form-error">{err(put.error)}</p>}
        <h3>{t("survey.assign.newGroup")}</h3>
        <div className="survey-inline">
          <label className="field">
            <span>{t("survey.assign.groupName")}</span>
            <input
              value={groupName}
              maxLength={120}
              onChange={(e) => setGroupName(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="btn btn--primary"
            disabled={!groupName.trim() || group.isPending}
            onClick={() => group.mutate()}
          >
            {t("survey.assign.createGroup", { count: groupAgents.length })}
          </button>
        </div>
        <p className="muted small">
          {groupAgents.map((a) => a.name).join(t("common.listSeparator"))}
        </p>
        {group.error && <p className="form-error">{err(group.error)}</p>}
      </section>
      <section className="card">
        <h2>{t("survey.team.title")}</h2>
        <p className="muted">{t("survey.team.intro")}</p>
        <ul className="survey-list">
          {members.map((m) => (
            <li key={m.subject}>
              <b>{m.name || m.subject}</b>
              <button
                type="button"
                className="btn btn--small"
                onClick={() =>
                  setMembers(members.filter((x) => x.subject !== m.subject))
                }
              >
                {t("survey.team.remove")}
              </button>
            </li>
          ))}
        </ul>
        <div className="survey-inline">
          <label className="field">
            <span>{t("survey.team.subject")}</span>
            <input
              value={subject}
              dir="ltr"
              onChange={(e) => setSubject(e.target.value)}
            />
          </label>
          <label className="field">
            <span>{t("survey.team.name")}</span>
            <input
              value={memberName}
              onChange={(e) => setMemberName(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="btn"
            disabled={!subject.trim()}
            onClick={() => {
              setMembers([
                ...members.filter((m) => m.subject !== subject.trim()),
                { subject: subject.trim(), name: memberName.trim() },
              ]);
              setSubject("");
              setMemberName("");
            }}
          >
            {t("survey.assign.add")}
          </button>
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={canDelete}
            onChange={(e) => setCanDelete(e.target.checked)}
          />{" "}
          {t("survey.team.canDelete")}
        </label>
        <p className="muted small">{t("survey.team.rights")}</p>
        {team.error && <p className="form-error">{err(team.error)}</p>}
        <div className="form-actions">
          <button
            type="button"
            className="btn btn--primary"
            disabled={team.isPending}
            onClick={() => team.mutate()}
          >
            {t("survey.save")}
          </button>
        </div>
      </section>
    </div>
  );
}

// ---------------------------------------------------------------- the survey map, adding a point by hand

const STATE_COLOUR = {
  approved: "#2E7D32",
  proposed: "#1565C0",
  rejected: "#9AA3B2",
} as const;

function MapTab({ layer }: { layer: SurveyLayer }) {
  const { t } = useTranslation();
  const lang = useLanguage();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const { mapStyleUrl } = useServices();
  const map = useQuery({
    queryKey: surveyKeys.map(layer.id),
    queryFn: ({ signal }) => sv.map(layer.id, signal),
  });
  const [pick, setPick] = useState<{ lat: number; lon: number } | null>(null);
  const [values, setValues] = useState<Record<string, unknown>>({});
  const add = useMutation({
    mutationFn: () =>
      sv.addPoint(layer.id, {
        lat: pick?.lat ?? 0,
        lon: pick?.lon ?? 0,
        values,
      }),
    onSuccess: () => {
      setPick(null);
      setValues({});
      void qc.invalidateQueries({ queryKey: surveyKeys.all });
    },
  });
  if (map.isLoading) return <Loading />;
  if (map.error)
    return <ErrorBox error={map.error} onRetry={() => void map.refetch()} />;
  const data = map.data;
  if (!data) return null;
  const pois: MapPoi[] = [
    ...data.points.map((p) => ({
      id: p.id,
      lat: p.lat,
      lon: p.lon,
      kind: "place" as const,
      title: `${p.code} · ${text(p.values.name, layer.one)}`,
      subtitle: `${t(`survey.proposal.${p.proposal}`)} · ${coords(p.lat, p.lon)}`,
      iconPath: iconPathOf(layer.icon),
      colour: STATE_COLOUR[p.state],
      details: [
        t("survey.map.agents", { count: p.agents }),
        t(`survey.origin.${p.origin}`),
      ],
    })),
    ...data.others.map((p) => ({
      id: `o:${p.id}`,
      lat: p.lat,
      lon: p.lon,
      kind: "place" as const,
      title: `${p.code} · ${text(p.values.name)}`,
      subtitle: t("survey.map.other"),
      iconPath: iconPathOf("pin"),
      colour: "#6A1B9A",
    })),
  ];
  const polygons: MapPolygon[] = data.points
    .filter((p) => p.state !== "rejected")
    .map((p) => ({
      id: `c:${p.id}`,
      coordinates: [circle(p.lat, p.lon, layer.radius_m)],
      tone: "low",
      colour: layer.colour,
      outline: "dashed",
    }));
  if (pick)
    polygons.push({
      id: "pick",
      coordinates: [circle(pick.lat, pick.lon, layer.radius_m)],
      tone: "medium",
      colour: "#6A1B9A",
      outline: "dashed",
    });
  const lats = data.points.map((p) => p.lat);
  const lons = data.points.map((p) => p.lon);
  // Close enough to read the merge circles: a margin of a fifth of the spread, at least about 150 m.
  const pad = lats.length
    ? Math.max(
        0.0015,
        (Math.max(...lats) - Math.min(...lats)) * 0.2,
        (Math.max(...lons) - Math.min(...lons)) * 0.2,
      )
    : 0;
  const bounds: BBox = lats.length
    ? [
        Math.min(...lons) - pad,
        Math.min(...lats) - pad,
        Math.max(...lons) + pad,
        Math.max(...lats) + pad,
      ]
    : TUNISIA;
  const nearest = pick
    ? data.points
        .map((p) => ({
          p,
          d: Math.hypot(
            (p.lat - pick.lat) * 111_320,
            (p.lon - pick.lon) * 111_320 * Math.cos((pick.lat * Math.PI) / 180),
          ),
        }))
        .sort((a, b) => a.d - b.d)[0]
    : undefined;
  return (
    <div className="survey-grid survey-grid--map">
      <section className="card">
        <h2>{t("survey.map.title", { name: layer.name })}</h2>
        <Suspense fallback={<Loading />}>
          <LazyMapView
            className="map survey-map"
            markers={[]}
            bounds={bounds}
            // Street level: the merge circles are tens of metres wide.
            zoom={18}
            ariaLabel={t("survey.map.title", { name: layer.name })}
            styleUrl={mapStyleUrl}
            dir={directionOf(lang)}
            pois={pois}
            polygons={polygons}
            onMapClick={(lon, lat) => setPick({ lat, lon })}
          />
        </Suspense>
        <p className="muted small">
          {t("survey.map.legend", { radius: layer.radius_m })}
        </p>
      </section>
      <section className="card">
        <h2>{t("survey.addPoint.title")}</h2>
        <p className="muted">{t("survey.addPoint.intro")}</p>
        {layer.map_status === "published" && (
          <p className="form-error">
            {t("survey.errors.hide_the_layer_first")}
          </p>
        )}
        {pick ? (
          <>
            <p>
              <Coord lat={pick.lat} lon={pick.lon} />
            </p>
            {nearest && (
              <p
                className={nearest.d <= layer.radius_m ? "form-error" : "muted"}
              >
                {t("survey.addPoint.nearest", {
                  code: nearest.p.code,
                  d: Math.round(nearest.d),
                })}
              </p>
            )}
            <ValuesForm
              fields={layer.fields}
              values={values}
              onChange={setValues}
            />
            {add.error && <p className="form-error">{err(add.error)}</p>}
            <div className="form-actions">
              <button
                type="button"
                className="btn btn--primary"
                disabled={add.isPending}
                onClick={() => add.mutate()}
              >
                {t("survey.save")}
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => setPick(null)}
              >
                {t("survey.cancel")}
              </button>
            </div>
          </>
        ) : (
          <p className="muted">{t("survey.addPoint.click")}</p>
        )}
        <h3>{t("survey.map.counts")}</h3>
        <p>
          {t("survey.layers.counts", {
            approved: layer.counts.approved,
            proposed: layer.counts.proposed,
            conflicts: layer.counts.conflicts,
          })}
        </p>
      </section>
    </div>
  );
}

function ValuesForm({
  fields,
  values,
  onChange,
}: {
  fields: FieldDef[];
  values: Record<string, unknown>;
  onChange: (v: Record<string, unknown>) => void;
}) {
  const { t } = useTranslation();
  const id = useId();
  const set = (k: string, v: unknown) => onChange({ ...values, [k]: v });
  return (
    <div className="form-grid">
      {fields
        .filter((f) => f.type !== "photo")
        .map((f) => {
          const v = values[f.key];
          const label = `${f.label}${f.required ? " *" : ""}`;
          if (f.type === "list")
            return (
              <label key={f.key} className="field">
                <span>{label}</span>
                <select
                  value={text(v)}
                  onChange={(e) => set(f.key, e.target.value)}
                >
                  <option value="">—</option>
                  {f.options.map((o) => (
                    <option key={o}>{o}</option>
                  ))}
                </select>
              </label>
            );
          if (f.type === "yesno")
            return (
              <label key={f.key} className="field">
                <span>{label}</span>
                <select
                  value={text(v)}
                  onChange={(e) => set(f.key, e.target.value)}
                >
                  <option value="">—</option>
                  <option value={t("survey.yes")}>{t("survey.yes")}</option>
                  <option value={t("survey.no")}>{t("survey.no")}</option>
                </select>
              </label>
            );
          return (
            <label key={f.key} className="field" htmlFor={`${id}-${f.key}`}>
              <span>{label}</span>
              <input
                id={`${id}-${f.key}`}
                type={
                  f.type === "number" || f.type === "stars"
                    ? "number"
                    : f.type === "phone"
                      ? "tel"
                      : "text"
                }
                min={f.min ?? undefined}
                max={f.max ?? (f.type === "stars" ? 5 : undefined)}
                value={text(v)}
                onChange={(e) =>
                  set(
                    f.key,
                    f.type === "number" || f.type === "stars"
                      ? e.target.value === ""
                        ? ""
                        : Number(e.target.value)
                      : e.target.value,
                  )
                }
              />
            </label>
          );
        })}
    </div>
  );
}

// ---------------------------------------------------------------- conflicts and duplicates

function ConflictsTab({
  layer,
  layers,
}: {
  layer: SurveyLayer;
  layers: SurveyLayer[];
}) {
  const { t } = useTranslation();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const data = useQuery({
    queryKey: surveyKeys.conflicts(layer.id),
    queryFn: ({ signal }) => sv.conflicts(layer.id, signal),
  });
  const map = useQuery({
    queryKey: surveyKeys.map(layer.id),
    queryFn: ({ signal }) => sv.map(layer.id, signal),
  });
  const [asking, setAsking] = useState<{ c: Conflict; action: Action } | null>(
    null,
  );
  const [moveTo, setMoveTo] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<string[]>([]);
  const [at, setAt] = useState<string>("");
  const [splitting, setSplitting] = useState<SurveyPoint | null>(null);
  const [groupsOf, setGroupsOf] = useState<Record<string, number>>({});
  const done = () => void qc.invalidateQueries({ queryKey: surveyKeys.all });
  const resolve = useMutation({
    mutationFn: (p: { c: Conflict; action: Action }) =>
      sv.resolve(
        p.c.id,
        p.action,
        p.action === "move" ? moveTo[p.c.id] : undefined,
      ),
    onSuccess: () => {
      setAsking(null);
      done();
    },
  });
  const merge = useMutation({ mutationFn: () => sv.merge(selected, at || null), onSuccess: () => {
    setSelected([]);
    done();
  } }); // prettier-ignore
  const split = useMutation({
    mutationFn: () => {
      const caps = (map.data?.captures ?? []).filter(
        (c) => c.point_id === splitting?.id,
      );
      const n = Math.max(...caps.map((c) => groupsOf[c.id] ?? 1));
      const groups = Array.from({ length: n }, (_, i) =>
        caps.filter((c) => (groupsOf[c.id] ?? 1) === i + 1).map((c) => c.id),
      );
      return sv.split(
        splitting?.id ?? "",
        groups.filter((g) => g.length),
      );
    },
    onSuccess: () => {
      setSplitting(null);
      setGroupsOf({});
      done();
    },
  });
  if (data.isLoading) return <Loading />;
  if (data.error)
    return <ErrorBox error={data.error} onRetry={() => void data.refetch()} />;
  const rows = data.data?.conflicts ?? [];
  const dups = data.data?.duplicates ?? [];
  const press = (c: Conflict, action: Action) => {
    if (DESTRUCTIVE.has(action) || action === "merge" || action === "move")
      setAsking({ c, action });
    else resolve.mutate({ c, action });
  };
  const who = (p: SurveyPoint | null) =>
    p ? (
      <>
        <b>{p.code}</b> {text(p.values.name)} ·{" "}
        {layers.find((l) => l.id === p.layer_id)?.one ?? ""}{" "}
        <Coord lat={p.lat} lon={p.lon} />
      </>
    ) : null;
  return (
    <>
      <section className="card">
        <h2>{t("survey.conflicts.title", { count: rows.length })}</h2>
        <p className="muted">{t("survey.conflicts.intro")}</p>
        {rows.length === 0 ? (
          <p className="muted">{t("survey.conflicts.none")}</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>{t("survey.conflicts.kind")}</th>
                  <th>{t("survey.conflicts.what")}</th>
                  <th>{t("survey.conflicts.distance")}</th>
                  <th>{t("survey.conflicts.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <Pill tone={KIND_TONE[c.kind]}>
                        {t(`survey.kinds.${c.kind}`)}
                      </Pill>
                    </td>
                    <td>
                      {who(c.point)}
                      {c.other && <div>{who(c.other)}</div>}
                      {c.capture && (
                        <div>
                          {c.capture.agent_name} ·{" "}
                          {t("survey.conflicts.accuracy", {
                            value: Math.round(c.capture.accuracy_m),
                          })}{" "}
                          <Coord lat={c.capture.lat} lon={c.capture.lon} />
                        </div>
                      )}
                      {c.kind === "diff" && (
                        <div className="muted small">
                          {t("survey.conflicts.diff", {
                            fields: (
                              (c.detail.fields as string[] | undefined) ?? []
                            ).join("، "),
                          })}
                        </div>
                      )}
                      {c.kind === "update" &&
                        Object.entries(
                          (c.detail.changes as
                            | Record<string, [unknown, unknown]>
                            | undefined) ?? {},
                        ).map(([k, [a, b]]) => (
                          <div key={k} className="small">
                            {layer.fields.find((f) => f.key === k)?.label ?? k}:{" "}
                            {text(a, "—")} ← {text(b)}
                          </div>
                        ))}
                    </td>
                    <td>
                      {c.distance_m !== null
                        ? `${Math.round(c.distance_m)} ${t("survey.m")}`
                        : "—"}
                    </td>
                    <td>
                      <div className="survey-actions">
                        {ACTIONS[c.kind].map((a) =>
                          a === "move" ? (
                            <span key={a} className="survey-move">
                              <select
                                aria-label={t("survey.actions.moveTo")}
                                value={moveTo[c.id] ?? ""}
                                onChange={(e) =>
                                  setMoveTo({
                                    ...moveTo,
                                    [c.id]: e.target.value,
                                  })
                                }
                              >
                                <option value="">
                                  {t("survey.actions.moveTo")}
                                </option>
                                {layers
                                  .filter((l) => l.id !== c.point?.layer_id)
                                  .map((l) => (
                                    <option key={l.id} value={l.id}>
                                      {l.name}
                                    </option>
                                  ))}
                              </select>
                              <button
                                type="button"
                                className="btn btn--small"
                                disabled={!moveTo[c.id]}
                                onClick={() => press(c, a)}
                              >
                                {t("survey.actions.move")}
                              </button>
                            </span>
                          ) : (
                            <button
                              key={a}
                              type="button"
                              className={`btn btn--small${DESTRUCTIVE.has(a) ? " btn--danger" : ""}`}
                              disabled={resolve.isPending}
                              onClick={() => press(c, a)}
                            >
                              {t(`survey.actions.${c.kind}.${a}`, {
                                defaultValue: t(`survey.actions.${a}`),
                              })}
                            </button>
                          ),
                        )}
                      </div>
                      {asking?.c.id === c.id && (
                        <Confirm
                          title={t(`survey.actions.confirm.${asking.action}`, {
                            code: c.point?.code ?? "",
                          })}
                          confirmLabel={t("survey.confirm")}
                          danger={DESTRUCTIVE.has(asking.action)}
                          onConfirm={() => resolve.mutate(asking)}
                          onCancel={() => setAsking(null)}
                        />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {resolve.error && <p className="form-error">{err(resolve.error)}</p>}
      </section>
      <section className="card">
        <h2>{t("survey.duplicates.title", { count: dups.length })}</h2>
        <p className="muted">
          {t("survey.duplicates.intro", { radius: layer.radius_m })}
        </p>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th />
                <th>{t("survey.duplicates.point")}</th>
                <th>{t("survey.duplicates.captures")}</th>
                <th>{t("survey.conflicts.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {(map.data?.points ?? [])
                .filter((p) => p.state !== "rejected")
                // The likely duplicates first; the other points stay below to be merged by hand.
                .sort(
                  (a, b) =>
                    Number(dups.some((d) => d.id === b.id)) -
                    Number(dups.some((d) => d.id === a.id)),
                )
                .map((p) => (
                  <tr
                    key={p.id}
                    className={
                      dups.some((d) => d.id === p.id) ? "" : "survey-row--quiet"
                    }
                  >
                    <td>
                      <input
                        type="checkbox"
                        aria-label={p.code}
                        checked={selected.includes(p.id)}
                        onChange={(e) =>
                          setSelected(
                            e.target.checked
                              ? [...selected, p.id]
                              : selected.filter((x) => x !== p.id),
                          )
                        }
                      />
                    </td>
                    <td>{who(p)}</td>
                    <td>
                      {(map.data?.captures ?? [])
                        .filter((c) => c.point_id === p.id)
                        .map((c) => (
                          <div key={c.id} className="small">
                            {c.agent_name} ·{" "}
                            {new Date(c.captured_at).toLocaleTimeString()}{" "}
                            <Coord lat={c.lat} lon={c.lon} />
                            {splitting?.id === p.id && (
                              <select
                                aria-label={t("survey.duplicates.group")}
                                value={groupsOf[c.id] ?? 1}
                                onChange={(e) =>
                                  setGroupsOf({
                                    ...groupsOf,
                                    [c.id]: Number(e.target.value),
                                  })
                                }
                              >
                                {[1, 2, 3, 4, 5].map((n) => (
                                  <option key={n} value={n}>
                                    {t("survey.duplicates.pointN", { n })}
                                  </option>
                                ))}
                              </select>
                            )}
                          </div>
                        ))}
                    </td>
                    <td>
                      {p.captures >= 2 && splitting?.id !== p.id && (
                        <button
                          type="button"
                          className="btn btn--small"
                          onClick={() => setSplitting(p)}
                        >
                          {t("survey.duplicates.split")}
                        </button>
                      )}
                      {splitting?.id === p.id && (
                        <Confirm
                          title={t("survey.duplicates.confirmSplit", {
                            code: p.code,
                          })}
                          confirmLabel={t("survey.confirm")}
                          disabled={split.isPending}
                          onConfirm={() => split.mutate()}
                          onCancel={() => setSplitting(null)}
                        />
                      )}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {selected.length >= 2 && (
          <div className="survey-mergebar">
            <span>
              {t("survey.duplicates.selected", { count: selected.length })}
            </span>
            <select
              aria-label={t("survey.duplicates.at")}
              value={at}
              onChange={(e) => setAt(e.target.value)}
            >
              <option value="">{t("survey.duplicates.mean")}</option>
              {selected.map((id) => (
                <option key={id} value={id}>
                  {t("survey.duplicates.placeOf", {
                    code: map.data?.points.find((p) => p.id === id)?.code ?? "",
                  })}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn btn--primary"
              disabled={merge.isPending}
              onClick={() => merge.mutate()}
            >
              {t("survey.duplicates.merge")}
            </button>
          </div>
        )}
        {(merge.error ?? split.error) && (
          <p className="form-error">{err(merge.error ?? split.error)}</p>
        )}
      </section>
    </>
  );
}

// ---------------------------------------------------------------- the proposal, cards, a file of points

function ProposalTab({ layer }: { layer: SurveyLayer }) {
  const { t } = useTranslation();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const map = useQuery({
    queryKey: surveyKeys.map(layer.id),
    queryFn: ({ signal }) => sv.map(layer.id, signal),
  });
  const [selected, setSelected] = useState<string[]>([]);
  const [asking, setAsking] = useState<"approved" | "rejected" | null>(null);
  const [editing, setEditing] = useState<SurveyPoint | null>(null);
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [file, setFile] = useState<{ name: string; points: PointIn[] } | null>(
    null,
  );
  const [fileError, setFileError] = useState<string | null>(null);
  const done = () => void qc.invalidateQueries({ queryKey: surveyKeys.all });
  const decide = useMutation({
    mutationFn: (state: "approved" | "rejected") =>
      sv.decide(layer.id, selected, state),
    onSuccess: () => {
      setSelected([]);
      setAsking(null);
      done();
    },
  });
  const confirmed = useMutation({
    mutationFn: () => sv.approveConfirmed(layer.id),
    onSuccess: done,
  });
  const card = useMutation({
    mutationFn: () => sv.updatePoint(editing?.id ?? "", values),
    onSuccess: () => {
      setEditing(null);
      done();
    },
  });
  const bulk = useMutation({ mutationFn: () => sv.bulk(layer.id, file?.name ?? "", file?.points ?? []), onSuccess: () => {
    setFile(null);
    done();
  } }); // prettier-ignore
  if (map.isLoading) return <Loading />;
  if (map.error)
    return <ErrorBox error={map.error} onRetry={() => void map.refetch()} />;
  const points = map.data?.points ?? [];
  const read = async (f: File) => {
    setFileError(null);
    try {
      setFile({ name: f.name, points: parsePoints(await f.text(), f.name) });
    } catch (e) {
      setFileError(
        t(
          `survey.file.${e instanceof Error && e.message === "no_lat_lon" ? "noLatLon" : "unreadable"}`,
        ),
      );
    }
  };
  return (
    <>
      <section className="card">
        <h2>{t("survey.proposal.title")}</h2>
        <p className="muted">{t("survey.proposal.intro")}</p>
        <div className="form-actions">
          <button
            type="button"
            className="btn btn--primary"
            disabled={confirmed.isPending}
            onClick={() => confirmed.mutate()}
          >
            {t("survey.proposal.approveConfirmed")}
          </button>
          <button
            type="button"
            className="btn"
            disabled={!selected.length}
            onClick={() => setAsking("approved")}
          >
            {t("survey.proposal.approve", { count: selected.length })}
          </button>
          <button
            type="button"
            className="btn btn--danger"
            disabled={!selected.length}
            onClick={() => setAsking("rejected")}
          >
            {t("survey.proposal.reject", { count: selected.length })}
          </button>
        </div>
        {asking && (
          <Confirm
            title={t(`survey.proposal.confirm.${asking}`, {
              count: selected.length,
            })}
            confirmLabel={t("survey.confirm")}
            danger={asking === "rejected"}
            onConfirm={() => decide.mutate(asking)}
            onCancel={() => setAsking(null)}
          />
        )}
        {(decide.error ?? confirmed.error) && (
          <p className="form-error">{err(decide.error ?? confirmed.error)}</p>
        )}
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th />
                <th>{t("survey.duplicates.point")}</th>
                <th>{t("survey.proposal.coords")}</th>
                <th>{t("survey.proposal.agents")}</th>
                <th>{t("survey.proposal.state")}</th>
                <th>{t("survey.proposal.source")}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {points.map((p) => (
                <tr key={p.id}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={p.code}
                      checked={selected.includes(p.id)}
                      onChange={(e) =>
                        setSelected(
                          e.target.checked
                            ? [...selected, p.id]
                            : selected.filter((x) => x !== p.id),
                        )
                      }
                    />
                  </td>
                  <td>
                    <b>{p.code}</b> {text(p.values.name)}
                    {p.moved_from && (
                      <div className="muted small">
                        {t("survey.proposal.movedFrom", { name: p.moved_from })}
                      </div>
                    )}
                  </td>
                  <td>
                    <Coord lat={p.lat} lon={p.lon} />
                    {p.accuracy_m !== null && (
                      <div className="muted small">
                        ± {Math.round(p.accuracy_m)} {t("survey.m")}
                      </div>
                    )}
                  </td>
                  <td>{p.agents}</td>
                  <td>
                    <Pill tone={PROPOSAL_TONE[p.proposal]}>
                      {t(`survey.proposal.${p.proposal}`)}
                    </Pill>
                  </td>
                  <td className="small">
                    {t(`survey.origin.${p.origin}`)}
                    {p.decided_by_name && (
                      <div className="muted">{p.decided_by_name}</div>
                    )}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn btn--small"
                      onClick={() => {
                        setEditing(p);
                        setValues(p.values);
                      }}
                    >
                      <Icon name="edit" size={16} /> {t("survey.proposal.card")}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      {editing && (
        <section className="card">
          <h2>{t("survey.proposal.cardOf", { code: editing.code })}</h2>
          <ValuesForm
            fields={layer.fields}
            values={values}
            onChange={setValues}
          />
          {card.error && <p className="form-error">{err(card.error)}</p>}
          <div className="form-actions">
            <button
              type="button"
              className="btn btn--primary"
              disabled={card.isPending}
              onClick={() => card.mutate()}
            >
              {t("survey.save")}
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => setEditing(null)}
            >
              {t("survey.cancel")}
            </button>
          </div>
        </section>
      )}
      {layer.can_manage && (
        <section className="card">
          <h2>{t("survey.file.title")}</h2>
          <p className="muted">{t("survey.file.intro")}</p>
          {layer.map_status === "published" && (
            <p className="form-error">
              {t("survey.errors.hide_the_layer_first")}
            </p>
          )}
          <input
            type="file"
            accept=".csv,.geojson,.json,text/csv,application/geo+json"
            aria-label={t("survey.file.title")}
            onChange={(e) =>
              e.target.files?.[0] && void read(e.target.files[0])
            }
          />
          {fileError && <p className="form-error">{fileError}</p>}
          {file && (
            <Confirm
              title={t("survey.file.confirm", {
                count: file.points.length,
                name: file.name,
              })}
              confirmLabel={t("survey.file.read")}
              disabled={bulk.isPending || file.points.length === 0}
              onConfirm={() => bulk.mutate()}
              onCancel={() => setFile(null)}
            />
          )}
          {bulk.data && (
            <ul className="survey-list">
              {(
                [
                  "merged_into_existing",
                  "changes",
                  "unchanged",
                  "new_points",
                  "outside_area",
                  "conflicts",
                ] as const
              ).map((k) => (
                <li key={k}>
                  {t(`survey.file.result.${k}`)}: <b>{bulk.data[k]}</b>
                </li>
              ))}
            </ul>
          )}
          {bulk.error && <p className="form-error">{err(bulk.error)}</p>}
        </section>
      )}
    </>
  );
}

// ---------------------------------------------------------------- integrity, registering, showing, hiding, export

function PublishTab({ layer }: { layer: SurveyLayer }) {
  const { t } = useTranslation();
  const sv = useSurvey();
  const err = useErr();
  const qc = useQueryClient();
  const check = useQuery({
    queryKey: surveyKeys.check(layer.id),
    queryFn: ({ signal }) => sv.check(layer.id, signal),
  });
  const [audiences, setAudiences] = useState<Audience[]>(["room", "command"]);
  const [asking, setAsking] = useState<"show" | "hidden" | "toggle" | null>(
    null,
  );
  const done = () => {
    setAsking(null);
    void qc.invalidateQueries({ queryKey: surveyKeys.all });
  };
  const publish = useMutation({
    mutationFn: (show: boolean) => sv.publish(layer.id, show, audiences),
    onSuccess: done,
  });
  const toggle = useMutation({
    mutationFn: () => sv.visibility(layer.id, layer.map_status !== "published"),
    onSuccess: done,
  });
  const download = useMutation({
    mutationFn: async (fmt: "geojson") => {
      const r = await sv.exportFile(layer.id, fmt);
      saveDownload({ blob: await r.blob(), filename: `${layer.key}.${fmt}` });
    },
  });
  const file = async (fmt: ExportFormat) => {
    const r = await sv.exportFile(layer.id, fmt);
    return { blob: await r.blob(), filename: `${layer.key}.${fmt}` };
  };
  if (check.isLoading) return <Loading />;
  if (check.error)
    return (
      <ErrorBox error={check.error} onRetry={() => void check.refetch()} />
    );
  const ready = check.data?.ready ?? false;
  return (
    <div className="survey-grid">
      <section className="card">
        <h2>
          {t("survey.check.title", { name: layer.name })}{" "}
          <Pill tone={ready ? "green" : "red"}>
            {ready ? t("survey.check.ready") : t("survey.check.notReady")}
          </Pill>
        </h2>
        <ul className="survey-checks">
          {(check.data?.checks ?? []).map((c) => (
            <li
              key={c.key}
              className={
                c.ok
                  ? "survey-check--ok"
                  : c.blocking
                    ? "survey-check--block"
                    : "survey-check--warn"
              }
            >
              <Icon name={c.ok ? "check" : "warning"} size={18} />
              <div>
                <b>{t(`survey.check.${c.key}.title`)}</b>
                {/* What failed, in words (a check passed needs no detail). */}
                {!c.ok && (
                  <div className="muted small">
                    {t(`survey.check.${c.key}.detail`, {
                      ...(c.detail as Record<string, string>),
                      ...(c.key === "campaign"
                        ? {
                            status: t(
                              `survey.status.${String(c.detail.status)}`,
                            ),
                          }
                        : {}),
                    })}
                  </div>
                )}
              </div>
            </li>
          ))}
        </ul>
        <p className="muted small">{t("survey.check.note")}</p>
        <button
          type="button"
          className="btn btn--small"
          onClick={() => void check.refetch()}
        >
          {t("survey.check.again")}
        </button>
      </section>
      <section className="card">
        <h2>{t("survey.publish.title")}</h2>
        <p className="muted">
          {layer.published_version
            ? t("survey.publish.version", {
                version: layer.published_version,
                by: layer.published_by_name ?? "",
              })
            : t("survey.publish.first")}
        </p>
        {layer.can_manage ? (
          <>
            <fieldset className="field">
              <legend>{t("survey.publish.audiences")}</legend>
              {AUDIENCES.map((a) => (
                <label key={a} className="check">
                  <input
                    type="checkbox"
                    checked={audiences.includes(a)}
                    onChange={(e) =>
                      setAudiences(
                        e.target.checked
                          ? [...audiences, a]
                          : audiences.filter((x) => x !== a),
                      )
                    }
                  />
                  {t(`layers.manage.groups.${a}`)}
                </label>
              ))}
            </fieldset>
            <div className="form-actions">
              <button
                type="button"
                className="btn btn--primary"
                disabled={!ready}
                onClick={() => setAsking("show")}
              >
                <Icon name="visibility" size={18} /> {t("survey.publish.show")}
              </button>
              <button
                type="button"
                className="btn"
                disabled={!ready}
                onClick={() => setAsking("hidden")}
              >
                {t("survey.publish.hidden")}
              </button>
              {layer.map_status && (
                <button
                  type="button"
                  className="btn"
                  onClick={() => setAsking("toggle")}
                >
                  {layer.map_status === "published"
                    ? t("survey.publish.hide")
                    : t("survey.publish.reveal")}
                </button>
              )}
            </div>
            {(asking === "show" || asking === "hidden") && (
              <Confirm
                title={t(`survey.publish.confirm.${asking}`, {
                  name: layer.name,
                  count: layer.counts.approved,
                  version: layer.published_version + 1,
                })}
                confirmLabel={t("survey.publish.register")}
                disabled={publish.isPending}
                onConfirm={() => publish.mutate(asking === "show")}
                onCancel={() => setAsking(null)}
              >
                <p className="muted small">{t("survey.publish.what")}</p>
              </Confirm>
            )}
            {asking === "toggle" && (
              <Confirm
                title={
                  layer.map_status === "published"
                    ? t("survey.publish.confirmHide", { name: layer.name })
                    : t("survey.publish.confirmReveal", { name: layer.name })
                }
                confirmLabel={t("survey.confirm")}
                onConfirm={() => toggle.mutate()}
                onCancel={() => setAsking(null)}
              />
            )}
            {(publish.error ?? toggle.error) && (
              <p className="form-error">{err(publish.error ?? toggle.error)}</p>
            )}
          </>
        ) : (
          <p className="muted">{t("survey.publish.adminOnly")}</p>
        )}
        <h3>{t("survey.export.title")}</h3>
        <ExportButtons label={t("survey.export.title")} file={file}>
          <button
            type="button"
            className="btn btn--small"
            onClick={() => download.mutate("geojson")}
          >
            <Icon name="download" size={16} /> GeoJSON
          </button>
        </ExportButtons>
        {download.error && <p className="form-error">{err(download.error)}</p>}
      </section>
    </div>
  );
}
