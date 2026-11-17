import { useQuery } from "@tanstack/react-query";
import type { TFunction } from "i18next";
import type { NavEntry } from "../components/Navigation";
import { iconOr } from "../components/Icon";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import type { Language } from "../i18n";
import { hospitalKeys, type KindItem } from "./hospitals";
import { canReadOrgs } from "./roles";

/** The path of a kind singled out in the main menu: the institutions page, filtered on it (Yamen 2026-11-17). */
export function kindPath(kind: string): string {
  return `/orgs/kind/${encodeURIComponent(kind)}`;
}

/** Who sees the singled-out kinds: the readers of the institutions, and the system administrator (the accounts). */
export function seesKindLists(roles: readonly string[]): boolean {
  return canReadOrgs(roles) || roles.includes("sysadmin");
}

/** The kinds the system administrator singled out in the dashboard's main menu. */
export function useMenuKinds(enabled: boolean): KindItem[] {
  const { api } = useServices();
  const { user } = useAuth();
  const q = useQuery({
    queryKey: hospitalKeys.menuKinds,
    queryFn: ({ signal }) => api.menuKinds(signal),
    enabled: enabled && seesKindLists(user?.identity.roles ?? []),
    staleTime: 5 * 60_000,
  });
  // Only a list is a menu: anything else (an older server, a proxy page) adds no entry and never breaks the layout.
  return Array.isArray(q.data) ? q.data : [];
}

/** A kind's own list name: the administrator's name for it, or «المؤسسات: <kind>». */
export function kindListLabel(item: Pick<KindItem, "kind" | "label_ar" | "label_fr" | "label_en">, t: TFunction, lang: Language): string {
  const own = lang === "fr" ? item.label_fr : lang === "en" ? item.label_en : item.label_ar;
  return own || t(`orgs.kindLists.${item.kind}`, { defaultValue: t("orgs.kindList", { kind: t(`orgs.kind.${item.kind}`) }) });
}

export function kindEntries(items: readonly KindItem[], t: TFunction, lang: Language): NavEntry[] {
  return items.map((k) => ({
    to: kindPath(k.kind),
    icon: iconOr(k.icon ?? "", k.kind === "health" ? "medicalServices" : "apartment"),
    tone: k.kind === "health" ? "red" : "navy",
    label: kindListLabel(k, t, lang),
  }));
}
