import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { LiveClient, type LiveEvent, type LiveState } from "../lib/live";
import { applyLiveEvent } from "../lib/liveCache";
import { applySyncItems, type SyncItem } from "../lib/sync";
import { useAuth } from "./auth";
import { useServices } from "./services";

type Listener = (event: LiveEvent) => void;

/** Data sync (Yamen 2026-11-17): when this screen last heard of a change, and what the last change was. */
export interface SyncStatus {
  /** Live channel, or polling on the administrator's period while it is down. */
  via: "live" | "poll";
  lastAt: number | null;
  last: SyncItem[];
}

interface LiveContextValue {
  state: LiveState;
  sync: SyncStatus;
  subscribe: (listener: Listener) => () => void;
}

const LiveContext = createContext<LiveContextValue | null>(null);

// Data sync: how long the live channel may be connecting before the screen starts polling.
const SYNC_GRACE_MS = 10_000;
const KPI_DEBOUNCE_MS = 2000;
const KPI_EVENTS: ReadonlySet<LiveEvent["type"]> = new Set([
  "report.created",
  "report.status_changed",
  "report.enriched",
  "org.updated",
  "certificate.updated",
]);

/**
 * Owns the live WebSocket for the signed-in user: re-authenticates after each token renewal,
 * patches react-query caches on every event and fans events out to subscribed screens.
 */
export function LiveProvider({ children }: { children: ReactNode }) {
  const { auth, liveUrl, createSocket, api } = useServices();
  const { status } = useAuth();
  const queryClient = useQueryClient();
  const [state, setState] = useState<LiveState>("idle");
  const [sync, setSync] = useState<SyncStatus>({
    via: "live",
    lastAt: null,
    last: [],
  });
  const listeners = useRef(new Set<Listener>());

  useEffect(() => {
    if (status !== "signedIn") return;
    let kpiTimer: ReturnType<typeof setTimeout> | null = null;
    const client = new LiveClient({
      url: liveUrl,
      getToken: () => auth.getAccessToken(),
      renewToken: () => auth.renew(),
      createSocket,
      onStateChange: setState,
      onEvent: (event) => {
        applyLiveEvent(queryClient, event);
        if (event.type === "data.changed") {
          applySyncItems(queryClient, event.items);
          setSync({ via: "live", lastAt: Date.now(), last: event.items });
        }
        // KPIs count reports (incl. high_priority / analysis_pending): only report and institution events change them.
        if (KPI_EVENTS.has(event.type)) {
          if (kpiTimer) clearTimeout(kpiTimer);
          kpiTimer = setTimeout(() => void queryClient.invalidateQueries({ queryKey: ["kpis"] }), KPI_DEBOUNCE_MS);
        }
        for (const l of listeners.current) l(event);
      },
    });
    const unsubscribe = auth.subscribe((user) => {
      if (user) client.updateToken(user.accessToken);
    });
    const onVisible = () => {
      if (document.visibilityState === "visible") client.reconnectNow();
    };
    const onOnline = () => client.reconnectNow();
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("online", onOnline);
    client.start();
    return () => {
      unsubscribe();
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("online", onOnline);
      if (kpiTimer) clearTimeout(kpiTimer);
      client.stop();
      setState("idle");
    };
  }, [status, auth, liveUrl, createSocket, queryClient]);

  // While the live channel is down, poll what changed on the administrator's period (20 s by default); the first
  // poll, after a short grace so a channel that is only connecting never polls, takes the cursor of now. A screen whose axis is hidden is refused (403) and stops polling.
  useEffect(() => {
    if (status !== "signedIn" || state === "open" || state === "idle" || typeof api.syncChanges !== "function") return;
    let cursor: string | null = null;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let stopped = false;
    const controller = new AbortController();
    const poll = async () => {
      let every = 20;
      try {
        const out = await api.syncChanges(cursor, "", controller.signal);
        cursor = out.cursor;
        every = out.rule.every_s;
        if (out.items.length > 0) {
          applySyncItems(queryClient, out.items);
          setSync({ via: "poll", lastAt: Date.now(), last: out.items });
        } else {
          setSync((prev) => ({
            ...prev,
            via: "poll",
            lastAt: prev.lastAt ?? Date.now(),
          }));
        }
        if (!out.rule.on) return;
      } catch (e) {
        if (stopped || (e as { status?: number }).status === 403) return;
      }
      if (!stopped) timer = setTimeout(() => void poll(), every * 1000);
    };
    timer = setTimeout(() => void poll(), SYNC_GRACE_MS);
    return () => {
      stopped = true;
      controller.abort();
      if (timer) clearTimeout(timer);
    };
  }, [status, state, api, queryClient]);

  const subscribe = useCallback((listener: Listener) => {
    listeners.current.add(listener);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);

  const value = useMemo(() => ({ state, sync, subscribe }), [state, sync, subscribe]);
  return <LiveContext value={value}>{children}</LiveContext>;
}

function useLiveContext(): LiveContextValue {
  const v = useContext(LiveContext);
  if (!v) throw new Error("LiveProvider missing");
  return v;
}

export function useLiveState(): LiveState {
  return useLiveContext().state;
}

export function useSyncStatus(): SyncStatus {
  return useLiveContext().sync;
}

/** Subscribe a screen to live events; the handler may change between renders. */
export function useLiveEvents(handler: Listener): void {
  const { subscribe } = useLiveContext();
  const ref = useRef(handler);
  useEffect(() => {
    ref.current = handler;
  });
  useEffect(() => subscribe((e) => ref.current(e)), [subscribe]);
}
