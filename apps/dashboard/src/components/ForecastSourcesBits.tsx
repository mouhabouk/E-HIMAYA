import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import {
  isRiverLevel,
  RIVER_COLOURS,
  RIVERS_PATH,
  SPI_COLOURS,
  type FloodDrought,
  type FloodRiver,
  type RiverLevel,
  type SpiClass,
} from "../lib/forecastSources";
import { useFormat, useLanguage } from "../lib/hooks";
import { SimTag } from "./StreamBits";

/** OS23: a river level as a pill with its word (the colour is never alone). */
export function RiverPill({ level }: { level: RiverLevel }) {
  const { t } = useTranslation();
  return (
    <span className={`river-pill river-pill--${level}`}>
      <span className="river-pill__dot" style={{ background: RIVER_COLOURS[level] }} aria-hidden="true" />
      {t(`forecastSources.level.${level}`)}
    </span>
  );
}

/** OS23: an SPI value with its class (McKee 1993). */
export function SpiPill({ value, cls }: { value: number; cls: SpiClass }) {
  const { t } = useTranslation();
  const dark = cls !== "normal" && cls !== "moderate_dry" && cls !== "moderate_wet";
  return (
    <span className="spi-pill" style={{ background: SPI_COLOURS[cls], color: dark ? "#fff" : "#182038" }}>
      <bdi className="code">{value > 0 ? `+${value.toFixed(2)}` : value.toFixed(2)}</bdi>{" "}
      {t(`forecastSources.spi.class.${cls}`)}
    </span>
  );
}

/**
 * OS23: the lines the extra sources add to the flood advisory of an incident: the level from the rain, the river
 * point nearby (GloFAS) and the level kept (the higher), and the drought of the place for information.
 */
export function FloodSourcesLines({ inputs }: { inputs: Record<string, unknown> }) {
  const { t } = useTranslation();
  const lang = useLanguage();
  const fmt = useFormat();
  const river = inputs.river as FloodRiver | undefined;
  const drought = inputs.drought as FloodDrought | undefined;
  const rainLevel = inputs.rain_level;
  if (!river && !drought) return null;
  return (
    <div className="flood-sources">
      {river && isRiverLevel(river.level) && (
        <table className="table table--compact">
          <tbody>
            {isRiverLevel(rainLevel) && (
              <tr>
                <th scope="row">{t("forecastSources.flood.rain")}</th>
                <td>
                  <RiverPill level={rainLevel} />
                </td>
              </tr>
            )}
            <tr>
              <th scope="row">
                <Link to={`${RIVERS_PATH}?point=${river.point_id}`} dir="auto">
                  {river.river[lang] || river.river.ar} · {river.name[lang] || river.name.ar}
                </Link>{" "}
                <span className="muted">
                  (
                  {t("forecastSources.flood.distance", {
                    km: fmt.number(river.distance_km),
                  })}
                  )
                </span>
              </th>
              <td>
                <RiverPill level={river.level} />{" "}
                {river.return_period && river.day
                  ? t("forecastSources.exceedsOn", {
                      rp: river.return_period,
                      pct: Math.round(river.probability * 100),
                      day: fmt.date(river.day),
                    })
                  : null}
                {river.simulated && <SimTag />}
              </td>
            </tr>
            <tr>
              <th scope="row">{t("forecastSources.flood.kept")}</th>
              <td>
                {t(
                  inputs.level_from === "river" ? "forecastSources.flood.fromRiver" : "forecastSources.flood.fromRain",
                )}
              </td>
            </tr>
          </tbody>
        </table>
      )}
      {drought && (
        <p className="muted">
          {t("forecastSources.flood.drought")} <SpiPill value={drought.spi3} cls={drought.class} />
          {drought.simulated && <SimTag />}
        </p>
      )}
      {river && <p className="sources-credit">{t("forecastSources.credit")}</p>}
    </div>
  );
}
