import { useId, useState } from "react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useServices } from "../../context/services";
import { errorMessageKey } from "../../lib/api";
import {
  SEAT_MEANS,
  SEAT_ZONES,
  crisisKeys,
  type Axis,
  type Seat,
  type SeatIn,
  type SeatMeans,
  type SeatPreset,
  type SeatRoute,
  type SeatUpdate,
  type SeatUpdateIn,
  type SeatZone,
} from "../../lib/crisis";
import { useCan } from "../../lib/features";
import { useFormat } from "../../lib/hooks";
import { ExportButtons } from "../ExportButtons";
import { ErrorBox, Loading } from "../Feedback";
import { Pill } from "../Icon";
import { ListSearch } from "../ListSearch";
import { Stepper } from "../Stepper";
import { useContactBodies } from "./DirectiveBodies";

/** The incident categories a seat may receive (the same keys as the reports). */
const CATEGORIES = [
  "sos",
  "fire",
  "flood",
  "traffic_accident",
  "drowning",
  "landslide",
  "chemical_leak",
  "medical",
  "other",
  "earthquake",
  "casualties",
];

/** «casualties» is not a report category: every intervention with casualties, whatever its category (health). */
function categoryLabel(t: TFunction, c: string): string {
  return c === "casualties"
    ? t("crisis.seats.casualties")
    : t(`category.${c}`, { defaultValue: c });
}

/**
 * Partner bodies' seats in the crisis committee (0156). While crisis management is active on the axis, the room opens a
 * seat for each body the crisis needs, scoped to its sub-unit and field; each seat writes structured updates on its
 * own field (the member from its window in «ء-حماية شريك», or the room for a body reached by phone). The automatic
 * attachment of the incoming interventions is a switch of the axis, off by default; the attached interventions are
 * routed to the seats whose field covers them. Search, edit, add and freeze (never deleted) follow قاعدة الأزرار.
 */
export function AxisSeats({ axis }: { axis: Axis }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [frozen, setFrozen] = useState(false);
  const list = useQuery({
    queryKey: crisisKeys.seats(axis.id, q.trim(), frozen),
    queryFn: ({ signal }) => api.axisSeats(axis.id, q.trim(), frozen, signal),
  });
  const state = list.data;
  const canAdd = useCan("axes.seats_add", state?.can_manage ?? false);
  const canEdit = useCan("axes.seats_edit", state?.can_manage ?? false);
  const canFreeze = useCan("axes.seats_freeze", state?.can_manage ?? false);
  const canAuto = useCan("axes.auto_attach", state?.can_manage ?? false);
  const canRecord = useCan("axes.seat_updates_add", state?.can_record ?? false);
  const updatesOpen = useCan("axes.seat_updates", true);
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["crisis", "seats", axis.id] });
    void qc.invalidateQueries({
      queryKey: ["crisis", "seat-updates", axis.id],
    });
    void qc.invalidateQueries({ queryKey: crisisKeys.seatRoutings(axis.id) });
  };
  const rows = state?.items ?? [];
  return (
    <section className="axis-seats" aria-label={t("crisis.seats.title")}>
      <p className="muted">{t("crisis.seats.intro")}</p>
      {state && !state.crisis_active && axis.status === "open" && (
        <p className="alert alert--info" role="status">
          {t("crisis.seats.inactive")}
        </p>
      )}
      {state && canAuto && state.crisis_active && (
        <AutoAttach axisId={axis.id} state={state} onChange={refresh} />
      )}
      {state && !canAuto && state.auto_attach && (
        <p className="muted">{t("crisis.seats.autoOn")}</p>
      )}
      <ListSearch feature="axes.search" value={q} onChange={setQ} />
      <div className="actions">
        <label className="chip-toggle">
          <input
            type="checkbox"
            checked={frozen}
            onChange={(e) => setFrozen(e.target.checked)}
          />
          <span>{t("crisis.seats.showFrozen")}</span>
        </label>
        <ExportButtons
          label={t("crisis.seats.title")}
          file={(format) =>
            api.exportAxisSeats(axis.id, q.trim(), frozen, format)
          }
        />
      </div>
      {list.isLoading && <Loading />}
      {list.isError && <ErrorBox error={list.error} />}
      {list.isSuccess && rows.length === 0 && (
        <p className="muted">{t("crisis.seats.empty")}</p>
      )}
      <ul className="plain-list">
        {rows.map((seat) => (
          <SeatRow
            key={seat.id}
            seat={seat}
            canEdit={canEdit}
            canFreeze={canFreeze}
            canRecord={canRecord}
            onChange={refresh}
          />
        ))}
      </ul>
      {state && canAdd && state.crisis_active && (
        <AddSeat axisId={axis.id} presets={state.presets} onAdded={refresh} />
      )}
      <Routings axisId={axis.id} />
      {updatesOpen && (
        <SeatUpdates axisId={axis.id} canArchive={state?.can_manage ?? false} />
      )}
    </section>
  );
}

