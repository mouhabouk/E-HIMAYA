import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { isApiError } from "../lib/api";
import { queryKeys, type SyncChanges } from "../lib/portalApi";

/** The portal follows the system's single change feed (SY1): an institution card or a hospital updated anywhere
 * (dashboard, mapping team, another member) is reloaded here within the period the administrator set. */
/** The kinds the portal reloads (tests/test_sync_registry.py checks them against the server's public kinds). */
export const PORTAL_SYNC_KINDS = ["org", "hospital", "org_kinds"] as const;

export function applyPortalSync(client: QueryClient, answer: SyncChanges): void {
  if (answer.reset) return;
  for (const item of answer.items) {
    if (item.kind === "org") {
      void client.invalidateQueries({ queryKey: queryKeys.org(item.id) });
      void client.invalidateQueries({ queryKey: queryKeys.myOrgs });
    } else if (item.kind === "org_kinds") {
      void client.invalidateQueries({ queryKey: queryKeys.portalKinds });
    } else if (item.kind === "hospital") {
      void client.invalidateQueries({ queryKey: ["hospital"] });
      void client.invalidateQueries({ queryKey: ["org"], predicate: (q) => q.queryKey.includes("hospitals") });
    }
  }
}

function isChanges(value: unknown): value is SyncChanges {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Partial<SyncChanges>;
  return typeof v.cursor === "string" && Array.isArray(v.items) && typeof v.rule === "object";
}

const FIRST_S = 60;

export function SyncFollower() {
  const { status } = useAuth();
  const { api } = useServices();
  const client = useQueryClient();

  useEffect(() => {
    if (status !== "signedIn") return;
    let cursor: string | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;
    const controller = new AbortController();

    const poll = async (): Promise<void> => {
      clearTimeout(timer);
      let next = FIRST_S;
      try {
        const answer: unknown = await api.syncChanges(cursor, controller.signal);
        if (stopped) return;
        if (!isChanges(answer)) return; // not this server's feed: stay quiet
        if (!answer.rule.on) return; // the administrator turned the portal's sync off
        applyPortalSync(client, answer);
        cursor = answer.cursor;
        next = Math.max(5, answer.rule.every_s);
      } catch (error) {
        // A refusal (the window hidden, not a member) is not transient: stop; a network error retries later.
        if (stopped || (isApiError(error) && error.status >= 400 && error.status < 500)) return;
      }
      timer = setTimeout(() => void poll(), next * 1000);
    };
    const onVisible = () => {
      if (document.visibilityState === "visible" && cursor !== null) void poll();
    };

    void poll();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      stopped = true;
      controller.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [status, api, client]);

  return null;
}
