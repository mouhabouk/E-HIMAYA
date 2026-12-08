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
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import metrics
from app.core.config import get_settings
from app.modules.monitoring import statistics, stats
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
    root = GRAFANA / "dashboards"
    on_disk = {str(p.relative_to(root)): p.read_text(encoding="utf-8") for p in root.rglob("*.json")}
    # Edit infra/grafana/build.py, then run it: the JSON files are never edited by hand.
    assert on_disk == files


def test_every_dashboard_is_listed_by_the_api_and_importable() -> None:
    rendered = _builder().render()
    uids = [json.loads(text)["uid"] for text in rendered.values()]
    assert [b.uid for b in stats.BOARDS] == uids
    # Each in the folder of its audience: «tech» (Admin and Editor only) or «ops» (rooms and committees).
    assert [name.split("/")[0] for name in rendered] == [b.folder for b in stats.BOARDS]
    assert [b.uid for b in stats.BOARDS if b.security] == ["ehimaya-admin", "ehimaya-identity"]
    for text in rendered.values():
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


def test_the_builder_and_the_catalogue_name_the_same_statistics() -> None:
    assert _builder().STATS == stats.STAT_KEYS
    assert stats.SECURITY_STATS == {"services", "accounts", "logins", "alerts"}


def _queries(board: dict) -> list[tuple[str, str]]:
    return [
        (p["title"], t["expr"])
        for p in board["panels"]
        for t in p.get("targets", [])
        if t.get("datasource", p.get("datasource", {})).get("type") == "prometheus"
    ]


def test_every_panel_keeps_only_what_the_account_may_see() -> None:
    """Every Prometheus query of the admin's screen and of the rooms' and committees' boards is guarded by the
    account's allowance (ehimaya_grafana_allow), and every gouvernorat figure of the ops boards by its scope."""
    builder = _builder()
    for name, text in builder.render().items():
        board = json.loads(text)
        guarded = 'ehimaya_grafana_allow{login="${__user.login}",board="' + board["uid"] + '"'
        for title, expr in _queries(board):
            assert guarded in expr, (board["uid"], title)
        if not name.startswith("ops/"):
            continue
        # No server, service or error rate on a room's or a committee's board (Yamen, 2026-12-07).
        assert not re.search(r"\b(up|node_|container_|ehimaya_http_)", text), name
        for title, expr in _queries(board):
            for gov_metric in re.findall(
                r"\b(ehimaya_(?:crisis|incidents|resources|gov_performance|weather|reports"
                r"|committee|clients)[a-z_]*)\b",
                expr,
            ):
                if gov_metric in {"ehimaya_crisis_updated_timestamp_seconds", "ehimaya_weather_simulated"}:
                    continue
                assert "ehimaya_grafana_scope" in expr, (board["uid"], title, gov_metric)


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
    # A room never sees a technical board (Yamen, 2026-12-07: «لا نجد لمستعمل قاعة إظهار لحالة الخوادم»).
    assert [b["uid"] for b in r.json()["boards"]] == ["ehimaya-operations"]
    r = await client.get("/api/v1/staff/monitoring/command", headers=governor)
    assert r.status_code == 200, r.text
    boards = r.json()["boards"]
    assert [b["uid"] for b in boards] == ["ehimaya-committee-regional", "ehimaya-operations"]
    assert "var-gov=" in boards[0]["path"]
    minister = staff(["minister"], gouvernorat=None)
    r = await client.get("/api/v1/staff/monitoring/command", headers=minister)
    assert [b["uid"] for b in r.json()["boards"]] == [
        "ehimaya-committee-national",
        "ehimaya-committee-regional",
        "ehimaya-operations",
    ]
    r = await client.get("/api/v1/staff/monitoring/technical", headers=sysadmin)
    assert [b["uid"] for b in r.json()["boards"]][:2] == ["ehimaya-admin", "ehimaya-intake"]
    # The security administrator: the administrator's screen and the sign-ins, nothing else (item E).
    security = staff(["security_admin"], gouvernorat=None)
    r = await client.get("/api/v1/staff/monitoring/technical", headers=security)
    assert [b["uid"] for b in r.json()["boards"]] == ["ehimaya-admin", "ehimaya-identity"]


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
    r = await client.get(url, headers=staff(["security_admin"], gouvernorat=None, preferred_username="sec"))
    assert (r.json()["grafana_role"], r.json()["places"]) == ("Editor", ["technical"])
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


async def test_a_hidden_board_leaves_the_frames(client: httpx.AsyncClient, staff: Staff) -> None:
    governor = staff(["governor"], gouvernorat=61)
    r = await rule(
        client, staff, feature_key="grafana.board_operations", effect="hide", target_kind="role", target="governor"
    )
    assert r.status_code == 201, r.text
    rule_id = r.json()["id"]
    try:
        r = await client.get("/api/v1/staff/monitoring/command", headers=governor)
        assert [b["uid"] for b in r.json()["boards"]] == ["ehimaya-committee-regional"]
    finally:
        await revoke(client, staff, rule_id)


def _samples(name: str) -> set[tuple[tuple[str, str], ...]]:
    return {
        tuple(sorted(s.labels.items()))
        for m in metrics.REGISTRY.collect()
        for s in m.samples
        if s.name == name and s.value == 1
    }


