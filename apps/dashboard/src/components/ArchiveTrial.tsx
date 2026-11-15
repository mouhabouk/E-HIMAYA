// covers: the trial space of the training centre (Yamen 2026-11-16, docs/learning.md §7): the Office's archive of
// intervention photos and videos is brought in by intervention, for the fire and smoke or the victims training, then
// an even sample is drawn across the interventions for the GPU machine. No training starts here; counts only.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useFormat, useGouvernorats } from "../lib/hooks";
import { saveDownload } from "../lib/layersApi";
import {
  ARCHIVE_TASKS,
  learningKeys,
  type ArchiveBatch,
  type ArchiveKind,
  type ArchiveOverview,
  type ArchiveTask,
} from "../lib/learning";
import { ErrorBox, Loading } from "./Feedback";
import { Icon } from "./Icon";
import { Stepper } from "./Stepper";
import { SimTag } from "./StreamBits";

function Failure({ error }: { error: unknown }) {
  const { t } = useTranslation();
  if (!error) return null;
  return (
    <p role="alert" className="field__error">
      {t(errorMessageKey(error))}
    </p>
  );
}

function Step({
  n,
  title,
  children,
  id,
}: {
  n: number;
  title: string;
  children: ReactNode;
  id: string;
}) {
  return (
    <section className="card archive__step" aria-labelledby={id}>
      <div className="archive__head">
        <span className="archive__num" aria-hidden="true">
          {n}
        </span>
        <h2 id={id}>{title}</h2>
      </div>
      {children}
    </section>
  );
}

function Segmented<T extends string | number>({
  legend,
  name,
  value,
  options,
  label,
  onChange,
}: {
  legend: string;
  name: string;
  value: T;
  options: readonly T[];
  label: (v: T) => string;
  onChange: (v: T) => void;
}) {
  return (
    <fieldset className="segmented">
      <legend>{legend}</legend>
      {options.map((o) => (
        <label key={String(o)} className="segmented__item">
          <input
            type="radio"
            name={name}
            checked={value === o}
            onChange={() => onChange(o)}
          />
          <span>{label(o)}</span>
        </label>
      ))}
    </fieldset>
  );
}

