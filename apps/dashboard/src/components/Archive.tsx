// قاعدة الأزرار (Yamen 2026-11-19): a record that must be kept is archived, not deleted. The archive button sits at the
// end of the record's row, after update, as a danger button with a confirmation, held by the page's `<page>.delete` key;
// the archived records leave the list and the map and come back read-only under «المؤرشفة».
import { useTranslation } from "react-i18next";
import { useFormat } from "../lib/hooks";

export function ArchiveButton({
  feature,
  name,
  pending,
  onArchive,
}: {
  /** The catalogue key of the button, `<page>.delete`. */
  feature: string;
  /** The record's name, said in the confirmation. */
  name: string;
  pending?: boolean;
  onArchive: () => void;
}) {
  const { t } = useTranslation();
  return (
    <button
      type="button"
      className="btn btn--small btn--danger"
      data-feature={feature}
      disabled={pending}
      onClick={() => {
        if (window.confirm(t("archiving.confirm", { name }))) onArchive();
      }}
    >
      {t("archiving.action")}
    </button>
  );
}

/** The switch between the records in service and the archived ones. */
export function ArchivedSwitch({ value, onChange }: { value: boolean; onChange: (archived: boolean) => void }) {
  const { t } = useTranslation();
  return (
    <label className="checkbox archived-switch">
      <input type="checkbox" checked={value} onChange={(e) => onChange(e.target.checked)} /> {t("archiving.show")}
    </label>
  );
}

/** When and by whom a record was archived. */
export function ArchivedNote({ at, by }: { at: string | null | undefined; by: string | null | undefined }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  if (!at) return null;
  return <div className="muted archived-note">{t("archiving.note", { at: fmt.dateTime(at), by: by ?? "—" })}</div>;
}
