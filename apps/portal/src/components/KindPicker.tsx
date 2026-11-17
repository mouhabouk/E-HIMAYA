import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useServices } from "../context/services";
import { useLanguage } from "../lib/hooks";
import { queryKeys } from "../lib/portalApi";
import type { KindItem, OrgKind } from "../lib/types";
import { Notice } from "./Feedback";

const STORAGE_KEY = "ehimaya.portal.kind";

/** The kind chosen in the sign-in window, kept for the tab only (never a decision: the server checks it). */
export function chosenKind(): OrgKind | null {
  try {
    return (sessionStorage.getItem(STORAGE_KEY) as OrgKind | null) ?? null;
  } catch {
    return null;
  }
}

export function chooseKind(kind: OrgKind | null): void {
  try {
    if (kind) sessionStorage.setItem(STORAGE_KEY, kind);
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Private mode: the choice is asked again.
  }
}

/** The kind's name: the administrator's own name when set, otherwise the portal's. */
export function useKindLabel(): (item: Pick<KindItem, "kind" | "label_ar" | "label_fr" | "label_en">) => string {
  const { t } = useTranslation();
  const lang = useLanguage();
  return (item) => {
    const own = lang === "fr" ? item.label_fr : lang === "en" ? item.label_en : item.label_ar;
    return own || t(`kindMenu.kinds.${item.kind}`);
  };
}

/** «صبغة المؤسسة»: the drop-down of the sign-in window (OS5). Hidden when the administrator hid it. */
export function KindPicker() {
  const { t } = useTranslation();
  const { api } = useServices();
  const label = useKindLabel();
  const menu = useQuery({ queryKey: queryKeys.portalKinds, queryFn: ({ signal }) => api.portalKinds(signal) });
  const [kind, setKind] = useState<OrgKind | "">(() => chosenKind() ?? "");
  useEffect(() => chooseKind(kind || null), [kind]);
  if (!menu.data?.shown || menu.data.kinds.length === 0) return null;
  return (
    <div className="field kind-picker">
      <label htmlFor="org-kind">
        {t("kindMenu.label")} <span aria-hidden="true">*</span>
      </label>
      <select id="org-kind" value={kind} onChange={(e) => setKind(e.target.value as OrgKind | "")}>
        <option value="">{t("kindMenu.choose")}</option>
        {menu.data.kinds.map((k) => (
          <option key={k.kind} value={k.kind}>
            {label(k)}
          </option>
        ))}
      </select>
      <p className="muted field__hint">{t("kindMenu.hint")}</p>
    </div>
  );
}

/** After sign-in: the server says whether the account may enter the space of the kind it chose (no crossing). */
export function KindGate() {
  const { t } = useTranslation();
  const { api } = useServices();
  const [kind, setKind] = useState<OrgKind | null>(chosenKind);
  const check = useMutation({ mutationFn: (k: string) => api.kindCheck(k) });
  const { mutate } = check;
  useEffect(() => {
    if (kind) mutate(kind);
  }, [kind, mutate]);
  if (!kind || !check.data) return null;
  const name = t(`kindMenu.kinds.${kind}`);
  const result = check.data;
  if (result.allowed) {
    return kind === "health" ? (
      <Notice tone="ok">
        <p>{t("kindMenu.allowedHealth")}</p>
      </Notice>
    ) : null;
  }
  if (result.reason === "no_institution") {
    return (
      <Notice tone="info">
        <p>{t(kind === "health" ? "kindMenu.noHealth" : "kindMenu.noInstitution", { kind: name })}</p>
        {kind === "health" ? (
          <a className="btn btn--primary" href="#hospital-account">
            {t("kindMenu.requestHealth")}
          </a>
        ) : (
          <Link className="btn btn--primary" to="/orgs/new">
            {t("myOrgs.register")}
          </Link>
        )}
      </Notice>
    );
  }
  const own = result.kinds[0];
  return (
    <div className="alert alert--error kind-deny" role="alert">
      <p>
        <strong>{t("kindMenu.denied")}</strong>
      </p>
      <p>
        {result.reason === "kind_hidden"
          ? t("kindMenu.hidden", { kind: name })
          : t("kindMenu.crossing", { kind: name, own: t(`kindMenu.kinds.${own}`) })}
      </p>
      {own && (
        <button
          type="button"
          className="btn"
          onClick={() => {
            chooseKind(own);
            setKind(own);
          }}
        >
          {t("kindMenu.enterAs", { kind: t(`kindMenu.kinds.${own}`) })}
        </button>
      )}
    </div>
  );
}
