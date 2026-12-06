import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { p7Keys } from "../lib/phase7Api";
import type { CallTranscript, StaffCall } from "../lib/telephonyTypes";
import { ExportButtons } from "./ExportButtons";

/** Seconds of audio per piece sent from the operator's audio input (the server transcribes each piece). */
export const PIECE_S = 6;
const LIVE_REFRESH_MS = 3000;
const DEVICE_KEY = "ehimaya.call-line.device";

function clock(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

/**
 * The text of a call (Yamen 2026-12-06, «تفريغ مكالمات 198»): the live pieces while it lasts, then the draft the
 * operator corrects and approves. The same text on the softphone, the calls page and the report it is linked to; the
 * approved text is closed (read-only everywhere).
 */
export function CallTranscriptPanel({
  callId,
  compact = false,
}: {
  callId: string;
  compact?: boolean;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const boxId = useId();
  const query = useQuery({
    queryKey: p7Keys.transcript(callId),
    queryFn: ({ signal }) => api.callTranscript(callId, signal),
    refetchInterval: (q) =>
      q.state.data?.status === "live" ? LIVE_REFRESH_MS : false,
  });
  const data = query.data;
  // The operator's edit while it is not saved; the saved text otherwise.
  const [edited, setText] = useState<string | null>(null);
  const text = edited ?? data?.text ?? "";
  const done = (next: CallTranscript) => {
    qc.setQueryData(p7Keys.transcript(callId), next);
    setText(null);
  };
  const save = useMutation({
    mutationFn: () => api.editCallTranscript(callId, text),
    onSuccess: done,
  });
  const approve = useMutation({
    mutationFn: () => api.approveCallTranscript(callId),
    onSuccess: done,
  });
  const error = save.error ?? approve.error;

  if (!data || data.status === "none") {
    return compact ? null : (
      <p className="muted" data-feature="calls.transcript">
        {t("transcript.none")}
      </p>
    );
  }
  const segments = compact ? data.segments.slice(-4) : data.segments;
  return (
    <section
      className="call-transcript"
      aria-label={t("transcript.title")}
      data-feature="calls.transcript"
    >
      <h4 className="call-transcript__head">
        {t("transcript.title")}{" "}
        <span className={`chip chip--transcript-${data.status}`} role="status">
          {t(`transcript.status.${data.status}`)}
        </span>
      </h4>
      {data.status === "live" && segments.length === 0 && (
        <p className="muted">{t("transcript.listening")}</p>
      )}
      {(data.status === "live" || !compact) && segments.length > 0 && (
        <ol
          className="call-transcript__pieces"
          aria-live={data.status === "live" ? "polite" : "off"}
        >
          {segments.map((s) => (
            <li key={s.seq}>
              <time className="muted" dir="ltr">
                {clock(s.offset_s)}
              </time>{" "}
              <span dir="auto">{s.text}</span>
            </li>
          ))}
        </ol>
      )}
      {data.status !== "live" && (
        <>
          <label htmlFor={boxId} className="visually-hidden">
            {t("transcript.text")}
          </label>
          <textarea
            id={boxId}
            dir="auto"
            rows={compact ? 4 : 8}
            value={text}
            readOnly={data.status === "final"}
            onChange={(e) => setText(e.target.value)}
          />
          <p className="muted">
            {t(`transcript.source.${data.draft_source ?? "live"}`)}
            {data.status === "final" && ` · ${t("transcript.closed")}`}
          </p>
          {data.status === "draft" && (
            <div className="actions">
              <button
                type="button"
                className="btn"
                data-feature="calls.transcript_edit"
                disabled={save.isPending || text === (data.text ?? "")}
                onClick={() => save.mutate()}
              >
                {t("transcript.edit")}
              </button>
              <button
                type="button"
                className="btn btn--primary"
                data-feature="calls.transcript_approve"
                disabled={
                  approve.isPending ||
                  text !== (data.text ?? "") ||
                  !text.trim()
                }
                onClick={() => approve.mutate()}
              >
                {t("transcript.approve")}
              </button>
            </div>
          )}
          {!compact && (
            <ExportButtons
              label={t("transcript.title")}
              file={(format) => api.exportCallTranscript(callId, format)}
            />
          )}
        </>
      )}
      {error !== null && (
        <p className="field__error" role="alert">
          {t(errorMessageKey(error))}
        </p>
      )}
    </section>
  );
}

/** Sends the chosen audio input a piece at a time while `active` (each piece a whole file the model can read). */
function useLineCapture(callId: string | null, deviceId: string) {
  const { api } = useServices();
  const [level, setLevel] = useState(0);
  const [failed, setFailed] = useState<unknown>(null);
  // An insecure page (http) or an old browser has no audio capture: said once, nothing is sent.
  const supported =
    "mediaDevices" in navigator && typeof MediaRecorder !== "undefined";
  useEffect(() => {
    if (!callId || !supported) return;
    let stopped = false;
    let stream: MediaStream | null = null;
    let recorder: MediaRecorder | null = null;
    let seq = 0;
    let offset = 0;
    let meter = 0;
    let context: AudioContext | null = null;
    const piece = () => {
      if (stopped || !stream) return;
      const chunks: Blob[] = [];
      const rec = new MediaRecorder(stream);
      recorder = rec;
      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data);
      };
      rec.onstop = () => {
        const audio = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
        const n = seq++;
        const at = offset;
        offset += PIECE_S;
        if (audio.size > 0)
          void api.sendCallAudio(callId, n, at, audio).catch(setFailed);
        piece();
      };
      rec.start();
      window.setTimeout(() => {
        if (rec.state === "recording") rec.stop();
      }, PIECE_S * 1000);
    };
    navigator.mediaDevices
      .getUserMedia({
        audio: deviceId ? { deviceId: { exact: deviceId } } : true,
      })
      .then((s) => {
        if (stopped) {
          s.getTracks().forEach((track) => track.stop());
          return;
        }
        stream = s;
        try {
          context = new AudioContext();
          const analyser = context.createAnalyser();
          context.createMediaStreamSource(s).connect(analyser);
          const buf = new Uint8Array(analyser.fftSize);
          meter = window.setInterval(() => {
            analyser.getByteTimeDomainData(buf);
            let peak = 0;
            for (const v of buf) peak = Math.max(peak, Math.abs(v - 128));
            setLevel(Math.min(1, peak / 64));
          }, 200);
        } catch {
          /* the meter is a comfort only */
        }
        piece();
      }, setFailed);
    return () => {
      stopped = true;
      window.clearInterval(meter);
      if (recorder?.state === "recording") recorder.stop();
      stream?.getTracks().forEach((track) => track.stop());
      void context?.close();
    };
  }, [api, callId, deviceId, supported]);
  const unsupported =
    callId && !supported
      ? new DOMException("no audio capture", "NotSupportedError")
      : null;
  return { level, failed: failed ?? unsupported };
}

