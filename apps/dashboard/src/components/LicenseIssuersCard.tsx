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

/** Roles that may audit the online payments: the issuers' roles and the general inspectorate. */
export const AUDITOR_CHOICES = [...ISSUER_CHOICES, "inspector_general"] as const;

/** Ticks the roles of a setting holding a list of roles; at least one stays. */
function RoleChoiceCard({
  setting,
  choices,
  fallback,
  prefix,
  testId,
}: {
  setting: PlatformSetting;
  choices: readonly string[];
  fallback: string;
  prefix: "licenseIssuers" | "paymentAuditors";
  testId: string;
}) {
  const { t } = useTranslation();
  const id = useId();
  const initial = Array.isArray(setting.value) ? (setting.value as string[]) : [fallback];
  const [chosen, setChosen] = useState<string[]>(initial);
  const toggle = (role: string, on: boolean) =>
    setChosen((prev) => (on ? [...prev.filter((r) => r !== role), role] : prev.filter((r) => r !== role)));
  return (
    <SettingForm
      setting={setting}
      title={t(`settings.${prefix}.title`)}
      help={t(`settings.${prefix}.help`)}
      error={chosen.length === 0 ? t("settings.licenseIssuers.atLeastOne") : null}
      toValue={() => choices.filter((r) => chosen.includes(r))}
    >
      {() => (
        <fieldset className="field" data-testid={testId}>
          <legend>{t(`settings.${prefix}.label`)}</legend>
          {choices.map((role) => (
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

/**
 * Early-warning cameras (Yamen 2026-11-14): who approves an institution's written request and issues its activation
 * codes. The system administrator ticks the roles; at least one stays.
 */
export function LicenseIssuersCard({ setting }: { setting: PlatformSetting }) {
  return (
    <RoleChoiceCard
      setting={setting}
      choices={ISSUER_CHOICES}
      fallback="org_auditor"
      prefix="licenseIssuers"
      testId="license-issuers"
    />
  );
}

/** Online payments (Yamen 2026-11-15): who sees the auditor's panel (payments, prices, exports, refunds). */
export function PaymentAuditorsCard({ setting }: { setting: PlatformSetting }) {
  return (
    <RoleChoiceCard
      setting={setting}
      choices={AUDITOR_CHOICES}
      fallback="inspector_general"
      prefix="paymentAuditors"
      testId="payment-auditors"
    />
  );
}
