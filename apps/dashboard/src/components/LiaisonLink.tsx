import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import { useFormat } from "../lib/hooks";
import {
  ALWAYS_FIELDS,
  CHANNELS,
  CHANNEL_TONE,
  HANDOVER_WHATS,
  TALKING,
  PERSONAL_FIELDS,
  SHARE_FIELDS,
  SHARE_STAGES,
  liaisonKeys,
  type AgreementIn,
  type Channel,
  type ContactBody,
  type HandoverWhat,
  type IncidentLiaison,
  type Party,
  type Rule,
  type Share,
  type ShareField,
} from "../lib/liaison";
import { ErrorBox, Loading } from "./Feedback";
import { Icon, Pill } from "./Icon";
import { StageTrack, type Stage } from "./StageTrack";

/**
 * The automatic link with a partner body that has a system (OS20-1, docs/phase-os20-1/design-os20-1.md), inside the
 * body's row of the report. The room chooses what is sent (the kind, the place and the time always; the reporter and
 * the photos only with a written reason, when the agreement allows them), sees the message as the body receives it,
 * then follows the stages: sent, received (the signed receipt), accepted with the means and the arrival, en route, on
 * scene. Short messages both ways. No receipt after the agreement's attempts or window: a red bar asks to call the
 * body with the call buttons of the row. A closed report is read-only. The trial channel is the simulated partner
 * [SIM]. Hidden by the system administrator (``idea.liaison_exchange``): the body is reached by phone only.
 */
export function PartyLink({
  incidentId,
  party,
  canWrite,
  closed,
  onCall,
}: {
  incidentId: string;
  party: Party;
  canWrite: boolean;
  closed: boolean;
  onCall: () => void;
}) {
  const { t } = useTranslation();
  const channel = party.channel ?? "phone";
  const canShare = useCan("liaison.share", canWrite);
  const [open, setOpen] = useState(false);
  if (channel === "phone") return null;
  const share = party.share ?? null;
  const write = canShare && !closed;
  return (
    <div className="liaison-link">
      <div className="liaison-link__head">
        <Pill tone={CHANNEL_TONE[channel]}>
          <Icon name="hub" size={14} /> {t(`liaison.channel.${channel}`)}
        </Pill>
        {channel === "trial" && <span className="tag tag--sim">[SIM]</span>}
        {!share && write && !open && (
          <button
            type="button"
            className="btn btn--small btn--primary"
            onClick={() => setOpen(true)}
          >
            <Icon name="sync" size={16} /> {t("liaison.share.open")}
          </button>
        )}
        {closed && <Pill tone="slate">{t("liaison.share.closed")}</Pill>}
      </div>
      {!share && open && (
        <ShareBox
          incidentId={incidentId}
          party={party}
          channel={channel}
          onClose={() => setOpen(false)}
        />
      )}
      {share && (
        <ShareView
          incidentId={incidentId}
          party={party}
          share={share}
          write={write}
          onCall={onCall}
        />
      )}
    </div>
  );
}

function useSaveShare(incidentId: string, partyId: string) {
  const qc = useQueryClient();
  return (share: Share) => {
    qc.setQueryData<IncidentLiaison>(liaisonKeys.incident(incidentId), (old) =>
      old
        ? {
            ...old,
            parties: old.parties.map((p) =>
              p.id === partyId ? { ...p, share } : p,
            ),
          }
        : old,
    );
    void qc.invalidateQueries({ queryKey: liaisonKeys.incident(incidentId) });
  };
}

