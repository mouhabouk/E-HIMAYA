import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ANY_CATEGORY,
  checkSitesSettings,
  sitesSettingsOf,
  type SiteKind,
  type SitesSettings,
} from "../lib/incidentSites";
import { CLASSIFICATIONS } from "../lib/opsTypes";
import type { PlatformSetting } from "../lib/phase9Types";
import { CATEGORIES } from "../lib/types";
import { SettingForm } from "./PhaseASettings";
import { Stepper } from "./Stepper";

const MAX_KINDS = 40;
const RULES = [
  { name: "radius_m", min: 10, max: 1000, step: 5, unit: "settings.metres" },
  { name: "accuracy_max_m", min: 5, max: 500, step: 5, unit: "settings.metres" },
  { name: "repeat", min: 2, max: 50, step: 1, unit: null },
  { name: "repeat_months", min: 1, max: 60, step: 1, unit: "sites.settings.months" },
] as const;

/** A key the administrator never types: the first free `kind_<n>`. */
function freeKey(kinds: SiteKind[]): string {
  const used = new Set(kinds.map((k) => k.key));
  let n = kinds.length + 1;
  while (used.has(`kind_${n}`)) n += 1;
  return `kind_${n}`;
}

/**
 * IL1 (Yamen 2026-11-17): the rules of the actual incident locations, set by the system administrator: the merge
 * radius (50 m), the accuracy beyond which the report position is kept and marked approximate (30 m), the repeat that
 * makes a recurring place, and the kinds of the board: each its colour, the interventions it gathers (a category or
 * one of its classifications), its own radius, and whether its recurring places are proposed to the dangerous addresses.
 */
