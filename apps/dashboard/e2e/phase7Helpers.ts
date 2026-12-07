/**
 * Shared set-up of the phase 7 browser tests (weather layer, softphone): a signed-in staff session, the map style,
 * the live feed and a JSON helper. Every request leaving the *.e2e.test hosts is aborted and recorded.
 */
import type { Page, Route, WebSocketRoute } from "@playwright/test";
import { E2E_ENV } from "../playwright.config";
import { BASEMAP } from "../src/test/basemapData";
import { SIM_CALL_CARDS } from "../src/test/callCardsData";

export const API = E2E_ENV.VITE_API_BASE_URL;

/** A 1×1 transparent PNG. */
const BLANK_TILE = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);

// ┏━━ SIMULATION ━━ signed-in staff session (unsigned JWT, national scope, roles given by the test)
// ┃ PRODUCTION: Keycloak (realm ehimaya-staff) issues a signed token after Authorization Code + PKCE and MFA; the
// ┃ API verifies it. To run against a real stack, remove this and sign in through the Keycloak login page first.
// ┗━━━━━━━━━━━━━━━━
export async function signIn(
  page: Page,
  roles: string[],
  name = "Sami Operator",
  /** Claims replacing the defaults, e.g. a regional room: `{ scope_level: "regional", gouvernorat_code: 21 }`. */
  claims: Record<string, unknown> = {},
): Promise<void> {
  const b64url = (value: object) =>
    Buffer.from(JSON.stringify(value)).toString("base64url");
  const now = Math.floor(Date.now() / 1000);
  const token = `${b64url({ alg: "none", typ: "JWT" })}.${b64url({
    iss: E2E_ENV.VITE_OIDC_ISSUER,
    sub: "e2e-staff",
    name,
    exp: now + 3600,
    iat: now,
    realm_access: { roles },
    scope_level: "national",
    ...claims,
  })}.`;
  const key = `oidc.user:${E2E_ENV.VITE_OIDC_ISSUER}:${E2E_ENV.VITE_OIDC_CLIENT_ID}`;
  const user = JSON.stringify({
    access_token: token,
    token_type: "Bearer",
    scope: "openid profile",
    profile: {
      sub: "e2e-staff",
      iss: E2E_ENV.VITE_OIDC_ISSUER,
      aud: E2E_ENV.VITE_OIDC_CLIENT_ID,
      exp: 0,
      iat: 0,
    },
    expires_at: now + 3600,
  });
  await page.addInitScript(
    ([storageKey, value]) => {
      window.sessionStorage.setItem(storageKey, value);
      window.localStorage.setItem("ehimaya.lang", "fr");
    },
    [key, user] as const,
  );
}

export const json = (route: Route, body: unknown, status = 200) =>
  route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify(body),
  });

export interface BaseMock {
  unexpected: string[];
  live: WebSocketRoute | null;
}

/**
 * Map style (one plain background layer), live feed (answers "ready") and the network fence. `extraHosts` lists
 * further mocked hosts (e.g. the SIP WebSocket).
 */
export async function baseMock(page: Page): Promise<BaseMock> {
  const m: BaseMock = { unexpected: [], live: null };
  await page.route(
    (url) =>
      url.hostname !== "localhost" && !url.hostname.endsWith(".e2e.test"),
    (route) => {
      m.unexpected.push(route.request().url());
      return route.abort();
    },
  );
  // The open satellite and label tiles of the map background (phase R): a blank tile, so a test that picks the
  // satellite background draws it without leaving the fence.
  const tileHosts = new Set(
    [...BASEMAP.satellite.tiles, ...BASEMAP.labels.tiles].map((u) => new URL(u).hostname),
  );
  await page.route(
    (url) => tileHosts.has(url.hostname),
    (route) => route.fulfill({ status: 200, contentType: "image/png", body: BLANK_TILE }),
  );
  await page.route(E2E_ENV.VITE_MAP_STYLE_URL, (route) =>
    json(route, {
      version: 8,
      sources: {},
      layers: [
        {
          id: "background",
          type: "background",
          paint: { "background-color": "#e8eef2" },
        },
      ],
    }),
  );
  await page.routeWebSocket(
    `${API.replace("http", "ws")}/api/v1/staff/live`,
    (ws) => {
      m.live = ws;
      ws.onMessage((raw) => {
        const msg = JSON.parse(String(raw)) as { type?: string };
        if (msg.type === "auth") ws.send(JSON.stringify({ type: "ready" }));
      });
    },
  );
  return m;
}

/** OS20: an incident's file asks for its level and bodies informed; no level set, nobody informed. */
export function liaisonAnswer(method: string, pathname: string, route: Route): Promise<void> | null {
  if (method !== "GET" || !pathname.startsWith("/api/v1/staff/liaison/")) return null;
  const incident = /^\/api\/v1\/staff\/liaison\/incidents\/([^/]+)$/.exec(pathname);
  if (incident) {
    return json(route, { incident_id: incident[1], gouvernorat_code: null, level: null, parties: [], suggestions: [] });
  }
  return json(route, []);
}

