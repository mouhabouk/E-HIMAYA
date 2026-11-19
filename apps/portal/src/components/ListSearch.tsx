// قاعدة الأزرار (Yamen 2026-11-19): the search box of a portal section, the same as on the dashboard: labelled «بحث»,
// first above the list, held by the page's `<page>.search` key (HiddenButtons hides it when the administrator
// withholds the key).
import { useId } from "react";
import { useTranslation } from "react-i18next";

export function ListSearch({
  feature,
  value,
  onChange,
}: {
  /** The catalogue key of the button, `<page>.search`. */
  feature: string;
  value: string;
  onChange: (q: string) => void;
}) {
  const { t } = useTranslation();
  const id = useId();
  return (
    <div className="field field--search list-search" data-feature={feature}>
      <label htmlFor={id}>{t("common.search")}</label>
      <input id={id} type="search" dir="auto" maxLength={200} value={value} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

/** True when every word of `q` is found in one of `values` (case and accents aside); an empty `q` matches all. */
export function matches(q: string, ...values: (string | number | null | undefined)[]): boolean {
  const words = fold(q).split(/\s+/).filter(Boolean);
  if (words.length === 0) return true;
  const text = fold(values.filter((v) => v !== null && v !== undefined).join(" "));
  return words.every((w) => text.includes(w));
}

function fold(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[̀-ًͯ-ْ]/g, "")
    .toLowerCase();
}
