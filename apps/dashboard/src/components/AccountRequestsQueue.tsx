// covers: self-audit on duplication, item 8 (Yamen 2026-12-05): one queue of the account requests on the system
// administrator's mother board. The doctors, the volunteers, the health institutions' accounts, the partner bodies'
// members and the institutions keep their own screens and decisions; the queue reads them together, sorted by type,
// and each row opens the screen where its flow decides.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useServices } from "../context/services";
import {
  ACCOUNT_REQUEST_KINDS,
  accountRequestKeys,
  type AccountRequestKind,
  type AccountRequestQuery,
} from "../lib/accountRequests";
import { useFormat, useGouvernorats } from "../lib/hooks";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { ListSearch } from "./ListSearch";

export function AccountRequestsQueue() {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const govs = useGouvernorats();
  const [query, setQuery] = useState<AccountRequestQuery>({ kind: "", q: "" });
  const list = useQuery({
    queryKey: accountRequestKeys.list(query),
    queryFn: ({ signal }) => api.accountRequests(query, signal),
    refetchInterval: 60_000,
  });
  const rows = list.data?.items ?? [];
  const govName = (code: number | null) => govs.nameOf(code) ?? "—";
  return (
    <section className="account-requests" aria-labelledby="account-requests-title" data-feature="admin_board.requests">
      <h2 id="account-requests-title">{t("accountRequests.title")}</h2>
      <p className="muted">{t("accountRequests.intro")}</p>
      {list.data && (
        <dl className="kpis" aria-label={t("accountRequests.title")}>
          {list.data.counts.map((c) => (
            <div key={c.kind} className={`kpi${c.count > 0 ? " tone-amber" : ""}`}>
              <dt className="kpi__label">{t(`accountRequests.kinds.${c.kind}`)}</dt>
              <dd className="kpi__value">{fmt.number(c.count)}</dd>
            </div>
          ))}
        </dl>
      )}
      <div className="filters">
        <ListSearch feature="admin_board.requests" value={query.q} onChange={(q) => setQuery((v) => ({ ...v, q }))} />
        <label className="field">
          <span>{t("accountRequests.kind")}</span>
          <select
            value={query.kind}
            onChange={(e) => setQuery((v) => ({ ...v, kind: e.target.value as AccountRequestKind | "" }))}
          >
            <option value="">{t("accountRequests.allKinds")}</option>
            {ACCOUNT_REQUEST_KINDS.map((k) => (
              <option key={k} value={k}>
                {t(`accountRequests.kinds.${k}`)}
              </option>
            ))}
          </select>
        </label>
        <ExportButtons
          label={t("accountRequests.title")}
          file={(format) => api.exportAccountRequests(format, query)}
        />
      </div>
      {list.isLoading && <Loading />}
      {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
      {list.data && rows.length === 0 && <p className="empty">{t("accountRequests.none")}</p>}
      {rows.length > 0 && (
        <div className="table-wrap card">
          <table className="table table--compact">
            <caption className="visually-hidden">{t("accountRequests.title")}</caption>
            <thead>
              <tr>
                <th scope="col">{t("accountRequests.col.kind")}</th>
                <th scope="col">{t("accountRequests.col.name")}</th>
                <th scope="col">{t("accountRequests.col.detail")}</th>
                <th scope="col">{t("accountRequests.col.gouvernorat")}</th>
                <th scope="col">{t("accountRequests.col.at")}</th>
                <th scope="col">
                  <span className="visually-hidden">{t("accountRequests.col.open")}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={`${r.kind}-${r.id}`}>
                  <td>{t(`accountRequests.kinds.${r.kind}`)}</td>
                  <td dir="auto">{r.name}</td>
                  <td dir="auto">{r.detail ?? "—"}</td>
                  <td>{govName(r.gouvernorat_code)}</td>
                  <td>{fmt.dateTime(r.submitted_at)}</td>
                  <td>
                    <Link to={r.link}>{t("accountRequests.open")}</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
