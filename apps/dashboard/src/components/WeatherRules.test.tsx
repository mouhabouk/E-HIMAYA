// covers: قاعدة الأزرار (Yamen 2026-11-19): the weather alert thresholds are edited on the suggestions page they feed,
// behind the `weather.rules` key; a room edits its gouvernorat's own rules and may return to the national ones.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { WeatherRule } from "../lib/weatherRules";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { WeatherRulesCard } from "./WeatherRules";

const rule = (metric: WeatherRule["metric"], threshold: number, code: number | null = null): WeatherRule => ({
  id: Math.round(threshold * 10) + (code ?? 0),
  gouvernorat_code: code,
  metric,
  threshold,
  severity: "high",
  enabled: true,
  updated_by: null,
  updated_at: "2026-11-19T08:00:00Z",
});
const NATIONAL = [rule("fire_danger", 3), rule("wind_gust", 80), rule("rain_24h", 50), rule("rain_1h", 20)];
const claims = (roles: string[], gouvernorat?: string) => ({
  sub: `u-${roles[0]}`,
  name: "Test",
  realm_access: { roles },
  ...(gouvernorat ? { gouvernorat_code: gouvernorat } : { scope_level: "national" }),
});

describe("WeatherRulesCard", () => {
  it("shows the rules in force and lets a room give its gouvernorat its own", async () => {
    const api = fakeApi({
      weatherRules: vi.fn(() => Promise.resolve(NATIONAL)),
      setWeatherRules: vi.fn(() => Promise.resolve(NATIONAL)),
    });
    renderApp(<WeatherRulesCard />, { api, auth: fakeAuth(claims(["ops_manager"], "32")), lang: "ar" });
    const card = await screen.findByRole("region", { name: "قواعد الطقس" });
    expect(card).toHaveTextContent("تتبع القواعد الوطنية");
    expect(within(card).getByRole("row", { name: /خطر الحرائق/ })).toHaveTextContent("مرتفع جدا");
    const edit = within(card).getByRole("button", { name: "تعديل" });
    expect(edit).toHaveAttribute("data-feature", "weather.rules");
    fireEvent.click(edit);
    fireEvent.change(within(card).getAllByRole("spinbutton", { name: "العتبة" })[0] as HTMLElement, {
      target: { value: "90" },
    });
    fireEvent.click(within(card).getByRole("button", { name: "حفظ القواعد" }));
    await waitFor(() => expect(api.setWeatherRules).toHaveBeenCalled());
    const [body] = vi.mocked(api.setWeatherRules).mock.calls[0] ?? [];
    expect(body?.gouvernorat_code).toBe(32);
    expect(body?.rules.find((r) => r.metric === "wind_gust")?.threshold).toBe(90);
  });

  it("is read-only without the key's role", async () => {
    const api = fakeApi({ weatherRules: vi.fn(() => Promise.resolve(NATIONAL)) });
    renderApp(<WeatherRulesCard />, { api, auth: fakeAuth(claims(["operator"], "32")), lang: "ar" });
    const card = await screen.findByRole("region", { name: "قواعد الطقس" });
    expect(within(card).queryByRole("button", { name: "تعديل" })).not.toBeInTheDocument();
  });
});
