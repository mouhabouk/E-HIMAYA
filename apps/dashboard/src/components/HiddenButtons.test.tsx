import { describe, expect, it } from "vitest";
import { hiddenButtonsCss } from "./HiddenButtons";

const access = (hidden: string[]) => ({ granted: new Set<string>(), hidden: new Set(hidden), lent: {} });

describe("hiddenButtonsCss", () => {
  it("hides the buttons of a hidden key, and every button of a hidden page", () => {
    const css = hiddenButtonsCss(access(["resources.add", "fleet"]));
    expect(css).toContain('[data-feature="resources.add"]');
    expect(css).toContain('[data-feature^="fleet."]');
    expect(css).toContain("display: none !important");
  });

  it("writes nothing when nothing is hidden, and never a key that is not a catalogue key", () => {
    expect(hiddenButtonsCss(access([]))).toBe("");
    expect(hiddenButtonsCss(access(['x"] body { color: red']))).toBe("");
  });
});
