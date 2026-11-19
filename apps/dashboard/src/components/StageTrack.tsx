// A row of stages, each with its time (design-system.md: always a text label and an icon, never colour alone).
// Generic: the share of a report with a partner body (OS20-1) and the life of a report both draw it; it holds no
// business logic, the caller gives the stages and their state.
import { useTranslation } from "react-i18next";
import { useFormat } from "../lib/hooks";
import { Icon, type IconName } from "./Icon";

export type StageState = "done" | "current" | "todo" | "skipped" | "failed";

export interface Stage {
  key: string;
  label: string;
  /** When the stage was reached (ISO time). */
  at?: string | null;
  /** A short line under the label (who, means, expected arrival...). */
  sub?: string | null;
  state: StageState;
  /** A current stage waiting past its time limit (drawn orange, said to screen readers). */
  late?: boolean;
}

export interface StageTrackProps {
  steps: Stage[];
  /** The name of the track for screen readers. */
  label?: string;
  /** One line, without the subtitles (a list row). */
  compact?: boolean;
}

const ICON: Record<StageState, IconName> = {
  done: "check",
  current: "schedule",
  todo: "schedule",
  skipped: "chevronLeft",
  failed: "close",
};

export function StageTrack({ steps, label, compact }: StageTrackProps) {
  const { t } = useTranslation();
  const fmt = useFormat();
  return (
    <ol
      className={`stage-track${compact ? " stage-track--compact" : ""}`}
      aria-label={label}
    >
      {steps.map((s) => (
        <li
          key={s.key}
          className={`stage-track__step stage-track__step--${s.state}${s.late ? " stage-track__step--late" : ""}`}
          aria-current={s.state === "current" ? "step" : undefined}
        >
          <span className="stage-track__dot" aria-hidden="true">
            <Icon name={ICON[s.state]} size={14} />
          </span>
          <span className="stage-track__label">{s.label}</span>
          <span className="visually-hidden">{t(`stageTrack.${s.state}`)}</span>
          {s.late && <span className="visually-hidden">{t("stageTrack.late")}</span>}
          {s.at && (
            <span className="stage-track__at mono">{fmt.time(s.at)}</span>
          )}
          {!compact && s.sub && (
            <span className="stage-track__sub muted" dir="auto">
              {s.sub}
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}
