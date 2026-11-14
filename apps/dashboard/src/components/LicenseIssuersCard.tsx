import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import type { PlatformSetting } from "../lib/phase9Types";
import { SettingForm } from "./PhaseASettings";

/** Roles the system administrator may name issuers of activation codes: administrative roles, never a technical one. */
export const ISSUER_CHOICES = [
  "org_auditor",
  "ops_manager",
  "local_committee",
  "central_committee",
  "personnel_officer",
  "maintenance_officer",
] as const;

/**
 * Early-warning cameras (Yamen 2026-11-14): who approves an institution's written request and issues its activation
 * codes. The system administrator ticks the roles; at least one stays.
 */
export function LicenseIssuersCard({ setting }: { setting: PlatformSetting }) {
  const { t } = useTranslation();
  const id = useId();
  const initial = Array.isArray(setting.value) ? (setting.value as string[]) : ["org_auditor"];
  const [chosen, setChosen] = useState<string[]>(initial);
  const toggle = (role: string, on: boolean) =>
    setChosen((prev) => (on ? [...prev.filter((r) => r !== role), role] : prev.filter((r) => r !== role)));
  return (
    <SettingForm
      setting={setting}
      title={t("settings.licenseIssuers.title")}
      help={t("settings.licenseIssuers.help")}
      error={chosen.length === 0 ? t("settings.licenseIssuers.atLeastOne") : null}
      toValue={() => ISSUER_CHOICES.filter((r) => chosen.includes(r))}
    >
      {() => (
        <fieldset className="field" data-testid="license-issuers">
          <legend>{t("settings.licenseIssuers.label")}</legend>
          {ISSUER_CHOICES.map((role) => (
            <label key={role} className="checkbox" htmlFor={`${id}-${role}`}>
              <input
                id={`${id}-${role}`}
                type="checkbox"
                checked={chosen.includes(role)}
                onChange={(e) => toggle(role, e.target.checked)}
              />{" "}
              {t(`roles.${role}`)}
            </label>
          ))}
        </fieldset>
      )}
    </SettingForm>
  );
}
