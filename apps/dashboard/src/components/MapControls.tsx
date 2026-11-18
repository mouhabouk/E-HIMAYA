// covers: additions/36-map-controls (Yamen 2026-11-17, standing rule): «every map of the system has + and − buttons,
// moves with the hand, and shows the satellite when the internet is reached». One control for every MapLibre map of
// the dashboard (and the centre screen): + and −, the return to the view of the page, the background chip (street map
// or satellite, with the place names in the hybrid view). The satellite is an axis in the administrator's hands
// («idea.map_satellite», catalogue key `map.satellite`): hidden, the chip leaves every map and the street map stays.
import { useQuery } from "@tanstack/react-query";
import type { Map as MlMap } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { basemapKeys, storedMode, storeMode, type Basemap, type BasemapMode } from "../lib/basemap";
import { applyBackground, BASEMAP_SOURCE, type Background } from "../lib/mapBackground";
import { useCan } from "../lib/features";

export const SATELLITE_FEATURE = "map.satellite";
/** Tile errors of the imagery in a row after which the map goes back to the street map (the internet is not reached). */
const FAILED_TILES = 4;

function subscribeOnline(onChange: () => void): () => void {
  window.addEventListener("online", onChange);
  window.addEventListener("offline", onChange);
  return () => {
    window.removeEventListener("online", onChange);
    window.removeEventListener("offline", onChange);
  };
}

/** The browser's own view of the network (a phone in a tunnel, a room cut from the internet). */
export function useOnline(): boolean {
  return useSyncExternalStore(subscribeOnline, () => navigator.onLine, () => true);
}

/** Runs `fn` on the map now if its style can take it, otherwise as soon as the map is idle. */
function onStyle(map: MlMap, fn: () => void): () => void {
  let done = false;
  const run = () => {
    if (done) return;
    try {
      fn();
      done = true;
    } catch {
      map.once("idle", run);
    }
  };
  run();
  return () => {
    done = true;
    map.off("idle", run);
  };
}

export interface MapControlsProps {
  map: MlMap | null;
  /** "tv": 60 px buttons for the centre screen, read from afar and touched with the whole finger. */
  size?: "normal" | "tv";
  /** The view of the page: shows the button that returns there. */
  onHome?: (() => void) | null;
  /** With `onHome`: returns there by itself after this long without a touch (the centre screen). */
  idleMs?: number;
  /** Other buttons of this map (e.g. 2D/3D), in the same stack. */
  children?: ReactNode;
  /** Without the background chip (a map whose style must stay, e.g. the night room). */
  noBackground?: boolean;
  /**
   * Where the imagery comes from, for a screen without a staff sign-in (the centre screen reads it from its board);
   * the staff API is not asked then.
   */
  basemap?: Basemap | null;
  /** Whether the satellite is offered, decided by the caller's own server (skips the caller's features). */
  satellite?: boolean;
  /** Drawn where the component sits (beside a map container named as an image) instead of inside the map. */
  inline?: boolean;
}

