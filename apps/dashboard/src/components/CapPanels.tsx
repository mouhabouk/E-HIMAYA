import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import {
  CAP_CERTAINTIES,
  CAP_RESPONSES,
  CAP_URGENCIES,
  capKeys,
  capTone,
  capUrl,
  checkCapSettings,
  feedUrl,
  useBeachCap,
  useMessageCap,
  type CapPartnerCreated,
  type CapSettings,
  type CapVersion,
} from "../lib/cap";
import { useFormat } from "../lib/hooks";
import type { Localized } from "../lib/opsTypes";
import type { PlatformSetting } from "../lib/phase9Types";
import { SettingForm } from "./PhaseASettings";

const LANGS = ["ar", "fr", "en"] as const;
const LANG_DIR = { ar: "rtl", fr: "ltr", en: "ltr" } as const;

/** The pill of a CAP message type (Alert, Update, Cancel), with «test» while the platform is in its trial. */
export function CapPill({ type, test }: { type: string | null | undefined; test?: boolean }) {
  const { t } = useTranslation();
  if (!type) return null;
  return (
    <span className={`tag ${capTone(type)}`} data-testid="cap-pill" dir="ltr">
      CAP · {t(`cap.type.${type}`, { defaultValue: type })}
      {test ? ` · ${t("cap.test")}` : ""}
    </span>
  );
}

