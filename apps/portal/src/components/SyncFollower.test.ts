import { QueryClient } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { applyPortalSync } from "./SyncFollower";

describe("applyPortalSync", () => {
  it("reloads the changed institution card and the hospitals, nothing else", () => {
    const client = new QueryClient();
    for (const key of [
      ["org", "o1"],
      ["org", "o1", "hospitals"],
      ["org", "o2"],
      ["orgs", "mine"],
      ["hospital", "map"],
    ])
      client.setQueryData(key, 1);
    const rule = { every_s: 60, on: true };
    applyPortalSync(client, { cursor: "1.0", items: [{ kind: "org", id: "o1" }], rule });
    const stale = (key: unknown[]) => client.getQueryState(key)?.isInvalidated;
    expect(stale(["org", "o1"])).toBe(true);
    expect(stale(["orgs", "mine"])).toBe(true);
    expect(stale(["org", "o2"])).toBe(false);
    expect(stale(["hospital", "map"])).toBe(false);
    applyPortalSync(client, { cursor: "2.0", items: [{ kind: "hospital", id: "h1" }], rule });
    expect(stale(["hospital", "map"])).toBe(true);
    expect(stale(["org", "o2"])).toBe(false);
  });

  it("ignores the first answer (reset): it only sets the cursor", () => {
    const client = new QueryClient();
    client.setQueryData(["org", "o1"], 1);
    applyPortalSync(client, {
      cursor: "1.0",
      items: [{ kind: "org", id: "o1" }],
      rule: { every_s: 60, on: true },
      reset: true,
    });
    expect(client.getQueryState(["org", "o1"])?.isInvalidated).toBe(false);
  });
});
