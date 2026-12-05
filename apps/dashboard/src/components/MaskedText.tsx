import { Fragment, useSyncExternalStore, type KeyboardEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { allowed, useMyFeatures } from "../lib/features";
import type { ClearText, MaskedField } from "../lib/staffApi";

/**
 * `[start, end, kind]` in UTF-16 code units, as the API's `*_masks` fields. `hide`: obscene or insulting word;
 * `flag`: threat, incitement to violence or hatred, terrorism.
 */
export type Masks = [number, number, "hide" | "flag"][];

type Part = { text: string; kind: "shown" | "hide" | "flag"; start: number };

/** Splits `text` into the shown parts, the hidden ones and the flagged ones (rule 4, moderation.masks). */
export function maskedParts(text: string, masks: Masks | undefined): Part[] {
  const parts: Part[] = [];
  let at = 0;
  for (const [start, end, kind] of [...(masks ?? [])].sort(
    (a, b) => a[0] - b[0],
  )) {
    if (start < at || end <= start || end > text.length) continue;
    if (start > at)
      parts.push({ text: text.slice(at, start), kind: "shown", start: at });
    parts.push({
      text: text.slice(start, end),
      kind: kind === "flag" ? "flag" : "hide",
      start,
    });
    at = end;
  }
  if (at < text.length)
    parts.push({ text: text.slice(at), kind: "shown", start: at });
  return parts;
}

/** Where a shaded word comes from, for the API that reveals it. */
export interface MaskSource {
  reportId: string;
  field: MaskedField;
  mediaId?: string | null;
}

// One word read at a time on the whole screen (Yamen 2026-12-05): a click anywhere else, or on another word, shades
// it again.
type Revealed = { key: string; word: string } | null;
let revealed: Revealed = null;
const listeners = new Set<() => void>();

function setRevealed(next: Revealed): void {
  revealed = next;
  listeners.forEach((l) => l());
  if (typeof document === "undefined") return;
  if (next) {
    document.addEventListener("click", onDocument, true);
    document.addEventListener("keydown", onKey, true);
  } else {
    document.removeEventListener("click", onDocument, true);
    document.removeEventListener("keydown", onKey, true);
  }
}

function onDocument(event: MouseEvent): void {
  const target =
    event.target instanceof Element
      ? event.target.closest("[data-shade-key]")
      : null;
  if (!revealed || target?.getAttribute("data-shade-key") !== revealed.key)
    setRevealed(null);
}

function onKey(event: globalThis.KeyboardEvent): void {
  if (event.key === "Escape") setRevealed(null);
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Shades every revealed word again (tests, leaving a page). */
export const shadeAll = (): void => setRevealed(null);

const dots = (n: number): string => "•".repeat(Math.min(Math.max(n, 3), 8));

/**
 * A citizen's text with its obscene and insulting words shaded grey and its threats, incitement and terrorism shaded
 * red (Yamen 2026-12-05). The API never sends the words: a reader the system administrator granted «كشف الكلمة
 * المظلّلة» (`reports.reveal_word`) clicks one to read it, alone; a click anywhere else shades it again. Printing keeps
 * every word shaded, unless the reader holds «الطباعة دون تظليل» (`reports.print_clear`) and the page passes the clear
 * text (`clear`). Both kinds say what they are (tooltip and screen reader), not by colour alone. The shown parts stay
 * plain text of the parent element (its `lang` and `dir` apply to them).
 */
export function MaskedText({
  text,
  masks,
  source,
  clear,
}: {
  text: string;
  masks?: Masks;
  source?: MaskSource;
  clear?: string | null;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const access = useMyFeatures();
  const current = useSyncExternalStore(
    subscribe,
    () => revealed,
    () => null,
  );
  const canReveal =
    source !== undefined && allowed(access, "reports.reveal_word", false);
  const printable =
    clear !== undefined && clear !== null && clear.length === text.length;

  return (
    <>
      {maskedParts(text, masks).map((p, i) => {
        if (p.kind === "shown") return <Fragment key={i}>{p.text}</Fragment>;
        const label = t(
          p.kind === "flag" ? "moderation.flagged" : "moderation.masked",
        );
        const key = source
          ? `${source.reportId}|${source.field}|${source.mediaId ?? ""}|${p.start}`
          : `${i}`;
        const open = current?.key === key ? current.word : null;
        const reveal = async () => {
          if (!source || !canReveal) return;
          if (open !== null) return setRevealed(null);
          const word = await api.revealWord(source.reportId, {
            field: source.field,
            media_id: source.mediaId ?? null,
            start: p.start,
          });
          setRevealed({ key, word: word.word });
        };
        return (
          <span
            key={i}
            data-shade-key={key}
            className={`shaded-word shaded-word--${p.kind}${open !== null ? " shaded-word--open" : ""}${
              printable ? " shaded-word--printable" : ""
            }`}
            title={
              canReveal ? t("moderation.clickToRead", { what: label }) : label
            }
            {...(canReveal
              ? {
                  role: "button",
                  tabIndex: 0,
                  "aria-pressed": open !== null,
                  onClick: () => void reveal(),
                  onKeyDown: (e: KeyboardEvent) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      void reveal();
                    }
                  },
                }
              : { role: "img" })}
            aria-label={open ?? label}
          >
            {open !== null ? (
              <span className="shaded-word__word">{open}</span>
            ) : null}
            <span className="shaded-word__dots" aria-hidden="true">
              {dots(p.text.length)}
            </span>
            {printable ? (
              <span className="shaded-word__print" aria-hidden="true">
                {clear.slice(p.start, p.start + p.text.length)}
              </span>
            ) : null}
          </span>
        );
      })}
    </>
  );
}

/**
 * The report's texts without shading, only for a reader granted «الطباعة دون تظليل» (`reports.print_clear`): fetched
 * once per report (the API audits it) and printed in place of the shading. Undefined for everyone else.
 */
export function useClearText(
  reportId: string | undefined,
): ClearText | undefined {
  const { api } = useServices();
  const access = useMyFeatures();
  const enabled =
    reportId !== undefined && allowed(access, "reports.print_clear", false);
  const q = useQuery({
    queryKey: ["reports", "clear-text", reportId ?? ""],
    queryFn: () => api.clearText(reportId ?? ""),
    enabled,
    staleTime: Infinity,
    retry: false,
  });
  return enabled ? q.data : undefined;
}