/**
 * A call answered on the room's desk phone (Yamen 2026-12-06): the operator opens it here, picks the audio input
 * the handset adapter (or the line recorder box) is plugged into, and the text appears while they talk.
 */
export function LineCallPanel() {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const ids = { number: useId(), device: useId() };
  const [open, setOpen] = useState(false);
  const [number, setNumber] = useState("");
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [deviceId, setDeviceId] = useState(
    () => localStorage.getItem(DEVICE_KEY) ?? "",
  );
  const [call, setCall] = useState<StaffCall | null>(null);
  const capture = useLineCapture(
    call && !call.ended_at ? call.id : null,
    deviceId,
  );
  useEffect(() => {
    if (!open || !("mediaDevices" in navigator)) return;
    // Labels are shown once the page was allowed the microphone; ask once so the adapter can be recognised.
    void navigator.mediaDevices
      .getUserMedia({ audio: true })
      .then((s) => s.getTracks().forEach((track) => track.stop()))
      .catch(() => undefined)
      .then(() => navigator.mediaDevices.enumerateDevices())
      .then((all) => setDevices(all.filter((d) => d.kind === "audioinput")));
  }, [open]);
  const begin = useMutation({
    mutationFn: () => api.openLineCall(number.trim() || null),
    onSuccess: (c) => {
      setCall(c);
      void qc.invalidateQueries({ queryKey: p7Keys.callsAll });
    },
  });
  const end = useMutation({
    mutationFn: (id: string) => api.endLineCall(id),
    onSuccess: (c) => {
      setCall(c);
      void qc.invalidateQueries({ queryKey: p7Keys.callsAll });
    },
  });
  const chooseDevice = (id: string) => {
    setDeviceId(id);
    localStorage.setItem(DEVICE_KEY, id);
  };
  if (!open) {
    return (
      <button
        type="button"
        className="btn"
        data-feature="calls.line"
        onClick={() => setOpen(true)}
      >
        {t("transcript.line.open")}
      </button>
    );
  }
  const live = call !== null && !call.ended_at;
  return (
    <section
      className="card line-call"
      aria-label={t("transcript.line.title")}
      data-feature="calls.line"
    >
      <h3>{t("transcript.line.title")}</h3>
      <p className="muted">{t("transcript.line.intro")}</p>
      <div className="filters">
        <div className="field">
          <label htmlFor={ids.device}>{t("transcript.line.device")}</label>
          <select
            id={ids.device}
            value={deviceId}
            disabled={live}
            onChange={(e) => chooseDevice(e.target.value)}
          >
            <option value="">{t("transcript.line.defaultDevice")}</option>
            {devices.map((d, i) => (
              <option key={d.deviceId || i} value={d.deviceId}>
                {d.label || t("transcript.line.deviceN", { n: i + 1 })}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={ids.number}>{t("transcript.line.number")}</label>
          <input
            id={ids.number}
            type="tel"
            dir="ltr"
            value={number}
            disabled={call !== null}
            onChange={(e) => setNumber(e.target.value)}
          />
        </div>
      </div>
      {live && (
        <p className="muted" role="status">
          <span className="live-dot" aria-hidden="true" />{" "}
          {t("transcript.line.listening")}{" "}
          <meter
            min={0}
            max={1}
            value={capture.level}
            aria-label={t("transcript.line.level")}
          />
        </p>
      )}
      <div className="actions">
        {call === null && (
          <button
            type="button"
            className="btn btn--primary"
            disabled={begin.isPending}
            onClick={() => begin.mutate()}
          >
            {t("transcript.line.start")}
          </button>
        )}
        {live && (
          <button
            type="button"
            className="btn btn--danger"
            disabled={end.isPending}
            onClick={() => end.mutate(call.id)}
          >
            {t("transcript.line.end")}
          </button>
        )}
        {(call === null || call.ended_at) && (
          <button
            type="button"
            className="btn"
            onClick={() => {
              setCall(null);
              setNumber("");
              setOpen(false);
            }}
          >
            {t("transcript.line.close")}
          </button>
        )}
      </div>
      {[begin.error, end.error, capture.failed].map(
        (e, i) =>
          e !== null && (
            <p key={i} className="field__error" role="alert">
              {e instanceof DOMException
                ? t("transcript.line.noDevice")
                : t(errorMessageKey(e))}
            </p>
          ),
      )}
      {call && <CallTranscriptPanel callId={call.id} />}
    </section>
  );
}
