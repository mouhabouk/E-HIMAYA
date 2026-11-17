// covers: OS5 (Yamen 2026-11-17): a kind of institution the system administrator singles out in the main menu: its
// own entry right after «المؤسسات» (the same page, filtered on the kind), named by the administrator or by default.
import { describe, expect, it } from "vitest";
import { navGroups } from "../components/Navigation";
import { kindEntries, kindListLabel, kindPath } from "./kindMenu";
import type { KindItem } from "./hospitals";

const t = ((k: string, o?: { defaultValue?: string; kind?: string }) =>
  k === "orgs.kindLists.health" ? "المؤسسات الاستشفائية" : (o?.defaultValue ?? (o?.kind ? `${k}:${o.kind}` : k))) as never;

const health: KindItem = {
  kind: "health",
  shown: true,
  in_menu: true,
  sort: 0,
  label_ar: null,
  label_fr: null,
  label_en: "Hospitals",
  icon: null,
  orgs: 24,
};

describe("a kind singled out in the main menu", () => {
  it("is named by the administrator, or by default", () => {
    expect(kindListLabel(health, t, "en")).toBe("Hospitals");
    expect(kindListLabel(health, t, "ar")).toBe("المؤسسات الاستشفائية");
  });

  it("opens the institutions page filtered on the kind, right after «المؤسسات»", () => {
    const identity = { subject: "s", name: "n", roles: ["ops_manager"], gouvernoratCode: null, national: true, hasScope: true, mfa: true };
    const groups = navGroups(identity, t, undefined, false, [], "ar", kindEntries([health], t, "ar"));
    const orgs = groups.find((g) => g.key === "orgs");
    const links = orgs?.items.map((i) => i.to) ?? [];
    expect(links.indexOf(kindPath("health"))).toBe(links.indexOf("/orgs") + 1);
    expect(kindPath("health")).toBe("/orgs/kind/health");
  });

  it("adds nothing when no kind is singled out", () => {
    const identity = { subject: "s", name: "n", roles: ["ops_manager"], gouvernoratCode: null, national: true, hasScope: true, mfa: true };
    const links = navGroups(identity, t).flatMap((g) => g.items.map((i) => i.to));
    expect(links.some((l) => l.startsWith("/orgs/kind/"))).toBe(false);
  });
});