export function IncidentSitesSettingsCard({ setting }: { setting: PlatformSetting }) {
  const { t } = useTranslation();
  const id = useId();
  const [value, setValue] = useState<SitesSettings>(() => sitesSettingsOf(setting.value));
  const problem = checkSitesSettings(value);
  const editable = setting.editable;
  const setKind = (i: number, patch: Partial<SiteKind>) =>
    setValue((v) => ({ ...v, kinds: v.kinds.map((k, j) => (j === i ? { ...k, ...patch } : k)) }));
  return (
    <SettingForm
      setting={setting}
      title={t("sites.settings.title")}
      help={t("sites.settings.help")}
      error={problem ? t(`sites.settings.error.${problem}`) : null}
      toValue={() => value}
    >
      {() => (
        <div data-testid="incident-sites-settings">
          <div className="settings-grid">
            {RULES.map((r) => (
              <div key={r.name} className="field field--number">
                <label htmlFor={`${id}-${r.name}`}>{t(`sites.settings.${r.name}`)}</label>
                <Stepper
                  id={`${id}-${r.name}`}
                  dir="ltr"
                  min={r.min}
                  max={r.max}
                  step={r.step}
                  value={value[r.name]}
                  readOnly={!editable}
                  label={t(`sites.settings.${r.name}`)}
                  onChange={(n) => setValue((v) => ({ ...v, [r.name]: n }))}
                />
                {r.unit && <span className="muted">{t(r.unit)}</span>}
              </div>
            ))}
          </div>
          <div className="table-wrap">
            <table className="table table--compact sites-kinds-table">
              <caption>{t("sites.settings.kinds")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("sites.settings.colour")}</th>
                  <th scope="col">{t("sites.settings.names")}</th>
                  <th scope="col">{t("sites.settings.category")}</th>
                  <th scope="col">{t("sites.settings.classification")}</th>
                  <th scope="col">{t("sites.settings.kindRadius")}</th>
                  <th scope="col">{t("sites.settings.suggest")}</th>
                  <th scope="col">{t("sites.settings.shown")}</th>
                  <th scope="col">
                    <span className="visually-hidden">{t("sites.col.actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {value.kinds.map((k, i) => {
                  const classes = k.category === ANY_CATEGORY ? [] : (CLASSIFICATIONS[k.category] ?? []);
                  const named = k.names.ar || k.key;
                  return (
                    <tr key={i}>
                      <td>
                        <input
                          type="color"
                          aria-label={t("sites.settings.colourOf", { name: named })}
                          value={k.colour}
                          disabled={!editable}
                          onChange={(e) => setKind(i, { colour: e.target.value.toUpperCase() })}
                        />
                      </td>
                      <td className="sites-kinds-table__names">
                        {(["ar", "fr", "en"] as const).map((lang) => (
                          <input
                            key={lang}
                            type="text"
                            lang={lang}
                            dir={lang === "ar" ? "rtl" : "ltr"}
                            placeholder={t(`sites.settings.name${lang === "ar" ? "Ar" : lang === "fr" ? "Fr" : "En"}`)}
                            aria-label={t(`sites.settings.name${lang === "ar" ? "Ar" : lang === "fr" ? "Fr" : "En"}`)}
                            value={k.names[lang]}
                            maxLength={60}
                            readOnly={!editable}
                            onChange={(e) => setKind(i, { names: { ...k.names, [lang]: e.target.value } })}
                          />
                        ))}
                      </td>
                      <td>
                        <select
                          aria-label={t("sites.settings.category")}
                          value={k.category}
                          disabled={!editable}
                          onChange={(e) => setKind(i, { category: e.target.value, classification: null })}
                        >
                          {CATEGORIES.map((c) => (
                            <option key={c} value={c}>
                              {t(`category.${c}`)}
                            </option>
                          ))}
                          <option value={ANY_CATEGORY}>{t("sites.settings.anyCategory")}</option>
                        </select>
                      </td>
                      <td>
                        <select
                          aria-label={t("sites.settings.classification")}
                          value={k.classification ?? ""}
                          disabled={!editable || classes.length === 0}
                          onChange={(e) => setKind(i, { classification: e.target.value || null })}
                        >
                          <option value="">{t("sites.settings.wholeCategory")}</option>
                          {classes.map((c) => (
                            <option key={c} value={c}>
                              {t(`ops.classification.${c}`)}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td>
                        <Stepper
                          dir="ltr"
                          min={10}
                          max={2000}
                          step={10}
                          value={k.radius_m}
                          start={value.radius_m}
                          readOnly={!editable}
                          label={t("sites.settings.kindRadiusOf", { name: named })}
                          onChange={(n) => setKind(i, { radius_m: n })}
                          onClear={() => setKind(i, { radius_m: null })}
                        />
                      </td>
                      <td>
                        <input
                          type="checkbox"
                          role="switch"
                          aria-label={t("sites.settings.suggestOf", { name: named })}
                          checked={k.suggest_aw}
                          disabled={!editable}
                          onChange={(e) => setKind(i, { suggest_aw: e.target.checked })}
                        />
                      </td>
                      <td>
                        <input
                          type="checkbox"
                          role="switch"
                          aria-label={t("sites.settings.shownOf", { name: named })}
                          checked={k.shown}
                          disabled={!editable}
                          onChange={(e) => setKind(i, { shown: e.target.checked })}
                        />
                      </td>
                      <td>
                        {editable && value.kinds.length > 1 && (
                          <button
                            type="button"
                            className="btn btn--small"
                            onClick={() => setValue((v) => ({ ...v, kinds: v.kinds.filter((_, j) => j !== i) }))}
                          >
                            {t("sites.settings.remove")}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {editable && value.kinds.length < MAX_KINDS && (
            <button
              type="button"
              className="btn btn--small"
              onClick={() =>
                setValue((v) => ({
                  ...v,
                  kinds: [
                    ...v.kinds,
                    {
                      key: freeKey(v.kinds),
                      names: { ar: "", fr: "", en: "" },
                      colour: "#5B6478",
                      category: "other",
                      classification: null,
                      radius_m: null,
                      suggest_aw: false,
                      shown: true,
                    },
                  ],
                }))
              }
            >
              {t("sites.settings.add")}
            </button>
          )}
          <p className="muted">{t("sites.settings.kindsHelp")}</p>
        </div>
      )}
    </SettingForm>
  );
}
