import { pageOf, type FeatureAccess } from "../lib/features";

/**
 * قاعدة الأزرار (Yamen 2026-11-19): every button of a page carries its catalogue key as `data-feature`
 * (`<button data-feature="resources.add">`); a key the administrator hides for the caller, or the page it belongs to,
 * hides the button on every screen at once. The server refuses the route anyway.
 */
export function hiddenButtonsCss(access: FeatureAccess): string {
  const keys = [...access.hidden].filter((k) => /^[a-z_]+(\.[a-z_]+)*$/.test(k));
  if (keys.length === 0) return "";
  const rules = keys.map((k) => (k.includes(".") ? `[data-feature="${k}"]` : `[data-feature^="${pageOf(k)}."]`));
  return `${rules.join(",\n")} { display: none !important; }`;
}

export function HiddenButtons({ access }: { access: FeatureAccess }) {
  const css = hiddenButtonsCss(access);
  return css ? <style data-testid="hidden-buttons">{css}</style> : null;
}
