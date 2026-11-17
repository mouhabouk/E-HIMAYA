import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ScreensView } from "../components/ScreenManager";
import { ApiError } from "../lib/api";
import {
  DEFAULT_SETTINGS,
  isNight,
  named,
  TICKER_THEMES,
  tickerDirection,
  tickerDuration,
  TOKEN_KEY,
  type Board,
  type Screen,
  type ScreenItem,
} from "../lib/screens";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp, SCREEN_KINDS } from "../test/render";
import { ScreenPage, type DeviceClient } from "./ScreenPage";

// OS17: the large screen of a centre, paired by a code, read without an agent's sign-in.

const MANAGER = { ...OPERATOR_CLAIMS, realm_access: { roles: ["ops_manager"] } };

function board(over: Partial<Board> = {}): Board {
  return {
    screen: { id: "s-1", name: "قاعة صفاقس", content: "centre", settings: { ...DEFAULT_SETTINGS, pages: ["board"] } },
    now: "2026-11-17T13:50:00Z",
    centre: { id: "u-1", name: { ar: "مركز صفاقس المدينة", fr: "Centre Sfax Ville" }, lat: 34.74, lon: 10.76 },
    gouvernorat: { code: 61, name: { ar: "صفاقس", fr: "Sfax" } },
    states: { ready: 1, assigned: 1 },
    vehicles: [
      {
        id: "v-1",
        label: "AMB-1",
        code: null,
        kind: "ambulance",
        category: null,
        category_name: null,
        state: "assigned",
        step: "en_route",
        since: "2026-11-17T13:40:00Z",
        incident_id: "i-1",
        leader: "م. الطرابلسي",
        crew: 3,
        unit: null,
        host: null,
        guest: false,
        out_reason: null,
        position: null,
      },
    ],
    incidents: [],
    dispatch: [],
    duty: { availability: { on_duty: 12 }, teams: 2, crew: 6 },
    programme: [{ id: "p-1", activity: "drill", title: "تمرين إخلاء", starts_at: "09:00", ends_at: "11:00", place: null }],
    weather: null,
    basemap: null,
    pinned: [{ id: "n-1", kind: "pinned", text: "الطريق الحزامية مغلقة", since: "2026-11-17T08:00:00Z" }],
    ticker: [{ id: "t-1", kind: "handover", text: "تسليم المناوبة: صهريج في الصيانة", label: "تسليم المناوبة", tone: "teal", icon: "schedule" }],
    units: [],
    directives: [],
    regions: [],
    ...over,
  };
}

function client(over: Partial<DeviceClient> = {}): DeviceClient {
  return {
    pair: vi.fn(() => Promise.resolve({ id: "p-1", code: "K7Q-4M2", secret: "s", expires_at: "2026-11-17T14:00:00Z" })),
    pairingState: vi.fn(() => Promise.resolve({ status: "waiting" as const })),
    board: vi.fn(() => Promise.resolve(board())),
    ...over,
  };
}

afterEach(() => {
  localStorage.clear();
  vi.useRealTimers();
});

