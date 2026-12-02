// The export rule (Yamen 2026-11-18, «قاعدة التصدير»): every table, list or report of the platform is exported as
// CSV, Excel and PDF, with these three buttons, in this order, on every page. The file is fetched with the caller's
// token and saved by the browser; the page that shows the table decides who sees the buttons (hidden with it when the
// administrator hides the page, the tab or the button that holds them).
import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { EXPORT_FORMATS, type ExportFormat, type ExportTable } from "../lib/exports";
import { saveDownload, type Download } from "../lib/layersApi";
import { Icon, type IconName } from "./Icon";

const ICONS: Record<ExportFormat, IconName> = { csv: "description", xlsx: "table", pdf: "print" };

type Source =
  /** An export route of the API, asked for the format. */
  | { file: (format: ExportFormat) => Promise<Download>; table?: never }
  /** The table the screen computed itself: built when pressed, turned into a file by `POST /exports/table`. */
  | { table: () => ExportTable; file?: never };

export type ExportButtonsProps = Source & {
  /** What is exported, read by screen readers and shown before the buttons when `showLabel`. */
  label?: string;
  showLabel?: boolean;
  disabled?: boolean;
  /** After the file is saved (a page that records or closes something). */
  onDone?: (format: ExportFormat) => void;
  /** More buttons of the same group (the GeoJSON of a map layer, the SQL of the console). */
  children?: ReactNode;
  className?: string;
};

export function ExportButtons({ label, showLabel, disabled, onDone, children, className, ...source }: ExportButtonsProps) {
  const { t } = useTranslation();
  const { api } = useServices();
  const [busy, setBusy] = useState<ExportFormat | null>(null);
  const [error, setError] = useState<unknown>(null);
  const go = (format: ExportFormat) => {
    setBusy(format);
    setError(null);
    const run = source.file ? source.file(format) : api.exportTable(format, source.table());
    run.then(
      (download) => {
        saveDownload(download);
        setBusy(null);
        onDone?.(format);
      },
      (e: unknown) => {
        setBusy(null);
        setError(e);
      },
    );
  };
  const group = label ?? t("export.label");
  return (
    <div className={`export-buttons no-print${className ? ` ${className}` : ""}`} role="group" aria-label={group}>
      {showLabel && <span className="export-buttons__label">{group}</span>}
      {EXPORT_FORMATS.map((format) => (
        <button
          key={format}
          type="button"
          className="btn btn--small"
          disabled={disabled || busy !== null}
          aria-busy={busy === format}
          title={t(`export.hint.${format}`)}
          onClick={() => go(format)}
        >
          <Icon name={ICONS[format]} size={16} />
          {busy === format ? t("export.busy") : t(`export.format.${format}`)}
        </button>
      ))}
      {children}
      {error !== null && (
        <span className="field__error" role="alert">
          {t(errorMessageKey(error))}
        </span>
      )}
    </div>
  );
}
