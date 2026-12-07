/**
 * The monitoring dashboards of the platform (Grafana fed by Prometheus, Yamen 2026-12-07; docs/monitoring/grafana.md),
 * framed where they help: every dashboard in the system logs page, the committees and operations boards in the command screen and on
 * the operations room wall view. Each place is a catalogue key the system administrator reveals or withholds
 * (`MONITORING_KEYS`): hidden, nothing shows here and the API refuses the place.
 *
 * The frame follows the dashboard's own theme (dark or light, the header toggle) and opens in kiosk mode. Grafana
 * signs in through Keycloak; the sign-in page cannot be framed, so the first time «Sign in to Grafana» opens it in
 * a window of its own, and the frame reloads when the person comes back.
 */
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { ApiError } from "../lib/api";
import { useMyFeatures } from "../lib/features";
import {
  grafanaFrameUrl,
  MONITORING_KEYS,
  systemKeys,
  type MonitoringBoard,
  type MonitoringPlace,
} from "../lib/systemApi";
import { useDarkMode } from "./crisis/theme";
import { Icon } from "./Icon";

function boardName(board: MonitoringBoard, lang: string): string {
  return lang === "fr"
    ? board.name_fr
    : lang === "en"
      ? board.name_en
      : board.name_ar;
}

export function GrafanaFrame({
  place,
  height = 720,
  theme,
}: {
  place: MonitoringPlace;
  height?: number;
  /** The look the frame starts with; by default the dashboard's own (the header toggle). */
  theme?: "dark" | "light";
}) {
  const { t, i18n } = useTranslation();
  const { api } = useServices();
  const access = useMyFeatures();
  const pageDark = useDarkMode();
  // Dark or day: the page's look, or the one the person picks on the frame (Yamen 2026-12-07: «خلفيتين داكنة ونهارية»).
  const [picked, setPicked] = useState<"dark" | "light" | null>(null);
  const dark = (picked ?? theme ?? (pageDark ? "dark" : "light")) === "dark";
  const key = MONITORING_KEYS[place];
  const hidden = access.hidden.has(key);
  const frames = useQuery({
    queryKey: systemKeys.monitoring(place),
    queryFn: ({ signal }) => api.monitoringFrames(place, signal),
    enabled: !hidden,
    retry: false,
    staleTime: 300_000,
  });
  const [uid, setUid] = useState<string | null>(null);
  const [generation, setGeneration] = useState(0);
  const signingIn = useRef(false);

  // Back from the sign-in window: the Grafana session now exists, the frame loads again.
  useEffect(() => {
    const back = () => {
      if (!signingIn.current) return;
      signingIn.current = false;
      setGeneration((g) => g + 1);
    };
    window.addEventListener("focus", back);
    return () => window.removeEventListener("focus", back);
  }, []);

  if (hidden) return null;
  if (frames.error instanceof ApiError && frames.error.status === 403)
    return null;
  if (!frames.data) return null;
  const { url, boards } = frames.data;
  if (!url || boards.length === 0) {
    return (
      <p className="grafana-frame__off muted" data-feature={key}>
        {t("grafana.off")}
      </p>
    );
  }
  const lang = i18n.language.slice(0, 2);
  const board = boards.find((b) => b.uid === uid) ?? boards[0];
  if (!board) return null;
  const src = grafanaFrameUrl(url, board, dark, lang, place === "room");
  const signIn = () => {
    signingIn.current = true;
    window.open(`${url}/login`, "ehimaya-grafana", "width=720,height=760");
  };

  return (
    <section
      className="grafana-frame card"
      data-feature={key}
      aria-label={t("grafana.title")}
    >
      <div className="grafana-frame__bar">
        <h2 className="section-title grafana-frame__title">
          <Icon name="monitoring" />{" "}
          {boards.length > 1 ? t("grafana.title") : boardName(board, lang)}
        </h2>
        {boards.length > 1 && (
          <div
            role="tablist"
            className="tabs grafana-frame__boards"
            aria-label={t("grafana.boards")}
          >
            {boards.map((b) => (
              <button
                key={b.uid}
                type="button"
                role="tab"
                aria-selected={b.uid === board.uid}
                className={`tabs__tab${b.uid === board.uid ? " tabs__tab--active" : ""}`}
                onClick={() => setUid(b.uid)}
              >
                {boardName(b, lang)}
              </button>
            ))}
          </div>
        )}
        <div className="grafana-frame__actions">
          <div
            role="group"
            className="grafana-frame__theme"
            aria-label={t("grafana.theme")}
          >
            {(["dark", "light"] as const).map((k) => (
              <button
                key={k}
                type="button"
                aria-pressed={dark === (k === "dark")}
                className={`btn btn--small${dark === (k === "dark") ? " btn--primary" : " btn--ghost"}`}
                onClick={() => setPicked(k)}
              >
                {t(`grafana.${k}`)}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="btn btn--small btn--ghost"
            onClick={signIn}
          >
            {t("grafana.signIn")}
          </button>
          <button
            type="button"
            className="btn btn--small btn--ghost"
            onClick={() => setGeneration((g) => g + 1)}
          >
            {t("grafana.reload")}
          </button>
          <a
            className="btn btn--small btn--ghost"
            href={src.replace("kiosk&", "")}
            target="_blank"
            rel="noreferrer"
          >
            {t("grafana.open")}
          </a>
        </div>
      </div>
      <iframe
        key={`${board.uid}-${generation}-${dark ? "d" : "l"}`}
        className="grafana-frame__frame"
        title={boardName(board, lang)}
        src={src}
        style={{ height }}
        loading="lazy"
        referrerPolicy="no-referrer"
        sandbox="allow-scripts allow-same-origin allow-popups allow-forms allow-downloads"
      />
      <p className="grafana-frame__note muted">{t("grafana.note")}</p>
    </section>
  );
}