function AutoAttach({
  axisId,
  state,
  onChange,
}: {
  axisId: string;
  state: { auto_attach: boolean; auto_route: SeatRoute };
  onChange: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const save = useMutation({
    mutationFn: (v: { on: boolean; route: SeatRoute }) =>
      api.setAutoAttach(axisId, v.on, v.route),
    onSuccess: onChange,
  });
  return (
    <fieldset className="chips" data-feature="axes.auto_attach">
      <legend>{t("crisis.seats.auto")}</legend>
      <label className="chip-toggle">
        <input
          type="checkbox"
          role="switch"
          checked={state.auto_attach}
          disabled={save.isPending}
          onChange={(e) =>
            save.mutate({ on: e.target.checked, route: state.auto_route })
          }
        />
        <span>
          {state.auto_attach
            ? t("crisis.seats.autoOn")
            : t("crisis.seats.autoOff")}
        </span>
      </label>
      {(["info", "request"] as const).map((r) => (
        <label key={r} className="chip-toggle">
          <input
            type="radio"
            name={`${id}-route`}
            checked={state.auto_route === r}
            disabled={save.isPending}
            onChange={() => save.mutate({ on: state.auto_attach, route: r })}
          />
          <span>{t(`crisis.seats.route.${r}`)}</span>
        </label>
      ))}
      <p className="muted">{t("crisis.seats.autoHint")}</p>
      {save.isError && (
        <p className="field__error">{t(errorMessageKey(save.error))}</p>
      )}
    </fieldset>
  );
}

function SeatRow({
  seat,
  canEdit,
  canFreeze,
  canRecord,
  onChange,
}: {
  seat: Seat;
  canEdit: boolean;
  canFreeze: boolean;
  canRecord: boolean;
  onChange: () => void;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const [mode, setMode] = useState<"none" | "edit" | "update">("none");
  const active = seat.status === "active";
  const freeze = useMutation({
    mutationFn: (reason: string) => api.freezeSeat(seat.id, reason),
    onSuccess: onChange,
  });
  const done = () => {
    setMode("none");
    onChange();
  };
  return (
    <li>
      <strong dir="auto">{seat.body_name}</strong>
      {seat.sub_unit && <span dir="auto">{` · ${seat.sub_unit}`}</span>}{" "}
      <Pill tone={active ? "green" : "slate"}>
        {t(`crisis.seats.status.${seat.status}`)}
      </Pill>
      <p className="muted" dir="auto">
        {t(`crisis.seats.zone.${seat.zone}`)}
        {seat.zone_label && ` · ${seat.zone_label}`}
        {seat.delegation_names.length > 0 &&
          ` · ${seat.delegation_names.join("، ")}`}
      </p>
      <p className="muted">
        {seat.categories.length > 0
          ? seat.categories.map((c) => categoryLabel(t, c)).join("، ")
          : t("crisis.seats.allCategories")}
        {" · "}
        {seat.holder ?? t("crisis.seats.noHolder")}
        {seat.holder_phone && ` (${seat.holder_phone})`}
      </p>
      <p className="muted">
        {t("crisis.seats.counts", {
          updates: seat.updates,
          routed: seat.routed,
          unreceived: seat.unreceived,
        })}
        {seat.last_update_at &&
          ` · ${t("crisis.seats.lastUpdate")} ${fmt.dateTime(seat.last_update_at)}`}
      </p>
      {seat.freeze_reason && (
        <p
          className="muted"
          dir="auto"
        >{`${t("crisis.seats.freezeReason")}: ${seat.freeze_reason}`}</p>
      )}
      {active && mode === "none" && (canEdit || canFreeze || canRecord) && (
        <span className="row-actions">
          {canRecord && (
            <button
              type="button"
              className="btn btn--small btn--ghost"
              data-feature="axes.seat_updates_add"
              onClick={() => setMode("update")}
            >
              {t("crisis.seats.recordUpdate")}
            </button>
          )}
          {canEdit && (
            <button
              type="button"
              className="btn btn--small btn--ghost"
              data-feature="axes.seats_edit"
              onClick={() => setMode("edit")}
            >
              {t("crisis.seats.edit")}
            </button>
          )}
          {canFreeze && (
            <button
              type="button"
              className="btn btn--small btn--ghost"
              data-feature="axes.seats_freeze"
              disabled={freeze.isPending}
              onClick={() => {
                const reason = (
                  window.prompt(t("crisis.seats.freezeReason")) ?? ""
                ).trim();
                if (reason) freeze.mutate(reason);
              }}
            >
              {t("crisis.seats.freeze")}
            </button>
          )}
        </span>
      )}
      {freeze.isError && (
        <p className="field__error">{t(errorMessageKey(freeze.error))}</p>
      )}
      {mode === "edit" && (
        <EditSeat seat={seat} onDone={done} onCancel={() => setMode("none")} />
      )}
      {mode === "update" && (
        <RecordUpdate
          seat={seat}
          onDone={done}
          onCancel={() => setMode("none")}
        />
      )}
    </li>
  );
}

function CategoryChips({
  value,
  onChange,
}: {
  value: string[];
  onChange: (v: string[]) => void;
}) {
  const { t } = useTranslation();
  const chosen = new Set(value);
  return (
    <fieldset className="chips">
      <legend>{t("crisis.seats.categories")}</legend>
      {CATEGORIES.map((c) => (
        <label key={c} className="chip-toggle">
          <input
            type="checkbox"
            checked={chosen.has(c)}
            onChange={() =>
              onChange(
                chosen.has(c) ? value.filter((x) => x !== c) : [...value, c],
              )
            }
          />
          <span>{categoryLabel(t, c)}</span>
        </label>
      ))}
    </fieldset>
  );
}

function ZoneFields({
  zone,
  label,
  delegations,
  onZone,
  onLabel,
  onDelegations,
}: {
  zone: SeatZone;
  label: string;
  delegations: string;
  onZone: (z: SeatZone) => void;
  onLabel: (v: string) => void;
  onDelegations: (v: string) => void;
}) {
  const { t } = useTranslation();
  const id = useId();
  return (
    <>
      <fieldset className="segmented">
        <legend>{t("crisis.seats.zoneLabel")}</legend>
        {SEAT_ZONES.map((z) => (
          <label key={z}>
            <input
              type="radio"
              name={`${id}-zone`}
              checked={zone === z}
              onChange={() => onZone(z)}
            />
            {t(`crisis.seats.zone.${z}`)}
          </label>
        ))}
      </fieldset>
      {zone === "delegations" && (
        <div className="field">
          <label htmlFor={`${id}-dl`}>{t("crisis.seats.delegations")}</label>
          <input
            id={`${id}-dl`}
            dir="ltr"
            inputMode="numeric"
            value={delegations}
            onChange={(e) => onDelegations(e.target.value)}
          />
        </div>
      )}
      <div className="field">
        <label htmlFor={`${id}-label`}>{t("crisis.seats.fieldText")}</label>
        <input
          id={`${id}-label`}
          dir="auto"
          value={label}
          onChange={(e) => onLabel(e.target.value)}
        />
      </div>
    </>
  );
}

const ids = (text: string) =>
  text
    .split(/[\s,،]+/)
    .map((x) => Number.parseInt(x, 10))
    .filter((n) => Number.isFinite(n));

function AddSeat({
  axisId,
  presets,
  onAdded,
}: {
  axisId: string;
  presets: SeatPreset[];
  onAdded: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const bodies = useContactBodies();
  const [bodyId, setBodyId] = useState("");
  const [sub, setSub] = useState("");
  const [zone, setZone] = useState<SeatZone>("crisis_area");
  const [label, setLabel] = useState("");
  const [delegations, setDelegations] = useState("");
  const [categories, setCategories] = useState<string[]>([]);
  const [holder, setHolder] = useState("");
  const [phone, setPhone] = useState("");
  const apply = (p: SeatPreset) => {
    setSub(p.sub_unit);
    setZone(p.zone);
    setLabel(p.zone_label);
    setCategories(p.categories);
  };
  const add = useMutation({
    mutationFn: () => {
      const body: SeatIn = {
        body_id: bodyId,
        sub_unit: sub.trim() || null,
        zone,
        zone_label: label.trim() || null,
        delegation_ids: zone === "delegations" ? ids(delegations) : [],
        categories,
        holder_name: holder.trim() || null,
        holder_phone: phone.trim() || null,
      };
      return api.openSeat(axisId, body);
    },
    onSuccess: () => {
      setBodyId("");
      setSub("");
      setHolder("");
      setPhone("");
      onAdded();
    },
  });
  return (
    <form
      className="form-grid"
      data-feature="axes.seats_add"
      onSubmit={(e) => {
        e.preventDefault();
        if (bodyId) add.mutate();
      }}
    >
      <h3>{t("crisis.seats.add")}</h3>
      <div className="field">
        <label htmlFor={`${id}-preset`}>{t("crisis.seats.preset")}</label>
        <select
          id={`${id}-preset`}
          defaultValue=""
          onChange={(e) => {
            const p = presets[Number(e.target.value)];
            if (p) apply(p);
          }}
        >
          <option value="">—</option>
          {presets.map((p, i) => (
            <option
              key={`${p.body_hint}-${p.sub_unit}`}
              value={i}
            >{`${p.body_hint} · ${p.sub_unit}`}</option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor={`${id}-body`}>
          {t("crisis.seats.body")} <span className="req">*</span>
        </label>
        <select
          id={`${id}-body`}
          required
          value={bodyId}
          onChange={(e) => setBodyId(e.target.value)}
        >
          <option value="">—</option>
          {(bodies.data ?? [])
            .filter((b) => b.status === "active")
            .map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor={`${id}-sub`}>{t("crisis.seats.subUnit")}</label>
        <input
          id={`${id}-sub`}
          dir="auto"
          value={sub}
          onChange={(e) => setSub(e.target.value)}
        />
      </div>
      <ZoneFields
        zone={zone}
        label={label}
        delegations={delegations}
        onZone={setZone}
        onLabel={setLabel}
        onDelegations={setDelegations}
      />
      <CategoryChips value={categories} onChange={setCategories} />
      <div className="field">
        <label htmlFor={`${id}-holder`}>{t("crisis.seats.holder")}</label>
        <input
          id={`${id}-holder`}
          dir="auto"
          value={holder}
          onChange={(e) => setHolder(e.target.value)}
        />
      </div>
      <div className="field">
        <label htmlFor={`${id}-phone`}>{t("crisis.seats.phone")}</label>
        <input
          id={`${id}-phone`}
          dir="ltr"
          type="tel"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
      </div>
      <div className="actions">
        <button
          type="submit"
          className="btn btn--small btn--primary"
          disabled={add.isPending || !bodyId}
        >
          {t("crisis.seats.open")}
        </button>
      </div>
      {add.isError && (
        <p className="field__error">{t(errorMessageKey(add.error))}</p>
      )}
    </form>
  );
}

function EditSeat({
  seat,
  onDone,
  onCancel,
}: {
  seat: Seat;
  onDone: () => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const [sub, setSub] = useState(seat.sub_unit ?? "");
  const [zone, setZone] = useState<SeatZone>(seat.zone);
  const [label, setLabel] = useState(seat.zone_label ?? "");
  const [delegations, setDelegations] = useState(
    seat.delegation_ids.join(", "),
  );
  const [categories, setCategories] = useState<string[]>(seat.categories);
  const [holder, setHolder] = useState(
    seat.account_id ? "" : (seat.holder ?? ""),
  );
  const [phone, setPhone] = useState(
    seat.account_id ? "" : (seat.holder_phone ?? ""),
  );
  const save = useMutation({
    mutationFn: () =>
      api.editSeat(seat.id, {
        sub_unit: sub.trim() || null,
        zone,
        zone_label: label.trim() || null,
        delegation_ids: zone === "delegations" ? ids(delegations) : [],
        categories,
        ...(seat.account_id
          ? {}
          : {
              holder_name: holder.trim() || null,
              holder_phone: phone.trim() || null,
            }),
      }),
    onSuccess: onDone,
  });
  return (
    <form
      className="form-grid"
      data-feature="axes.seats_edit"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <div className="field">
        <label htmlFor={`${id}-sub`}>{t("crisis.seats.subUnit")}</label>
        <input
          id={`${id}-sub`}
          dir="auto"
          value={sub}
          onChange={(e) => setSub(e.target.value)}
        />
      </div>
      <ZoneFields
        zone={zone}
        label={label}
        delegations={delegations}
        onZone={setZone}
        onLabel={setLabel}
        onDelegations={setDelegations}
      />
      <CategoryChips value={categories} onChange={setCategories} />
      {!seat.account_id && (
        <>
          <div className="field">
            <label htmlFor={`${id}-holder`}>{t("crisis.seats.holder")}</label>
            <input
              id={`${id}-holder`}
              dir="auto"
              value={holder}
              onChange={(e) => setHolder(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}-phone`}>{t("crisis.seats.phone")}</label>
            <input
              id={`${id}-phone`}
              dir="ltr"
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>
        </>
      )}
      <div className="actions">
        <button
          type="submit"
          className="btn btn--small btn--primary"
          disabled={save.isPending}
        >
          {t("crisis.seats.save")}
        </button>
        <button
          type="button"
          className="btn btn--small btn--ghost"
          onClick={onCancel}
        >
          {t("crisis.seats.cancel")}
        </button>
      </div>
      {save.isError && (
        <p className="field__error">{t(errorMessageKey(save.error))}</p>
      )}
    </form>
  );
}

const NO_MEANS: SeatMeans = {
  personnel: 0,
  vehicles: 0,
  aircraft: 0,
  boats: 0,
  machines: 0,
};

function RecordUpdate({
  seat,
  onDone,
  onCancel,
}: {
  seat: Seat;
  onDone: () => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const [done, setDone] = useState("");
  const [needs, setNeeds] = useState("");
  const [difficulties, setDifficulties] = useState("");
  const [tally, setTally] = useState("");
  const [means, setMeans] = useState<SeatMeans>(NO_MEANS);
  const [visibility, setVisibility] =
    useState<SeatUpdateIn["visibility"]>("shared");
  const [channel, setChannel] = useState<SeatUpdateIn["channel"]>("phone");
  const empty =
    ![done, needs, difficulties, tally].some((x) => x.trim()) &&
    !Object.values(means).some((n) => n > 0);
  const save = useMutation({
    mutationFn: () =>
      api.recordSeatUpdate(seat.id, {
        done: done.trim() || null,
        needs: needs.trim() || null,
        difficulties: difficulties.trim() || null,
        tally: tally.trim() || null,
        means,
        visibility,
        channel,
      }),
    onSuccess: onDone,
  });
  const area = (key: string, value: string, set: (v: string) => void) => (
    <div className="field">
      <label htmlFor={`${id}-${key}`}>{t(`crisis.seats.u.${key}`)}</label>
      <textarea
        id={`${id}-${key}`}
        dir="auto"
        rows={2}
        value={value}
        onChange={(e) => set(e.target.value)}
      />
    </div>
  );
  return (
    <form
      className="form-grid"
      data-feature="axes.seat_updates_add"
      onSubmit={(e) => {
        e.preventDefault();
        if (!empty) save.mutate();
      }}
    >
      {area("done", done, setDone)}
      <fieldset className="chips">
        <legend>{t("crisis.seats.u.means")}</legend>
        {SEAT_MEANS.map((k) => (
          <Stepper
            key={k}
            label={t(`crisis.seats.means.${k}`)}
            value={means[k]}
            min={0}
            max={10000}
            onChange={(v) => setMeans({ ...means, [k]: v })}
          />
        ))}
      </fieldset>
      {area("needs", needs, setNeeds)}
      {area("difficulties", difficulties, setDifficulties)}
      {area("tally", tally, setTally)}
      <fieldset className="segmented">
        <legend>{t("crisis.seats.u.visibility")}</legend>
        {(["shared", "committee"] as const).map((v) => (
          <label key={v}>
            <input
              type="radio"
              name={`${id}-vis`}
              checked={visibility === v}
              onChange={() => setVisibility(v)}
            />
            {t(`crisis.seats.vis.${v}`)}
          </label>
        ))}
      </fieldset>
      <fieldset className="segmented">
        <legend>{t("crisis.seats.u.channel")}</legend>
        {(["phone", "radio"] as const).map((c) => (
          <label key={c}>
            <input
              type="radio"
              name={`${id}-ch`}
              checked={channel === c}
              onChange={() => setChannel(c)}
            />
            {t(`crisis.seats.channel.${c}`)}
          </label>
        ))}
      </fieldset>
      <div className="actions">
        <button
          type="submit"
          className="btn btn--small btn--primary"
          disabled={save.isPending || empty}
        >
          {t("crisis.seats.save")}
        </button>
        <button
          type="button"
          className="btn btn--small btn--ghost"
          onClick={onCancel}
        >
          {t("crisis.seats.cancel")}
        </button>
      </div>
      {save.isError && (
        <p className="field__error">{t(errorMessageKey(save.error))}</p>
      )}
    </form>
  );
}

function Routings({ axisId }: { axisId: string }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const list = useQuery({
    queryKey: crisisKeys.seatRoutings(axisId),
    queryFn: ({ signal }) => api.seatRoutings(axisId, signal),
  });
  const rows = list.data ?? [];
  return (
    <section aria-label={t("crisis.seats.routings")}>
      <h3>{t("crisis.seats.routings")}</h3>
      <div className="actions">
        <ExportButtons
          label={t("crisis.seats.routings")}
          file={(format) => api.exportSeatRoutings(axisId, format)}
        />
      </div>
      {list.isError && <ErrorBox error={list.error} />}
      {list.isSuccess && rows.length === 0 && (
        <p className="muted">{t("crisis.seats.noRoutings")}</p>
      )}
      <ul className="plain-list">
        {rows.map((r) => (
          <li key={`${r.seat_id}-${r.incident_id}`}>
            <Pill tone={r.mode === "request" ? "orange" : "sky"}>
              {t(`crisis.seats.route.${r.mode}`)}
            </Pill>{" "}
            {t(`category.${r.category}`, { defaultValue: r.category })}
            {r.delegation && ` · ${r.delegation}`}
            {" → "}
            <strong dir="auto">{r.body_name}</strong>
            {r.sub_unit && ` (${r.sub_unit})`}
            <span className="muted">
              {` · ${fmt.dateTime(r.routed_at)} · `}
              {r.received_at
                ? `${t("crisis.seats.received")} ${fmt.dateTime(r.received_at)}`
                : t("crisis.seats.notReceived")}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function SeatUpdates({
  axisId,
  canArchive,
}: {
  axisId: string;
  canArchive: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const [q, setQ] = useState("");
  const [archived, setArchived] = useState(false);
  const allowArchive = useCan("axes.seat_updates_archive", canArchive);
  const list = useQuery({
    queryKey: crisisKeys.seatUpdates(axisId, q.trim(), archived),
    queryFn: ({ signal }) =>
      api.seatUpdates(axisId, q.trim(), archived, signal),
  });
  const archive = useMutation({
    mutationFn: (v: { id: string; reason: string }) =>
      api.archiveSeatUpdate(v.id, v.reason),
    onSuccess: () =>
      void qc.invalidateQueries({
        queryKey: ["crisis", "seat-updates", axisId],
      }),
  });
  const rows = list.data ?? [];
  return (
    <section aria-label={t("crisis.seats.updates")}>
      <h3>{t("crisis.seats.updates")}</h3>
      <ListSearch feature="axes.search" value={q} onChange={setQ} />
      <div className="actions">
        <label className="chip-toggle">
          <input
            type="checkbox"
            checked={archived}
            onChange={(e) => setArchived(e.target.checked)}
          />
          <span>{t("crisis.seats.showArchived")}</span>
        </label>
        <ExportButtons
          label={t("crisis.seats.updates")}
          file={(format) =>
            api.exportSeatUpdates(axisId, q.trim(), archived, format)
          }
        />
      </div>
      {list.isError && <ErrorBox error={list.error} />}
      {list.isSuccess && rows.length === 0 && (
        <p className="muted">{t("crisis.seats.noUpdates")}</p>
      )}
      <ul className="plain-list">
        {rows.map((u) => (
          <UpdateRow
            key={u.id}
            u={u}
            canArchive={allowArchive && u.status === "active"}
            onArchive={(reason) => archive.mutate({ id: u.id, reason })}
            when={fmt.dateTime(u.posted_at)}
          />
        ))}
      </ul>
      {archive.isError && (
        <p className="field__error">{t(errorMessageKey(archive.error))}</p>
      )}
    </section>
  );
}

function UpdateRow({
  u,
  canArchive,
  onArchive,
  when,
}: {
  u: SeatUpdate;
  canArchive: boolean;
  onArchive: (reason: string) => void;
  when: string;
}) {
  const { t } = useTranslation();
  const means = SEAT_MEANS.filter((k) => u.means[k] > 0).map(
    (k) => `${t(`crisis.seats.means.${k}`)} ${u.means[k]}`,
  );
  const parts: [string, string | null][] = [
    ["done", u.done],
    ["needs", u.needs],
    ["difficulties", u.difficulties],
    ["tally", u.tally],
  ];
  return (
    <li>
      <strong dir="auto">{u.body_name}</strong>
      {u.sub_unit && ` · ${u.sub_unit}`}{" "}
      <Pill tone={u.visibility === "committee" ? "amber" : "teal"}>
        {t(`crisis.seats.vis.${u.visibility}`)}
      </Pill>{" "}
      <span className="muted">{`${when} · ${t(`crisis.seats.channel.${u.channel}`)} · ${u.posted_by_name ?? ""}`}</span>
      {parts
        .filter(([, v]) => v)
        .map(([k, v]) => (
          <p key={k} dir="auto">{`${t(`crisis.seats.u.${k}`)}: ${v}`}</p>
        ))}
      {means.length > 0 && (
        <p className="muted">{`${t("crisis.seats.u.means")}: ${means.join("، ")}`}</p>
      )}
      {u.archive_reason && (
        <p
          className="muted"
          dir="auto"
        >{`${t("crisis.seats.archiveReason")}: ${u.archive_reason}`}</p>
      )}
      {canArchive && (
        <span className="row-actions">
          <button
            type="button"
            className="btn btn--small btn--ghost"
            data-feature="axes.seat_updates_archive"
            onClick={() => {
              const reason = (
                window.prompt(t("crisis.seats.archiveReason")) ?? ""
              ).trim();
              if (reason) onArchive(reason);
            }}
          >
            {t("crisis.seats.archive")}
          </button>
        </span>
      )}
    </li>
  );
}
