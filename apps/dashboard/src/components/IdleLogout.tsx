// covers: idle timeout of the staff sessions (Yamen 2026-12-07: «المصادقة الثنائية عند التسجيل الأول فقط وبعد ذلك
// time out للصفحات يستطيع المدير تغييره من الإعدادات»). The dashboard renews its tokens on its own and polls the API,
// so the Keycloak session never idles while a tab is open: the dashboard itself signs out after the administrator's
// number of minutes without a click, a key or a scroll, in any of its tabs. The next sign-in asks for the password and
// the second factor again.
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../context/auth";
import { useIdleMinutes } from "../lib/features";
import { useFormat } from "../lib/hooks";

/** Last activity in any tab of the dashboard (the tabs of one browser share it). */
export const LAST_ACTIVITY_KEY = "ehimaya.lastActivity";
/** Seconds of warning before the sign-out, at most a quarter of the timeout. */
export const WARNING_S = 60;
const EVENTS = ["pointerdown", "keydown", "wheel", "touchstart", "mousemove", "scroll"] as const;
// A mouse move is written at most every few seconds (the other tabs read it on their next tick).
const WRITE_EVERY_MS = 5_000;

export type IdleState = { kind: "active" } | { kind: "warning"; remainingS: number } | { kind: "expired" };

/** Where a session stands `idleMs` after its last activity, for a timeout of `minutes`. */
export function idleState(idleMs: number, minutes: number): IdleState {
  const limitMs = minutes * 60_000;
  const warnMs = Math.min(WARNING_S * 1000, limitMs / 4);
  if (idleMs >= limitMs) return { kind: "expired" };
  if (idleMs >= limitMs - warnMs) return { kind: "warning", remainingS: Math.ceil((limitMs - idleMs) / 1000) };
  return { kind: "active" };
}

function readShared(): number {
  try {
    const raw = window.localStorage.getItem(LAST_ACTIVITY_KEY);
    const n = raw ? Number(raw) : Number.NaN;
    return Number.isFinite(n) ? n : 0;
  } catch {
    return 0;
  }
}

function writeShared(at: number): void {
  try {
    window.localStorage.setItem(LAST_ACTIVITY_KEY, String(at));
  } catch {
    // storage unavailable: this tab keeps its own count
  }
}

/** Watches the activity and signs out at the timeout; shows the last minute as a warning with «stay signed in». */
export function IdleLogout() {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { signOut } = useAuth();
  const minutes = useIdleMinutes();
  const last = useRef(0);
  const written = useRef(0);
  const done = useRef(false);
  const [state, setState] = useState<IdleState>({ kind: "active" });
  const signOutRef = useRef(signOut);

  useEffect(() => {
    signOutRef.current = signOut;
  }, [signOut]);

  useEffect(() => {
    // Signing in counts as activity for every tab.
    last.current = Date.now();
    writeShared(last.current);
  }, []);

  useEffect(() => {
    const touch = (e?: Event) => {
      const now = Date.now();
      last.current = now;
      if (e?.type !== "mousemove" || now - written.current >= WRITE_EVERY_MS) {
        written.current = now;
        writeShared(now);
      }
    };
    for (const name of EVENTS) window.addEventListener(name, touch, { passive: true });
    const id = window.setInterval(() => {
      const next = idleState(Date.now() - Math.max(last.current, readShared()), minutes);
      setState((prev) =>
        prev.kind === next.kind && (prev.kind !== "warning" || prev.remainingS === (next as typeof prev).remainingS)
          ? prev
          : next,
      );
      if (next.kind === "expired" && !done.current) {
        done.current = true;
        void signOutRef.current();
      }
    }, 1000);
    return () => {
      window.clearInterval(id);
      for (const name of EVENTS) window.removeEventListener(name, touch);
    };
  }, [minutes]);

  if (state.kind !== "warning") return null;
  return (
    <div className="alert alert--warn idle-warning" role="alertdialog" aria-live="assertive" aria-labelledby="idle-warning-text">
      <span id="idle-warning-text">{t("idle.warning", { seconds: fmt.number(state.remainingS) })}</span>
      <button
        type="button"
        className="btn btn--primary"
        onClick={() => {
          last.current = Date.now();
          writeShared(last.current);
          setState({ kind: "active" });
        }}
      >
        {t("idle.stay")}
      </button>
    </div>
  );
}
