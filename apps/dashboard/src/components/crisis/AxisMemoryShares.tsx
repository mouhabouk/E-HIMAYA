import { useId, useMemo, useState } from "react";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useServices } from "../../context/services";
import { errorMessageKey } from "../../lib/api";
import { crisisKeys, type Axis, type AxisShare } from "../../lib/crisis";
import { useCan } from "../../lib/features";
import { useFormat } from "../../lib/hooks";
import { ExportButtons } from "../ExportButtons";
import { ErrorBox, Loading } from "../Feedback";
import { Pill } from "../Icon";
import { ListSearch } from "../ListSearch";
import { useContactBodies } from "./DirectiveBodies";

/**
 * Yamen 2026-12-04 (0157): «the axis stays open until the commander closes it himself; he opens it when he is asked,
 * read-only, for reference: a national memory for the bodies». The closed axis is opened to the partner body that
 * asked (or to all the bodies), with the request it answers, and the opening is withdrawn with its reason (never
 * deleted). Search, add (open) and archive (withdraw) follow قاعدة الأزرار; the axis itself is read-only.
 */
export function AxisMemoryShares({ axis }: { axis: Axis }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [withdrawn, setWithdrawn] = useState(false);
  const canShare = useCan("axes.memory_share", Boolean(axis.can_share));
  const canWithdraw = useCan("axes.memory_withdraw", Boolean(axis.can_share));
  const list = useQuery({
    queryKey: crisisKeys.shares(axis.id, q.trim(), withdrawn),
    queryFn: ({ signal }) =>
      api.axisShares(axis.id, q.trim(), withdrawn, signal),
    enabled: axis.status === "closed",
  });
  const refresh = () =>
    void qc.invalidateQueries({ queryKey: ["crisis", "shares", axis.id] });
  const withdraw = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      api.withdrawAxisShare(axis.id, id, reason),
    onSuccess: refresh,
  });
  const rows = list.data ?? [];
  if (axis.status !== "closed") return <PastCrises axis={axis} />;
  return (
    <section className="axis-shares" aria-label={t("crisis.shares.title")}>
      <p className="muted">{t("crisis.shares.hint")}</p>
      <ListSearch feature="axes.search" value={q} onChange={setQ} />
      <div className="actions">
        <label className="chip-toggle">
          <input
            type="checkbox"
            checked={withdrawn}
            onChange={(e) => setWithdrawn(e.target.checked)}
          />
          <span>{t("crisis.shares.showWithdrawn")}</span>
        </label>
        <ExportButtons
          label={t("crisis.shares.export")}
          file={(format) =>
            api.exportAxisShares(axis.id, q.trim(), withdrawn, format)
          }
        />
      </div>
      {list.isLoading && <Loading />}
      {list.isError && <ErrorBox error={list.error} />}
      {list.isSuccess && rows.length === 0 && (
        <p className="muted">{t("crisis.shares.empty")}</p>
      )}
      <ul className="plain-list">
        {rows.map((row: AxisShare) => (
          <li key={row.id}>
            <strong>{row.body_name ?? t("crisis.shares.allBodies")}</strong>{" "}
            <Pill tone={row.status === "shared" ? "green" : "slate"}>
              {t(`crisis.shares.status.${row.status}`)}
            </Pill>
            <span className="muted">
              {" · "}
              {fmt.date(row.shared_at)}
              {row.shared_by_name && ` · ${row.shared_by_name}`}
            </span>
            <p dir="auto">{row.request}</p>
            {row.withdraw_reason && (
              <p className="muted" dir="auto">
                {t("crisis.shares.withdrawReason")}: {row.withdraw_reason}
              </p>
            )}
            {row.status === "shared" && canWithdraw && (
              <span className="row-actions">
                <button
                  type="button"
                  className="btn btn--small btn--ghost"
                  data-feature="axes.memory_withdraw"
                  disabled={withdraw.isPending}
                  onClick={() => {
                    const reason = (
                      window.prompt(t("crisis.shares.withdrawReason")) ?? ""
                    ).trim();
                    if (reason) withdraw.mutate({ id: row.id, reason });
                  }}
                >
                  {t("crisis.shares.withdraw")}
                </button>
              </span>
            )}
          </li>
        ))}
      </ul>
      {withdraw.isError && (
        <p className="field__error">{t(errorMessageKey(withdraw.error))}</p>
      )}
      {canShare && <ShareForm axisId={axis.id} onDone={refresh} />}
    </section>
  );
}

