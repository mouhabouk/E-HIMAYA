import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useFormat } from "../lib/hooks";
import { hospitalKeys, type KindItem, type KindMenu, type KindPatch } from "../lib/hospitals";
import { ErrorBox, Loading } from "./Feedback";

/**
 * OS5 (Yamen 2026-11-17): the institution kinds, in the system administrator's hands. The portal's drop-down
 * «صبغة المؤسسة» and each kind in it (shown or hidden, name, icon, order), and whether a kind is singled out as its
 * own entry of the dashboard's main menu (the institutions page, filtered on it). Every change is logged.
 */
export function OrgKindsPanel() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: hospitalKeys.orgKinds, queryFn: ({ signal }) => api.orgKinds(signal) });
  const done = (out: KindMenu) => {
    qc.setQueryData(hospitalKeys.orgKinds, out);
    void qc.invalidateQueries({ queryKey: hospitalKeys.menuKinds });
  };
  const patch = useMutation({ mutationFn: ({ kind, body }: { kind: string; body: KindPatch }) => api.patchOrgKind(kind, body), onSuccess: done });
  const menu = useMutation({ mutationFn: (shown: boolean) => api.setKindMenu(shown), onSuccess: done });
  const error = patch.error ?? menu.error;
  return (
    <section className="card" aria-labelledby="perm-kinds">
      <h2 id="perm-kinds">{t("permissions.kinds.title")}</h2>
      <p className="muted">{t("permissions.kinds.help")}</p>
      {q.isPending && <Loading />}
      {q.isError && <ErrorBox error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && (
        <>
          <label className="checkbox">
            <input type="checkbox" data-feature="permissions.edit" checked={q.data.shown} disabled={menu.isPending} onChange={(e) => menu.mutate(e.target.checked)} />
            {t("permissions.kinds.dropDown")}
          </label>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("permissions.kinds.kind")}</th>
                  <th scope="col" className="num">
                    {t("permissions.kinds.orgs")}
                  </th>
                  <th scope="col">{t("permissions.kinds.portal")}</th>
                  <th scope="col">{t("permissions.kinds.mainMenu")}</th>
                  <th scope="col">{t("permissions.kinds.names")}</th>
                </tr>
              </thead>
              <tbody>
                {q.data.kinds.map((k) => (
                  <KindRow key={k.kind} item={k} busy={patch.isPending} count={fmt.number(k.orgs)} onPatch={(body) => patch.mutate({ kind: k.kind, body })} />
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {error && (
        <p role="alert" className="alert alert--error">
          {t(errorMessageKey(error))}
        </p>
      )}
    </section>
  );
}

function KindRow({ item, busy, count, onPatch }: { item: KindItem; busy: boolean; count: string; onPatch: (b: KindPatch) => void }) {
  const { t } = useTranslation();
  const [names, setNames] = useState({ label_ar: item.label_ar ?? "", label_fr: item.label_fr ?? "", label_en: item.label_en ?? "" });
  const name = t(`orgs.kind.${item.kind}`);
  return (
    <tr>
      <th scope="row">{name}</th>
      <td className="num">{count}</td>
      <td>
        <label className="checkbox">
          <input type="checkbox" checked={item.shown} disabled={busy} onChange={(e) => onPatch({ shown: e.target.checked })} />
          {t(item.shown ? "permissions.kinds.shown" : "permissions.kinds.hidden")}
        </label>
      </td>
      <td>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={item.in_menu}
            disabled={busy}
            aria-label={t("permissions.kinds.inMenuFor", { kind: name })}
            onChange={(e) => onPatch({ in_menu: e.target.checked })}
          />
          {t(item.in_menu ? "permissions.kinds.inMenu" : "permissions.kinds.insideOrgs")}
        </label>
      </td>
      <td>
        <div className="inline-form">
          {(["label_ar", "label_fr", "label_en"] as const).map((k) => (
            <input
              key={k}
              aria-label={t(`permissions.kinds.${k}`, { kind: name })}
              placeholder={t(`permissions.kinds.${k}`, { kind: name })}
              dir={k === "label_ar" ? "rtl" : "ltr"}
              value={names[k]}
              onChange={(e) => setNames({ ...names, [k]: e.target.value })}
            />
          ))}
          <button type="button" className="btn btn--small" data-feature="permissions.edit" disabled={busy} onClick={() => onPatch(names)}>
            {t("permissions.kinds.save")}
          </button>
        </div>
      </td>
    </tr>
  );
}
