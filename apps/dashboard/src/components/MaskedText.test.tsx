import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { fakeApi, renderApp } from "../test/render";
import { MaskedText, maskedParts, type Masks } from "./MaskedText";

describe("maskedParts", () => {
  it("hides and flags exactly the given ranges", () => {
    expect(
      maskedParts("يا كلب زبي، نذبحك", [
        [0, 6, "hide"],
        [7, 10, "hide"],
        [12, 17, "flag"],
      ]),
    ).toEqual([
      { text: "يا كلب", kind: "hide", start: 0 },
      { text: " ", kind: "shown", start: 6 },
      { text: "زبي", kind: "hide", start: 7 },
      { text: "، ", kind: "shown", start: 10 },
      { text: "نذبحك", kind: "flag", start: 12 },
    ]);
  });

  it("counts UTF-16 units, as the API does", () => {
    expect(maskedParts("😀 fuck", [[3, 7, "hide"]])).toEqual([
      { text: "😀 ", kind: "shown", start: 0 },
      { text: "fuck", kind: "hide", start: 3 },
    ]);
  });

  it("shows the text as is without masks and ignores ranges that do not fit", () => {
    expect(maskedParts("feu", undefined)).toEqual([
      { text: "feu", kind: "shown", start: 0 },
    ]);
    expect(
      maskedParts("feu", [
        [2, 9, "hide"],
        [1, 1, "flag"],
      ]),
    ).toEqual([{ text: "feu", kind: "shown", start: 0 }]);
  });
});

describe("MaskedText (Yamen 2026-12-05)", () => {
  // "يا كلب، قال لي باش نقتلك": the API sends the words shaded.
  const TEXT = "••••••، قال لي •••••••••";
  const MASKS: Masks = [
    [0, 6, "hide"],
    [15, 24, "flag"],
  ];
  const source = { reportId: "r-1", field: "text" as const };

  it("shades both kinds and reads nothing without the grant", async () => {
    const api = fakeApi({
      myFeatures: vi.fn(() =>
        Promise.resolve({ granted: [], hidden: [], lent: {} }),
      ),
    });
    renderApp(
      <p>{<MaskedText text={TEXT} masks={MASKS} source={source} />}</p>,
      { api, lang: "ar" },
    );
    await waitFor(() => expect(api.myFeatures).toHaveBeenCalled());
    expect(screen.getAllByRole("img")).toHaveLength(2);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(document.querySelector(".shaded-word--hide")).not.toBeNull();
    expect(document.querySelector(".shaded-word--flag")).not.toBeNull();
  });

  it("reveals one word at a time to a granted reader, and shades it again on a click elsewhere", async () => {
    const revealWord = vi.fn((_: string, body: { start: number }) =>
      Promise.resolve(
        body.start === 0
          ? { word: "يا كلب", kind: "hide" as const }
          : { word: "باش نقتلك", kind: "flag" as const },
      ),
    );
    const api = fakeApi({
      myFeatures: vi.fn(() =>
        Promise.resolve({
          granted: ["reports.reveal_word"],
          hidden: [],
          lent: {},
        }),
      ),
      revealWord,
    });
    renderApp(
      <div>
        <p>
          <MaskedText text={TEXT} masks={MASKS} source={source} />
        </p>
        <span>elsewhere</span>
      </div>,
      { api, lang: "ar" },
    );
    const buttons = await screen.findAllByRole("button");
    const [first, second] = [
      buttons[0] as HTMLElement,
      buttons[1] as HTMLElement,
    ];
    fireEvent.click(first);
    expect(await screen.findByText("يا كلب")).toBeInTheDocument();
    fireEvent.click(second);
    expect(await screen.findByText("باش نقتلك")).toBeInTheDocument();
    expect(screen.queryByText("يا كلب")).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("elsewhere"));
    await waitFor(() =>
      expect(screen.queryByText("باش نقتلك")).not.toBeInTheDocument(),
    );
    expect(revealWord).toHaveBeenCalledWith("r-1", {
      field: "text",
      media_id: null,
      start: 15,
    });
  });

  it("prints the clear text only when the page passes it", () => {
    const clear = "يا كلب، قال لي باش نقتلك";
    renderApp(<p>{<MaskedText text={TEXT} masks={MASKS} clear={clear} />}</p>, {
      api: fakeApi({}),
      lang: "ar",
    });
    expect(
      [...document.querySelectorAll(".shaded-word__print")].map(
        (e) => e.textContent,
      ),
    ).toEqual(["يا كلب", "باش نقتلك"]);
  });
});