describe("screens (pure)", () => {
  it("moves the news bar so the start of a line comes in first, and reads a name in the screen's language", () => {
    expect(tickerDirection("ar")).toBe("ltr-in");
    expect(tickerDirection("fr")).toBe("rtl-in");
    expect(tickerDuration(10, "fast")).toBe(20);
    expect(tickerDuration(400, "slow")).toBeGreaterThan(tickerDuration(400, "fast"));
    expect(named({ ar: "صفاقس", fr: "Sfax" }, "en")).toBe("Sfax");
    expect(isNight("always", new Date())).toBe(true);
    expect(isNight("auto", new Date("2026-11-17T21:00:00Z"))).toBe(true);
    expect(isNight("auto", new Date("2026-11-17T11:00:00Z"))).toBe(false);
  });

  it("offers only legible colour pairs for the news bar (4.5:1 or more)", () => {
    const lum = (hex: string) => {
      const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
      const [r = 0, g = 0, b = 0] = c;
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    for (const { text, background } of Object.values(TICKER_THEMES)) {
      const hi = Math.max(lum(text), lum(background));
      const lo = Math.min(lum(text), lum(background));
      expect((hi + 0.05) / (lo + 0.05)).toBeGreaterThanOrEqual(4.5);
    }
  });
});

describe("ScreenPage (the television)", () => {
  it("shows the pairing code, then the board once the room paired it", async () => {
    let paired = false;
    const c = client({
      pairingState: vi.fn(() => Promise.resolve(paired ? { status: "paired" as const, token: "tok", name: "قاعة" } : { status: "waiting" as const })),
    });
    renderApp(<ScreenPage client={c} />);
    expect(await screen.findByText("K7Q-4M2")).toBeInTheDocument();
    paired = true;
    expect(await screen.findByText("AMB-1", {}, { timeout: 5000 })).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_KEY)).toBe("tok");
    expect(c.board).toHaveBeenCalledWith("tok", expect.anything());
    expect(screen.getByText("الطريق الحزامية مغلقة")).toBeInTheDocument();
    expect(screen.getAllByText("تسليم المناوبة: صهريج في الصيانة").length).toBeGreaterThan(0);
    expect(screen.getByText("تمرين إخلاء")).toBeInTheDocument();
  });

  it("forgets a revoked token and pairs again; says when the screens are stopped", async () => {
    localStorage.setItem(TOKEN_KEY, "old");
    const c = client({ board: vi.fn(() => Promise.reject(new ApiError(401, "screen_unpaired", "screen_unpaired"))) });
    const view = renderApp(<ScreenPage client={c} />);
    expect(await screen.findByText("K7Q-4M2")).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
    view.unmount();

    localStorage.setItem(TOKEN_KEY, "tok");
    const stopped = client({ board: vi.fn(() => Promise.reject(new ApiError(403, "screen_stopped", "screen_stopped"))) });
    renderApp(<ScreenPage client={stopped} />);
    expect(await screen.findByText("الشاشة موقوفة")).toBeInTheDocument();
  });

  it("lifts the banner of a vehicle sent out, once per order", async () => {
    localStorage.setItem(TOKEN_KEY, "tok");
    const out = board({
      dispatch: [{ id: "a-1", incident_id: "i-1", at: "2026-11-17T13:49:00Z", category: "fire", classification: null, delegation: { ar: "ساقية الزيت", fr: "Sakiet Ezzit" }, vehicles: ["FPT-2"] }],
    });
    renderApp(<ScreenPage client={client({ board: vi.fn(() => Promise.resolve(out)) })} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("FPT-2");
    expect(JSON.parse(localStorage.getItem("ehimaya.screen.dispatched") ?? "[]")).toEqual(["a-1"]);
  });
});

