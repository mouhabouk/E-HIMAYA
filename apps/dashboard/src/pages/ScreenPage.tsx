// covers: OS17 (docs/phase-os17/design-os17.md, Yamen 2026-11-17): the television of a centre or of the operations
// room. No agent signs in here: the screen shows a short code, the room pairs it from the fleet's tab «شاشات العرض»,
// and the television keeps a token of its own. It reads its board every 15 seconds, turns its pages, darkens at night
// and lifts the banner of a vehicle sent out, once per order.
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ScreenBoard } from "../components/ScreenBoard";
import { config } from "../config";
import { useServices } from "../context/services";
import { playAlertTone } from "../lib/alertSound";
import { ApiError } from "../lib/api";
import {
  deviceClient,
  isNight,
  readStored,
  SHOWN_KEY,
  store,
  TOKEN_KEY,
  type Board,
  type BoardDispatch,
  type Pairing,
} from "../lib/screens";

export type DeviceClient = ReturnType<typeof deviceClient>;

const BOARD_EVERY_MS = 15_000;
const PAIRING_EVERY_MS = 3_000;
const STOPPED_EVERY_MS = 60_000;
const BANNER_MS = 45_000;
const SHOWN_MAX = 60;

type Phase = "pairing" | "board" | "stopped";

function shownIds(): string[] {
  try {
    const raw = readStored(SHOWN_KEY);
    const ids: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(ids) ? ids.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

function code(e: unknown): string | null {
  return e instanceof ApiError ? e.code : null;
}

/** Pairing: a code on the screen, then the token the television keeps. */
function PairingView({ client, onPaired, onStopped }: { client: DeviceClient; onPaired: (token: string) => void; onStopped: () => void }) {
  const { t } = useTranslation();
  const [pairing, setPairing] = useState<Pairing | null>(null);
  const [failed, setFailed] = useState(false);
  const [round, setRound] = useState(0);
  useEffect(() => {
    const ctl = new AbortController();
    client
      .pair()
      .then((p) => {
        if (ctl.signal.aborted) return;
        setFailed(false);
        setPairing(p);
      })
      .catch((e: unknown) => {
        if (ctl.signal.aborted) return;
        if (code(e) === "screen_stopped") onStopped();
        else setFailed(true);
      });
    return () => ctl.abort();
  }, [client, round, onStopped]);
  useEffect(() => {
    if (failed) {
      const retry = window.setTimeout(() => {
        setFailed(false);
        setRound((r) => r + 1);
      }, PAIRING_EVERY_MS * 5);
      return () => window.clearTimeout(retry);
    }
    if (!pairing) return;
    const ctl = new AbortController();
    const tick = window.setInterval(() => {
      client
        .pairingState(pairing, ctl.signal)
        .then((s) => {
          if (s.status === "paired") onPaired(s.token);
          else if (s.status === "expired") {
            setPairing(null);
            setRound((r) => r + 1);
          }
        })
        .catch(() => undefined);
    }, PAIRING_EVERY_MS);
    return () => {
      ctl.abort();
      window.clearInterval(tick);
    };
  }, [client, pairing, failed, onPaired]);
  return (
    <main className="sb-pair" dir="rtl" lang="ar">
      <img src="/brand/logo.png" alt="" width="120" height="120" />
      <h1>{t("screens.pair.title")}</h1>
      {pairing ? (
        <>
          <p>{t("screens.pair.how")}</p>
          <output className="sb-pair__code sb-num" dir="ltr" aria-live="polite">
            {pairing.code}
          </output>
          <p className="sb-muted">{t("screens.pair.expires")}</p>
        </>
      ) : (
        <p className="sb-muted">{t(failed ? "screens.pair.unreachable" : "screens.pair.loading")}</p>
      )}
    </main>
  );
}

function Stopped() {
  const { t } = useTranslation();
  return (
    <main className="sb-pair" dir="rtl" lang="ar">
      <img src="/brand/logo.png" alt="" width="120" height="120" />
      <h1>{t("screens.stopped.title")}</h1>
      <p className="sb-muted">{t("screens.stopped.sub")}</p>
    </main>
  );
}

export function ScreenPage({ client: given }: { client?: DeviceClient }) {
  const { t, i18n } = useTranslation();
  const { mapStyleUrl } = useServices();
  const client = useMemo(() => given ?? deviceClient(config.apiBaseUrl), [given]);
  const [token, setToken] = useState<string | null>(() => readStored(TOKEN_KEY));
  const [phase, setPhase] = useState<Phase>(() => (readStored(TOKEN_KEY) ? "board" : "pairing"));
  const [board, setBoard] = useState<Board | null>(null);
  const [offline, setOffline] = useState(false);
  const [page, setPage] = useState(0);
  const [banner, setBanner] = useState<BoardDispatch | null>(null);
  const queue = useRef<BoardDispatch[]>([]);

  const onPaired = useMemo(
    () => (value: string) => {
      store(TOKEN_KEY, value);
      setToken(value);
      setPhase("board");
    },
    [],
  );
  const onStopped = useMemo(() => () => setPhase("stopped"), []);

  // The board, every 15 seconds; once a minute while the screens are stopped, to come back by themselves.
  useEffect(() => {
    if (!token || phase === "pairing") return;
    const ctl = new AbortController();
    const load = () =>
      client
        .board(token, ctl.signal)
        .then((b) => {
          setBoard(b);
          setOffline(false);
          setPhase("board");
        })
        .catch((e: unknown) => {
          if (ctl.signal.aborted) return;
          const c = code(e);
          if (c === "screen_unpaired") {
            store(TOKEN_KEY, null);
            setToken(null);
            setBoard(null);
            setPhase("pairing");
          } else if (c === "screen_stopped") setPhase("stopped");
          else setOffline(true);
        });
    void load();
    const every = window.setInterval(load, phase === "stopped" ? STOPPED_EVERY_MS : BOARD_EVERY_MS);
    return () => {
      ctl.abort();
      window.clearInterval(every);
    };
  }, [client, token, phase]);

  const settings = board?.screen.settings;
  const pages = settings?.pages.length ? settings.pages : (["board"] as const);

  // The language the room chose for this screen.
  useEffect(() => {
    if (settings && i18n.language !== settings.lang) void i18n.changeLanguage(settings.lang);
  }, [settings, i18n]);

  // The pages turn.
  useEffect(() => {
    if (!settings || pages.length < 2) return;
    const turn = window.setInterval(() => setPage((p) => (p + 1) % pages.length), settings.seconds * 1000);
    return () => window.clearInterval(turn);
  }, [settings, pages.length]);

  // A vehicle sent out: its banner, once per order, with the tone when the room allowed sound.
  useEffect(() => {
    if (!board || !settings?.dispatch) return;
    const seen = shownIds();
    const fresh = board.dispatch.filter((d) => !seen.includes(d.id) && !queue.current.some((q) => q.id === d.id));
    if (fresh.length === 0) return;
    store(SHOWN_KEY, JSON.stringify([...seen, ...fresh.map((d) => d.id)].slice(-SHOWN_MAX)));
    queue.current.push(...fresh);
    if (!banner) setBanner(queue.current.shift() ?? null);
  }, [board, settings?.dispatch, banner]);
  useEffect(() => {
    if (!banner) return;
    if (settings?.sound) playAlertTone();
    const end = window.setTimeout(() => setBanner(queue.current.shift() ?? null), BANNER_MS);
    return () => window.clearTimeout(end);
  }, [banner, settings?.sound]);

  if (phase === "stopped") return <Stopped />;
  if (phase === "pairing" || !token) return <PairingView client={client} onPaired={onPaired} onStopped={onStopped} />;
  if (!board || !settings) return <main className="sb-pair"><p className="sb-muted">{t("screens.pair.loading")}</p></main>;
  const current = pages[page % pages.length] ?? "board";
  return (
    <>
      <ScreenBoard board={board} page={current} styleUrl={mapStyleUrl} night={isNight(settings.night, new Date())} dispatch={banner} />
      {offline && (
        <p className="sb-offline" role="status">
          {t("screens.offline")}
        </p>
      )}
    </>
  );
}
