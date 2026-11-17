// covers: OS17 (docs/phase-os17/design-os17.md, Yamen 2026-11-17): the fleet's tab «شاشات العرض». A manager pairs a
// television by the code it shows; the room sets each screen (pages, night, names, language, the colours and speed of
// the news bar) and writes what the screens carry: important facts pinned on the board, news, instructions, information
// and the handover between shifts, which run in the news bar. The preview draws the very board the television reads.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type CSSProperties, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { inventoryKeys } from "../lib/inventory";
import { canManageScreens, canReadScreens } from "../lib/roles";
import {
  DEFAULT_SETTINGS,
  isNight,
  ITEM_KINDS,
  named,
  screenKeys,
  TICKER_THEME_KEYS,
  TICKER_THEMES,
  type ItemKind,
  type Screen,
  type ScreenContent,
  type ScreenLang,
  type ScreenPage,
  type ScreenSettings,
} from "../lib/screens";
import { ErrorBox, Loading } from "./Feedback";
import { Icon, IconTile } from "./Icon";
import { InlineDialog } from "./Phase9Bits";
import { ScreenBoard } from "./ScreenBoard";
import { Stepper } from "./Stepper";

const LANGS: readonly ScreenLang[] = ["ar", "fr", "en"];
const PAGES: readonly ScreenPage[] = ["board", "map"];

function Segmented<T extends string>({
  legend,
  name,
  options,
  value,
  label,
  onChange,
}: {
  legend: string;
  name: string;
  options: readonly T[];
  value: T;
  label: (o: T) => string;
  onChange: (o: T) => void;
}) {
  return (
    <fieldset className="segmented">
      <legend>{legend}</legend>
      {options.map((o) => (
        <label key={o} className="segmented__item">
          <input type="radio" name={name} checked={value === o} onChange={() => onChange(o)} />
          <span>{label(o)}</span>
        </label>
      ))}
    </fieldset>
  );
}

function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children}
    </div>
  );
}

/** The settings of a screen; the room changes them, and the colours of the news bar come from legible pairs only. */
export function SettingsFields({ value, onChange }: { value: ScreenSettings; onChange: (s: ScreenSettings) => void }) {
  const { t } = useTranslation();
  const id = useId();
  const set = (patch: Partial<ScreenSettings>) => onChange({ ...value, ...patch });
  const togglePage = (p: ScreenPage) => {
    const pages = value.pages.includes(p) ? value.pages.filter((x) => x !== p) : PAGES.filter((x) => x === p || value.pages.includes(x));
    if (pages.length > 0) set({ pages });
  };
  return (
    <div className="sb-settings">
      <fieldset className="chips">
        <legend>{t("screens.settings.pages")}</legend>
        {PAGES.map((p) => (
          <label key={p} className="chip-toggle">
            <input type="checkbox" checked={value.pages.includes(p)} onChange={() => togglePage(p)} />
            <span>{t(`screens.page.${p}`)}</span>
          </label>
        ))}
      </fieldset>
      <div className="field field--number">
        <label htmlFor={`${id}-sec`}>{t("screens.settings.seconds")}</label>
        <Stepper id={`${id}-sec`} value={value.seconds} min={10} max={120} step={5} unit={t("screens.settings.secondsUnit")} onChange={(n) => set({ seconds: n })} />
      </div>
      <Segmented
        legend={t("screens.settings.lang")}
        name={`${id}-lang`}
        options={LANGS}
        value={value.lang}
        label={(l) => t(`screens.lang.${l}`)}
        onChange={(lang) => set({ lang })}
      />
      <Segmented
        legend={t("screens.settings.night")}
        name={`${id}-night`}
        options={["auto", "always", "never"] as const}
        value={value.night}
        label={(n) => t(`screens.night.${n}`)}
        onChange={(night) => set({ night })}
      />
      <Segmented
        legend={t("screens.settings.names")}
        name={`${id}-names`}
        options={["full", "initials", "hidden"] as const}
        value={value.names}
        label={(n) => t(`screens.names.${n}`)}
        onChange={(names) => set({ names })}
      />
      <fieldset className="chips">
        <legend>{t("screens.settings.show")}</legend>
        {(["dispatch", "sound", "programme"] as const).map((k) => (
          <label key={k} className="chip-toggle">
            <input type="checkbox" checked={value[k]} onChange={(e) => set({ [k]: e.target.checked })} />
            <span>{t(`screens.settings.${k}`)}</span>
          </label>
        ))}
      </fieldset>
      <fieldset className="sb-swatches">
        <legend>{t("screens.settings.tickerTheme")}</legend>
        <p className="muted">{t("screens.settings.tickerThemeHint")}</p>
        <div className="sb-swatches__list">
          {TICKER_THEME_KEYS.map((k) => {
            const c = TICKER_THEMES[k];
            return (
              <label key={k} className="sb-swatch" style={{ "--sw-fg": c.text, "--sw-bg": c.background } as CSSProperties}>
                <input type="radio" name={`${id}-theme`} checked={value.ticker_theme === k} onChange={() => set({ ticker_theme: k })} />
                <span>
                  <b>{t("screens.settings.sample")}</b>
                  <small>{t(`screens.theme.${k}`)}</small>
                </span>
              </label>
            );
          })}
        </div>
      </fieldset>
      <Segmented
        legend={t("screens.settings.tickerSpeed")}
        name={`${id}-speed`}
        options={["slow", "normal", "fast"] as const}
        value={value.ticker_speed}
        label={(s) => t(`screens.speed.${s}`)}
        onChange={(ticker_speed) => set({ ticker_speed })}
      />
    </div>
  );
}

