// covers: idle timeout of the staff sessions (Yamen 2026-12-07): the warning, «stay signed in» and the sign-out.
import { act, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { IdleLogout, idleState, LAST_ACTIVITY_KEY } from "./IdleLogout";

describe("idleState", () => {
  it("warns in the last minute and expires at the timeout", () => {
    expect(idleState(0, 20)).toEqual({ kind: "active" });
    expect(idleState(19 * 60_000 - 1, 20)).toEqual({ kind: "active" });
    expect(idleState(19 * 60_000, 20)).toEqual({ kind: "warning", remainingS: 60 });
    expect(idleState(20 * 60_000 - 500, 20)).toEqual({ kind: "warning", remainingS: 1 });
    expect(idleState(20 * 60_000, 20)).toEqual({ kind: "expired" });
    // A short timeout warns for a quarter of it at most.
    expect(idleState(90_000, 2)).toEqual({ kind: "warning", remainingS: 30 });
  });
});

describe("IdleLogout", () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    window.localStorage.removeItem(LAST_ACTIVITY_KEY);
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  async function setup() {
    const signOut = vi.fn(() => Promise.resolve());
    const auth = { ...fakeAuth(OPERATOR_CLAIMS), signOut };
    const api = fakeApi({
      myFeatures: vi.fn(() => Promise.resolve({ granted: [], hidden: [], lent: {}, idle_minutes: 2 })),
    });
    renderApp(<IdleLogout />, { api, auth, lang: "en" });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10);
    });
    return signOut;
  }

  it("signs out after the administrator's minutes without activity", async () => {
    const signOut = await setup();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(91_000);
    });
    expect(screen.getByRole("alertdialog")).toHaveTextContent("No activity for a while");
    expect(signOut).not.toHaveBeenCalled();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(30_000);
    });
    expect(signOut).toHaveBeenCalledTimes(1);
  });

  it("«stay signed in» starts the count again", async () => {
    const signOut = await setup();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(91_000);
    });
    fireEvent.click(screen.getByRole("button", { name: "Stay signed in" }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(signOut).not.toHaveBeenCalled();
  });
});