function ShareBox({
  incidentId,
  party,
  channel,
  onClose,
}: {
  incidentId: string;
  party: Party;
  channel: Channel;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const base = useId();
  const saved = useSaveShare(incidentId, party.id);
  const offer = useQuery({
    queryKey: liaisonKeys.offer(party.id),
    queryFn: ({ signal }) =>
      api.liaisonShareOffer(incidentId, party.id, signal),
  });
  const [chosen, setChosen] = useState<Set<ShareField> | null>(null);
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const profile = offer.data?.profile;
  const fields =
    chosen ??
    new Set<ShareField>(SHARE_FIELDS.filter((f) => profile?.[f] === "send"));
  const needsReason = [...fields].some((f) => profile?.[f] === "reason");
  const send = useMutation({
    mutationFn: () =>
      api.liaisonShare(incidentId, party.id, {
        fields: [...fields],
        reason: needsReason ? reason.trim() : null,
        note: note.trim() || null,
      }),
    onSuccess: (share) => {
      saved(share);
      onClose();
    },
  });
  const toggle = (f: ShareField) => {
    const next = new Set(fields);
    if (next.has(f)) next.delete(f);
    else next.add(f);
    setChosen(next);
  };
  const ready = !needsReason || reason.trim().length >= 5;
  return (
    <div className="liaison-share card">
      <h4>{t("liaison.share.title", { body: party.body_name })}</h4>
      {offer.isLoading && <Loading />}
      {offer.isError && <ErrorBox error={offer.error} />}
      {profile && (
        <>
          <fieldset className="liaison-share__fields">
            <legend>{t("liaison.share.fields")}</legend>
            {SHARE_FIELDS.map((f) => {
              const rule = profile[f] ?? "never";
              const fixed = ALWAYS_FIELDS.includes(f);
              return (
                <label
                  key={f}
                  className={`liaison-share__field liaison-share__field--${rule}`}
                >
                  <input
                    type="checkbox"
                    checked={fixed || fields.has(f)}
                    disabled={fixed || rule === "never"}
                    onChange={() => toggle(f)}
                  />
                  <span>{t(`liaison.field.${f}`)}</span>
                  <small className="muted">
                    {fixed
                      ? t("liaison.share.always")
                      : t(`liaison.rule.${rule}`)}
                  </small>
                </label>
              );
            })}
          </fieldset>
          {needsReason && (
            <div className="field">
              <label htmlFor={`${base}-reason`}>
                {t("liaison.share.reason")}
              </label>
              <textarea
                id={`${base}-reason`}
                required
                minLength={5}
                maxLength={300}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>
          )}
          <div className="field">
            <label htmlFor={`${base}-note`}>{t("liaison.share.note")}</label>
            <textarea
              id={`${base}-note`}
              maxLength={500}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </div>
          <details className="liaison-share__preview">
            <summary>{t("liaison.share.preview")}</summary>
            <p className="muted">{t("liaison.share.previewHint")}</p>
            <pre dir="ltr">
              {JSON.stringify(offer.data?.preview ?? {}, null, 2)}
            </pre>
          </details>
          <p className="muted">
            {t(
              channel === "notify"
                ? "liaison.share.notifyHint"
                : "liaison.share.hint",
            )}
            {channel === "trial" && ` ${t("liaison.share.trialHint")}`}
          </p>
          {send.isError && <ErrorBox error={send.error} />}
          <div className="actions">
            <button
              type="button"
              className="btn btn--primary"
              disabled={!ready || send.isPending}
              onClick={() => send.mutate()}
            >
              <Icon name="sync" size={16} /> {t("liaison.share.send")}
            </button>
            <button type="button" className="btn btn--ghost" onClick={onClose}>
              {t("common.cancel")}
            </button>
          </div>
        </>
      )}
    </div>
  );
}

export function shareStages(share: Share, t: TFunction): Stage[] {
  const at: Record<string, string | null> = {
    pending: share.sent_at,
    received: share.received_at,
    accepted: share.accepted_at,
    en_route: share.en_route_at,
    on_scene: share.on_scene_at,
  };
  const reached =
    share.state === "declined" ? 1 : SHARE_STAGES.indexOf(share.state);
  const stages: Stage[] = SHARE_STAGES.map((s, i) => ({
    key: s,
    label: t(`liaison.stage.${s}`),
    at: at[s],
    state:
      i < reached || (i === reached && s === "on_scene")
        ? "done"
        : i === reached
          ? "current"
          : "todo",
    sub:
      s === "pending" && share.attempts > 1
        ? t("liaison.share.attempts", { n: share.attempts })
        : s === "accepted" && share.means
          ? share.means
          : null,
  }));
  if (share.state === "declined") {
    stages.splice(2, stages.length - 2, {
      key: "declined",
      label: t("liaison.stage.declined"),
      at: share.declined_at,
      state: "failed",
      sub: share.declined_reason,
    });
  }
  return stages;
}

function ShareView({
  incidentId,
  party,
  share,
  write,
  onCall,
}: {
  incidentId: string;
  party: Party;
  share: Share;
  write: boolean;
  onCall: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const base = useId();
  const saved = useSaveShare(incidentId, party.id);
  const [text, setText] = useState("");
  const update = useMutation({
    mutationFn: () => api.liaisonShareUpdate(incidentId, party.id),
    onSuccess: saved,
  });
  const message = useMutation({
    mutationFn: () => api.liaisonMessage(incidentId, party.id, text.trim()),
    onSuccess: (s) => {
      saved(s);
      setText("");
    },
  });
  const talks = TALKING.includes(share.channel);
  // Hand-over (Yamen 2026-12-06): the room hands the report over to the body (the injured to health ...).
  const canHandOver = useCan("liaison.handover", write);
  const [what, setWhat] = useState<HandoverWhat>("injured");
  const handOver = useMutation({
    mutationFn: () => api.liaisonHandOver(incidentId, party.id, what),
    onSuccess: saved,
  });
  const handed = share.purpose === "handover";
  return (
    <div className="liaison-share-view">
      {handed && (
        <p className="liaison-share-view__handover">
          <Pill tone="purple">
            {t(`liaison.handover.what.${share.handover_what ?? "other"}`)}
          </Pill>{" "}
          {share.handed_at &&
            t("liaison.handover.at", { time: fmt.time(share.handed_at) })}
        </p>
      )}
      <StageTrack
        steps={shareStages(share, t)}
        label={t("liaison.share.track", { body: party.body_name })}
      />
      {share.eta_at &&
        share.state !== "on_scene" &&
        share.state !== "declined" && (
          <p className="liaison-share-view__eta">
            <Icon name="schedule" size={16} />{" "}
            {t("liaison.share.eta", { time: fmt.time(share.eta_at) })}
          </p>
        )}
      {share.call_now && (
        <div className="liaison-callbar" role="alert">
          <Icon name="warning" size={18} />
          <span>
            {t("liaison.share.callNow", {
              body: party.body_name,
              n: share.attempts,
            })}
          </span>
          {write && (
            <button
              type="button"
              className="btn btn--small btn--call"
              onClick={onCall}
            >
              <Icon name="call" size={16} /> {t("liaison.share.call")}
            </button>
          )}
        </div>
      )}
      <p className="muted liaison-share-view__sent">
        {t("liaison.share.sent", {
          fields: share.fields.map((f) => t(`liaison.field.${f}`)).join("، "),
          name: share.by_name ?? "—",
        })}
        {share.reason &&
          ` · ${t("liaison.share.reasonGiven", { reason: share.reason })}`}
        {share.simulated && <span className="tag tag--sim">[SIM]</span>}
      </p>
      {talks && (
        <div className="liaison-messages">
          {share.messages.length > 0 && (
            <ol aria-label={t("liaison.share.messages")}>
              {share.messages.map((m) => (
                <li
                  key={m.id}
                  className={`liaison-message liaison-message--${m.direction}`}
                >
                  <span dir="auto">{m.text}</span>
                  <small className="muted">
                    {m.by_name ?? ""} ·{" "}
                    <span className="mono">{fmt.time(m.at)}</span>
                    {m.direction === "out" &&
                      (m.received_at
                        ? ` · ${t("liaison.share.delivered")}`
                        : ` · ${t("liaison.share.waiting")}`)}
                  </small>
                </li>
              ))}
            </ol>
          )}
          {write && (
            <form
              className="liaison-messages__form"
              onSubmit={(e) => {
                e.preventDefault();
                if (text.trim()) message.mutate();
              }}
            >
              <label htmlFor={`${base}-msg`} className="visually-hidden">
                {t("liaison.share.message")}
              </label>
              <input
                id={`${base}-msg`}
                maxLength={500}
                placeholder={t("liaison.share.message")}
                value={text}
                onChange={(e) => setText(e.target.value)}
              />
              <button
                type="submit"
                className="btn btn--small"
                disabled={!text.trim() || message.isPending}
              >
                {t("liaison.share.sendMessage")}
              </button>
            </form>
          )}
        </div>
      )}
      {write && (
        <div className="actions">
          <button
            type="button"
            className="btn btn--small"
            disabled={update.isPending}
            onClick={() => update.mutate()}
          >
            <Icon name="sync" size={16} /> {t("liaison.share.update")}
          </button>
          {canHandOver && !handed && share.state !== "declined" && (
            <span className="liaison-handover">
              <label htmlFor={`${base}-what`} className="visually-hidden">
                {t("liaison.handover.whatLabel")}
              </label>
              <select
                id={`${base}-what`}
                value={what}
                onChange={(e) => setWhat(e.target.value as HandoverWhat)}
              >
                {HANDOVER_WHATS.map((w) => (
                  <option key={w} value={w}>
                    {t(`liaison.handover.what.${w}`)}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn btn--small"
                disabled={handOver.isPending}
                onClick={() => handOver.mutate()}
              >
                {t("liaison.handover.button", { body: party.body_name })}
              </button>
            </span>
          )}
        </div>
      )}
      {(update.isError || message.isError || handOver.isError) && (
        <ErrorBox error={update.error ?? message.error ?? handOver.error} />
      )}
    </div>
  );
}

// ---------------------------------------------------------------- the agreement of a body

const RULES: readonly Rule[] = ["send", "reason", "never"];

/**
 * The agreement of a body in its card: the channel, the endpoint, the key and its expiry, the data profile, the receipt
 * window, the connection test and the exchange of the last 30 days. The central room's operations manager keeps it.
 */
export function AgreementBox({ body }: { body: ContactBody }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const qc = useQueryClient();
  const keeper =
    Boolean(user?.identity.national) &&
    (user?.identity.roles ?? []).includes("ops_manager");
  const canKeep = useCan("liaison.agreements", keeper);
  const [editing, setEditing] = useState(false);
  const [secret, setSecret] = useState<string | null>(null);
  const q = useQuery({
    queryKey: liaisonKeys.agreement(body.id),
    queryFn: ({ signal }) => api.liaisonAgreement(body.id, signal),
    enabled: canKeep || (body.channel ?? "phone") !== "phone",
  });
  const refresh = () =>
    void qc.invalidateQueries({ queryKey: liaisonKeys.all });
  const key = useMutation({
    mutationFn: () => api.liaisonNewKey(body.id),
    onSuccess: (k) => {
      setSecret(k.secret);
      refresh();
    },
  });
  const test = useMutation({
    mutationFn: () => api.liaisonTestLink(body.id),
    onSuccess: refresh,
  });
  const a = q.data;
  if (!a) return null;
  if (!canKeep && a.channel === "phone") return null;
  return (
    <div className="liaison-agreement">
      <div className="liaison-agreement__head">
        <Pill tone={CHANNEL_TONE[a.channel]}>
          <Icon name="hub" size={14} /> {t(`liaison.channel.${a.channel}`)}
        </Pill>
        {a.channel === "trial" && <span className="tag tag--sim">[SIM]</span>}
        {a.reference && (
          <span className="muted" dir="auto">
            {a.reference}
          </span>
        )}
        {a.key_expiring && (
          <Pill tone="amber">{t("liaison.agreement.expiring")}</Pill>
        )}
        {a.test_ok !== null && (
          <Pill tone={a.test_ok ? "green" : "red"}>
            {t(
              a.test_ok
                ? "liaison.agreement.testOk"
                : "liaison.agreement.testFailed",
            )}
          </Pill>
        )}
      </div>
      {a.channel !== "phone" && (
        <p className="muted">
          {t("liaison.agreement.stats", {
            sent: a.sent_30d,
            received: a.received_30d,
            s: a.receipt_s === null ? "—" : a.receipt_s.toFixed(1),
          })}
          {a.key_expires_on &&
            ` · ${t("liaison.agreement.expires", { date: fmt.date(a.key_expires_on) })}`}
        </p>
      )}
      {secret && (
        <div className="liaison-agreement__secret" role="status">
          <strong>{t("liaison.agreement.secretOnce")}</strong>
          <code dir="ltr">{secret}</code>
          <button
            type="button"
            className="btn btn--small btn--ghost"
            onClick={() => setSecret(null)}
          >
            {t("common.close")}
          </button>
        </div>
      )}
      {canKeep && !editing && (
        <div className="actions">
          <button
            type="button"
            className="btn btn--small"
            onClick={() => setEditing(true)}
          >
            <Icon name="edit" size={16} /> {t("liaison.agreement.edit")}
          </button>
          {a.version > 0 && (
            <button
              type="button"
              className="btn btn--small"
              disabled={key.isPending}
              onClick={() => key.mutate()}
            >
              {t("liaison.agreement.newKey")}
            </button>
          )}
          {a.channel !== "phone" && (
            <button
              type="button"
              className="btn btn--small"
              disabled={test.isPending}
              onClick={() => test.mutate()}
            >
              {t("liaison.agreement.test")}
            </button>
          )}
        </div>
      )}
      {(key.isError || test.isError) && (
        <ErrorBox error={key.error ?? test.error} />
      )}
      {editing && (
        <AgreementForm
          bodyId={body.id}
          initial={{
            // A body inside reads as its app; its agreement still chooses a link or the phone.
            channel: a.channel === "app" ? "phone" : a.channel,
            reference: a.reference,
            signed_on: a.signed_on,
            endpoint: a.endpoint,
            key_expires_on: a.key_expires_on,
            profile: a.profile,
            receipt_window_s: a.receipt_window_s,
            attempts: a.attempts,
            version: a.version,
          }}
          onDone={() => {
            setEditing(false);
            refresh();
          }}
        />
      )}
    </div>
  );
}

function AgreementForm({
  bodyId,
  initial,
  onDone,
}: {
  bodyId: string;
  initial: AgreementIn;
  onDone: () => void;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const base = useId();
  const [v, setV] = useState<AgreementIn>(initial);
  const save = useMutation({
    mutationFn: () =>
      api.liaisonPutAgreement(bodyId, {
        ...v,
        reference: v.reference?.trim() || null,
        endpoint: v.endpoint?.trim() || null,
        signed_on: v.signed_on || null,
        key_expires_on: v.key_expires_on || null,
      }),
    onSuccess: onDone,
  });
  const set = <K extends keyof AgreementIn>(k: K, value: AgreementIn[K]) =>
    setV((o) => ({ ...o, [k]: value }));
  const needsEndpoint = v.channel === "two_way" || v.channel === "notify";
  return (
    <form
      className="liaison-agreement__form"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <div className="field">
        <label htmlFor={`${base}-channel`}>
          {t("liaison.agreement.channel")}
        </label>
        <select
          id={`${base}-channel`}
          value={v.channel}
          onChange={(e) => set("channel", e.target.value as Channel)}
        >
          {CHANNELS.map((c) => (
            <option key={c} value={c}>
              {t(`liaison.channel.${c}`)}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor={`${base}-ref`}>
          {t("liaison.agreement.reference")}
        </label>
        <input
          id={`${base}-ref`}
          value={v.reference ?? ""}
          onChange={(e) => set("reference", e.target.value)}
        />
      </div>
      <div className="field">
        <label htmlFor={`${base}-signed`}>
          {t("liaison.agreement.signedOn")}
        </label>
        <input
          id={`${base}-signed`}
          type="date"
          value={v.signed_on ?? ""}
          onChange={(e) => set("signed_on", e.target.value)}
        />
      </div>
      {needsEndpoint && (
        <div className="field">
          <label htmlFor={`${base}-endpoint`}>
            {t("liaison.agreement.endpoint")}
          </label>
          <input
            id={`${base}-endpoint`}
            type="url"
            dir="ltr"
            required
            pattern="https://.+"
            value={v.endpoint ?? ""}
            onChange={(e) => set("endpoint", e.target.value)}
          />
        </div>
      )}
      <div className="field">
        <label htmlFor={`${base}-expires`}>
          {t("liaison.agreement.keyExpires")}
        </label>
        <input
          id={`${base}-expires`}
          type="date"
          value={v.key_expires_on ?? ""}
          onChange={(e) => set("key_expires_on", e.target.value)}
        />
      </div>
      <fieldset className="liaison-agreement__profile">
        <legend>{t("liaison.agreement.profile")}</legend>
        {SHARE_FIELDS.map((f) => {
          const fixed = ALWAYS_FIELDS.includes(f);
          const value = fixed ? "send" : (v.profile[f] ?? "never");
          return (
            <label key={f}>
              <span>{t(`liaison.field.${f}`)}</span>
              <select
                value={value}
                disabled={fixed}
                onChange={(e) =>
                  set("profile", { ...v.profile, [f]: e.target.value as Rule })
                }
              >
                {RULES.filter(
                  (r) => !(PERSONAL_FIELDS.includes(f) && r === "send"),
                ).map((r) => (
                  <option key={r} value={r}>
                    {t(`liaison.rule.${r}`)}
                  </option>
                ))}
              </select>
            </label>
          );
        })}
      </fieldset>
      <div className="field">
        <label htmlFor={`${base}-window`}>
          {t("liaison.agreement.window")}
        </label>
        <input
          id={`${base}-window`}
          type="number"
          min={10}
          max={600}
          value={v.receipt_window_s}
          onChange={(e) => set("receipt_window_s", Number(e.target.value))}
        />
      </div>
      <div className="field">
        <label htmlFor={`${base}-attempts`}>
          {t("liaison.agreement.attempts")}
        </label>
        <input
          id={`${base}-attempts`}
          type="number"
          min={1}
          max={10}
          value={v.attempts}
          onChange={(e) => set("attempts", Number(e.target.value))}
        />
      </div>
      {save.isError && <ErrorBox error={save.error} />}
      <div className="actions">
        <button
          type="submit"
          className="btn btn--primary"
          disabled={save.isPending}
        >
          {t("liaison.agreement.save")}
        </button>
        <button type="button" className="btn btn--ghost" onClick={onDone}>
          {t("common.cancel")}
        </button>
      </div>
    </form>
  );
}