/** Reference answers every screen asks for. */
export function commonAnswer(
  method: string,
  pathname: string,
  route: Route,
): Promise<void> | null {
  // Data sync (SY1): the fallback poll while the live channel is down; nothing changed.
  if (method === "GET" && pathname === "/api/v1/staff/sync/changes")
    return json(route, {
      cursor: "0.0",
      items: [],
      rule: { surface: "dashboard", mode: "live", every_s: 20, on: true, pulse: true, resurvey_days: 30 },
      reset: false,
    });
  // Environment strip (backlog G3): production-like, no strip.
  if (method === "GET" && pathname === "/api/v1/app/environment") return json(route, { banner: null });
  // Grafana frames (GRAF): no Grafana on the test stack, so the frames say it is off.
  if (method === "GET" && /^\/api\/v1\/staff\/monitoring\/(technical|command|room)$/.test(pathname))
    return json(route, { url: null, boards: [] });
  // The «Strategies» menu group (phase S): no item added by the system administrator.
  if (method === "GET" && pathname === "/api/v1/staff/strategies")
    return json(route, { items: [], can_manage: false });
  if (method === "GET" && pathname === "/api/v1/geo/gouvernorats") {
    return json(route, [
      {
        code: 11,
        iso_code: "TN-11",
        name: "تونس",
        name_ar: "تونس",
        name_fr: "Tunis",
        delegation_count: 21,
      },
      {
        code: 61,
        iso_code: "TN-61",
        name: "صفاقس",
        name_ar: "صفاقس",
        name_fr: "Sfax",
        delegation_count: 16,
      },
    ]);
  }
  // The guided call-taking cards (OS2): the nine simulated cards of migration 0100.
  if (method === "GET" && pathname === "/api/v1/staff/call-cards")
    return json(route, { cards: SIM_CALL_CARDS });
  // The weather alert thresholds (a list, not a page): the generic `{ items: [] }` answer made the rules card of
  // /weather/suggestions throw (`rules.some is not a function`) and blank the page whenever it arrived first.
  if (method === "GET" && pathname === "/api/v1/staff/weather/rules") return json(route, []);
  // The life of a report (OS25): every report just received, no unit sent yet, no body informed.
  if (method === "GET" && pathname === "/api/v1/staff/life/incidents") return json(route, []);
  const life = /^\/api\/v1\/staff\/life\/incidents\/([^/]+)$/.exec(pathname);
  if (method === "GET" && life) {
    const at = new Date(Date.now() - 60_000).toISOString();
    return json(route, {
      incident_id: life[1],
      status: "open",
      stage: "received",
      closed: false,
      steps: [
        { key: "received", state: "done", at },
        { key: "dispatched", state: "current", since: at, late_after_min: 3 },
        ...["en_route", "on_scene", "controlled", "closed"].map((key) => ({ key, state: "todo" })),
      ],
      units: [],
      partners: [],
    });
  }
  // OS5: no kind singled out in the main menu, no hospital capacity layer, the kinds as shipped.
  if (method === "GET" && pathname === "/api/v1/staff/org-kinds/menu") return json(route, []);
  if (method === "GET" && pathname === "/api/v1/staff/hospital-capacity/map") return json(route, []);
  if (method === "GET" && pathname === "/api/v1/staff/features/org-kinds")
    return json(route, { shown: true, kinds: [] });
  // Saved places of the room (phase M): none.
  if (method === "GET" && pathname === "/api/v1/staff/places") return json(route, []);
  if (method === "GET" && pathname === "/api/v1/staff/levels")
    return json(route, []);
  if (method === "GET" && pathname === "/api/v1/staff/streams")
    return json(route, { items: [], next_cursor: null });
  // What the system administrator grants and hides (phase L4 §8): nothing here.
  if (method === "GET" && pathname === "/api/v1/staff/features/mine")
    return json(route, { granted: [], hidden: [], lent: {} });
  // The decision window (phase L4b): the menu asks whether a delegation opens it; none here.
  if (method === "GET" && pathname === "/api/v1/staff/window/access")
    return json(route, { full: false, delegated: false, may_delegate: false, keeps_dictionary: false, delegations: [] });
  // Active break-glass grants of the signed-in user (banner in the layout, phase 9).
  // National settings (priority bands, phase 9); an empty list keeps the built-in defaults.
  if (method === "GET" && pathname === "/api/v1/staff/settings")
    return json(route, { items: [] });
  // Map data layers (phase B1): none, so the map shows only its built-in layers.
  if (method === "GET" && pathname === "/api/v1/staff/layers") {
    return json(route, {
      items: [],
      can_manage: false,
      icons: [],
      palette: [],
      limits: { file_bytes: 10485760, rows: 50000 },
    });
  }
  // Map data layers (phase B1): none, so the map shows only its built-in layers.
  if (method === "GET" && pathname === "/api/v1/staff/layers") {
    return json(route, { items: [], can_manage: false, icons: [], palette: [], limits: { file_bytes: 10485760, rows: 50000 } });
  }
  // Map background (phase R): the open satellite source, read by the background switch of the map.
  if (method === "GET" && pathname === "/api/v1/staff/basemap") return json(route, BASEMAP);
  if (method === "GET" && pathname === "/api/v1/staff/break-glass")
    return json(route, { items: [], next_cursor: null });
  return null;
}
