import { useFormat } from "../lib/hooks";

export interface ColumnSeries {
  key: string;
  label: string;
  /** A tone of the design system (`--tone-*`). */
  tone: string;
}

export interface ColumnGroup {
  key: string;
  label: string;
  /** One value per series, in the order of the series. */
  values: number[];
}

/**
 * Vertical columns by month, one or two series side by side (the Sfax app's monthly charts): each column carries its
 * value, each month its name. The figure is described for screen readers by its caption; the table beside it holds
 * the same numbers.
 */
export function MonthColumns({ caption, series, groups, emptyText }: { caption: string; series: ColumnSeries[]; groups: ColumnGroup[]; emptyText: string }) {
  const fmt = useFormat();
  const max = Math.max(0, ...groups.flatMap((g) => g.values));
  return (
    <figure className="month-cols" aria-label={caption}>
      <figcaption className="month-cols__caption">
        <span>{caption}</span>
        {series.length > 1 && (
          <span className="month-cols__legend">
            {series.map((s) => (
              <span key={s.key}>
                <span className="month-cols__swatch" style={{ background: `var(--tone-${s.tone})` }} aria-hidden="true" /> {s.label}
              </span>
            ))}
          </span>
        )}
      </figcaption>
      {max === 0 ? (
        <p className="muted">{emptyText}</p>
      ) : (
        <div className="month-cols__plot" aria-hidden="true">
          {groups.map((g) => (
            <div key={g.key} className="month-cols__group">
              <div className="month-cols__bars">
                {g.values.map((v, i) => (
                  <div key={series[i]?.key ?? i} className="month-cols__col">
                    <span className="month-cols__value">{fmt.decimal(v)}</span>
                    <span className="month-cols__bar" style={{ blockSize: `calc((100% - 1rem) * ${v / max})`, background: `var(--tone-${series[i]?.tone ?? "slate"})` }} />
                  </div>
                ))}
              </div>
              <span className="month-cols__label">{g.label}</span>
            </div>
          ))}
        </div>
      )}
    </figure>
  );
}
