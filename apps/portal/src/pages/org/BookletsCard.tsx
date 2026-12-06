import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { loadConfig } from "../../config";
import { useServices } from "../../context/services";
import { buildUrl } from "../../lib/api";
import { useFormat, useLanguage } from "../../lib/hooks";
import { queryKeys, type Booklet } from "../../lib/portalApi";

const API_BASE = loadConfig().apiBaseUrl;

function textIn(texts: Record<string, string>, lang: string): string {
  return texts[lang]?.trim() || texts.ar || "";
}

/** The address of a booklet's PDF, or of its Word edition (a public download, no token needed). */
export function bookletHref(
  b: Booklet,
  base: string = API_BASE,
  word = false,
): string {
  return buildUrl(base, word ? b.word_url : b.url);
}

/**
 * Awareness booklets (Yamen 2026-12-06) in the institutions' space, next to the drills and events: «شركاء في الوقاية»
 * (unit 4: what to do in an accident; unit 6: prevention and safety in institutions) and the facilitator's guide for
 * the awareness sessions, each as a printed PDF and as a Word file. The server lists only what the system administrator shows the caller (`citizen_booklets` and one button per booklet);
 * nothing listed, or the axis stopped, and the card stays out.
 */
export function BookletsCard() {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const fmt = useFormat();
  const list = useQuery({
    queryKey: queryKeys.booklets,
    queryFn: ({ signal }) => api.booklets(signal),
    staleTime: 10 * 60_000,
    retry: false,
  });
  const items = list.data?.items ?? [];
  if (items.length === 0) return null;
  return (
    <section
      className="card"
      aria-labelledby="booklets-title"
      data-feature="citizen_booklets"
    >
      <div className="section-head">
        <h2 id="booklets-title">{t("booklets.title")}</h2>
      </div>
      <p className="muted">{t("booklets.help")}</p>
      <ul className="plain-list">
        {items.map((b) => (
          <li key={b.key} data-feature={`citizen_booklets.${b.key}`}>
            <a
              href={bookletHref(b)}
              target="_blank"
              rel="noopener noreferrer"
              download
            >
              {textIn(b.title, lang)}
            </a>
            <span className="muted cell-sub">
              {textIn(b.audience, lang)} ·{" "}
              {t("booklets.meta", {
                pages: b.pages,
                size: fmt.bytes(b.size_bytes),
              })}{" "}
              ·{" "}
              <a
                href={bookletHref(b, API_BASE, true)}
                target="_blank"
                rel="noopener noreferrer"
                download
              >
                {t("booklets.word", { size: fmt.bytes(b.word_size_bytes) })}
              </a>
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