function download(version: CapVersion) {
  const url = URL.createObjectURL(new Blob([version.xml], { type: "application/cap+xml" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `${version.identifier}.xml`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Versions({ items }: { items: CapVersion[] }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const [shown, setShown] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);
  return (
    <ul className="cap-versions">
      {items.map((v) => (
        <li key={v.identifier}>
          <div className="cap-versions__row">
            <CapPill type={v.msg_type} test={v.status === "Test"} />
            <span>{fmt.dateTime(v.sent)}</span>
            <span className="muted">{t("cap.until", { at: fmt.dateTime(v.expires) })}</span>
          </div>
          <div className="actions">
            <button
              type="button"
              className="btn btn--small"
              aria-expanded={shown === v.identifier}
              onClick={() => setShown(shown === v.identifier ? null : v.identifier)}
            >
              {shown === v.identifier ? t("cap.hideXml") : t("cap.showXml")}
            </button>
            <button type="button" className="btn btn--small" onClick={() => download(v)}>
              {t("cap.download")}
            </button>
            <button
              type="button"
              className="btn btn--small"
              onClick={() => {
                void navigator.clipboard.writeText(capUrl(v.identifier)).then(() => setCopied(v.identifier));
              }}
            >
              {copied === v.identifier ? t("cap.copied") : t("cap.copyLink")}
            </button>
          </div>
          {shown === v.identifier && (
            <pre className="cap-xml" dir="ltr" tabIndex={0} aria-label={t("cap.xmlLabel")}>
              {v.xml}
            </pre>
          )}
        </li>
      ))}
    </ul>
  );
}

/** The CAP side of a published geographic alert: what was built, its versions, the public feed's state. */
export function MessageCapPanel({ messageId, enabled }: { messageId: string; enabled: boolean }) {
  const { t } = useTranslation();
  const side = useMessageCap(messageId, enabled);
  if (!enabled || !side.data || !side.data.exportable) return null;
  const data = side.data;
  return (
    <section className="card cap-card" aria-labelledby="sec-cap" data-testid="cap-panel">
      <h2 id="sec-cap">{t("cap.title")}</h2>
      <p className="muted">{t("cap.help")}</p>
      <p>
        {data.public ? (
          <span className="tag tag--level-ok">{t("cap.publicOpen")}</span>
        ) : (
          <span className="tag tag--level-warn">{t("cap.publicClosed")}</span>
        )}
      </p>
      {data.proposed && (
        <dl className="fields">
          <dt>{t("cap.fields.urgency")}</dt>
          <dd>{t(`cap.urgency.${data.proposed.urgency}`)}</dd>
          <dt>{t("cap.fields.certainty")}</dt>
          <dd>{t(`cap.certainty.${data.proposed.certainty}`)}</dd>
          <dt>{t("cap.fields.response")}</dt>
          <dd>{t(`cap.response.${data.proposed.response}`)}</dd>
        </dl>
      )}
      {data.items.length === 0 ? <p className="muted">{t("cap.none")}</p> : <Versions items={data.items} />}
    </section>
  );
}

/** The CAP message of one beach alert, opened from the coastal page. */
export function BeachCapDetails({ alertId }: { alertId: string }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const versions = useBeachCap(alertId, open);
  return (
    <div className="cap-beach">
      <button type="button" className="btn btn--small" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? t("cap.hideXml") : t("cap.showXml")}
      </button>
      {open && versions.data && <Versions items={versions.data} />}
    </div>
  );
}

type Choice = string;

/** The three CAP values and the instructions, under the alert's fields in the editor (only while the export is shown). */
export function CapFields({
  urgency,
  certainty,
  response,
  instruction,
  onChange,
}: {
  urgency: Choice;
  certainty: Choice;
  response: Choice;
  instruction: Localized;
  onChange: (patch: {
    capUrgency?: string;
    capCertainty?: string;
    capResponse?: string;
    instruction?: Localized;
  }) => void;
}) {
  const { t } = useTranslation();
  const base = useId();
  const select = (
    name: "urgency" | "certainty" | "response",
    value: Choice,
    values: readonly string[],
    key: string,
  ) => (
    <div className="field">
      <label htmlFor={`${base}-${name}`}>{t(`cap.fields.${name}`)}</label>
      <select
        id={`${base}-${name}`}
        value={value}
        onChange={(e) => onChange({ [key]: e.target.value })}
        data-testid={`cap-${name}`}
      >
        <option value="">{t("cap.proposed")}</option>
        {values.map((v) => (
          <option key={v} value={v}>
            {t(`cap.${name}.${v}`)}
          </option>
        ))}
      </select>
    </div>
  );
  return (
    <fieldset className="cap-fields" data-testid="cap-fields">
      <legend>{t("cap.fieldsTitle")}</legend>
      <p className="muted">{t("cap.fieldsHelp")}</p>
      <div className="fields-row">
        {select("urgency", urgency, CAP_URGENCIES, "capUrgency")}
        {select("certainty", certainty, CAP_CERTAINTIES, "capCertainty")}
        {select("response", response, CAP_RESPONSES, "capResponse")}
      </div>
      <div className="composer__langs">
        {LANGS.map((l) => (
          <div key={l} className="field" lang={l}>
            <label htmlFor={`${base}-ins-${l}`}>{t(`cap.fields.instruction.${l}`)}</label>
            <textarea
              id={`${base}-ins-${l}`}
              dir={LANG_DIR[l]}
              rows={2}
              maxLength={500}
              value={instruction[l]}
              onChange={(e) =>
                onChange({
                  instruction: { ...instruction, [l]: e.target.value },
                })
              }
            />
          </div>
        ))}
      </div>
    </fieldset>
  );
}

function names(value: unknown): { ar: string; fr: string; en: string } {
  const v = (value ?? {}) as Partial<Record<"ar" | "fr" | "en", string>>;
  return { ar: v.ar ?? "", fr: v.fr ?? "", en: v.en ?? "" };
}

/** The system administrator's card: show or hide the export, the public feed on the Office's approval, the sender. */
export function CapSettingsCard({ setting }: { setting: PlatformSetting }) {
  const { t } = useTranslation();
  const id = useId();
  const start = setting.value as CapSettings;
  const [v, setV] = useState<CapSettings>({
    ...start,
    sender_name: names(start.sender_name),
    weather_authority: names(start.weather_authority),
  });
  const set = (patch: Partial<CapSettings>) => setV((prev) => ({ ...prev, ...patch }));
  const problem = checkCapSettings(v);
  const nameFields = (key: "sender_name" | "weather_authority") =>
    LANGS.map((l) => (
      <div key={l} className="field" lang={l}>
        <label htmlFor={`${id}-${key}-${l}`}>{t(`settings.cap.${key}.${l}`)}</label>
        <input
          id={`${id}-${key}-${l}`}
          dir={LANG_DIR[l]}
          value={v[key][l]}
          maxLength={120}
          onChange={(e) => set({ [key]: { ...v[key], [l]: e.target.value } })}
        />
      </div>
    ));
  return (
    <SettingForm
      setting={setting}
      title={t("settings.cap.title")}
      help={t("settings.cap.help")}
      error={problem ? t(`settings.cap.error.${problem}`) : null}
      toValue={() => ({
        ...v,
        sender: v.sender.trim(),
        contact: v.contact.trim(),
        web: v.web?.trim() ? v.web.trim() : null,
        approval_ref: v.approval_ref?.trim() ? v.approval_ref.trim() : null,
        approval_date: v.approval_date || null,
      })}
    >
      {() => (
        <div className="cap-settings" data-testid="cap-settings">
          <label className="checkbox">
            <input
              type="checkbox"
              checked={v.enabled}
              onChange={(e) =>
                set({
                  enabled: e.target.checked,
                  public: e.target.checked && v.public,
                })
              }
            />
            <span>{t("settings.cap.enabled")}</span>
          </label>
          <p className="muted">{t("settings.cap.enabledHelp")}</p>
          {v.enabled && (
            <>
              <fieldset className="chips">
                <legend>{t("settings.cap.status")}</legend>
                {(["Test", "Actual"] as const).map((s) => (
                  <label key={s} className="chip">
                    <input
                      type="radio"
                      name={`${id}-status`}
                      checked={v.status === s}
                      onChange={() => set({ status: s })}
                    />
                    <span>{t(`settings.cap.statusOf.${s}`)}</span>
                  </label>
                ))}
              </fieldset>
              <label className="checkbox">
                <input type="checkbox" checked={v.public} onChange={(e) => set({ public: e.target.checked })} />
                <span>{t("settings.cap.public")}</span>
              </label>
              <p className="muted">{t("settings.cap.publicHelp")}</p>
              {v.public && (
                <div className="fields-row">
                  <div className="field">
                    <label htmlFor={`${id}-ref`}>{t("settings.cap.approvalRef")}</label>
                    <input
                      id={`${id}-ref`}
                      maxLength={60}
                      value={v.approval_ref ?? ""}
                      onChange={(e) => set({ approval_ref: e.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor={`${id}-date`}>{t("settings.cap.approvalDate")}</label>
                    <input
                      id={`${id}-date`}
                      type="date"
                      dir="ltr"
                      value={v.approval_date ?? ""}
                      onChange={(e) => set({ approval_date: e.target.value })}
                    />
                  </div>
                </div>
              )}
              <div className="fields-row">
                <div className="field">
                  <label htmlFor={`${id}-sender`}>{t("settings.cap.sender")}</label>
                  <input
                    id={`${id}-sender`}
                    dir="ltr"
                    value={v.sender}
                    onChange={(e) => set({ sender: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label htmlFor={`${id}-contact`}>{t("settings.cap.contact")}</label>
                  <input
                    id={`${id}-contact`}
                    dir="ltr"
                    value={v.contact}
                    onChange={(e) => set({ contact: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label htmlFor={`${id}-web`}>{t("settings.cap.web")}</label>
                  <input
                    id={`${id}-web`}
                    dir="ltr"
                    placeholder="https://"
                    value={v.web ?? ""}
                    onChange={(e) => set({ web: e.target.value })}
                  />
                </div>
              </div>
              <fieldset className="cap-group">
                <legend>{t("settings.cap.senderNameTitle")}</legend>
                <div className="fields-row">{nameFields("sender_name")}</div>
              </fieldset>
              <fieldset className="cap-group">
                <legend>{t("settings.cap.authorityTitle")}</legend>
                <p className="muted">{t("settings.cap.authorityHelp")}</p>
                <div className="fields-row">{nameFields("weather_authority")}</div>
              </fieldset>
              <label className="checkbox">
                <input type="checkbox" checked={v.coastal} onChange={(e) => set({ coastal: e.target.checked })} />
                <span>{t("settings.cap.coastal")}</span>
              </label>
              <div className="field">
                <label htmlFor={`${id}-radius`}>{t("settings.cap.radius")}</label>
                <input
                  id={`${id}-radius`}
                  type="number"
                  min={0.2}
                  max={10}
                  step={0.1}
                  value={v.beach_radius_km}
                  onChange={(e) => set({ beach_radius_km: Number(e.target.value) })}
                />
              </div>
              <p className="muted">
                {t("settings.cap.feed")} <code dir="ltr">{feedUrl()}</code>
              </p>
            </>
          )}
        </div>
      )}
    </SettingForm>
  );
}

/** The partners reading the feed with their own key while the public feed is closed (system administrator). */
export function CapPartnersCard({ editable }: { editable: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const id = useId();
  const [name, setName] = useState("");
  const [created, setCreated] = useState<CapPartnerCreated | null>(null);
  const list = useQuery({
    queryKey: capKeys.partners,
    queryFn: ({ signal }) => api.capPartners(signal),
    enabled: editable,
  });
  const add = useMutation({
    mutationFn: () => api.addCapPartner(name.trim()),
    onSuccess: (p) => {
      setCreated(p);
      setName("");
      void qc.invalidateQueries({ queryKey: capKeys.partners });
    },
  });
  const revoke = useMutation({
    mutationFn: (partnerId: string) => api.revokeCapPartner(partnerId),
    onSuccess: () => void qc.invalidateQueries({ queryKey: capKeys.partners }),
  });
  if (!editable) return null;
  return (
    <section className="card" aria-labelledby={`${id}-title`} data-testid="cap-partners">
      <h2 id={`${id}-title`}>{t("settings.cap.partners.title")}</h2>
      <p className="muted">{t("settings.cap.partners.help")}</p>
      {created && (
        <div className="alert alert--info" role="status">
          <p>{t("settings.cap.partners.shownOnce", { name: created.name })}</p>
          <code dir="ltr" className="cap-key">
            {created.key}
          </code>
        </div>
      )}
      {list.data && list.data.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">{t("settings.cap.partners.title")}</caption>
            <thead>
              <tr>
                <th scope="col">{t("settings.cap.partners.name")}</th>
                <th scope="col">{t("settings.cap.partners.key")}</th>
                <th scope="col">{t("settings.cap.partners.lastRead")}</th>
                <th scope="col">{t("settings.cap.partners.state")}</th>
              </tr>
            </thead>
            <tbody>
              {list.data.map((p) => (
                <tr key={p.id}>
                  <th scope="row" dir="auto">
                    {p.name}
                  </th>
                  <td dir="ltr">…{p.key_last4}</td>
                  <td>{p.last_read_at ? fmt.dateTime(p.last_read_at) : t("settings.cap.partners.never")}</td>
                  <td>
                    {p.revoked_at ? (
                      <span className="tag tag--level-none">{t("settings.cap.partners.revoked")}</span>
                    ) : (
                      <>
                        <span className="tag tag--level-ok">{t("settings.cap.partners.active")}</span>{" "}
                        <button
                          type="button"
                          className="btn btn--small"
                          disabled={revoke.isPending}
                          onClick={() => revoke.mutate(p.id)}
                        >
                          {t("settings.cap.partners.revoke")}
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <form
        className="fields-row"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim().length >= 2) add.mutate();
        }}
      >
        <div className="field">
          <label htmlFor={`${id}-name`}>{t("settings.cap.partners.name")}</label>
          <input id={`${id}-name`} dir="auto" maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <button type="submit" className="btn" disabled={add.isPending || name.trim().length < 2}>
          {t("settings.cap.partners.add")}
        </button>
      </form>
      {(add.error || revoke.error) && (
        <p className="field__error" role="alert">
          {t(errorMessageKey(add.error ?? revoke.error))}
        </p>
      )}
    </section>
  );
}