function PairForm({ gouvernorat, onDone }: { gouvernorat: number | null; onDone: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const lang = useLanguage();
  const gouvernorats = useGouvernorats();
  const qc = useQueryClient();
  const id = useId();
  const national = user?.identity.national ?? false;
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [content, setContent] = useState<ScreenContent>("centre");
  const [unit, setUnit] = useState("");
  const [gouv, setGouv] = useState<number | null>(gouvernorat);
  const [settings, setSettings] = useState<ScreenSettings>({ ...DEFAULT_SETTINGS, lang: lang === "fr" ? "fr" : lang === "en" ? "en" : "ar" });
  const [tried, setTried] = useState(false);
  const units = useQuery({ queryKey: inventoryKeys.units(gouv), queryFn: ({ signal }) => api.inventoryUnits(gouv, signal) });
  const clean = code.toUpperCase().replace(/[^A-Z0-9]/g, "");
  const missing = clean.length !== 6 || name.trim().length < 2 || (content === "centre" ? !unit : national && gouv === null);
  const pair = useMutation({
    mutationFn: () =>
      api.pairScreen({
        code: clean,
        name: name.trim(),
        content,
        unit_id: content === "centre" ? unit : null,
        gouvernorat_code: content === "gouvernorat" ? gouv : null,
        settings,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["screens"] });
      onDone();
    },
  });
  return (
    <form
      className="form-card"
      onSubmit={(e) => {
        e.preventDefault();
        setTried(true);
        if (!missing) pair.mutate();
      }}
    >
      <p className="muted">{t("screens.pairForm.how")}</p>
      <div className="form-grid">
        <Field id={`${id}-code`} label={t("screens.pairForm.code")}>
          <input
            id={`${id}-code`}
            className="sb-codefield"
            dir="ltr"
            autoComplete="off"
            maxLength={7}
            placeholder="K7Q-4M2"
            aria-required="true"
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
        </Field>
        <Field id={`${id}-name`} label={t("screens.pairForm.name")}>
          <input id={`${id}-name`} dir="auto" maxLength={80} aria-required="true" value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
      </div>
      <Segmented
        legend={t("screens.pairForm.content")}
        name={`${id}-content`}
        options={["centre", "gouvernorat"] as const}
        value={content}
        label={(c) => t(`screens.content.${c}`)}
        onChange={setContent}
      />
      <div className="form-grid">
        {national && (
          <Field id={`${id}-gouv`} label={t("filters.gouvernorat")}>
            <select id={`${id}-gouv`} value={gouv ?? ""} onChange={(e) => setGouv(e.target.value ? Number(e.target.value) : null)}>
              <option value="">—</option>
              {gouvernorats.list.map((g) => (
                <option key={g.code} value={g.code}>
                  {gouvernorats.nameOf(g.code)}
                </option>
              ))}
            </select>
          </Field>
        )}
        {content === "centre" && (
          <Field id={`${id}-unit`} label={t("screens.pairForm.unit")}>
            <select id={`${id}-unit`} value={unit} aria-required="true" onChange={(e) => setUnit(e.target.value)}>
              <option value="">—</option>
              {(units.data?.items ?? []).map((u) => (
                <option key={u.id} value={u.id}>
                  {lang === "ar" ? u.name_ar : u.name_fr}
                </option>
              ))}
            </select>
          </Field>
        )}
      </div>
      <h4>{t("screens.settings.title")}</h4>
      <SettingsFields value={settings} onChange={setSettings} />
      {tried && missing && <p className="alert alert--error">{t("screens.pairForm.missing")}</p>}
      {pair.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(pair.error))}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn--primary" disabled={pair.isPending}>
          {t("screens.pairForm.submit")}
        </button>
        <button type="button" className="btn btn--ghost" onClick={onDone}>
          {t("inventory.cancel")}
        </button>
      </div>
    </form>
  );
}

