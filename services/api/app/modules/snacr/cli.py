"""Load the interventions register of the regional directorates, one file after the other (Yamen, 2026-12-08: «إذا نجح
الأمر مع ملف ولاية أريانة جهّز سكريبت لجلب باقي الولايات»). Run in the API image with the API's environment:

python -m app.modules.snacr.cli clean FILE_OR_FOLDER... --out DIR   # a corrected copy of each file, nothing loaded
python -m app.modules.snacr.cli load FILE_OR_FOLDER...               # preview each file: nothing is written
python -m app.modules.snacr.cli load FILE_OR_FOLDER... --apply       # then load them, by NUM_SEQUENTIEL

«clean» applies the rule of every file (Yamen, 2026-12-08: a wrong line is repaired from what the same line says
elsewhere, else left out): it writes «<name>-corrected.xlsx» with the same columns, the repaired times and counts, and
two more sheets, the repaired lines and the lines left out with their reason, for a person to decide before loading.

A folder stands for every .xlsx and .csv file in it. Each file is read as the Office exports it (the layout of the
Ariana register, ``domain.COLUMNS``); the gouvernorat of each line comes from NOM_DIREC_REG, not from the file name.
Loading is the same as the «تحميل» button of the archive tab (``service.load``): each line replaces the intervention of
the same number and the others stay, so the file of each month is loaded again without a doubled row. The files stay
where they are: they are real operational data and never belong in the repository.
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook

from app.core.db import dispose_engine, get_system_sessionmaker
from app.modules.audit import service as audit
from app.modules.snacr import domain, service

ACTOR = "system:snacr-cli"
SUFFIXES = (".xlsx", ".csv")


def files_of(paths: list[Path]) -> list[Path]:
    """The files named, and the .xlsx / .csv files of the folders named, in name order (Excel lock files skipped)."""
    out: list[Path] = []
    for path in paths:
        if path.is_dir():
            out.extend(
                sorted(p for p in path.iterdir() if p.suffix.lower() in SUFFIXES and not p.name.startswith("~$"))
            )
        else:
            out.append(path)
    return out


def summary(found: dict[str, Any]) -> dict[str, Any]:
    """The lines of the preview a technician reads before loading."""
    return {
        "read": found["read"],
        "kept": found["kept"],
        "skipped": found["skipped"],
        "arrival_missing": found["flags"].get("arrival_missing", 0),
        "arrival_estimated": found["flags"].get("arrival_estimated", 0),  # counted, left out of the arrival times
        "crew_missing": found["crew_missing"],
        "located_in_imada": found["located"],
        "names_to_tie": found["unmatched"][:20],
        "years": [{k: y[k] for k in ("year", "rows", "new", "existing", "without_number")} for y in found["years"]],
    }


async def run(paths: list[Path], apply: bool, mode: service.Mode) -> list[dict[str, Any]]:
    report: list[dict[str, Any]] = []
    try:
        for path in files_of(paths):
            entry: dict[str, Any] = {"file": path.name}
            try:
                records = list(domain.read(path.name, path.read_bytes()))
                async with get_system_sessionmaker()() as session:
                    entry["preview"] = summary(await service.preview(session, records))
                    if apply:
                        loaded = []
                        for year in service.years_in(records):
                            dataset = await service.load(
                                session, year, records, "office", path.name, ACTOR, None, mode=mode
                            )
                            loaded.append(dataset)
                            await audit.record(
                                session,
                                actor=ACTOR,
                                action="snacr.dataset_imported",
                                target=f"snacr_dataset:{year}",
                                details={
                                    "rows": dataset.rows,
                                    "file_name": path.name,
                                    "mode": mode,
                                    "added": dataset.quality.get("added"),
                                    "updated": dataset.quality.get("updated"),
                                    "skipped": dataset.quality.get("skipped"),
                                },
                            )
                        await session.commit()
                        entry["loaded"] = [
                            {
                                "year": d.year,
                                "rows_in_year": d.rows,
                                "added": d.quality.get("added"),
                                "updated": d.quality.get("updated"),
                            }
                            for d in loaded
                        ]
            except domain.FileError as exc:
                entry["error"] = exc.code if exc.detail is None else f"{exc.code}: {exc.detail}"
            except OSError as exc:
                entry["error"] = f"file_unreadable: {exc.strerror}"
            report.append(entry)
            print(json.dumps(entry, ensure_ascii=False, indent=2), flush=True)
    finally:
        await dispose_engine()
    return report


# The columns «clean» rewrites for each stage: the date and time, and its separate hour.
TIME_COLUMNS = {
    "called": ("DATE_D", "HEURE_D"),
    "departed": ("DATE_S", "HEURE_S"),
    "arrived": ("DATE_AR_SP", "HEURE_AR_SP"),
    "ended": ("DATE_F", "HEURE_F"),
    "returned": ("DATE_R", "HEURE_R"),
}
REASONS_AR = {
    "times_invalid": "أوقات متناقضة لا يمكن إصلاحها من معطيات السطر",
    "called_missing": "تاريخ البلاغ مفقود",
    "nature_unknown": "طبيعة التدخل غير معروفة",
    "gouvernorat_unknown": "الولاية غير معروفة",
    "seq_repeated": "رقم التدخل مكرر (أُبقي آخر سطر)",
}
STAGES_AR = {
    "called": "البلاغ",
    "departed": "الخروج",
    "arrived": "الوصول",
    "ended": "النهاية",
    "returned": "الرجوع",
    "crew": "عدد الأعوان",
    "arrived_estimated": domain.ESTIMATE_LABEL,
}


def _local(at: datetime | None) -> datetime | None:
    return at.astimezone(domain.TUNIS).replace(tzinfo=None) if at is not None else None


def _minutes_between(a: datetime | None, b: datetime | None) -> int | None:
    return round((b - a).total_seconds() / 60) if a is not None and b is not None else None


def clean_file(path: Path, out_dir: Path, places: domain.Places) -> dict[str, Any]:
    """Write the corrected copy of ``path`` in ``out_dir`` and say what changed."""
    rows = domain.rows_of(path.name, path.read_bytes())
    try:
        headings = [str(h or "") for h in next(rows)]
    except StopIteration as exc:
        raise domain.FileError("file_empty") from exc
    where = domain._heading_map(headings)
    col = {h.strip().upper(): i for i, h in enumerate(headings)}
    book = Workbook(write_only=True)
    kept_sheet = book.create_sheet("Sheet1")
    repaired_sheet = book.create_sheet(domain.REPAIRED_SHEET)
    dropped_sheet = book.create_sheet("الأسطر المحذوفة")
    kept_sheet.append(headings)
    repaired_sheet.append(["NUM_SEQUENTIEL", "ما أُصلح", "قبل", "بعد"])
    dropped_sheet.append(["السبب", *headings])
    quality = domain.Quality()
    lines: dict[Any, list[Any]] = {}
    for values in rows:
        if values is None or all(v in (None, "") for v in values):
            continue
        values = list(values) + [None] * (len(headings) - len(values))
        record = {key: values[i] for key, i in where.items()}
        before = dict(quality.skipped)
        repaired_before = dict(quality.repaired)
        row = domain.clean(record, places, quality)
        if row is None:
            why = next(k for k, n in quality.skipped.items() if n != before.get(k, 0))
            reason = REASONS_AR.get(why, why)
            if why == "times_invalid":
                found = domain.times_problem(tuple(domain.moment_of(record, k) for k in domain.STAGES))
                if found is not None:
                    stage, kind = found
                    reason += f": {STAGES_AR[stage]} " + ("قبل الوقت الذي يسبقه" if kind == "before" else
                                                          "بعيد جدًا عن الوقت الذي يسبقه")  # fmt: skip
            dropped_sheet.append([reason, *values])
            continue
        changed = [k for k, n in quality.repaired.items() if n != repaired_before.get(k, 0)]
        if changed:
            old, new = [], []
            times = dict(zip(domain.STAGES, (row.called_at, row.departed_at, row.arrived_at, row.ended_at,
                                             row.returned_at), strict=True))  # fmt: skip
            for stage in changed:
                if stage == "crew":
                    i = col.get("NBR_AGENT")
                    if i is not None:
                        old.append(f"{STAGES_AR[stage]}: {values[i] or '—'}")
                        values[i] = row.crew_count
                        new.append(f"{STAGES_AR[stage]}: {row.crew_count}")
                    continue
                date_col, hour_col = TIME_COLUMNS["arrived" if stage == "arrived_estimated" else stage]
                at = _local(times["arrived" if stage == "arrived_estimated" else stage])
                if date_col in col:
                    was = values[col[date_col]]
                    old.append(f"{STAGES_AR[stage]}: {was if was not in (None, '') else '—'}")
                    values[col[date_col]] = at
                    new.append(f"{STAGES_AR[stage]}: {at:%Y-%m-%d %H:%M}" if at else f"{STAGES_AR[stage]}: —")
                if hour_col in col:
                    values[col[hour_col]] = at.strftime(" %H:%M") if at else None
            if any(st != "crew" for st in changed):
                if "DUREE_INTERVENTION" in col:
                    values[col["DUREE_INTERVENTION"]] = _minutes_between(row.called_at, row.ended_at)
                if "TEMPS_MIS_EN_ROUTE" in col:
                    values[col["TEMPS_MIS_EN_ROUTE"]] = _minutes_between(row.departed_at, row.arrived_at)
            repaired_sheet.append([row.seq_num, "، ".join(STAGES_AR[c] for c in changed), " | ".join(old),
                                   " | ".join(new)])  # fmt: skip
        key = row.seq_num if row.seq_num is not None else object()
        if key in lines:
            dropped_sheet.append([REASONS_AR["seq_repeated"], *lines[key]])
            quality.skip("seq_repeated")
            quality.kept -= 1
        lines[key] = values
    for values in lines.values():
        kept_sheet.append(values)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{path.stem}-corrected.xlsx"
    book.save(target)
    out = quality.out()
    return {
        "file": path.name,
        "corrected_file": str(target),
        "read": out["read"],
        "kept": len(lines),
        "dropped": out["skipped"],
        "repaired": out["repaired"],
        "repaired_lines": out["flags"].get("times_repaired", 0),
        "arrival_missing": out["flags"].get("arrival_missing", 0),
        "names_to_tie": out["unmatched"][:20],
    }


async def clean(paths: list[Path], out_dir: Path) -> list[dict[str, Any]]:
    report: list[dict[str, Any]] = []
    try:
        async with get_system_sessionmaker()() as session:
            places = await service.places(session)
        for path in files_of(paths):
            try:
                entry = clean_file(path, out_dir, places)
            except domain.FileError as exc:
                entry = {"file": path.name, "error": exc.code if exc.detail is None else f"{exc.code}: {exc.detail}"}
            report.append(entry)
            print(json.dumps(entry, ensure_ascii=False, indent=2), flush=True)
    finally:
        await dispose_engine()
    return report


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.modules.snacr.cli", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    cleaning = commands.add_parser("clean", help="write a corrected copy of each file, nothing loaded")
    cleaning.add_argument("paths", nargs="+", type=Path, help="register files (.xlsx, .csv) or folders holding them")
    cleaning.add_argument("--out", type=Path, required=True, help="folder of the corrected copies")
    loading = commands.add_parser("load", help="preview each file, and load it with --apply")
    loading.add_argument("paths", nargs="+", type=Path, help="register files (.xlsx, .csv) or folders holding them")
    loading.add_argument("--apply", action="store_true", help="load the files after the preview (default: preview)")
    loading.add_argument(
        "--mode",
        choices=("upsert", "merge", "year"),
        default="upsert",
        help="upsert: by NUM_SEQUENTIEL (default); merge: replace the file's gouvernorats in each year; year: replace "
        "each year",
    )
    args = parser.parse_args()
    if args.command == "clean":
        report = asyncio.run(clean(args.paths, args.out))
    else:
        report = asyncio.run(run(args.paths, args.apply, args.mode))
    if not report:
        print("no .xlsx or .csv file found", file=sys.stderr)
    sys.exit(1 if not report or any("error" in e for e in report) else 0)


if __name__ == "__main__":
    main()
