// covers: قاعدة الأزرار (Yamen 2026-11-19): a button of the portal whose catalogue key the system administrator
// withholds leaves every section (data-feature), as on the dashboard.
import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderApp } from "../test/render";
import { HiddenButtons, hiddenButtonsCss } from "./HiddenButtons";

describe("HiddenButtons", () => {
  it("writes one rule for the withheld buttons, never for a whole page or an odd key", () => {
    expect(hiddenButtonsCss([])).toBe("");
    expect(hiddenButtonsCss(["portal_team", "portal_team.add", 'x"]{}'])).toBe('[data-feature="portal_team.add"] { display: none !important; }');
  });

  it("hides the buttons the administrator withholds", async () => {
    renderApp(<HiddenButtons />, {
      routes: { "GET /api/v1/app/features": { body: { hidden: ["portal_team.add", "portal_team.delete"], announcement: null } } },
    });
    await waitFor(() => expect(screen.getByTestId("hidden-buttons")).toHaveTextContent('[data-feature="portal_team.delete"]'));
  });
});