function ShareForm({ axisId, onDone }: { axisId: string; onDone: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const bodies = useContactBodies();
  const [bodyId, setBodyId] = useState("");
  const [request, setRequest] = useState("");
  const share = useMutation({
    mutationFn: () =>
      api.shareAxis(axisId, {
        body_id: bodyId || null,
        request: request.trim(),
      }),
    onSuccess: () => {
      setRequest("");
      onDone();
    },
  });
  return (
    <form
      className="form-grid"
      data-feature="axes.memory_share"
      onSubmit={(e) => {
        e.preventDefault();
        if (request.trim().length >= 3) share.mutate();
      }}
    >
      <label htmlFor={`${id}-body`}>{t("crisis.shares.body")}</label>
      <select
        id={`${id}-body`}
        value={bodyId}
        onChange={(e) => setBodyId(e.target.value)}
      >
        <option value="">{t("crisis.shares.allBodies")}</option>
        {(bodies.data ?? []).map((b) => (
          <option key={b.id} value={b.id}>
            {b.name}
          </option>
        ))}
      </select>
      <label htmlFor={`${id}-request`}>{t("crisis.shares.request")}</label>
      <input
        id={`${id}-request`}
        value={request}
        maxLength={500}
        onChange={(e) => setRequest(e.target.value)}
        required
      />
      <button
        type="submit"
        className="btn btn--small btn--primary"
        disabled={share.isPending || request.trim().length < 3}
      >
        {t("crisis.shares.share")}
      </button>
      {share.isError && (
        <p className="field__error">{t(errorMessageKey(share.error))}</p>
      )}
    </form>
  );
}

/**
 * Yamen 2026-12-04: «عند فتح أي أزمة جديدة تبقى الذاكرة الوطنية موجودة يتم العودة لها متى شاء». Inside an open crisis,
 * the closed crises (the same list as the axes page, one source), those of the same kind first, each opening its
 * closed axis read-only.
 */
function PastCrises({ axis }: { axis: Axis }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const [q, setQ] = useState("");
  const closed = useQuery({
    queryKey: crisisKeys.axes("closed"),
    queryFn: ({ signal }) => api.crisisAxes("closed", signal),
  });
  const rows = useMemo(() => {
    const term = q.trim().toLowerCase();
    return (closed.data ?? [])
      .filter(
        (x) =>
          x.id !== axis.id &&
          (!term || `${x.number} ${x.name}`.toLowerCase().includes(term)),
      )
      .sort(
        (x, y) => Number(y.kind === axis.kind) - Number(x.kind === axis.kind),
      );
  }, [closed.data, q, axis.id, axis.kind]);
  return (
    <section className="axis-shares" aria-label={t("crisis.shares.pastTitle")}>
      <p className="muted">{t("crisis.shares.pastHint")}</p>
      <ListSearch feature="axes.search" value={q} onChange={setQ} />
      {closed.isLoading && <Loading />}
      {closed.isError && <ErrorBox error={closed.error} />}
      {closed.isSuccess && rows.length === 0 && (
        <p className="muted">{t("crisis.shares.pastEmpty")}</p>
      )}
      <ul className="plain-list">
        {rows.map((x) => (
          <li key={x.id}>
            <Link to={`/axes/${x.id}`}>
              {x.number} · {x.name}
            </Link>{" "}
            <span className="muted">
              {t(`crisis.kind.${x.kind}`)}
              {x.closed_at && ` · ${fmt.date(x.closed_at)}`}
            </span>{" "}
            {x.closure === "partial" && (
              <Pill tone="amber">{t("crisis.axis.closure.partialPill")}</Pill>
            )}
            {x.kind === axis.kind && (
              <Pill tone="navy">{t("crisis.shares.sameKind")}</Pill>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