function SettingsForm({ screen, onDone }: { screen: Screen; onDone: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const [name, setName] = useState(screen.name);
  const [settings, setSettings] = useState<ScreenSettings>({ ...DEFAULT_SETTINGS, ...screen.settings });
  const save = useMutation({
    mutationFn: () => api.updateScreen(screen.id, { version: screen.version, name: name.trim(), settings }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["screens"] });
      onDone();
    },
  });
  return (
    <form
      className="form-card"
      onSubmit={(e) => {
        e.preventDefault();
        if (name.trim().length >= 2) save.mutate();
      }}
    >
      <Field id={`${id}-name`} label={t("screens.pairForm.name")}>
        <input id={`${id}-name`} dir="auto" maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <SettingsFields value={settings} onChange={setSettings} />
      {save.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(save.error))}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn--primary" disabled={save.isPending}>
          {t("screens.settings.save")}
        </button>
        <button type="button" className="btn btn--ghost" onClick={onDone}>
          {t("inventory.cancel")}
        </button>
      </div>
    </form>
  );
}

function Preview({ screen }: { screen: Screen }) {
  const { api, mapStyleUrl } = useServices();
  const [page, setPage] = useState<ScreenPage>(screen.settings.pages[0] ?? "board");
  const { t } = useTranslation();
  const q = useQuery({
    queryKey: screenKeys.preview(screen.id),
    queryFn: ({ signal }) => api.screenPreview(screen.id, signal),
    refetchInterval: 15_000,
  });
  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  return (
    <div className="sb-previewbox">
      <div className="segmented" role="group" aria-label={t("screens.preview.page")}>
        {PAGES.map((p) => (
          <button key={p} type="button" className={`btn btn--small ${page === p ? "btn--primary" : "btn--ghost"}`} aria-pressed={page === p} onClick={() => setPage(p)}>
            {t(`screens.page.${p}`)}
          </button>
        ))}
      </div>
      <div className="sb-previewbox__frame">
        <ScreenBoard board={q.data} page={page} styleUrl={mapStyleUrl} night={isNight(q.data.screen.settings.night, new Date())} preview />
      </div>
    </div>
  );
}

