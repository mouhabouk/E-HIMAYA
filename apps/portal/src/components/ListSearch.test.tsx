// covers: قاعدة الأزرار (Yamen 2026-11-19): the portal's search box, held by the page's `.search` key.
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderApp } from "../test/render";
import { ListSearch, matches } from "./ListSearch";

describe("ListSearch", () => {
  it("carries its catalogue key and its label", () => {
    renderApp(<ListSearch feature="portal_team.search" value="" onChange={() => undefined} />, { lang: "ar" });
    expect(screen.getByLabelText("بحث").closest("[data-feature]")).toHaveAttribute("data-feature", "portal_team.search");
  });

  it("matches every word, case and accents aside", () => {
    expect(matches("", "x")).toBe(true);
    expect(matches("sami SALAH", "Sami Ben Salah", null)).toBe(true);
    expect(matches("securite", "Équipe de sécurité")).toBe(true);
    expect(matches("sami extincteur", "Sami Ben Salah")).toBe(false);
  });
});