export function MapControls({ map, size = "normal", onHome, idleMs, children, noBackground = false, inline = false, basemap, satellite: offered }: MapControlsProps) {
  const { t } = useTranslation();
  const { api } = useServices();
  const online = useOnline();
  const can = useCan(SATELLITE_FEATURE, true);
  const allowed = (offered ?? can) && !noBackground;
  const given = basemap !== undefined;
  const [mode, setModeState] = useState<BasemapMode>(storedMode);
  const [unreachable, setUnreachable] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const query = useQuery({
    queryKey: basemapKeys.view,
    // The signed address of a paid provider lasts twelve hours.
    staleTime: 60 * 60 * 1000,
    refetchInterval: 6 * 60 * 60 * 1000,
    retry: false,
    enabled: allowed && online && !given,
    queryFn: ({ signal }) => api.basemap(signal),
  });
  const data = given ? (basemap ?? undefined) : query.data;
  const available = allowed && online && !unreachable && data !== undefined;
  const effective: BasemapMode = available ? mode : "map";
  const background = useMemo<Background | null>(
    () => (data && effective !== "map" ? { mode: effective, satellite: data.satellite, labels: data.labels } : null),
    [data, effective],
  );

  // Say why the map changed when the imagery goes away under the user's eyes.
  const noticeTimer = useRef(0);
  const satelliteShown = useRef(false);
  const lose = () => {
    if (!satelliteShown.current) return;
    setNotice(t("mapControls.lost"));
    window.clearTimeout(noticeTimer.current);
    noticeTimer.current = window.setTimeout(() => setNotice(null), 6000);
  };
  const loseRef = useRef(lose);
  useEffect(() => {
    loseRef.current = lose;
    satelliteShown.current = effective !== "map";
  });
  useEffect(() => {
    // Back on the network the imagery is tried again; cut from it, the street map comes back with a word.
    const onOnline = () => setUnreachable(false);
    const onOffline = () => loseRef.current();
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      window.clearTimeout(noticeTimer.current);
    };
  }, []);

  // Draw the background, and count the imagery tiles that do not arrive.
  useEffect(() => {
    if (!map) return;
    return onStyle(map, () => applyBackground(map, background));
  }, [map, background]);
  useEffect(() => {
    if (!map || effective === "map") return;
    let failed = 0;
    const onError = (e: object) => {
      if ((e as { sourceId?: string }).sourceId !== BASEMAP_SOURCE) return;
      failed += 1;
      if (failed === FAILED_TILES) {
        loseRef.current();
        setUnreachable(true);
      }
    };
    const onData = (e: object) => {
      const d = e as { sourceId?: string; tile?: unknown };
      if (d.sourceId === BASEMAP_SOURCE && d.tile) failed = 0;
    };
    map.on("error", onError);
    map.on("sourcedata", onData);
    return () => {
      map.off("error", onError);
      map.off("sourcedata", onData);
    };
  }, [map, effective]);

  // The centre screen: back to the view of the page after a while without a touch.
  const home = useRef(onHome);
  useEffect(() => {
    home.current = onHome;
  });
  useEffect(() => {
    if (!map || !idleMs || !onHome) return;
    let timer = 0;
    const arm = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => home.current?.(), idleMs);
    };
    const container = map.getContainer();
    const events = ["pointerdown", "wheel", "keydown", "touchstart"] as const;
    for (const ev of events) container.addEventListener(ev, arm, { passive: true });
    arm();
    return () => {
      window.clearTimeout(timer);
      for (const ev of events) container.removeEventListener(ev, arm);
    };
  }, [map, idleMs, onHome !== undefined && onHome !== null]); // eslint-disable-line react-hooks/exhaustive-deps

  const setMode = (m: BasemapMode) => {
    setModeState(m);
    storeMode(m);
  };
  if (!map) return null;
  const zoom = (delta: number) => map.easeTo({ zoom: map.getZoom() + delta, duration: 250 });
  const satellite = effective !== "map";
  const offline = allowed && (!online || unreachable);

  const content = (
    <>
      <div className={`map-controls map-controls--${size}`} role="group" aria-label={t("mapControls.label")}>
        <div className="map-controls__stack">
          <button type="button" className="map-controls__btn" onClick={() => zoom(1)} aria-label={t("mapControls.zoomIn")} title={t("mapControls.zoomIn")}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 5v14M5 12h14" />
            </svg>
          </button>
          <button type="button" className="map-controls__btn" onClick={() => zoom(-1)} aria-label={t("mapControls.zoomOut")} title={t("mapControls.zoomOut")}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M5 12h14" />
            </svg>
          </button>
          {onHome && (
            <button type="button" className="map-controls__btn" onClick={onHome} aria-label={t("mapControls.home")} title={t("mapControls.home")}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <circle cx="12" cy="12" r="6" />
                <circle cx="12" cy="12" r="1.5" />
                <path d="M12 2v4M12 18v4M2 12h4M18 12h4" />
              </svg>
            </button>
          )}
          {children}
        </div>
        {allowed && (
          <button
            type="button"
            className={`map-controls__chip map-controls__chip--${satellite ? "map" : "satellite"}`}
            aria-label={t(satellite ? "mapControls.toMap" : "mapControls.toSatellite")}
            aria-pressed={satellite}
            aria-disabled={offline || !data}
            title={offline ? t("mapControls.offline") : undefined}
            onClick={() => {
              if (offline || !data) return;
              setMode(satellite ? "map" : "satellite");
            }}
          >
            <span className="map-controls__caption" aria-hidden="true">{t(satellite ? "mapControls.toMap" : "mapControls.toSatellite")}</span>
            {offline && (
              <span className="map-controls__offline" aria-hidden="true">
                {t("mapControls.noInternet")}
              </span>
            )}
          </button>
        )}
        {allowed && satellite && (
          <label className="map-controls__labels">
            <input type="checkbox" checked={mode === "hybrid"} onChange={(e) => setMode(e.target.checked ? "hybrid" : "satellite")} />
            <span>{t("mapControls.placeNames")}</span>
          </label>
        )}
      </div>
      {notice && (
        <p className="map-controls__notice" role="status">
          {notice}
        </p>
      )}
    </>
  );
  return inline ? content : createPortal(content, map.getContainer());
}