/** Step 1: open a batch for one intervention (training, material, consent). */
function NewBatch({ onOpened }: { onOpened: (id: string) => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const gouvernorats = useGouvernorats();
  const [task, setTask] = useState<ArchiveTask>("fire_smoke");
  const [kind, setKind] = useState<ArchiveKind>("image");
  const [every, setEvery] = useState<1 | 2>(1);
  const [intervention, setIntervention] = useState("");
  const [consent, setConsent] = useState("");
  const [date, setDate] = useState("");
  const [gouvernorat, setGouvernorat] = useState("");
  const [simulated, setSimulated] = useState(false);
  const create = useMutation({
    mutationFn: () =>
      api.createArchiveBatch({
        task,
        media_kind: kind,
        intervention: intervention.trim(),
        consent_ref: consent.trim(),
        occurred_on: date || null,
        gouvernorat_code: gouvernorat ? Number(gouvernorat) : null,
        frame_every_s: kind === "video" ? every : null,
        simulated,
      }),
    onSuccess: (r) => {
      setIntervention("");
      onOpened(r.id);
      void qc.invalidateQueries({ queryKey: learningKeys.archive });
    },
  });
  const ready = intervention.trim() !== "" && consent.trim() !== "";
  const submit = (e: { preventDefault: () => void }) => {
    e.preventDefault();
    if (ready) create.mutate();
  };
  return (
    <Step n={1} title={t("archive.new.title")} id={`${id}-t`}>
      <p className="muted">{t("archive.new.help")}</p>
      <form className="archive__form" onSubmit={submit}>
        <Segmented
          legend={t("archive.new.task")}
          name={`${id}-task`}
          value={task}
          options={ARCHIVE_TASKS}
          label={(v) => t(`archive.task.${v}`)}
          onChange={setTask}
        />
        <Segmented
          legend={t("archive.new.kind")}
          name={`${id}-kind`}
          value={kind}
          options={["image", "video"] as const}
          label={(v) => t(`archive.kind.${v}`)}
          onChange={setKind}
        />
        {kind === "video" && (
          <Segmented
            legend={t("archive.new.every")}
            name={`${id}-every`}
            value={every}
            options={[1, 2] as const}
            label={(v) => t(`archive.new.every${v}`)}
            onChange={setEvery}
          />
        )}
        <div className="field">
          <label htmlFor={`${id}-int`}>{t("archive.new.intervention")}</label>
          <input
            id={`${id}-int`}
            value={intervention}
            maxLength={120}
            required
            placeholder={t("archive.new.interventionHint")}
            onChange={(e) => setIntervention(e.target.value)}
          />
        </div>
        <div className="archive__row">
          <div className="field">
            <label htmlFor={`${id}-date`}>{t("archive.new.date")}</label>
            <input
              id={`${id}-date`}
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}-gov`}>{t("archive.new.gouvernorat")}</label>
            <select
              id={`${id}-gov`}
              value={gouvernorat}
              onChange={(e) => setGouvernorat(e.target.value)}
            >
              <option value="">{t("archive.new.noGouvernorat")}</option>
              {gouvernorats.list.map((g) => (
                <option key={g.code} value={g.code}>
                  {gouvernorats.nameOf(g.code)}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="field">
          <label htmlFor={`${id}-consent`}>{t("archive.new.consent")}</label>
          <input
            id={`${id}-consent`}
            value={consent}
            maxLength={120}
            required
            placeholder={t("archive.new.consentHint")}
            onChange={(e) => setConsent(e.target.value)}
          />
        </div>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={simulated}
            onChange={(e) => setSimulated(e.target.checked)}
          />
          <span>{t("archive.new.simulated")}</span>
        </label>
        <div className="actions">
          <button
            type="submit"
            className="btn btn--primary"
            disabled={!ready || create.isPending}
          >
            {t("archive.new.open")}
          </button>
        </div>
        <Failure error={create.error} />
      </form>
    </Step>
  );
}

interface Progress {
  total: number;
  added: number;
  duplicate: number;
  refused: number;
}

/** Step 2: bring the files of a batch in, from the browser or from a folder of the GPU machine. */
function BringFiles({
  batches,
  selected,
  onSelect,
  data,
}: {
  batches: ArchiveBatch[];
  selected: string;
  onSelect: (id: string) => void;
  data: ArchiveOverview;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const id = useId();
  const batch = batches.find((b) => b.id === selected);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [busy, setBusy] = useState(false);
  const send = async (files: File[]) => {
    if (!batch) return;
    setBusy(true);
    const p: Progress = {
      total: files.length,
      added: 0,
      duplicate: 0,
      refused: 0,
    };
    setProgress({ ...p });
    for (const file of files) {
      try {
        const r = await api.uploadArchiveFile(batch.id, file);
        if (r.status === "added") p.added += 1;
        else p.duplicate += 1;
      } catch {
        p.refused += 1;
      }
      setProgress({ ...p });
    }
    setBusy(false);
    void qc.invalidateQueries({ queryKey: learningKeys.archive });
  };
  const accept = batch ? data.limits.types[batch.media_kind].join(",") : "";
  return (
    <Step n={2} title={t("archive.bring.title")} id={`${id}-t`}>
      <p className="muted">{t("archive.bring.help")}</p>
      <div className="field">
        <label htmlFor={`${id}-batch`}>{t("archive.bring.batch")}</label>
        <select
          id={`${id}-batch`}
          value={selected}
          onChange={(e) => onSelect(e.target.value)}
        >
          <option value="">{t("archive.bring.choose")}</option>
          {batches.map((b) => (
            <option key={b.id} value={b.id}>
              {b.intervention} · {t(`archive.task.${b.task}`)} ·{" "}
              {t(`archive.kind.${b.media_kind}`)}
            </option>
          ))}
        </select>
      </div>
      {batch && (
        <>
          <div className="archive__drop">
            <Icon
              name={batch.media_kind === "video" ? "videocam" : "folderOpen"}
            />
            <label className="btn btn--primary" htmlFor={`${id}-files`}>
              {t(`archive.bring.pick.${batch.media_kind}`)}
            </label>
            <input
              id={`${id}-files`}
              className="visually-hidden"
              type="file"
              multiple
              accept={accept}
              disabled={busy}
              onChange={(e) => {
                const files = Array.from(e.target.files ?? []);
                e.target.value = "";
                if (files.length) void send(files);
              }}
            />
            <span className="muted">
              {t("archive.bring.limits", {
                types: data.limits.types[batch.media_kind]
                  .map((x) => x.split("/")[1])
                  .join("، "),
                size: fmt.bytes(data.limits.max_bytes[batch.media_kind]),
              })}
            </span>
          </div>
          {progress && (
            <div role="status" className="archive__progress">
              <progress
                max={progress.total}
                value={progress.added + progress.duplicate + progress.refused}
              />
              <span>
                {t("archive.bring.progress", {
                  done: progress.added + progress.duplicate + progress.refused,
                  total: progress.total,
                  added: progress.added,
                  duplicate: progress.duplicate,
                  refused: progress.refused,
                })}
              </span>
            </div>
          )}
        </>
      )}
      <details className="archive__folder">
        <summary>{t("archive.bring.folder.title")}</summary>
        <p className="muted">{t("archive.bring.folder.help")}</p>
        <pre dir="ltr">
          {
            'python training/archive_import.py --api https://ehimaya.local/api --task fire_smoke \\\n    --kind image --consent "<مرجع الموافقة>" D:\\ARCHIVE\\حرائق'
          }
        </pre>
      </details>
    </Step>
  );
}

function SideTag({ side }: { side: ArchiveBatch["side"] }) {
  const { t } = useTranslation();
  return (
    <span className={`pill ${side === "train" ? "tone-navy" : "tone-purple"}`}>
      {t(`archive.side.${side}`)}
    </span>
  );
}

/** The interventions brought in: counts only, never the images. */
function Batches({
  batches,
  canImport,
}: {
  batches: ArchiveBatch[];
  canImport: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const gouvernorats = useGouvernorats();
  const id = useId();
  const [confirming, setConfirming] = useState<string | null>(null);
  const remove = useMutation({
    mutationFn: (batchId: string) => api.deleteArchiveBatch(batchId),
    onSuccess: () => {
      setConfirming(null);
      void qc.invalidateQueries({ queryKey: learningKeys.archive });
    },
  });
  return (
    <section className="card archive__step" aria-labelledby={`${id}-t`}>
      <h2 id={`${id}-t`}>{t("archive.list.title")}</h2>
      <p className="muted">{t("archive.list.help")}</p>
      {batches.length === 0 ? (
        <p className="muted">{t("archive.list.none")}</p>
      ) : (
        <div className="table-wrap">
          <table className="table table--compact">
            <caption className="visually-hidden">
              {t("archive.list.title")}
            </caption>
            <thead>
              <tr>
                <th scope="col">{t("archive.list.intervention")}</th>
                <th scope="col">{t("archive.list.task")}</th>
                <th scope="col">{t("archive.list.kind")}</th>
                <th scope="col">{t("archive.list.files")}</th>
                <th scope="col">{t("archive.list.side")}</th>
                <th scope="col">{t("archive.list.sampled")}</th>
                <th scope="col">{t("archive.list.consent")}</th>
                {canImport && <th scope="col">{t("archive.list.actions")}</th>}
              </tr>
            </thead>
            <tbody>
              {batches.map((b) => (
                <tr key={b.id}>
                  <th scope="row">
                    {b.intervention}{" "}
                    {b.simulated && <SimTag label={t("archive.simTitle")} />}
                    <div className="muted">
                      {[
                        b.occurred_on && fmt.date(b.occurred_on),
                        gouvernorats.nameOf(b.gouvernorat_code),
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </div>
                  </th>
                  <td>{t(`archive.task.${b.task}`)}</td>
                  <td>
                    {t(`archive.kind.${b.media_kind}`)}
                    {b.frame_every_s && (
                      <div className="muted">
                        {t(`archive.new.every${b.frame_every_s}`)}
                      </div>
                    )}
                  </td>
                  <td>
                    {fmt.number(b.items)}{" "}
                    <span className="muted">({fmt.bytes(b.bytes)})</span>
                  </td>
                  <td>
                    <SideTag side={b.side} />
                  </td>
                  <td>{fmt.number(b.sampled)}</td>
                  <td>{b.consent_ref}</td>
                  {canImport && (
                    <td>
                      {confirming === b.id ? (
                        <span className="actions">
                          <button
                            type="button"
                            className="btn btn--small btn--danger"
                            disabled={remove.isPending}
                            onClick={() => remove.mutate(b.id)}
                          >
                            {t("archive.list.confirmDelete")}
                          </button>
                          <button
                            type="button"
                            className="btn btn--small btn--ghost"
                            onClick={() => setConfirming(null)}
                          >
                            {t("archive.list.cancel")}
                          </button>
                        </span>
                      ) : (
                        <button
                          type="button"
                          className="btn btn--small btn--ghost"
                          onClick={() => setConfirming(b.id)}
                        >
                          {t("archive.list.delete")}
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Failure error={remove.error} />
    </section>
  );
}

/** Step 3: the sample of one training, drawn evenly across its interventions; exported for the GPU machine. */
function SampleCard({
  task,
  data,
  canSample,
}: {
  task: ArchiveTask;
  data: ArchiveOverview;
  canSample: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const fmt = useFormat();
  const id = useId();
  const totals = data.totals[task];
  const [size, setSize] = useState(500);
  const [per, setPer] = useState(50);
  const refresh = () =>
    void qc.invalidateQueries({ queryKey: learningKeys.archive });
  const draw = useMutation({
    mutationFn: () =>
      api.drawArchiveSample({ task, size, per_intervention: per }),
    onSuccess: refresh,
  });
  const reset = useMutation({
    mutationFn: () => api.resetArchiveSample(task),
    onSuccess: refresh,
  });
  const download = useMutation({
    mutationFn: () => api.archiveManifest(task),
    onSuccess: saveDownload,
  });
  const files = totals.images + totals.videos;
  return (
    <div className="archive__sample">
      <h3>{t(`archive.task.${task}`)}</h3>
      <dl className="learning__figures">
        <div>
          <dt>{t("archive.sample.interventions")}</dt>
          <dd>{fmt.number(totals.interventions)}</dd>
        </div>
        <div>
          <dt>{t("archive.sample.images")}</dt>
          <dd>{fmt.number(totals.images)}</dd>
        </div>
        <div>
          <dt>{t("archive.sample.videos")}</dt>
          <dd>{fmt.number(totals.videos)}</dd>
        </div>
        <div>
          <dt>{t("archive.sample.inSample")}</dt>
          <dd>
            {fmt.number(totals.sampled)}{" "}
            <span className="muted">
              {t("archive.sample.split", {
                train: fmt.number(totals.sampled_train),
                heldout: fmt.number(totals.sampled_heldout),
                interventions: fmt.number(totals.sampled_interventions),
              })}
            </span>
          </dd>
        </div>
      </dl>
      {totals.sampled > 0 && totals.sampled_heldout === 0 && (
        <p className="archive__warn" role="note">
          <Icon name="warning" /> {t("archive.sample.noHeldout")}
        </p>
      )}
      {canSample && (
        <>
          <div className="archive__row">
            <div className="field field--inline">
              <span id={`${id}-size`}>{t("archive.sample.size")}</span>
              <Stepper
                value={size}
                min={10}
                max={data.limits.sample_max}
                step={50}
                labelledBy={`${id}-size`}
                unit={t("archive.sample.files")}
                onChange={setSize}
              />
            </div>
            <div className="field field--inline">
              <span id={`${id}-per`}>{t("archive.sample.per")}</span>
              <Stepper
                value={per}
                min={1}
                max={data.limits.per_intervention_max}
                step={10}
                labelledBy={`${id}-per`}
                unit={t("archive.sample.files")}
                onChange={setPer}
              />
            </div>
          </div>
          <div className="actions">
            <button
              type="button"
              className="btn btn--primary btn--small"
              disabled={files === 0 || draw.isPending}
              onClick={() => draw.mutate()}
            >
              {t("archive.sample.draw")}
            </button>
            <button
              type="button"
              className="btn btn--small"
              disabled={totals.sampled === 0 || download.isPending}
              onClick={() => download.mutate()}
            >
              {t("archive.sample.export")}
            </button>
            <button
              type="button"
              className="btn btn--small btn--ghost"
              disabled={totals.sampled === 0 || reset.isPending}
              onClick={() => reset.mutate()}
            >
              {t("archive.sample.reset")}
            </button>
          </div>
          {draw.data && (
            <p role="status" className="muted">
              {t("archive.sample.drawn", {
                added: fmt.number(draw.data.added),
                sampled: fmt.number(draw.data.sampled),
              })}
            </p>
          )}
          <Failure error={draw.error ?? reset.error ?? download.error} />
        </>
      )}
    </div>
  );
}

export function ArchiveTrial({
  canImport,
  canSample,
}: {
  canImport: boolean;
  canSample: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const [selected, setSelected] = useState("");
  const query = useQuery({
    queryKey: learningKeys.archive,
    queryFn: ({ signal }) => api.archive(signal),
  });
  const data = query.data;
  return (
    <div className="archive">
      <div className="archive__privacy" role="note">
        <Icon name="policy" />
        <p>{t("archive.privacy")}</p>
      </div>
      {query.isPending && <Loading />}
      {query.isError && (
        <ErrorBox error={query.error} onRetry={() => void query.refetch()} />
      )}
      {data && (
        <>
          {canImport && (
            <>
              <NewBatch onOpened={setSelected} />
              <BringFiles
                batches={data.batches}
                selected={selected}
                onSelect={setSelected}
                data={data}
              />
            </>
          )}
          <Batches batches={data.batches} canImport={canImport} />
          <Step n={3} title={t("archive.sample.title")} id={`${id}-s`}>
            <p className="muted">{t("archive.sample.help")}</p>
            <div className="archive__samples">
              {ARCHIVE_TASKS.map((task) => (
                <SampleCard
                  key={task}
                  task={task}
                  data={data}
                  canSample={canSample}
                />
              ))}
            </div>
          </Step>
        </>
      )}
    </div>
  );
}
