// covers: crisis management (Yamen 2026-12-02): the system administrator's switch «committees only after the
// activation» (setting crisis.committee_gate, off by default).
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import type { PlatformSetting } from "../lib/phase9Types";
import { SettingForm } from "./PhaseASettings";

export function CommitteeGateCard({ setting }: { setting: PlatformSetting }) {
  const { t } = useTranslation();
  const id = useId();
  const [on, setOn] = useState(setting.value === true);
  return (
    <SettingForm
      setting={setting}
      title={t("settings.committeeGate.title")}
      help={t("settings.committeeGate.help")}
      error={null}
      toValue={() => on}
    >
      {() => (
        <div className="field">
          <label className="checkbox" htmlFor={`${id}-on`}>
            <input id={`${id}-on`} type="checkbox" checked={on} onChange={(e) => setOn(e.target.checked)} />{" "}
            {t("settings.committeeGate.label")}
          </label>
        </div>
      )}
    </SettingForm>
  );
}
