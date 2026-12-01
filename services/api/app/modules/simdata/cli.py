"""Take the [SIM] badge off, partly or wholly, when real data comes in (Yamen 2026-12-01). Run in the API image with
the API's environment (scripts/sim/sim-badge.sh does it through docker compose):

python -m app.modules.simdata.cli report  [SCOPE] [--json]
python -m app.modules.simdata.cli unmark  [SCOPE] [--apply --reason "..."] [--journal FILE]
python -m app.modules.simdata.cli purge   [SCOPE] [--apply --reason "..."] [--journal FILE]
python -m app.modules.simdata.cli undo    FILE [--apply]
python -m app.modules.simdata.cli env

SCOPE: --system weather,coastal  --table inv.kit_item,sensor.device  --gouvernorat 11,12  --id <uuid>,<uuid>
(no scope = every mark: the whole platform). ``unmark`` confirms records checked by their owner as real data (only
the marks registry.CONFIRMABLE allows); ``purge`` deletes simulated rows once real data replaces them. Without
``--apply`` nothing is written: the same plan is printed with its counts.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from app.core.db import dispose_engine, get_system_sessionmaker
from app.modules.simdata import service
from app.modules.simdata.service import Line, Scope

POLICY_AR = {"confirmable": "تثبيت أو حذف", "generated": "حذف فقط", "unclassified": "حذف فقط (غير مصنّف)"}
PARTIAL_AR = "تثبيت فقط (وسم جزئي)"
KIND_AR = {"flag": "عمود", "prefix": "بادئة", "source": "مصدر"}


def _split(value: str | None) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def _scope(args: argparse.Namespace) -> Scope:
    return Scope(
        systems=_split(args.system),
        tables=_split(args.table),
        gouvernorats=[int(v) for v in _split(args.gouvernorat)],
        ids=_split(args.id),
    )


def _print(lines: list[Line], *, done: bool) -> None:
    head = ["الوسم", "النظام", "النوع", "الإجراء الممكن", "المعلَّم", "ضمن النطاق"] + (["المنفَّذ"] if done else [])
    print(" | ".join(head))
    for x in lines:
        policy = PARTIAL_AR if x.kind == "flag" and not x.mark.endswith(".simulated") else POLICY_AR[x.policy]
        row = [x.mark, x.system, KIND_AR[x.kind], policy, str(x.marked), str(x.selected)]
        if done:
            row.append(str(x.done))
        print(" | ".join(row) + (f"   ← {x.note}" if x.note else ""))
    total = sum(x.selected for x in lines)
    print(f"\nالمجموع ضمن النطاق: {total}" + (f" · المنفَّذ: {sum(x.done for x in lines)}" if done else ""))


async def _run(args: argparse.Namespace) -> int:
    try:
        async with get_system_sessionmaker()() as session:
            if args.command == "env":
                for name, what, on in service.environment():
                    print(f"{'[SIM] مفعّل' if on else 'حقيقي/متوقف'} | {name} | {what}")
                return 0
            if args.command == "report":
                lines = await service.report(session, _scope(args))
                if not args.all:
                    lines = [x for x in lines if x.marked]
                if args.json:
                    print(json.dumps([x.__dict__ for x in lines], ensure_ascii=False, indent=1))
                else:
                    _print(lines, done=False)
                return 0
            if args.command == "undo":
                journal: dict[str, Any] = json.loads(Path(args.file).read_text(encoding="utf-8"))  # noqa: ASYNC240 (a CLI, one small file)
                lines = await service.undo(session, journal, apply=args.apply, reason=args.reason)
                _print(lines, done=args.apply)
                if not args.apply:
                    print("\nتجربة دون كتابة: أضف --apply للتنفيذ.")
                return 0
            scope = _scope(args)
            if args.id and len(scope.tables) != 1:
                print("--id يتطلب جدولا واحدا في --table", file=sys.stderr)
                return 2
            outcome = await service.apply(session, args.command, scope, apply=args.apply, reason=args.reason)
            _print(outcome.lines, done=args.apply)
            if not args.apply:
                print("\nتجربة دون كتابة: أضف --apply (ومعه --reason) للتنفيذ.")
            elif args.journal:
                Path(args.journal).write_text(json.dumps(outcome.journal, ensure_ascii=False, indent=1), "utf-8")  # noqa: ASYNC240 (a CLI, one small file)
                print(f"\nالسجل: {args.journal}" + (" (للتراجع: undo)" if args.command == "unmark" else ""))
            refused = [x for x in outcome.lines if x.note.startswith("رُفض")]
            return 1 if refused else 0
    finally:
        await dispose_engine()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.modules.simdata.cli", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("report", "unmark", "purge"):
        p = sub.add_parser(name)
        p.add_argument("--system", help="المخططات (الأنظمة)، مفصولة بفواصل: weather,coastal")
        p.add_argument("--table", help="الجداول schema.table مفصولة بفواصل")
        p.add_argument("--gouvernorat", help="رموز الولايات مفصولة بفواصل")
        p.add_argument("--id", help="معرّفات السجلات مفصولة بفواصل (مع جدول واحد)")
        if name == "report":
            p.add_argument("--json", action="store_true")
            p.add_argument("--all", action="store_true", help="كل الأوسمة، حتى الفارغة")
        else:
            p.add_argument("--apply", action="store_true", help="التنفيذ (دونه تجربة فقط)")
            p.add_argument("--reason", default="", help="سبب يُكتب في سجل التدقيق")
            p.add_argument("--journal", help="ملف JSON يُكتب فيه ما تغيّر")
    p = sub.add_parser("undo")
    p.add_argument("file")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--reason", default="")
    sub.add_parser("env")
    raise SystemExit(asyncio.run(_run(parser.parse_args())))


if __name__ == "__main__":
    main()
