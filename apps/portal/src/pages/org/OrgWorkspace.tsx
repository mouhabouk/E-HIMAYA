import { IconTile, type IconName, type Tone } from "../../components/Icon";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useOutletContext, useParams } from "react-router";
import { OrgStatusBadge, RoleBadge } from "../../components/Badges";
import { ErrorBox, Loading } from "../../components/Feedback";
import { useServices } from "../../context/services";
import { isApiError } from "../../lib/api";
import { queryKeys } from "../../lib/portalApi";
import { useAdminFeatures } from "../../lib/hooks";
import { blockedReason, can, type OrgAction } from "../../lib/roles";
import type { Organization } from "../../lib/types";
import { PageTitle } from "../../components/PageTitle";

export interface OrgContext {
  org: Organization;
  /** Whether the caller's role and the institution's status allow an action. */
  can: (action: OrgAction) => boolean;
  /** Why an action is unavailable ("role" | "status"), null when allowed. */
  blocked: (action: OrgAction) => "role" | "status" | null;
}

export function useOrg(): OrgContext {
  return useOutletContext<OrgContext>();
}

export const TABS: readonly { path: string; key: string; icon: IconName; tone: Tone }[] = [
  { path: "", key: "overview", icon: "home", tone: "navy" },
  { path: "card", key: "card", icon: "description", tone: "navy" },
  { path: "team", key: "team", icon: "groups", tone: "green" },
  { path: "hazmat", key: "hazmat", icon: "warning", tone: "orange" },
  { path: "equipment", key: "equipment", icon: "localShipping", tone: "amber" },
  { path: "map", key: "map", icon: "map", tone: "teal" },
  { path: "documents", key: "documents", icon: "folderOpen", tone: "slate" },
  { path: "members", key: "members", icon: "manageAccounts", tone: "slate" },
  { path: "activities", key: "activities", icon: "schedule", tone: "pink" },
  { path: "reports", key: "reports", icon: "campaign", tone: "red" },
  { path: "certificate", key: "certificate", icon: "workspacePremium", tone: "amber" },
  { path: "prevention", key: "prevention", icon: "policy", tone: "purple" },
  { path: "changes", key: "changes", icon: "historyEdu", tone: "slate" },
  { path: "hospitals", key: "hospitals", icon: "medicalServices", tone: "red" },
];

/** Sections of one kind only: the hospitals space belongs to health institutions (OS5). */
const KIND_TABS: Record<string, string> = { hospitals: "health" };

/** Sections only an administrator of the institution opens. */
const ADMIN_TABS = new Set(["changes"]);

/** The catalogue key of a section (the administrator's permissions, phase 5); the overview is never closed. */
export function featureOfTab(key: string): string {
  return key === "overview" ? "" : key === "card" ? "portal_org" : `portal_${key}`;
}

/** Workspace of one institution: header, section navigation and the selected section. */
export function OrgWorkspace() {
  const { t } = useTranslation();
  const { orgId = "" } = useParams();
  const { api } = useServices();
  const query = useQuery({ queryKey: queryKeys.org(orgId), queryFn: ({ signal }) => api.org(orgId, signal) });
  // Phase 5: the sections the system administrator closed leave the navigation.
  const closed = new Set(useAdminFeatures().data?.hidden ?? []);

  if (query.isPending) return <Loading />;
  if (query.isError) {
    if (isApiError(query.error) && (query.error.code === "org_not_found" || query.error.status === 404)) {
      return (
        <section className="card notice" role="alert">
          <h1>{t("workspace.notFoundTitle")}</h1>
          <p>{t("errors.org_not_found")}</p>
          <Link className="btn" to="/orgs/mine">
            {t("nav.myOrgs")}
          </Link>
        </section>
      );
    }
    return <ErrorBox error={query.error} onRetry={() => void query.refetch()} />;
  }

  const org = query.data;
  const ctx: OrgContext = {
    org,
    can: (action) => can(org.my_role, org.status, action),
    blocked: (action) => blockedReason(org.my_role, org.status, action),
  };
  const base = `/orgs/${encodeURIComponent(org.id)}`;
  return (
    <div className="page workspace">
      <div className="page__head">
        <div>
          <p className="muted breadcrumb">
            <Link to="/orgs/mine">{t("nav.myOrgs")}</Link>
          </p>
          <PageTitle icon="apartment" tone="navy">
            {org.name}
          </PageTitle>
        </div>
        <div className="org-item__badges">
          <OrgStatusBadge status={org.status} />
          <span className="visually-hidden">{t("workspace.yourRole")}</span>
          <RoleBadge role={org.my_role} />
        </div>
      </div>
      <nav className="tabs" aria-label={t("workspace.sections")}>
        {TABS.filter(
          (tab) =>
            !closed.has(featureOfTab(tab.key)) &&
            (!ADMIN_TABS.has(tab.key) || org.my_role === "admin") &&
            (!KIND_TABS[tab.key] || KIND_TABS[tab.key] === org.kind),
        ).map((tab) => (
          <NavLink key={tab.key} to={tab.path ? `${base}/${tab.path}` : base} end={tab.path === ""}>
            <IconTile name={tab.icon} tone={tab.tone} size="sm" />
            {t(`workspace.tabs.${tab.key}`)}
          </NavLink>
        ))}
      </nav>
      <div className="workspace__body">
        <Outlet context={ctx} />
      </div>
    </div>
  );
}

/** Explanation shown in place of an action the caller cannot use. */
export function BlockedNote({ action }: { action: OrgAction }) {
  const { t } = useTranslation();
  const { org, blocked } = useOrg();
  const reason = blocked(action);
  if (!reason) return null;
  return (
    <p className="muted blocked-note">
      {reason === "role"
        ? t("workspace.roleRequired", { role: t(`roles.${org.my_role}`) })
        : t("workspace.notActive", { status: t(`orgStatus.${org.status}`) })}
    </p>
  );
}
