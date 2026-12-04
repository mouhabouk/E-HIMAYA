// covers: self-audit on duplication, item 3 (Yamen 2026-12-04): one register of the directives from above. The
// committee page's directives, the crisis axes' directives and the instructions a room writes down from a call, read
// together; a recording of a directive of the register shows on it, and is never a second line.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useServices } from "../context/services";
import { crisisCommandKeys, type RegisterState } from "../lib/crisisCommand";
import { useFormat } from "../lib/hooks";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { ListSearch } from "./ListSearch";

export function DirectiveRegister({ axisId = null }: { axisId?: string | null }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const [q, setQ] = useState("");
  const [state, setState] = useState<RegisterState>("standing");
  const query = useQuery({
    queryKey: crisisCommandKeys.register(state, q, axisId),
    queryFn: ({ signal }) => api.directiveRegister(state, q, axisId, signal),
  });
  return (
    <section className="directive-register" aria-labelledby="directive-register-title">
      <h3 id="directive-register-title">{t("directiveRegister.title")}</h3>
      <p className="muted">{t("directiveRegister.intro")}</p>
      <div className="filters">
        <ListSearch feature="command.search" value={q} onChange={setQ} />
        <label className="field">
          <span>{t("directiveRegister.state")}</span>
          <select value={state} onChange={(e) => setState(e.target.value as RegisterState)}>
            <option value="standing">{t("directiveRegister.standing")}</option>
            <option value="all">{t("directiveRegister.all")}</option>
          </select>
        </label>
        <ExportButtons
          label={t("directiveRegister.title")}
          file={(format) => api.exportDirectiveRegister(format, state, q, axisId)}
        />
      </div>
      {query.isLoading && <Loading />}
      {query.isError && <ErrorBox error={query.error} onRetry={() => void query.refetch()} />}
      {query.data && query.data.length === 0 && <p className="ops-empty">{t("directiveRegister.none")}</p>}
      {query.data && query.data.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th scope="col">{t("directiveRegister.col.when")}</th>
              <th scope="col">{t("directiveRegister.col.source")}</th>
              <th scope="col">{t("directiveRegister.col.text")}</th>
              <th scope="col">{t("directiveRegister.col.status")}</th>
            </tr>
          </thead>
          <tbody>
            {query.data.map((e) => (
              <tr key={`${e.source}-${e.id}`}>
                <td>
                  <time dateTime={e.issued_at}>{fmt.dateTime(e.issued_at)}</time>
                </td>
                <td>
                  {t(`directiveRegister.source.${e.source}`)}
                  {e.reference && (
                    <div className="cell-sub">
                      <bdi dir="ltr">{e.reference}</bdi>
                    </div>
                  )}
                  {e.axis_id && (
                    <div className="cell-sub">
                      <Link to={`/axes/${e.axis_id}`}>{e.axis_number ?? t("directiveRegister.axis")}</Link>
                    </div>
                  )}
                </td>
                <td>
                  {e.title && <strong dir="auto">{e.title}: </strong>}
                  <span dir="auto">{e.body}</span>
                  {e.issued_by && (
                    <div className="cell-sub" dir="auto">
                      {e.recorded_from ? `${t(`crisisCommand.source.${e.recorded_from}`, { defaultValue: e.recorded_from })} · ` : ""}
                      {e.issued_by}
                    </div>
                  )}
                </td>
                <td>
                  {t(`directiveRegister.status.${e.status}`)}
                  {e.progress && <div className="cell-sub">{e.progress}</div>}
                  {e.source !== "recorded" && e.recordings > 0 && (
                    <div className="cell-sub">{t("directiveRegister.recordings", { count: e.recordings })}</div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