function Items({ gouvernorat, canWrite }: { gouvernorat: number | null; canWrite: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const lang = useLanguage();
  const gouvernorats = useGouvernorats();
  const qc = useQueryClient();
  const id = useId();
  const national = user?.identity.national ?? false;
  const list = useQuery({ queryKey: screenKeys.items(gouvernorat), queryFn: ({ signal }) => api.screenItems(gouvernorat, signal) });
  const [kind, setKind] = useState<ItemKind>("news");
  const [ar, setAr] = useState("");
  const [fr, setFr] = useState("");
  const [en, setEn] = useState("");
  const [unit, setUnit] = useState("");
  const [gouv, setGouv] = useState<number | null>(gouvernorat);
  const [until, setUntil] = useState("");
  const units = useQuery({ queryKey: inventoryKeys.units(gouv), queryFn: ({ signal }) => api.inventoryUnits(gouv, signal), enabled: canWrite });
  const add = useMutation({
    mutationFn: () =>
      api.addScreenItem({
        kind,
        text: { ar: ar.trim(), ...(fr.trim() ? { fr: fr.trim() } : {}), ...(en.trim() ? { en: en.trim() } : {}) },
        unit_id: unit || null,
        gouvernorat_code: national ? gouv : null,
        ends_at: until ? new Date(until).toISOString() : null,
      }),
    onSuccess: () => {
      setAr("");
      setFr("");
      setEn("");
      void qc.invalidateQueries({ queryKey: ["screens"] });
    },
  });
  const withdraw = useMutation({
    mutationFn: (itemId: string) => api.withdrawScreenItem(itemId),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["screens"] }),
  });
  const tone = { pinned: "amber", news: "navy", instruction: "purple", info: "sky", handover: "teal" } as const;
  const icon = { pinned: "keep", news: "campaign", instruction: "policy", info: "description", handover: "schedule" } as const;
  return (
    <section className="card" aria-labelledby={`${id}-h`}>
      <h2 id={`${id}-h`}>
        <Icon name="campaign" /> {t("screens.items.title")}
      </h2>
      <p className="muted">{t("screens.items.intro")}</p>
      {canWrite && (
        <form
          className="form-card sb-itemform"
          onSubmit={(e) => {
            e.preventDefault();
            if (ar.trim().length >= 3 && (!national || gouv !== null)) add.mutate();
          }}
        >
          <Segmented legend={t("screens.items.kind")} name={`${id}-kind`} options={ITEM_KINDS} value={kind} label={(k) => t(`screens.kind.${k}`)} onChange={setKind} />
          <Field id={`${id}-ar`} label={t("screens.items.textAr")}>
            <textarea id={`${id}-ar`} dir="rtl" lang="ar" rows={2} maxLength={280} aria-required="true" value={ar} onChange={(e) => setAr(e.target.value)} />
          </Field>
          <div className="form-grid">
            <Field id={`${id}-fr`} label={t("screens.items.textFr")}>
              <input id={`${id}-fr`} dir="ltr" lang="fr" maxLength={280} value={fr} onChange={(e) => setFr(e.target.value)} />
            </Field>
            <Field id={`${id}-en`} label={t("screens.items.textEn")}>
              <input id={`${id}-en`} dir="ltr" lang="en" maxLength={280} value={en} onChange={(e) => setEn(e.target.value)} />
            </Field>
          </div>
          <div className="form-grid">
            {national && (
              <Field id={`${id}-gouv`} label={t("filters.gouvernorat")}>
                <select id={`${id}-gouv`} value={gouv ?? ""} onChange={(e) => setGouv(e.target.value ? Number(e.target.value) : null)}>
                  <option value="">—</option>
                  {gouvernorats.list.map((g) => (
                    <option key={g.code} value={g.code}>
                      {gouvernorats.nameOf(g.code)}
                    </option>
                  ))}
                </select>
              </Field>
            )}
            <Field id={`${id}-unit`} label={t("screens.items.scope")}>
              <select id={`${id}-unit`} value={unit} onChange={(e) => setUnit(e.target.value)}>
                <option value="">{t("screens.items.allScreens")}</option>
                {(units.data?.items ?? []).map((u) => (
                  <option key={u.id} value={u.id}>
                    {lang === "ar" ? u.name_ar : u.name_fr}
                  </option>
                ))}
              </select>
            </Field>
            <Field id={`${id}-until`} label={t("screens.items.until")}>
              <input id={`${id}-until`} type="datetime-local" dir="ltr" value={until} onChange={(e) => setUntil(e.target.value)} />
            </Field>
          </div>
          {add.isError && (
            <p className="alert alert--error" role="alert">
              {t(errorMessageKey(add.error))}
            </p>
          )}
          <div className="actions">
            <button type="submit" className="btn btn--primary" disabled={add.isPending || ar.trim().length < 3}>
              {t("screens.items.add")}
            </button>
          </div>
        </form>
      )}
      {list.isPending && <Loading />}
      {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
      {list.data?.length === 0 && <p className="ops-empty">{t("screens.items.empty")}</p>}
      {list.data && list.data.length > 0 && (
        <ul className="sb-items">
          {list.data.map((it) => (
            <li key={it.id}>
              <IconTile name={icon[it.kind]} tone={tone[it.kind]} size="sm" />
              <div>
                <span className={`pill tone-${tone[it.kind]}`}>{t(`screens.kind.${it.kind}`)}</span>{" "}
                <span dir="auto">{(lang !== "ar" && it.text[lang]) || it.text.ar}</span>
                <div className="muted">
                  {it.unit ? named(it.unit.name, lang) : t("screens.items.allScreens")} · {it.created_by_name ?? "—"} · {fmt.dateTime(it.created_at)}
                  {it.ends_at && ` · ${t("screens.items.endsAt", { time: fmt.dateTime(it.ends_at) })}`}
                </div>
              </div>
              {canWrite && (
                <button type="button" className="btn btn--ghost btn--small" disabled={withdraw.isPending} onClick={() => withdraw.mutate(it.id)}>
                  {t("screens.items.withdraw")}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

type Open = { kind: "pair" } | { kind: "settings" | "preview"; screen: Screen } | null;

/** The fleet's tab «شاشات العرض». */
export function ScreensView({ gouvernorat }: { gouvernorat: number | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const fmt = useFormat();
  const lang = useLanguage();
  const gouvernorats = useGouvernorats();
  const qc = useQueryClient();
  const roles = user?.identity.roles ?? [];
  const canPair = useCan("fleet.screens_pair", canManageScreens(roles));
  const canSet = useCan("fleet.screens_settings", canReadScreens(roles));
  const canItems = useCan("fleet.screens_items", canReadScreens(roles));
  const canPreview = useCan("fleet.screens_display", canReadScreens(roles));
  const [open, setOpen] = useState<Open>(null);
  const list = useQuery({ queryKey: screenKeys.list(gouvernorat), queryFn: ({ signal }) => api.screens(gouvernorat, signal), refetchInterval: 30_000 });
  const revoke = useMutation({
    mutationFn: (id: string) => api.revokeScreen(id),
    onSuccess: () => {
      setOpen(null);
      void qc.invalidateQueries({ queryKey: ["screens"] });
    },
  });
  const link = `${window.location.origin}/screen`;
  return (
    <div className="sb-manage">
      <section className="card">
        <div className="sb-manage__head">
          <h2>
            <Icon name="tv" /> {t("screens.list.title")}
          </h2>
          {canPair && (
            <button type="button" className="btn btn--primary" onClick={() => setOpen({ kind: "pair" })}>
              {t("screens.list.pair")}
            </button>
          )}
        </div>
        <p className="muted">
          {t("screens.list.intro")} <bdi dir="ltr">{link}</bdi>
        </p>
        {open?.kind === "pair" && (
          <InlineDialog title={t("screens.pairForm.title")} onClose={() => setOpen(null)}>
            <PairForm gouvernorat={gouvernorat} onDone={() => setOpen(null)} />
          </InlineDialog>
        )}
        {list.isPending && <Loading />}
        {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
        {list.data?.length === 0 && <p className="ops-empty">{t("screens.list.empty")}</p>}
        {list.data && list.data.length > 0 && (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">{t("screens.list.name")}</th>
                  <th scope="col">{t("screens.list.content")}</th>
                  <th scope="col">{t("screens.list.state")}</th>
                  <th scope="col">{t("screens.list.device")}</th>
                  <th scope="col">
                    <span className="visually-hidden">{t("screens.list.actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {list.data.map((s) => (
                  <tr key={s.id}>
                    <th scope="row">{s.name}</th>
                    <td>{s.unit ? named(s.unit.name, lang) : `${t("screens.content.gouvernorat")} · ${gouvernorats.nameOf(s.gouvernorat_code) ?? ""}`}</td>
                    <td>
                      <span className={`pill tone-${s.online ? "green" : "slate"}`}>{t(s.online ? "screens.list.online" : "screens.list.offline")}</span>
                      {s.last_seen_at && <div className="muted">{t("screens.list.seen", { time: fmt.dateTime(s.last_seen_at) })}</div>}
                    </td>
                    <td>
                      {s.device_label ?? "—"}
                      {s.paired_by_name && <div className="muted">{t("screens.list.pairedBy", { name: s.paired_by_name })}</div>}
                    </td>
                    <td className="actions">
                      {canSet && (
                        <button type="button" className="btn btn--ghost btn--small" onClick={() => setOpen({ kind: "settings", screen: s })}>
                          {t("screens.list.settings")}
                        </button>
                      )}
                      {canPreview && (
                        <button type="button" className="btn btn--ghost btn--small" onClick={() => setOpen({ kind: "preview", screen: s })}>
                          {t("screens.list.preview")}
                        </button>
                      )}
                      {canPair && (
                        <button type="button" className="btn btn--ghost btn--small" disabled={revoke.isPending} onClick={() => revoke.mutate(s.id)}>
                          {t("screens.list.revoke")}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {revoke.isError && (
          <p className="alert alert--error" role="alert">
            {t(errorMessageKey(revoke.error))}
          </p>
        )}
        {open?.kind === "settings" && (
          <InlineDialog title={t("screens.settings.titleOf", { name: open.screen.name })} onClose={() => setOpen(null)}>
            <SettingsForm key={open.screen.id} screen={open.screen} onDone={() => setOpen(null)} />
          </InlineDialog>
        )}
        {open?.kind === "preview" && (
          <InlineDialog title={t("screens.preview.titleOf", { name: open.screen.name })} onClose={() => setOpen(null)}>
            <Preview screen={open.screen} />
          </InlineDialog>
        )}
      </section>
      <Items gouvernorat={gouvernorat} canWrite={canItems} />
    </div>
  );
}
