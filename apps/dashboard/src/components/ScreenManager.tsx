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
  KIND_ICONS,
  KIND_TONES,
  named,
  screenKeys,
  TICKER_THEME_KEYS,
  TICKER_THEMES,
  type ItemKind,
  type ItemKindDef,
  type KindBody,
  type KindIcon,
  type KindPlace,
  type KindTone,
  type Screen,
  type ScreenItem,
  type ScreenContent,
  type ScreenLang,
  type ScreenPage,
  type ScreenSettings,
} from "../lib/screens";
import { ErrorBox, Loading } from "./Feedback";
import { Icon, IconTile, iconOr, toneOr } from "./Icon";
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
      <Segmented
        legend={t("screens.settings.tickerSize")}
        name={`${id}-size`}
        options={["small", "medium", "large"] as const}
        value={value.ticker_size}
        label={(s) => t(`screens.size.${s}`)}
        onChange={(ticker_size) => set({ ticker_size })}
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
  const missing =
    clean.length !== 6 || name.trim().length < 2 || (content === "centre" ? !unit : content === "gouvernorat" && national && gouv === null);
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
        options={national ? (["centre", "gouvernorat", "national"] as const) : (["centre", "gouvernorat"] as const)}
        value={content}
        label={(c) => t(`screens.content.${c}`)}
        onChange={setContent}
      />
      <div className="form-grid">
        {national && content !== "national" && (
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

/** The name of a kind in the dashboard's language. */
function kindName(k: ItemKindDef | undefined, key: string, lang: ScreenLang): string {
  if (!k) return key;
  return (lang !== "ar" && k.name[lang]) || k.name.ar;
}

/** «المحور»: the kinds as chips, each with its colour and icon; a pinned kind says so. */
function KindPicker({ kinds, value, onChange, name }: { kinds: ItemKindDef[]; value: string; onChange: (k: string) => void; name: string }) {
  const { t } = useTranslation();
  const lang = useLanguage();
  return (
    <fieldset className="sb-kinds">
      <legend>{t("screens.items.kind")}</legend>
      <p className="muted">{t("screens.items.kindHint")}</p>
      <div className="sb-kinds__list">
        {kinds.map((k) => (
          <label key={k.key} className={`sb-kind tone-${toneOr(k.tone, "navy")}`}>
            <input type="radio" name={name} checked={value === k.key} onChange={() => onChange(k.key)} />
            <span>
              <Icon name={iconOr(k.icon, "campaign")} size={20} />
              <b>{kindName(k, k.key, lang)}</b>
              <small>{t(k.place === "pinned" ? "screens.items.placePinned" : "screens.items.placeTicker")}</small>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/** «إدارة المحاور»: a manager adds an axis, renames it, changes its colour, icon or place, or sets it aside. */
function KindsManager({ kinds, national, lines }: { kinds: ItemKindDef[]; national: boolean; lines: ScreenItem[] }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const lang = useLanguage();
  const qc = useQueryClient();
  const id = useId();
  const [editing, setEditing] = useState<ItemKindDef | null>(null);
  const [ar, setAr] = useState("");
  const [fr, setFr] = useState("");
  const [en, setEn] = useState("");
  const [place, setPlace] = useState<KindPlace>("ticker");
  const [tone, setTone] = useState<KindTone>("navy");
  const [icon, setIcon] = useState<KindIcon>("campaign");
  const [urgent, setUrgent] = useState(false);
  // A gouvernorat changes its own axes only; the national ones (and every other) are the central room's.
  const mine = (k: ItemKindDef) => (national ? k.gouvernorat_code === null : k.gouvernorat_code !== null);
  const reset = (k: ItemKindDef | null) => {
    setEditing(k);
    setAr(k?.name.ar ?? "");
    setFr(k?.name.fr ?? "");
    setEn(k?.name.en ?? "");
    setPlace(k?.place ?? "ticker");
    setTone(k?.tone ?? "navy");
    setIcon(k?.icon ?? "campaign");
    setUrgent(false);
  };
  const done = () => {
    reset(null);
    void qc.invalidateQueries({ queryKey: ["screens"] });
  };
  const body = (): KindBody => ({
    name: { ar: ar.trim(), ...(fr.trim() ? { fr: fr.trim() } : {}), ...(en.trim() ? { en: en.trim() } : {}) },
    place,
    tone,
    icon,
    ...(national && !editing && urgent ? { urgent: true } : {}),
  });
  const save = useMutation({
    mutationFn: () => (editing ? api.updateScreenKind(editing.key, { version: editing.version, ...body() }) : api.addScreenKind(body())),
    onSuccess: done,
  });
  const toggle = useMutation({
    mutationFn: (k: ItemKindDef) => api.updateScreenKind(k.key, { version: k.version, active: !k.active }),
    onSuccess: done,
  });
  const show = useMutation({ mutationFn: (k: ItemKindDef) => api.showScreenKind(k.key), onSuccess: done });
  // «حذف محور» (Yamen 2026-11-18): an added axis, once confirmed; a built-in one is only set aside.
  const [removing, setRemoving] = useState<string | null>(null);
  const remove = useMutation({
    // A built-in axis is hidden for this room only; an added one is removed. Either way, this room's lines under it go.
    mutationFn: (k: ItemKindDef) => (k.builtin ? api.hideScreenKind(k.key) : api.removeScreenKind(k.key)),
    onSuccess: () => {
      setRemoving(null);
      done();
    },
  });
  return (
    <div className="sb-kindsmgr">
      <p className="muted">{t("screens.kinds.intro")}</p>
      {remove.isError && (
        <p className="alert alert--error" role="alert">
          {t(errorMessageKey(remove.error))}
        </p>
      )}
      <ul className="sb-items">
        {kinds.map((k) => (
          <li key={k.key} className={k.active ? undefined : "sb-items__off"}>
            <IconTile name={iconOr(k.icon, "campaign")} tone={toneOr(k.tone, "navy")} size="sm" />
            <div>
              <b>{kindName(k, k.key, lang)}</b>{" "}
              {k.builtin && <span className="pill tone-slate">{t("screens.kinds.builtin")}</span>}{" "}
              {!k.active && <span className="pill tone-amber">{t("screens.kinds.stopped")}</span>}{" "}
              {k.urgent && <span className="pill tone-red">{t("screens.kinds.urgent")}</span>}{" "}
              {k.gouvernorat_code !== null && <span className="pill tone-teal">{t("screens.kinds.regional")}</span>}
              {k.gouvernorat_code === null && !k.builtin && <span className="pill tone-red">{t("screens.kinds.central")}</span>}
              {k.hidden && <span className="pill tone-amber">{t("screens.kinds.hidden")}</span>}
              <div className="muted">{t(k.place === "pinned" ? "screens.items.placePinned" : "screens.items.placeTicker")}</div>
            </div>
            {(mine(k) || (k.builtin && !k.urgent)) && (
            <div className="actions">
              {mine(k) && (
                <button type="button" className="btn btn--ghost btn--small" onClick={() => reset(k)}>
                  {t("screens.kinds.edit")}
                </button>
              )}
              {mine(k) && k.key !== "alert" && k.key !== "central_directive" && (
                <button type="button" className="btn btn--ghost btn--small" disabled={toggle.isPending} onClick={() => toggle.mutate(k)}>
                  {t(k.active ? "screens.kinds.stop" : "screens.kinds.resume")}
                </button>
              )}
              {k.builtin && !k.urgent && k.hidden && (
                <button type="button" className="btn btn--ghost btn--small" disabled={show.isPending} onClick={() => show.mutate(k)}>
                  {t("screens.kinds.show")}
                </button>
              )}
              {((k.builtin && !k.urgent && !k.hidden) || (!k.builtin && mine(k))) &&
                (removing === k.key ? (
                  <>
                    <p className="alert alert--warning sb-kind__warn" role="alert">
                      {t(k.builtin ? "screens.kinds.hideWarn" : "screens.kinds.removeWarn", {
                        count: lines.filter((it) => it.kind === k.key && it.central === national).length,
                      })}
                    </p>
                    <button
                      type="button"
                      className="btn btn--danger btn--small"
                      disabled={remove.isPending}
                      onClick={() => remove.mutate(k)}
                    >
                      {t(k.builtin ? "screens.kinds.hideConfirm" : "screens.kinds.removeConfirm")}
                    </button>
                    <button type="button" className="btn btn--ghost btn--small" onClick={() => setRemoving(null)}>
                      {t("screens.items.cancel")}
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    className="btn btn--ghost btn--small"
                    onClick={() => {
                      remove.reset();
                      setRemoving(k.key);
                    }}
                  >
                    {t(k.builtin ? "screens.kinds.hide" : "screens.kinds.remove")}
                  </button>
                ))}
            </div>
            )}
          </li>
        ))}
      </ul>
      <form
        className="form-card"
        aria-labelledby={`${id}-h`}
        onSubmit={(e) => {
          e.preventDefault();
          if (ar.trim().length >= 2) save.mutate();
        }}
      >
        <h3 id={`${id}-h`}>{editing ? t("screens.kinds.editOf", { name: kindName(editing, editing.key, lang) }) : t("screens.kinds.add")}</h3>
        <div className="form-grid">
          <Field id={`${id}-ar`} label={t("screens.kinds.nameAr")}>
            <input id={`${id}-ar`} dir="rtl" lang="ar" maxLength={40} aria-required="true" value={ar} onChange={(e) => setAr(e.target.value)} />
          </Field>
          <Field id={`${id}-fr`} label={t("screens.kinds.nameFr")}>
            <input id={`${id}-fr`} dir="ltr" lang="fr" maxLength={40} value={fr} onChange={(e) => setFr(e.target.value)} />
          </Field>
          <Field id={`${id}-en`} label={t("screens.kinds.nameEn")}>
            <input id={`${id}-en`} dir="ltr" lang="en" maxLength={40} value={en} onChange={(e) => setEn(e.target.value)} />
          </Field>
        </div>
        <Segmented
          legend={t("screens.kinds.place")}
          name={`${id}-place`}
          options={["ticker", "pinned"] as const}
          value={place}
          label={(p) => t(p === "pinned" ? "screens.items.placePinned" : "screens.items.placeTicker")}
          onChange={setPlace}
        />
        <fieldset className="sb-kinds">
          <legend>{t("screens.kinds.tone")}</legend>
          <div className="sb-kinds__list">
            {KIND_TONES.map((x) => (
              <label key={x} className={`sb-kind sb-kind--tone tone-${x}`}>
                <input type="radio" name={`${id}-tone`} checked={tone === x} onChange={() => setTone(x)} />
                <span>
                  <b>{t(`screens.tone.${x}`)}</b>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset className="sb-kinds">
          <legend>{t("screens.kinds.icon")}</legend>
          <div className="sb-kinds__list sb-kinds__list--icons">
            {KIND_ICONS.map((x) => (
              <label key={x} className={`sb-kind sb-kind--icon tone-${tone}`} title={t(`screens.icon.${x}`)}>
                <input type="radio" name={`${id}-icon`} checked={icon === x} onChange={() => setIcon(x)} aria-label={t(`screens.icon.${x}`)} />
                <span>
                  <Icon name={x} size={22} />
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        {national && !editing && (
          <label className="checkbox">
            <input type="checkbox" checked={urgent} onChange={(e) => setUrgent(e.target.checked)} /> {t("screens.kinds.urgentHint")}
          </label>
        )}
        <p className="sb-kindpreview">
          {t("screens.kinds.preview")}:{" "}
          <span className={`pill tone-${tone}`}>
            <Icon name={icon} size={18} /> {ar.trim() || "…"}
          </span>
        </p>
        {(save.isError || toggle.isError) && (
          <p className="alert alert--error" role="alert">
            {t(errorMessageKey(save.error ?? toggle.error))}
          </p>
        )}
        <div className="actions">
          <button type="submit" className="btn btn--primary" disabled={save.isPending || ar.trim().length < 2}>
            {editing ? t("screens.kinds.save") : t("screens.kinds.add")}
          </button>
          {editing && (
            <button type="button" className="btn btn--ghost" onClick={() => reset(null)}>
              {t("screens.items.cancel")}
            </button>
          )}
        </div>
      </form>
    </div>
  );
}

function Items({ gouvernorat, canWrite, canKinds }: { gouvernorat: number | null; canWrite: boolean; canKinds: boolean }) {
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
  const kindsQ = useQuery({ queryKey: screenKeys.kinds(gouvernorat), queryFn: ({ signal }) => api.screenKinds(gouvernorat, signal) });
  const kinds = kindsQ.data ?? [];
  const byKey = new Map(kinds.map((k) => [k.key, k]));
  // The central room writes under the national axes; a gouvernorat under the built-in ones and its own, never under
  // an urgent axis nor one the central room added.
  const usable = kinds.filter((k) => k.active && !k.hidden && (national ? k.gouvernorat_code === null : !k.urgent && (k.builtin || k.gouvernorat_code !== null)));
  const [everywhere, setEverywhere] = useState(gouvernorat === null);
  const [targets, setTargets] = useState<number[]>(gouvernorat !== null ? [gouvernorat] : []);
  const [editing, setEditing] = useState<ScreenItem | null>(null);
  const [manage, setManage] = useState(false);
  const [picked, setKind] = useState<ItemKind | null>(null);
  // The axis chosen, else the central room's directive (central room) or a news line, else the first one offered.
  const wanted = picked ?? (national ? "central_directive" : "news");
  const kind = usable.some((k) => k.key === wanted) || usable.length === 0 ? wanted : (usable[0]?.key ?? wanted);
  const [ar, setAr] = useState("");
  const [fr, setFr] = useState("");
  const [en, setEn] = useState("");
  const [unit, setUnit] = useState("");
  const [until, setUntil] = useState("");
  const units = useQuery({
    queryKey: inventoryKeys.units(gouvernorat),
    queryFn: ({ signal }) => api.inventoryUnits(gouvernorat, signal),
    enabled: canWrite && !national,
  });
  const text = () => ({ ar: ar.trim(), ...(fr.trim() ? { fr: fr.trim() } : {}), ...(en.trim() ? { en: en.trim() } : {}) });
  const clear = () => {
    setEditing(null);
    setAr("");
    setFr("");
    setEn("");
    setUntil("");
    setEverywhere(gouvernorat === null);
    setTargets(gouvernorat !== null ? [gouvernorat] : []);
    void qc.invalidateQueries({ queryKey: ["screens"] });
  };
  const add = useMutation({
    mutationFn: () =>
      editing
        ? api.updateScreenItem(editing.id, {
            version: editing.version,
            kind,
            text: text(),
            ends_at: until ? new Date(until).toISOString() : null,
            // The central room unticks (or ticks) a gouvernorat and presses «تحيين»; the line itself stays.
            ...(editing.central ? (everywhere ? { everywhere: true } : { targets }) : {}),
          })
        : api.addScreenItem({
            kind,
            text: text(),
            unit_id: national ? null : unit || null,
            ...(national ? (everywhere ? { everywhere: true } : { targets }) : {}),
            ends_at: until ? new Date(until).toISOString() : null,
          }),
    onSuccess: clear,
  });
  const withdraw = useMutation({
    mutationFn: (itemId: string) => api.withdrawScreenItem(itemId),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["screens"] }),
  });
  const edit = (it: ScreenItem) => {
    setEditing(it);
    setKind(it.kind);
    setAr(it.text.ar);
    setFr(it.text.fr ?? "");
    setEn(it.text.en ?? "");
    setUntil(it.ends_at ? localInput(it.ends_at) : "");
    if (it.central) {
      setEverywhere(it.targets === null);
      setTargets(it.targets ?? gouvernorats.list.map((g) => g.code));
    }
    add.reset();
  };
  return (
    <section className="card" aria-labelledby={`${id}-h`}>
      <div className="sb-manage__head">
        <h2 id={`${id}-h`}>
          <Icon name="campaign" /> {t("screens.items.title")}
        </h2>
        {canKinds && (
          <button type="button" className="btn btn--ghost" aria-expanded={manage} onClick={() => setManage((m) => !m)}>
            <Icon name="settings" /> {t("screens.kinds.manage")}
          </button>
        )}
      </div>
      <p className="muted">{t("screens.items.intro")}</p>
      {manage && canKinds && (
        <InlineDialog title={t("screens.kinds.title")} onClose={() => setManage(false)}>
          <KindsManager kinds={kinds} national={national} lines={list.data ?? []} />
        </InlineDialog>
      )}
      {canWrite && (
        <form
          className={`form-card sb-itemform${editing ? " sb-itemform--editing" : ""}`}
          aria-label={editing ? t("screens.items.editing") : t("screens.items.title")}
          onSubmit={(e) => {
            e.preventDefault();
            if (ar.trim().length >= 3 && ((editing && !editing.central) || !national || everywhere || targets.length > 0)) add.mutate();
          }}
        >
          {editing && (
            <p className="alert alert--info">
              <b>{t("screens.items.editing")}</b> · {t("screens.items.editingHint")}
            </p>
          )}
          <KindPicker kinds={usable} value={kind} onChange={setKind} name={`${id}-kind`} />
          {national && (!editing || editing.central) && (
            <fieldset className="sb-targets">
              <legend>{t("screens.items.targets")}</legend>
              {editing && <p className="muted">{t("screens.items.targetsEdit")}</p>}
              <div className="segmented">
                <label className="segmented__item">
                  <input type="radio" name={`${id}-to`} checked={everywhere} onChange={() => setEverywhere(true)} />
                  <span>{t("screens.items.everywhere")}</span>
                </label>
                <label className="segmented__item">
                  <input type="radio" name={`${id}-to`} checked={!everywhere} onChange={() => setEverywhere(false)} />
                  <span>{t("screens.items.some")}</span>
                </label>
              </div>
              {!everywhere && (
                <div className="sb-targets__list">
                  {gouvernorats.list.map((g) => (
                    <label key={g.code} className="checkbox">
                      <input
                        type="checkbox"
                        checked={targets.includes(g.code)}
                        onChange={(e) => setTargets((ts) => (e.target.checked ? [...ts, g.code] : ts.filter((x) => x !== g.code)))}
                      />{" "}
                      {gouvernorats.nameOf(g.code)}
                    </label>
                  ))}
                </div>
              )}
            </fieldset>
          )}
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
            {editing || national ? (
              editing && !editing.central && <p className="muted">{t("screens.items.scopeFixed")}</p>
            ) : (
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
            )}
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
            <button
              type="submit"
              className="btn btn--primary"
              disabled={add.isPending || ar.trim().length < 3 || (national && !everywhere && targets.length === 0)}
            >
              {editing ? t("screens.items.save") : t("screens.items.add")}
            </button>
            {editing && (
              <button type="button" className="btn btn--ghost" onClick={clear}>
                {t("screens.items.cancel")}
              </button>
            )}
          </div>
        </form>
      )}
      {list.isPending && <Loading />}
      {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
      {list.data?.length === 0 && <p className="ops-empty">{t("screens.items.empty")}</p>}
      {list.data && list.data.length > 0 && (
        <ul className="sb-items">
          {list.data.map((it) => {
            const k = byKey.get(it.kind);
            const tone = toneOr(k?.tone ?? "navy", "navy");
            return (
              <li key={it.id} className={editing?.id === it.id ? "sb-items__editing" : undefined}>
                <IconTile name={iconOr(k?.icon ?? "campaign", "campaign")} tone={tone} size="sm" />
                <div>
                  <span className={`pill tone-${tone}`}>{kindName(k, it.kind, lang)}</span>{" "}
                  {it.central && (
                    <span className="pill tone-red">
                      {t("screens.items.fromCentral")} ·{" "}
                      {it.targets ? it.targets.map((c) => gouvernorats.nameOf(c)).join("، ") : t("screens.items.everywhere")}
                    </span>
                  )}{" "}
                  <span dir="auto">{(lang !== "ar" && it.text[lang]) || it.text.ar}</span>
                  <div className="muted">
                    {it.unit ? named(it.unit.name, lang) : it.central ? t("screens.items.centralRoom") : t("screens.items.allScreens")} · {it.created_by_name ?? "—"} · {fmt.dateTime(it.created_at)}
                    {it.ends_at && ` · ${t("screens.items.endsAt", { time: fmt.dateTime(it.ends_at) })}`}
                    {it.updated_at && ` · ${t("screens.items.updatedBy", { name: it.updated_by_name ?? "—", time: fmt.dateTime(it.updated_at) })}`}
                  </div>
                </div>
                {canWrite && it.central === national && (
                  <div className="actions">
                    <button type="button" className="btn btn--ghost btn--small" onClick={() => edit(it)}>
                      {t("screens.items.edit")}
                    </button>
                    <button type="button" className="btn btn--ghost btn--small" disabled={withdraw.isPending} onClick={() => withdraw.mutate(it.id)}>
                      {t("screens.items.withdraw")}
                    </button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

/** A time for a datetime-local field, in the browser's zone. */
function localInput(iso: string): string {
  const d = new Date(iso);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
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
  const national = user?.identity.national ?? false;
  const canPair = useCan("fleet.screens_pair", canManageScreens(roles));
  const canSet = useCan("fleet.screens_settings", canReadScreens(roles));
  const canItems = useCan("fleet.screens_items", canReadScreens(roles));
  const canPreview = useCan("fleet.screens_display", canReadScreens(roles));
  const canKinds = useCan("fleet.screens_kinds", canManageScreens(roles));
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
                    <td>
                      {s.unit
                        ? named(s.unit.name, lang)
                        : s.gouvernorat_code === null
                          ? t("screens.content.national")
                          : `${t("screens.content.gouvernorat")} · ${gouvernorats.nameOf(s.gouvernorat_code) ?? ""}`}
                    </td>
                    <td>
                      <span className={`pill tone-${s.online ? "green" : "slate"}`}>{t(s.online ? "screens.list.online" : "screens.list.offline")}</span>
                      {s.last_seen_at && <div className="muted">{t("screens.list.seen", { time: fmt.dateTime(s.last_seen_at) })}</div>}
                    </td>
                    <td>
                      {s.device_label ?? "—"}
                      {s.paired_by_name && <div className="muted">{t("screens.list.pairedBy", { name: s.paired_by_name })}</div>}
                    </td>
                    <td className="actions">
                      {canSet && (s.gouvernorat_code === null) === national && (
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
      <Items gouvernorat={gouvernorat} canWrite={canItems} canKinds={canKinds} />
    </div>
  );
}
