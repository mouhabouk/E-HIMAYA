"""The monitoring dashboards (Grafana fed by Prometheus, Yamen 2026-12-07; docs/monitoring/grafana.md): the dashboards
are code and in sync with their builder, every one is listed by the API, the API metrics they read exist, and who
signs in to Grafana (and with which role) follows the permissions catalogue."""

import importlib.util
import json
import re
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import httpx
import pytest

from app.core import metrics
from app.core.config import get_settings
from app.modules.monitoring import router as monitoring
from tests.test_features import revoke, rule

Staff = Callable[..., dict[str, str]]
ROOT = Path(__file__).resolve().parents[3]
GRAFANA = ROOT / "infra/grafana"


def _builder() -> ModuleType:
    spec = importlib.util.spec_from_file_location("grafana_build", GRAFANA / "build.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_dashboards_are_the_builder_output() -> None:
    files = _builder().render()
    on_disk = {p.name: p.read_text(encoding="utf-8") for p in (GRAFANA / "dashboards").glob("*.json")}
    # Edit infra/grafana/build.py, then run it: the JSON files are never edited by hand.
    assert on_disk == files


def test_every_dashboard_is_listed_by_the_api_and_importable() -> None:
    uids = [json.loads(text)["uid"] for text in _builder().render().values()]
    assert [b.uid for b in monitoring.BOARDS] == uids
    assert [b.uid for b in monitoring.BOARDS if b.pulse] == ["ehimaya-pulse"]
    for text in _builder().render().values():
        board = json.loads(text)
        # Another Grafana imports them: every query names its data source through a variable, never a fixed uid.
        sources = {json.dumps(p.get("datasource")) for p in board["panels"] if p["type"] != "row"}
        assert sources <= {
            json.dumps({"type": "prometheus", "uid": "${datasource}"}),
            json.dumps({"type": "loki", "uid": "${loki}"}),
        }
        ids = [p["id"] for p in board["panels"]]
        assert len(ids) == len(set(ids))
        for p in board["panels"]:
            g = p["gridPos"]
            assert 0 <= g["x"] and g["x"] + g["w"] <= 24, (board["uid"], p["title"])


def test_the_api_metrics_the_dashboards_read_exist() -> None:
    exposed = {m.name for m in metrics.REGISTRY.collect()}
    text = "\n".join(_builder().render().values())
    used = set(re.findall(r"\behimaya_[a-z_]+", text))
    backup = {
        "ehimaya_backup_last_wal_timestamp_seconds",
        "ehimaya_backup_last_base_timestamp_seconds",
        "ehimaya_backup_base_count",
        "ehimaya_backup_archive_bytes",
    }
    script = (ROOT / "infra/backup/backup.sh").read_text(encoding="utf-8")
    assert all(name in script for name in backup)

    def known(name: str) -> bool:
        base = re.sub(r"_(bucket|total|count|sum)$", "", name)
        return name in backup or name in exposed or base in exposed

    assert [n for n in sorted(used) if not known(n)] == []


def test_the_areas_of_the_api_are_bounded() -> None:
    assert metrics.area_of("/api/v1/staff/crisis/axes/{axis_id}") == "staff/crisis"
    assert metrics.area_of("/api/v1/@crew/missions/{assignment_id}/par") == "crew/missions"
    assert metrics.area_of("/api/v1/reports") == "reports"
    assert metrics.area_of("/health/ready") == "health"
    assert metrics.area_of("unmatched") == "unmatched"
    assert metrics.method_of("PROPFIND") == "other"


async def test_the_places_follow_the_roles(client: httpx.AsyncClient, staff: Staff) -> None:
    sysadmin = staff(["sysadmin"], gouvernorat=None)
    operator = staff(["operator"], gouvernorat=61)
    governor = staff(["governor"], gouvernorat=61)
    assert (await client.get("/api/v1/staff/monitoring/technical", headers=sysadmin)).status_code == 200
    assert (await client.get("/api/v1/staff/monitoring/technical", headers=operator)).status_code == 403
    r = await client.get("/api/v1/staff/monitoring/room", headers=operator)
    assert r.status_code == 200, r.text
    assert [b["uid"] for b in r.json()["boards"]] == ["ehimaya-pulse"]
    assert (await client.get("/api/v1/staff/monitoring/command", headers=governor)).status_code == 200


async def test_who_signs_in_to_grafana(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "grafana_public_url", "https://grafana.example.tn/")
    url = "/api/v1/monitoring/grafana-user"
    r = await client.get(url, headers=staff(["sysadmin"], gouvernorat=None, preferred_username="sys"))
    assert r.status_code == 200, r.text
    assert (r.json()["grafana_role"], r.json()["places"], r.json()["login"]) == ("Admin", ["technical"], "sys")
    r = await client.get(url, headers=staff(["operator"], gouvernorat=61))
    assert (r.json()["grafana_role"], r.json()["places"]) == ("Viewer", ["command", "room"])
    # Nothing left to the person: Grafana refuses the sign-in.
    assert (await client.get(url, headers=staff(["inspector_general"], gouvernorat=None))).status_code == 403
    frames = (await client.get("/api/v1/staff/monitoring/room", headers=staff(["operator"], gouvernorat=61))).json()
    assert frames["url"] == "https://grafana.example.tn"


async def test_hidden_from_a_role_the_place_and_grafana_close(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = staff(["operator"], gouvernorat=61)
    created = []
    for key in ("map.room_grafana", "command.grafana"):
        r = await rule(client, staff, feature_key=key, effect="hide", target_kind="role", target="operator")
        assert r.status_code == 201, r.text
        created.append(r.json()["id"])
    try:
        r = await client.get("/api/v1/staff/monitoring/room", headers=operator)
        assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
        assert (await client.get("/api/v1/monitoring/grafana-user", headers=operator)).status_code == 403
        manager = staff(["ops_manager"], gouvernorat=61)
        assert (await client.get("/api/v1/staff/monitoring/room", headers=manager)).status_code == 200
    finally:
        for rule_id in created:
            await revoke(client, staff, rule_id)
    assert (await client.get("/api/v1/monitoring/grafana-user", headers=operator)).status_code == 200