describe("ScreensView (the fleet's tab)", () => {
  const paired: Screen = {
    id: "s-1",
    name: "قاعة صفاقس",
    content: "centre",
    unit: { id: "u-1", name: { ar: "مركز صفاقس المدينة", fr: "Centre Sfax Ville" } },
    gouvernorat_code: 61,
    settings: DEFAULT_SETTINGS,
    paired: true,
    online: true,
    last_seen_at: "2026-11-17T13:49:00Z",
    device_label: "Android TV",
    paired_by_name: "سامي",
    created_at: "2026-11-17T10:00:00Z",
    version: 1,
  };

  it("lets the room change a screen's news bar colours and write a handover line, and a manager pair a screen", async () => {
    const api = fakeApi({
      screens: vi.fn(() => Promise.resolve([paired])),
      updateScreen: vi.fn(() => Promise.resolve(paired)),
      addScreenItem: vi.fn(() => Promise.resolve({} as never)),
      pairScreen: vi.fn(() => Promise.resolve(paired)),
      inventoryUnits: vi.fn(() => Promise.resolve({ items: [] })),
    });
    renderApp(<ScreensView gouvernorat={null} />, { api, auth: fakeAuth(MANAGER) });
    const row = (await screen.findByText("قاعة صفاقس")).closest("tr") as HTMLElement;
    expect(within(row).getByText("متصلة")).toBeInTheDocument();

    fireEvent.click(within(row).getByRole("button", { name: "الإعدادات" }));
    fireEvent.click(screen.getByRole("radio", { name: /أحمر/ }));
    fireEvent.click(screen.getByRole("radio", { name: "الفرنسية" }));
    fireEvent.click(screen.getByRole("button", { name: "حفظ" }));
    await waitFor(() =>
      expect(api.updateScreen).toHaveBeenCalledWith("s-1", {
        version: 1,
        name: "قاعة صفاقس",
        settings: { ...DEFAULT_SETTINGS, ticker_theme: "red", lang: "fr" },
      }),
    );

    fireEvent.click(await screen.findByRole("radio", { name: /تسليم المناوبة/ }));
    fireEvent.change(screen.getByLabelText("النص بالعربية"), { target: { value: "صهريج المركز في الصيانة إلى الغد" } });
    fireEvent.click(screen.getByRole("button", { name: "إضافة" }));
    await waitFor(() =>
      expect(api.addScreenItem).toHaveBeenCalledWith(expect.objectContaining({ kind: "handover", text: { ar: "صهريج المركز في الصيانة إلى الغد" } })),
    );

    expect(screen.getByRole("button", { name: "ربط شاشة" })).toBeInTheDocument();
  });

  it("does not offer pairing to an operator", async () => {
    renderApp(<ScreensView gouvernorat={null} />, { api: fakeApi({ screens: vi.fn(() => Promise.resolve([paired])) }) });
    await screen.findByText("قاعة صفاقس");
    expect(screen.queryByRole("button", { name: "ربط شاشة" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "سحب الربط" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "إدارة المحاور" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "الإعدادات" })).toBeInTheDocument();
  });

  it("writes a line under an axis, updates it after it was published, and lets a manager add an axis", async () => {
    const item: ScreenItem = {
      id: "it-1",
      kind: "leader_instruction",
      text: { ar: "تفقد المعدات قبل 18:00" },
      gouvernorat_code: 61,
      central: false,
      targets: null,
      unit: null,
      starts_at: "2026-11-17T12:00:00Z",
      ends_at: null,
      created_by_name: "سامي",
      created_at: "2026-11-17T12:00:00Z",
      updated_by_name: null,
      updated_at: null,
      version: 3,
    };
    const api = fakeApi({
      screens: vi.fn(() => Promise.resolve([paired])),
      screenItems: vi.fn(() => Promise.resolve([item])),
      updateScreenItem: vi.fn(() => Promise.resolve(item)),
      addScreenKind: vi.fn(() => Promise.resolve(SCREEN_KINDS[0] as never)),
      inventoryUnits: vi.fn(() => Promise.resolve({ items: [] })),
    });
    renderApp(<ScreensView gouvernorat={null} />, { api, auth: fakeAuth(MANAGER) });
    // The four axes Yamen named are offered, each with its colour and icon.
    for (const name of ["تنبيه", "تسليم المناوبة", "تعليمات رئيس الفرقة", "تعليمات المدير الجهوي"]) {
      expect(await screen.findByRole("radio", { name: new RegExp(name) })).toBeInTheDocument();
    }
    // «تحيين»: the line comes back into the form, under another axis and with a corrected text.
    fireEvent.click(await screen.findByRole("button", { name: "تحيين" }));
    expect(screen.getByLabelText("النص بالعربية")).toHaveValue("تفقد المعدات قبل 18:00");
    expect(screen.getByRole("radio", { name: /تعليمات رئيس الفرقة/ })).toBeChecked();
    fireEvent.click(screen.getByRole("radio", { name: /تعليمات المدير الجهوي/ }));
    fireEvent.change(screen.getByLabelText("النص بالعربية"), { target: { value: "تفقد المعدات قبل 17:00" } });
    fireEvent.click(screen.getByRole("button", { name: "حفظ التحيين" }));
    await waitFor(() =>
      expect(api.updateScreenItem).toHaveBeenCalledWith("it-1", { version: 3, kind: "director_instruction", text: { ar: "تفقد المعدات قبل 17:00" }, ends_at: null }),
    );

    // «إدارة المحاور»: a new axis with its colour and icon.
    fireEvent.click(screen.getByRole("button", { name: "إدارة المحاور" }));
    fireEvent.change(screen.getByLabelText("اسم المحور بالعربية"), { target: { value: "حالة الطرقات" } });
    fireEvent.click(screen.getByRole("radio", { name: "كهرماني" }));
    fireEvent.click(screen.getByRole("radio", { name: "خريطة" }));
    fireEvent.click(screen.getByRole("button", { name: "إضافة محور" }));
    await waitFor(() =>
      expect(api.addScreenKind).toHaveBeenCalledWith({ name: { ar: "حالة الطرقات" }, place: "ticker", tone: "amber", icon: "map" }),
    );
  });

  it("lets the central room send a directive to chosen gouvernorats, which a gouvernorat reads but cannot change", async () => {
    const CENTRAL = { sub: "u-9", name: "Central", realm_access: { roles: ["ops_manager"] }, scope_level: "national" };
    const api = fakeApi({
      screens: vi.fn(() => Promise.resolve([])),
      addScreenItem: vi.fn(() => Promise.resolve({} as never)),
    });
    renderApp(<ScreensView gouvernorat={null} />, { api, auth: fakeAuth(CENTRAL) });
    expect(await screen.findByRole("radio", { name: /توجيهات قيادية من القاعة المركزية/ })).toBeChecked();
    // A gouvernorat's own axes are not offered to the central room's lines; the national ones are.
    expect(screen.queryByRole("radio", { name: /معطى مهم/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio", { name: "ولايات مختارة" }));
    fireEvent.click(await screen.findByRole("checkbox", { name: "صفاقس" }));
    fireEvent.change(screen.getByLabelText("النص بالعربية"), { target: { value: "رفع درجة التأهب" } });
    fireEvent.click(screen.getByRole("button", { name: "إضافة" }));
    await waitFor(() =>
      expect(api.addScreenItem).toHaveBeenCalledWith(expect.objectContaining({ kind: "central_directive", targets: [61], unit_id: null })),
    );
  });

  it("shows a gouvernorat the central room's line without the buttons to change it", async () => {
    const sent: ScreenItem = {
      id: "c-1",
      kind: "central_directive",
      text: { ar: "تعليمات من القاعة المركزية للجميع" },
      gouvernorat_code: null,
      central: true,
      targets: null,
      unit: null,
      starts_at: "2026-11-17T12:00:00Z",
      ends_at: null,
      created_by_name: "القاعة المركزية",
      created_at: "2026-11-17T12:00:00Z",
      updated_by_name: null,
      updated_at: null,
      version: 1,
    };
    renderApp(<ScreensView gouvernorat={null} />, { api: fakeApi({ screens: vi.fn(() => Promise.resolve([])), screenItems: vi.fn(() => Promise.resolve([sent])) }) });
    const line = (await screen.findByText("تعليمات من القاعة المركزية للجميع")).closest("li") as HTMLElement;
    expect(within(line).getByText(/من القاعة المركزية ·/)).toBeInTheDocument();
    expect(within(line).queryByRole("button", { name: "تحيين" })).not.toBeInTheDocument();
    // The urgent axis is not offered to a gouvernorat.
    expect(screen.queryByRole("radio", { name: /توجيهات قيادية/ })).not.toBeInTheDocument();
  });
});

describe("ScreenBoard (the central room's directives)", () => {
  it("lays the directive across the board and leads the bar with it", async () => {
    localStorage.setItem(TOKEN_KEY, "tok");
    const line = { id: "d-1", kind: "central_directive", text: "رفع درجة التأهب", label: "توجيهات قيادية من القاعة المركزية", tone: "red" as const, icon: "crisisAlert" as const, urgent: true, central: true };
    const b = board({ directives: [line], ticker: [line] });
    renderApp(<ScreenPage client={client({ board: vi.fn(() => Promise.resolve(b)) })} />);
    const band = await screen.findByRole("alert");
    expect(band).toHaveTextContent("رفع درجة التأهب");
    expect(band).toHaveTextContent("توجيهات قيادية من القاعة المركزية");
  });
});
