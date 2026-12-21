"""The interventions register imported from Excel or CSV (Yamen, 2026-12-08): the preview before loading, one row per
NUM_SEQUENTIEL whatever the number of loads, the monthly file over the previous ones, the imada found in the address
(never stored), the counts of agents and vehicles, and the CSV variants Excel writes.

Every line here is made up [SIM]; the real registers of the regional directorates never enter the repository."""

import io
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from openpyxl import Workbook
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.snacr import cli, domain, service

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/snacr"
ARIANA = 12
YEARS = (2043, 2044)
SEQ = 990_000_000  # far from the numbers of the other tests
# The layout of the Office's register (the Ariana file of 2022–2025, 30 columns).
HEAD = [
    "NUM_SEQUENTIEL", "DATE_D", "HEURE_D", "DATE_F", "HEURE_F", "12h du jours", "DATE_S", "HEURE_S", "DATE_AR_SP",
    "HEURE_AR_SP", "DATE_R", "HEURE_R", "DUREE_INTERVENTION", "TEMPS_MIS_EN_ROUTE", "STR_CODE_STRUCTURE",
    "NOM_DIREC_REG", "DESIGANTION", "DESIG_DELEG", "DESIGNATION", "DESIGNATION_1", "DESIGNATION_2", "NOM_BRIGADE",
    "ADRESSE", "INTERV_OUI_NON", "NUM_PRIMAIRE", "NBR_EQUIP", "NBR_AGENT", "VEHICULES", "REMARQUE", "DESC_FINALE",
]  # fmt: skip


def _line(n: int, called: str, delegation: str, address: str, agents: Any = 3, travel: int | None = 6) -> list[Any]:
    d = datetime.fromisoformat(called)
    out, there, back = d + timedelta(minutes=1), None, d + timedelta(minutes=50)
    if travel is not None:
        there = out + timedelta(minutes=travel)
    hm = lambda t: "" if t is None else t.strftime(" %H:%M")  # noqa: E731
    return [
        SEQ + n, d, hm(d), back, hm(back), "S", out, hm(out), there, hm(there), back, hm(back), 50, travel, 17,
        "أريانة", "الإدارة الجهوية بأريانة", delegation, "الإسعاف في غير حوادث المرور", "", "SAP", "اريانة المدينة",
        address, "نعم", 1, 1, agents, f"99999,{agents},x,y,z", "[SIM] ملاحظة سرية", None,
    ]  # fmt: skip


