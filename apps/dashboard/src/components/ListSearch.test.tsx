import { describe, expect, it } from "vitest";
import { matches } from "./ListSearch";

describe("matches", () => {
  it("keeps everything for an empty search", () => {
    expect(matches("", "a")).toBe(true);
    expect(matches("  ")).toBe(true);
  });

  it("needs every word, in any field, without case or accents", () => {
    expect(matches("sfax PUMP", "Pompe Sfax", "pump 2")).toBe(true);
    expect(matches("sfax gabes", "Sfax")).toBe(false);
    expect(matches("ecole", "École")).toBe(true);
  });

  it("ignores Arabic diacritics and empty values", () => {
    expect(matches("صفاقس", "صَفَاقِس", null, undefined)).toBe(true);
    expect(matches("12", 125)).toBe(true);
  });
});
