import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import type { PlatformSetting } from "../lib/phase9Types";
import type { CameraPrices } from "../lib/streamsApi";
import { SettingForm } from "./PhaseASettings";

interface Row {
  devices: string;
  price: string;
}

const MAX_TIERS = 20;

function rowsOf(value: unknown): { rows: Row[]; extra: string; bridge: string } {
  const grid = value as Partial<CameraPrices> | null;
  const tiers = Array.isArray(grid?.tiers) ? grid.tiers : [{ devices: 1, year_tnd: 50 }];
  return {
    rows: tiers.map((t) => ({
      devices: String(t.devices),
      price: String(t.year_tnd),
    })),
    extra: String(grid?.extra_device_year_tnd ?? 0),
    bridge: String(grid?.bridge_tnd ?? 0),
  };
}

function badAmount(raw: string): boolean {
  const value = Number(raw);
  return raw.trim() === "" || !Number.isFinite(value) || value < 0 || value > 1_000_000;
}

/** The first problem of the grid, or null: 1 to 50 devices in increasing order, amounts in dinars (3 decimals). */
export function checkPrices(rows: Row[], extra: string, bridge = "0"): string | null {
  if (rows.length === 0) return "empty";
  let last = 0;
  for (const row of rows) {
    const devices = Number(row.devices);
    if (!Number.isInteger(devices) || devices < 1 || devices > 50) return "devices";
    if (devices <= last) return "order";
    last = devices;
    if (badAmount(row.price)) return "amount";
  }
  if (badAmount(extra) || badAmount(bridge)) return "amount";
  return null;
}

/**
 * The price list of the early-warning cameras (Yamen 2026-11-15), set by the system administrator: the price of one
 * year for 1 device, 2 devices…, then of each device beyond the largest number, and the bridge, paid once with the
 * first purchase (its first camera then warns free for three months). The institution sees it in its form; shorter
 * periods are paid pro rata. Every change is kept and shown to the auditors.
 */
export function CameraPricesCard({ setting }: { setting: PlatformSetting }) {
  const { t } = useTranslation();
  const id = useId();
  const start = rowsOf(setting.value);
  const [rows, setRows] = useState<Row[]>(start.rows);
  const [extra, setExtra] = useState(start.extra);
  const [bridge, setBridge] = useState(start.bridge);
  const problem = checkPrices(rows, extra, bridge);
  const set = (i: number, patch: Partial<Row>) =>
    setRows((prev) => prev.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  return (
    <SettingForm
      setting={setting}
      title={t("settings.cameraPrices.title")}
      help={t("settings.cameraPrices.help")}
      error={problem ? t(`settings.cameraPrices.error.${problem}`) : null}
      toValue={() => ({
        tiers: rows.map((r) => ({
          devices: Number(r.devices),
          year_tnd: Number(r.price),
        })),
        extra_device_year_tnd: Number(extra),
        bridge_tnd: Number(bridge),
      })}
    >
      {() => (
        <div data-testid="camera-prices">
          <table className="table">
            <caption className="visually-hidden">{t("settings.cameraPrices.title")}</caption>
            <thead>
              <tr>
                <th scope="col">{t("settings.cameraPrices.devices")}</th>
                <th scope="col">{t("settings.cameraPrices.year")}</th>
                <th scope="col">
                  <span className="visually-hidden">{t("cameras.ew.actions")}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i}>
                  <td>
                    <label className="visually-hidden" htmlFor={`${id}-d${i}`}>
                      {t("settings.cameraPrices.devices")}
                    </label>
                    <input
                      id={`${id}-d${i}`}
                      type="number"
                      inputMode="numeric"
                      min={1}
                      max={50}
                      value={row.devices}
                      onChange={(e) => set(i, { devices: e.target.value })}
                    />
                  </td>
                  <td>
                    <label className="visually-hidden" htmlFor={`${id}-p${i}`}>
                      {t("settings.cameraPrices.year")}
                    </label>
                    <input
                      id={`${id}-p${i}`}
                      type="number"
                      inputMode="decimal"
                      min={0}
                      step={0.001}
                      value={row.price}
                      onChange={(e) => set(i, { price: e.target.value })}
                    />
                  </td>
                  <td>
                    {rows.length > 1 && (
                      <button
                        type="button"
                        className="btn btn--small"
                        onClick={() => setRows((prev) => prev.filter((_, j) => j !== i))}
                      >
                        {t("settings.cameraPrices.remove")}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {rows.length < MAX_TIERS && (
            <button
              type="button"
              className="btn btn--small"
              onClick={() =>
                setRows((prev) => [
                  ...prev,
                  {
                    devices: String(Math.min(50, (Number(prev[prev.length - 1]?.devices) || 0) + 1)),
                    price: "",
                  },
                ])
              }
            >
              {t("settings.cameraPrices.add")}
            </button>
          )}
          <div className="field">
            <label htmlFor={`${id}-extra`}>{t("settings.cameraPrices.extra")}</label>
            <input
              id={`${id}-extra`}
              type="number"
              inputMode="decimal"
              min={0}
              step={0.001}
              value={extra}
              onChange={(e) => setExtra(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}-bridge`}>{t("settings.cameraPrices.bridge")}</label>
            <input
              id={`${id}-bridge`}
              type="number"
              inputMode="decimal"
              min={0}
              step={0.001}
              value={bridge}
              onChange={(e) => setBridge(e.target.value)}
            />
            <p className="muted">{t("settings.cameraPrices.bridgeHelp")}</p>
          </div>
        </div>
      )}
    </SettingForm>
  );
}
