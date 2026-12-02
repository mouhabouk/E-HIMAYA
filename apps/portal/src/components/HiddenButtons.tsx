import { useAdminFeatures } from "../lib/hooks";

/**
 * قاعدة الأزرار (Yamen 2026-11-19): every button of a portal page carries its catalogue key as `data-feature`
 * (`<button data-feature="portal_team.add">`); a key the system administrator withholds hides the button on every
 * section at once, as on the dashboard. The server refuses the route anyway.
 */
export function hiddenButtonsCss(hidden: readonly string[]): string {
  const keys = hidden.filter((k) => /^[a-z_]+\.[a-z_]+$/.test(k));
  if (keys.length === 0) return "";
  return `${keys.map((k) => `[data-feature="${k}"]`).join(",\n")} { display: none !important; }`;
}

export function HiddenButtons() {
  const css = hiddenButtonsCss(useAdminFeatures().data?.hidden ?? []);
  return css ? <style data-testid="hidden-buttons">{css}</style> : null;
}