async def test_the_allowances_follow_the_catalogue(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    """The loop «statistics» publishes, for each account seen in Grafana, what the catalogue leaves to it."""
    url = "/api/v1/monitoring/grafana-user"
    for roles, gov, login in (
        (["operator"], 61, "op61"),
        (["security_admin"], None, "sec"),
        (["sysadmin"], None, "sys"),
    ):
        r = await client.get(url, headers=staff(roles, gouvernorat=gov, preferred_username=login))
        assert r.status_code == 200, r.text
    await statistics.snapshot(session)
    allow = _samples("ehimaya_grafana_allow")

    def of(login: str) -> set[tuple[str, str]]:
        return {(d["board"], d["stat"]) for d in (dict(x) for x in allow) if d["login"] == login}

    assert {s for _, s in of("sec")} == {"services", "accounts", "logins", "alerts"}
    assert {b for b, _ in of("sec")} == {"ehimaya-admin", "ehimaya-identity"}
    assert ("ehimaya-admin", "server") in of("sys")
    scope = {dict(x)["code"] for x in _samples("ehimaya_grafana_scope") if dict(x)["login"] == "op61"}
    assert scope == {"61"}
    sys_scope = {dict(x)["code"] for x in _samples("ehimaya_grafana_scope") if dict(x)["login"] == "sys"}
    assert {"0", "61", "11"} <= sys_scope


# Hardening (Yamen, 2026-12-08; docs/monitoring/grafana.md §8): no call out, internal only, pinned images.
OFFLINE = {
    "GF_ANALYTICS_REPORTING_ENABLED": "false",
    "GF_ANALYTICS_CHECK_FOR_UPDATES": "false",
    "GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES": "false",
    "GF_ANALYTICS_FEEDBACK_LINKS_ENABLED": "false",
    "GF_NEWS_NEWS_FEED_ENABLED": "false",
    "GF_SECURITY_DISABLE_GRAVATAR": "true",
    "GF_SNAPSHOTS_EXTERNAL_ENABLED": "false",
    "GF_CLOUD_MIGRATION_ENABLED": "false",
    "GF_PUBLIC_DASHBOARDS_ENABLED": "false",
    "GF_PLUGINS_PREINSTALL_DISABLED": "true",
    "GF_PLUGINS_PREINSTALL_AUTO_UPDATE": "false",
    "GF_PLUGINS_PLUGIN_ADMIN_ENABLED": "false",
    "GF_PLUGINS_PUBLIC_KEY_RETRIEVAL_DISABLED": "true",
}


def _prod_service(name: str) -> dict[str, object]:
    """One service of infra/compose.prod.yml, read as text: its image, whether it publishes ports, its environment."""
    text = (ROOT / "infra/compose.prod.yml").read_text(encoding="utf-8")
    block = re.search(rf"^  {re.escape(name)}:\n((?:    .*\n|\s*\n)+)", text, re.M)
    assert block is not None, name
    body = block.group(1)
    image = re.search(r"^    image: (\S+)", body, re.M)
    env = dict(re.findall(r"^      ([A-Z][A-Z0-9_]+): \"?(.*?)\"?$", body, re.M))
    return {
        "image": image.group(1) if image else "",
        "ports": re.search(r"^    ports:", body, re.M),
        "environment": env,
    }


def test_grafana_calls_nothing_outside_the_server() -> None:
    env = _prod_service("grafana")["environment"]
    assert isinstance(env, dict)
    assert {k: env.get(k) for k in OFFLINE} == OFFLINE
    assert not any(k.startswith("GF_INSTALL_PLUGINS") or k == "GF_PLUGINS_PREINSTALL" for k in env)
    csp = env["GF_SECURITY_CONTENT_SECURITY_POLICY_TEMPLATE"]
    assert "grafana.com" not in csp and "img-src *" not in csp


def test_grafana_and_prometheus_stay_internal_and_pinned() -> None:
    for name in ("grafana", "grafana-init", "prometheus"):
        service = _prod_service(name)
        assert service["ports"] is None, name
        assert re.fullmatch(r"[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}", str(service["image"])), name
    # The DMZ edge never carries Grafana's name.
    for f in ("Caddyfile", "compose.dmz.yml"):
        assert "GRAFANA" not in (ROOT / "infra/dmz" / f).read_text(encoding="utf-8").upper(), f
    # The inner Caddy refuses Grafana from the DMZ host and from outside GRAFANA_ALLOW, before proxying.
    caddy = (ROOT / "infra/caddy/Caddyfile").read_text(encoding="utf-8")
    site = caddy[caddy.index("{$GRAFANA_HOST} {") :]
    site = site[: site.index("\n}\n")]
    assert "@dmz remote_ip {$DMZ_PROXY_IP}" in site and "not remote_ip {$GRAFANA_ALLOW}" in site
    assert site.index("handle @dmz") < site.index("reverse_proxy grafana:3000")
    assert site.index("handle @outside") < site.index("reverse_proxy grafana:3000")
    env = _prod_service("caddy")["environment"]
    assert isinstance(env, dict)
    assert env["GRAFANA_ALLOW"].startswith("${GRAFANA_ALLOW:-") and env["DMZ_PROXY_IP"].startswith("${DMZ_PROXY_IP:-")


def test_the_image_mirror_holds_every_docker_hub_image() -> None:
    spec = importlib.util.spec_from_file_location("image_mirror", ROOT / "scripts/install/image-mirror.py")
    assert spec is not None and spec.loader is not None
    mirror = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mirror)
    images = mirror.pinned_images()
    hub = [r for r in images if mirror.split(r)[0] == "docker.io"]
    for name in ("grafana/grafana:", "prom/prometheus:", "prom/alertmanager:", "grafana/loki:", "caddy:"):
        assert any(r.startswith(name) for r in hub), name
    assert mirror.split("caddy:2.11-alpine@sha256:" + "0" * 64) == ("docker.io", "library/caddy", "sha256:" + "0" * 64)
    assert mirror.split("gcr.io/cadvisor/cadvisor:v1@sha256:" + "1" * 64)[:2] == ("gcr.io", "cadvisor/cadvisor")
    assert mirror.split("prom/prometheus:v3@sha256:" + "2" * 64)[1] == "prom/prometheus"