def _xlsx(rows: list[list[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(HEAD)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_place_words_and_imada() -> None:
    assert domain.place_words("حي النصر 01 أريانة") == "حي النصر 1 اريانه"
    assert domain.place_words("النصر2") == "النصر 2"
    places = domain.places_from(
        [(12, "أريانة")],
        [(12, 1201, "أريانة المدينة"), (12, 1206, "رواد")],
        [],
        [(12, 1201, "120101", "النصر 1"), (12, 1201, "120102", "النصر 2"), (12, 1206, "120601", "برج الطويل"),
         (12, 1206, "120602", "رواد")],
    )  # fmt: skip
    assert places.sector(12, 1201, "حي النصر 02 قرب الجامع") == "120102"
    # Another délégation's imada, the only one the address names in the gouvernorat.
    assert places.sector(12, 1201, "طريق برج الطويل") == "120601"
    assert places.sector(12, 1201, "شارع الاستقلال") is None and places.sector(12, None, "") is None


def test_times_counts_and_csv_variants() -> None:
    row = {"called": "03/02/2043", "called_h": " 14:05"}
    assert domain.moment_of(row, "called") == datetime(2043, 2, 3, 14, 5, tzinfo=domain.TUNIS)
    full = {"called": datetime(2043, 2, 3, 9, 1), "called_h": " 14:05"}
    assert domain.moment_of(full, "called") == datetime(2043, 2, 3, 9, 1, tzinfo=domain.TUNIS)
    assert domain._count("3") == 3 and domain._count(2.0) == 2 and domain._count("0") is None
    assert domain._count("") is None and domain._count("x") is None and domain._count(900) is None
    body = (
        "NUM_SEQUENTIEL;DATE_D;HEURE_D;NOM_DIREC_REG;DESIG_DELEG;DESIGNATION\n1;03/02/2043; 14:05;أريانة;رواد;الإنقاذ\n"
    )
    for data in (body.encode("utf-8-sig"), body.encode("cp1256")):
        (record,) = list(domain.read("x.csv", data))
        assert record["seq"] == "1" and record["delegation"] == "رواد" and record["called_h"] == " 14:05"


def test_wrong_times_are_repaired_from_the_line_or_left_out() -> None:
    """The rule of every file (Yamen, 2026-12-08): call ≤ departure ≤ arrival ≤ end ≤ return."""
    at = lambda s: datetime.fromisoformat(s).replace(tzinfo=domain.TUNIS)  # noqa: E731
    stages = ("2043-01-09T04:40", "2043-01-09T04:46", "2043-01-09T01:00", "2043-01-09T06:00", "2043-01-09T06:00")
    times = tuple(at(x) for x in stages)
    # The arrival typed wrong: the vehicle whose times hold together gives it.
    packed = "51101,2,09-01-2043 04:46,09-01-2043 04:47,09-01-2043 06:00 | 51379,2,09-01-2043 05:20,09-01-2043 01:00,"
    fixed, changed = domain.repair_times({"vehicles_packed": packed + "09-01-2043 06:00"}, times) or ((), [])
    assert changed == ["arrived"] and fixed[2] == at("2043-01-09T04:47")
    # The arrival a day too late, nothing else to go on: the same time a day earlier.
    late = (times[0], times[1], at("2043-01-10T04:52"), times[3], times[4])
    fixed, changed = domain.repair_times({}, late) or ((), [])
    assert changed == ["arrived"] and fixed[2] == at("2043-01-09T04:52")
    # The end from the duration of the intervention.
    end = (times[0], times[1], at("2043-01-09T04:52"), at("2043-01-08T02:00"), None)
    fixed, changed = domain.repair_times({"duration": "80"}, end) or ((), [])
    assert changed == ["ended"] and fixed[3] == at("2043-01-09T06:00")
    # The arrival before the departure, nothing in the line to correct it: the departure + 10 minutes (Yamen), never
    # after the end.
    early = (times[0], times[1], at("2043-01-09T04:42"), None, None)
    assert domain.times_problem(early) == ("arrived", "before")
    fixed, changed = domain.repair_times({}, early) or ((), [])
    assert changed == ["arrived_estimated"] and fixed[2] == at("2043-01-09T04:56")
    soon = (times[0], times[1], at("2043-01-09T04:42"), at("2043-01-09T04:50"), at("2043-01-09T04:50"))
    fixed, changed = domain.repair_times({}, soon) or ((), [])
    assert changed == ["arrived_estimated"] and fixed[2] == at("2043-01-09T04:50")
    # An arrival before the call, no departure: nothing to go on, left out.
    assert domain.repair_times({}, (times[0], None, at("2043-01-09T03:00"), None, None)) is None
    # A missing time stays missing.
    assert domain.repair_times({}, (times[0], None, None, None, None)) == ((times[0], None, None, None, None), [])


async def test_preview_then_upsert_by_number(client: httpx.AsyncClient, staff: Staff, session: AsyncSession) -> None:
    central = staff(["central_committee"], gouvernorat=None)
    await session.execute(text("DELETE FROM snacr.dataset WHERE year = ANY(:y)"), {"y": list(YEARS)})
    await session.execute(text("DELETE FROM snacr.intervention WHERE seq_num BETWEEN :a AND :b"),
                          {"a": SEQ, "b": SEQ + 999})  # fmt: skip
    await session.commit()
    imada = (
        await session.execute(
            text("SELECT code, name_ar FROM geo.sector WHERE delegation_id = 1206 ORDER BY length(name_ar) DESC")
        )
    ).first()
    assert imada is not None
    rows = [
        _line(1, "2043-01-05T10:00", "رواد", f"حي {imada.name_ar} قرب المدرسة"),
        _line(2, "2043-06-05T22:00", "اريانة مدينة", "شارع غير معروف", agents=""),
        _line(3, "2044-01-02T08:00", "منيهلة", "", travel=None),
        _line(3, "2044-01-02T08:30", "منيهلة", ""),  # the same number twice: the last line wins
    ]
    body = _xlsx(rows)

    # Only the national level previews and loads; the preview writes nothing.
    r = await client.post(f"{URL}/datasets/preview", params={"file_name": "s.xlsx"}, content=body,
                          headers=staff(["ops_manager"]))  # fmt: skip
    assert r.status_code == 403
    r = await client.post(f"{URL}/datasets/preview", params={"file_name": "s.xlsx"}, content=body, headers=central)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["read"] == 4 and p["kept"] == 3 and p["skipped"] == {"seq_repeated": 1}  # the later line of 3 stays
    assert [(y["year"], y["rows"], y["new"], y["existing"]) for y in p["years"]] == [(2043, 2, 2, 0), (2044, 1, 1, 0)]
    assert p["located"] == 1 and p["crew_missing"] == 1 and p["flags"].get("arrival_missing") == 1
    assert (await session.execute(text("SELECT count(*) FROM snacr.dataset WHERE year = ANY(:y)"),
                                  {"y": list(YEARS)})).scalar() == 0  # fmt: skip

    # Loaded twice: the same rows, none doubled.
    for _ in range(2):
        r = await client.post(f"{URL}/datasets", params={"file_name": "s.xlsx", "mode": "upsert"}, content=body,
                              headers=central)  # fmt: skip
        assert r.status_code == 201, r.text
    assert {d["year"]: (d["rows"], d["quality"]["added"], d["quality"]["updated"]) for d in r.json()["datasets"]} == {
        2043: (2, 0, 2),
        2044: (1, 0, 1),
    }
    stored = (
        await session.execute(
            text(
                "SELECT seq_num, sector_code, crew_count, vehicle_count, returned_at, called_at, delegation_id "
                "FROM snacr.intervention WHERE seq_num BETWEEN :a AND :b ORDER BY seq_num"
            ),
            {"a": SEQ, "b": SEQ + 999},
        )
    ).all()
    assert [s.seq_num - SEQ for s in stored] == [1, 2, 3]
    assert stored[0].sector_code == imada.code and stored[1].sector_code is None
    assert (stored[0].crew_count, stored[0].vehicle_count, stored[1].crew_count) == (3, 1, None)
    assert stored[2].called_at.astimezone(domain.TUNIS).minute == 30 and stored[0].returned_at is not None
    assert stored[1].delegation_id == 1201  # «اريانة مدينة» is أريانة المدينة
    everything = (await session.execute(text("SELECT * FROM snacr.intervention WHERE seq_num BETWEEN :a AND :b"),
                                        {"a": SEQ, "b": SEQ + 999})).mappings().all()  # fmt: skip
    assert all("سرية" not in str(dict(x)) and "المدرسة" not in str(dict(x)) for x in everything)

    # The next month: one new intervention, one corrected; the others stay.
    month = _xlsx([_line(2, "2043-06-05T22:00", "اريانة مدينة", "شارع غير معروف", agents=4),
                   _line(4, "2043-07-01T12:00", "رواد", "")])  # fmt: skip
    r = await client.post(f"{URL}/datasets/preview", params={"file_name": "m.xlsx"}, content=month, headers=central)
    assert [(y["new"], y["existing"], y["loaded"]) for y in r.json()["years"]] == [(1, 1, 2)]
    r = await client.post(f"{URL}/datasets", params={"file_name": "m.xlsx", "mode": "upsert"}, content=month,
                          headers=central)  # fmt: skip
    (year,) = r.json()["datasets"]
    assert (year["rows"], year["quality"]["added"], year["quality"]["updated"]) == (3, 1, 1)
    assert year["quality"]["by_gouvernorat"][str(ARIANA)]["rows"] == 3
    crew = (await session.execute(text("SELECT crew_count FROM snacr.intervention WHERE seq_num = :s"),
                                  {"s": SEQ + 2})).scalar()  # fmt: skip
    assert crew == 4

    # A line without a number cannot be matched again, so «upsert» leaves it out.
    unnumbered = _line(5, "2043-08-01T12:00", "رواد", "")
    unnumbered[0] = None
    two = _xlsx([unnumbered, _line(6, "2043-08-02T12:00", "رواد", "")])
    r = await client.post(f"{URL}/datasets", params={"file_name": "n.xlsx", "mode": "upsert"}, content=two,
                          headers=central)  # fmt: skip
    assert r.status_code == 201 and r.json()["datasets"][0]["quality"]["skipped"] == {"seq_missing": 1}


@pytest.mark.parametrize("apply", [False, True])
async def test_cli_previews_then_loads_a_folder(
    tmp_path: Path, session: AsyncSession, apply: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "ariana.xlsx").write_bytes(_xlsx([_line(7, "2044-03-01T10:00", "سكرة", "")]))
    (tmp_path / "~$ariana.xlsx").write_bytes(b"lock")  # Excel's lock file is skipped
    (tmp_path / "notes.txt").write_text("x")
    disposed: list[bool] = []

    async def keep_engine() -> None:  # the tests share the engine
        disposed.append(True)

    monkeypatch.setattr(cli, "dispose_engine", keep_engine)
    report = await cli.run([tmp_path], apply, "upsert")
    assert [e["file"] for e in report] == ["ariana.xlsx"] and disposed
    assert report[0]["preview"]["years"][0]["year"] == 2044
    stored = (await session.execute(text("SELECT count(*) FROM snacr.intervention WHERE seq_num = :s"),
                                    {"s": SEQ + 7})).scalar()  # fmt: skip
    assert stored == int(apply) and ("loaded" in report[0]) is apply
    if apply:
        await session.execute(text("DELETE FROM snacr.dataset WHERE year = ANY(:y)"), {"y": list(YEARS)})
        await session.commit()


async def test_cli_writes_a_corrected_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    good = _line(11, "2044-04-01T10:00", "رواد", "")
    late = _line(12, "2044-04-01T11:00", "رواد", "")
    late[8] = late[8] + timedelta(days=1)  # the arrival a day too late
    wrong = _line(13, "2044-04-01T12:00", "رواد", "")
    wrong[1] = wrong[8] + timedelta(minutes=1)  # the call after the arrival: nothing repairs it
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "r.xlsx").write_bytes(_xlsx([good, late, wrong]))

    async def keep_engine() -> None:
        return None

    monkeypatch.setattr(cli, "dispose_engine", keep_engine)
    (entry,) = await cli.clean([tmp_path / "in"], tmp_path / "out")
    assert entry["kept"] == 2 and entry["dropped"] == {"times_invalid": 1} and entry["repaired"] == {"arrived": 1}
    from openpyxl import load_workbook

    book = load_workbook(entry["corrected_file"])
    assert book.sheetnames == ["Sheet1", "الأسطر المصلحة", "الأسطر المحذوفة"]
    kept = list(book["Sheet1"].iter_rows(values_only=True))
    assert kept[0] == tuple(HEAD) and [r[0] - SEQ for r in kept[1:]] == [11, 12]
    assert kept[2][8] == late[8] - timedelta(days=1) and kept[2][13] == 6  # TEMPS_MIS_EN_ROUTE again
    dropped = list(book["الأسطر المحذوفة"].iter_rows(values_only=True))
    assert dropped[1][1] == SEQ + 13 and "أوقات متناقضة" in dropped[1][0]
    # The corrected copy is clean: nothing more to repair or leave out.
    (again,) = await cli.clean([Path(entry["corrected_file"])], tmp_path / "out2")
    assert again["kept"] == 2 and again["dropped"] == {} and again["repaired"] == {}


def _estimated_marks(path: Path) -> dict[Any, Any]:
    return {r["seq"]: r.get("estimated") for r in domain.read(path.name, path.read_bytes())}


async def test_estimated_arrival_counts_the_intervention_not_its_time(
    tmp_path: Path, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Yamen, 2026-12-21: a line whose arrival became the departure + 10 minutes is loaded and counted, never measured;
    the corrected copy keeps that mark through its sheet of repaired lines, as loading the original would."""
    good = _line(21, "2044-05-01T10:00", "رواد", "")
    estimated = _line(22, "2044-05-01T11:00", "رواد", "")
    estimated[8] = estimated[6] - timedelta(minutes=3)  # arrived before leaving: nothing in the line corrects it
    estimated[13] = None
    (tmp_path / "in").mkdir()
    original = tmp_path / "in" / "r.xlsx"
    original.write_bytes(_xlsx([good, estimated]))

    async def keep_engine() -> None:
        return None

    monkeypatch.setattr(cli, "dispose_engine", keep_engine)
    (entry,) = await cli.clean([tmp_path / "in"], tmp_path / "out")
    corrected = Path(entry["corrected_file"])
    assert _estimated_marks(corrected) == {SEQ + 21: None, SEQ + 22: True}
    assert _estimated_marks(original) == {SEQ + 21: None, SEQ + 22: None}

    for source in (original, corrected):  # the original and its corrected copy load the same rows and flags
        await cli.run([source], True, "upsert")
        found = (
            await session.execute(
                text(
                    f"SELECT i.seq_num, 'arrival_estimated' = ANY(i.flags), {service._VALID} "  # noqa: S608
                    "FROM snacr.intervention i WHERE i.seq_num = ANY(:s) ORDER BY 1"
                ),
                {"s": [SEQ + 21, SEQ + 22]},
            )
        ).all()
        assert [tuple(r) for r in found] == [(SEQ + 21, False, True), (SEQ + 22, True, False)]
    await session.execute(text("DELETE FROM snacr.dataset WHERE year = ANY(:y)"), {"y": list(YEARS)})
    await session.commit()
