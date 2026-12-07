#!/usr/bin/env python3
"""Builds the Grafana dashboards of the platform (infra/grafana/dashboards/*.json) from this one file.

    python3 infra/grafana/build.py           write the JSON files
    python3 infra/grafana/build.py --check   exit 1 when a file differs from what this script writes (CI, tests)

Dashboards as code (Yamen, 2026-12-07; docs/monitoring/grafana.md): the platform's Grafana provisions them read-only,
and the Office's own Grafana imports the same files (Dashboards → New → Import): every query names its data source
through the variables ``datasource`` (Prometheus) and ``loki`` (Loki), so another Grafana picks its own.

The colours are the platform's (docs/design-system.md §2: navy, red for SOS and errors only, orange, green, purple,
teal, sky); Grafana draws them in its dark theme (wall screens) or its light theme (``?theme=light``), as the
dashboard asks. Standard library only.
"""

import json
import sys
from pathlib import Path
from typing import Any

OUT = Path(__file__).resolve().parent / "dashboards"
PROM = {"type": "prometheus", "uid": "${datasource}"}
LOKI = {"type": "loki", "uid": "${loki}"}

NAVY, RED, ORANGE, GREEN = "#1F3FA0", "#D7141A", "#F08C00", "#188038"
PURPLE, TEAL, SKY, PINK, AMBER = "#7838A0", "#00806A", "#1976D2", "#C2185B", "#F5B400"
BRIGHT = {"navy": "#3D63DD", "sky": "#1E9BF0", "teal": "#00B894", "green": "#22B455", "purple": "#9B59D0"}

# Arabic names of the report categories (app/modules/reports/domain.py) and of the services (Prometheus jobs).
CATEGORIES = {
    "sos": "استغاثة SOS",
    "fire": "حريق",
    "flood": "فيضان",
    "traffic_accident": "حادث مرور",
    "drowning": "غرق",
    "landslide": "انزلاق أرضي",
    "chemical_leak": "تسرّب كيميائي",
    "medical": "إسعاف",
    "earthquake": "زلزال",
    "other": "أخرى",
}
JOBS = {
    "api": "الواجهة البرمجية",
    "worker": "العامل",
    "mediamtx": "البث MediaMTX",
    "keycloak": "الهوية Keycloak",
    "backup": "النسخ الاحتياطي",
    "node": "الخادم",
    "cadvisor": "الحاويات",
    "prometheus": "Prometheus",
    "alertmanager": "Alertmanager",
    "grafana": "Grafana",
}


class Board:
    """A dashboard. ``folder`` is who may open it in Grafana itself (Yamen, 2026-12-07: «الاحصائيات تظهر حسب دور
    المستعمل»): ``tech`` (the system and security administrators only) or ``ops`` (the rooms and the committees)."""

    def __init__(
        self, uid: str, title: str, description: str, tags: list[str], refresh: str = "30s", folder: str = "tech"
    ) -> None:
        self.uid, self.title, self.description, self.tags, self.refresh = uid, title, description, tags, refresh
        self.folder = folder
        self.variables: list[dict[str, Any]] = []
        self.time_from = "now-6h"
        # The statistic of the panels added next (monitoring/stats.py): each Prometheus query keeps only what the
        # catalogue allows the account looking at it (guard).
        self.stat: str | None = None
        self.panels: list[dict[str, Any]] = []
        self.y = 0
        self.x = 0
        self.row_h = 0

    def add(self, panel: dict[str, Any], w: int, h: int) -> None:
        if self.stat is not None:
            for t in panel.get("targets", []):
                own = t.pop("stat", self.stat)
                if t.get("datasource") == PROM:
                    t["expr"] = guard(t["expr"], self.uid, own)
            defaults = panel.setdefault("fieldConfig", {"defaults": {}, "overrides": []})["defaults"]
            defaults.setdefault("noValue", "محجوب أو لا معطى")
        if self.x + w > 24:
            self.y += self.row_h
            self.x, self.row_h = 0, 0
        panel["id"] = len(self.panels) + 1
        panel["gridPos"] = {"x": self.x, "y": self.y, "w": w, "h": h}
        self.panels.append(panel)
        self.x += w
        self.row_h = max(self.row_h, h)

    def row(self, title: str) -> None:
        if self.x:
            self.y += self.row_h
        self.x, self.row_h = 0, 0
        self.panels.append(
            {
                "id": len(self.panels) + 1,
                "type": "row",
                "title": title,
                "collapsed": False,
                "panels": [],
                "gridPos": {"x": 0, "y": self.y, "w": 24, "h": 1},
            }
        )
        self.y += 1

    def json(self) -> dict[str, Any]:
        variables = [
            {
                "name": "datasource",
                "label": "Prometheus",
                "type": "datasource",
                "query": "prometheus",
                "current": {"text": "Prometheus", "value": "prometheus"},
                "hide": 0,
                "refresh": 1,
                "options": [],
            },
            {
                "name": "loki",
                "label": "Loki",
                "type": "datasource",
                "query": "loki",
                "current": {"text": "Loki", "value": "loki"},
                "hide": 2,
                "refresh": 1,
                "options": [],
            },
            *self.variables,
        ]
        return {
            "uid": self.uid,
            "title": self.title,
            "description": self.description,
            "tags": ["e-himaya", self.folder, *self.tags],
            "editable": False,
            "graphTooltip": 1,
            "refresh": self.refresh,
            "schemaVersion": 41,
            "time": {"from": self.time_from, "to": "now"},
            "timepicker": {"refresh_intervals": ["10s", "30s", "1m", "5m", "15m"]},
            "timezone": "browser",
            "fiscalYearStartMonth": 0,
            "liveNow": False,
            "weekStart": "monday",
            "templating": {"list": variables},
            "annotations": {
                "list": [
                    {
                        "builtIn": 1,
                        "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                        "enable": True,
                        "hide": True,
                        "iconColor": "rgba(0, 211, 255, 1)",
                        "name": "Annotations & Alerts",
                        "type": "dashboard",
                    }
                ]
            },
            "links": [
                {
                    "title": "ء-حماية",
                    "type": "dashboards",
                    "tags": ["e-himaya", self.folder],
                    "asDropdown": True,
                    "includeVars": False,
                    "keepTime": True,
                }
            ],
            "panels": self.panels,
            "version": 1,
        }


# ------------------------------------------------------------------------------------------------ who sees what
# Every statistic is a key of the permissions catalogue (services/api/app/modules/monitoring/stats.py, the same list;
# tests/test_grafana.py keeps them equal). The API's loop «statistics» publishes, for each account that signed in to
# Grafana, ehimaya_grafana_allow{login, board, stat} (what the catalogue leaves to it) and ehimaya_grafana_scope{login,
# code} (its gouvernorats): a query keeps nothing the account may not see, whatever the address typed in Grafana.
USER = 'login="${__user.login}"'
STATS = (
    "crisis_level", "casualties", "evacuation", "incidents", "means", "needs", "decisions", "sitreps",
    "committee_directives", "volunteers", "drownings", "weight", "reports", "response_time", "weather", "flagged",
    "services", "server", "online", "accounts", "logins", "loops", "queues", "backup", "alerts", "streams", "traffic",
)


def guard(expr: str, board: str, stat: str) -> str:
    assert stat in STATS, stat
    allow = f'(ehimaya_grafana_allow{{{USER},board="{board}",stat="{stat}"}} == 1)'
    for top in ("sort_desc(", "sort("):
        if expr.startswith(top) and expr.endswith(")"):
            return f"{top}({expr[len(top):-1]}) and on () {allow})"
    return f"({expr}) and on () {allow}"


def sc(selector: str) -> str:
    """A series selector kept to the gouvernorats of the account looking at it."""
    return f"({selector} and on (code) (ehimaya_grafana_scope{{{USER}}} == 1))"


# ------------------------------------------------------------------------------------------------ panel helpers


def target(expr: str, legend: str = "", *, instant: bool = False, ref: str = "A", fmt: str = "time_series") -> dict:
    out: dict[str, Any] = {"datasource": PROM, "expr": expr, "refId": ref, "legendFormat": legend or "__auto"}
    if instant:
        out.update({"instant": True, "range": False})
    if fmt != "time_series":
        out["format"] = fmt
    return out


def steps(*pairs: tuple[float | None, str]) -> dict:
    return {"mode": "absolute", "steps": [{"color": c, "value": v} for v, c in pairs]}


def stat(
    title: str,
    expr: str,
    *,
    unit: str = "short",
    color: str = NAVY,
    thresholds: dict | None = None,
    decimals: int | None = None,
    description: str = "",
    spark: bool = False,
    mappings: list | None = None,
    text_size: int | None = None,
) -> dict:
    defaults: dict[str, Any] = {
        "unit": unit,
        "color": {"mode": "thresholds"},
        "thresholds": thresholds or steps((None, color)),
        "mappings": mappings or [],
    }
    if decimals is not None:
        defaults["decimals"] = decimals
    options: dict[str, Any] = {
        "colorMode": "background",
        "graphMode": "area" if spark else "none",
        "justifyMode": "center",
        "textMode": "value",
        "orientation": "auto",
        "wideLayout": True,
        "showPercentChange": False,
        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
    }
    if text_size:
        options["text"] = {"valueSize": text_size}
    return {
        "type": "stat",
        "title": title,
        "description": description,
        "datasource": PROM,
        "targets": [target(expr, instant=not spark)],
        "fieldConfig": {"defaults": defaults, "overrides": []},
        "options": options,
    }


def timeseries(
    title: str,
    targets: list[dict],
    *,
    unit: str = "short",
    stack: bool = False,
    bars: bool = False,
    description: str = "",
    overrides: list | None = None,
    palette: str = "palette-classic",
    thresholds_line: float | None = None,
    min0: bool = True,
    legend: str = "list",
) -> dict:
    custom: dict[str, Any] = {
        "drawStyle": "bars" if bars else "line",
        "lineWidth": 2,
        "lineInterpolation": "smooth",
        "fillOpacity": 70 if bars else 28,
        "gradientMode": "opacity" if not bars else "hue",
        "showPoints": "never",
        "spanNulls": True,
        "stacking": {"mode": "normal" if stack else "none", "group": "A"},
        "axisBorderShow": False,
        "axisPlacement": "auto",
        "barAlignment": 0,
        "thresholdsStyle": {"mode": "line+area" if thresholds_line is not None else "off"},
    }
    defaults: dict[str, Any] = {"unit": unit, "color": {"mode": palette}, "custom": custom}
    if min0:
        defaults["min"] = 0
    if thresholds_line is not None:
        defaults["thresholds"] = steps((None, "transparent"), (thresholds_line, RED))
    return {
        "type": "timeseries",
        "title": title,
        "description": description,
        "datasource": PROM,
        "targets": targets,
        "fieldConfig": {"defaults": defaults, "overrides": overrides or []},
        "options": {
            "legend": {
                "showLegend": True,
                "displayMode": legend,
                "placement": "right" if legend == "table" else "bottom",
                "calcs": ["mean", "max", "lastNotNull"] if legend == "table" else [],
            },
            "tooltip": {"mode": "multi", "sort": "desc"},
        },
    }


def bargauge(
    title: str,
    expr: str,
    legend: str,
    *,
    unit: str = "short",
    scheme: str = "continuous-BlPu",
    orientation: str = "horizontal",
    description: str = "",
    decimals: int | None = 0,
    max_value: float | None = None,
    thresholds: dict | None = None,
) -> dict:
    defaults: dict[str, Any] = {
        "unit": unit,
        "min": 0,
        "color": {"mode": "thresholds"} if thresholds else {"mode": scheme},
        "thresholds": thresholds or steps((None, NAVY)),
    }
    if decimals is not None:
        defaults["decimals"] = decimals
    if max_value is not None:
        defaults["max"] = max_value
    return {
        "type": "bargauge",
        "title": title,
        "description": description,
        "datasource": PROM,
        "targets": [target(expr, legend, instant=True, fmt="time_series")],
        "fieldConfig": {"defaults": defaults, "overrides": []},
        "options": {
            "displayMode": "gradient",
            "orientation": orientation,
            "valueMode": "color",
            "namePlacement": "auto",
            "showUnfilled": True,
            "sizing": "auto",
            "minVizHeight": 16,
            "minVizWidth": 8,
            "maxVizHeight": 300,
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "legend": {"showLegend": False},
        },
    }


def donut(
    title: str, expr: str, legend: str, *, unit: str = "short", description: str = "", colors=None, names=None
) -> dict:
    overrides = [
        {
            "matcher": {"id": "byName", "options": name},
            "properties": [
                {"id": "color", "value": {"mode": "fixed", "fixedColor": c}},
                *([{"id": "displayName", "value": names[name]}] if names and name in names else []),
            ],
        }
        for name, c in (colors or {}).items()
    ]
    return {
        "type": "piechart",
        "title": title,
        "description": description,
        "datasource": PROM,
        "targets": [target(expr, legend, instant=True)],
        "fieldConfig": {"defaults": {"unit": unit, "color": {"mode": "palette-classic"}}, "overrides": overrides},
        "options": {
            "pieType": "donut",
            "displayLabels": ["percent"],
            "legend": {"showLegend": True, "displayMode": "table", "placement": "right", "values": ["value", "percent"]},
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "tooltip": {"mode": "single", "sort": "none"},
        },
    }


def gauge(title: str, expr: str, *, unit: str, thresholds: dict, max_value: float, description: str = "") -> dict:
    return {
        "type": "gauge",
        "title": title,
        "description": description,
        "datasource": PROM,
        "targets": [target(expr, instant=True)],
        "fieldConfig": {
            "defaults": {"unit": unit, "min": 0, "max": max_value, "color": {"mode": "thresholds"}, "thresholds": thresholds},
            "overrides": [],
        },
        "options": {
            "showThresholdLabels": False,
            "showThresholdMarkers": True,
            "sizing": "auto",
            "minVizHeight": 75,
            "minVizWidth": 75,
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        },
    }


def job_names() -> list[dict]:
    return [{"type": "value", "options": {k: {"text": v} for k, v in JOBS.items()}}]


def up_timeline() -> dict:
    return {
        "type": "state-timeline",
        "title": "حالة الخدمات عبر الزمن",
        "description": "up لكل خدمة يجمعها Prometheus: أخضر تعمل، أحمر لا تجيب.",
        "datasource": PROM,
        "targets": [target("max by (job) (up)", "{{job}}")],
        "fieldConfig": {
            "defaults": {
                "color": {"mode": "thresholds"},
                "thresholds": steps((None, RED), (1, GREEN)),
                "mappings": [
                    {"type": "value", "options": {"0": {"text": "متوقفة", "color": RED}, "1": {"text": "تعمل", "color": GREEN}}}
                ],
                "custom": {"fillOpacity": 80, "lineWidth": 0},
            },
            "overrides": [
                {"matcher": {"id": "byName", "options": job}, "properties": [{"id": "displayName", "value": name}]}
                for job, name in JOBS.items()
            ],
        },
        "options": {
            "showValue": "never",
            "mergeValues": True,
            "rowHeight": 0.8,
            "alignValue": "center",
            "legend": {"showLegend": False},
            "tooltip": {"mode": "single", "sort": "none"},
        },
    }


def alerts_table() -> dict:
    return {
        "type": "table",
        "title": "التنبيهات النشطة",
        "description": "قواعد infra/monitoring/alerts.yml التي تنطلق الآن (Alertmanager يرسلها بالبريد).",
        "datasource": PROM,
        "targets": [target('max by (alertname, severity) (ALERTS{alertstate="firing"})', instant=True, fmt="table")],
        "fieldConfig": {
            "defaults": {"custom": {"align": "auto", "cellOptions": {"type": "auto"}}, "noValue": "لا تنبيه نشط"},
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "severity"},
                    "properties": [
                        {"id": "displayName", "value": "الخطورة"},
                        {
                            "id": "mappings",
                            "value": [
                                {
                                    "type": "value",
                                    "options": {
                                        "critical": {"text": "حرجة", "color": RED},
                                        "warning": {"text": "تحذير", "color": ORANGE},
                                    },
                                }
                            ],
                        },
                        {"id": "custom.cellOptions", "value": {"type": "color-background", "mode": "gradient"}},
                    ],
                },
                {"matcher": {"id": "byName", "options": "alertname"}, "properties": [{"id": "displayName", "value": "التنبيه"}]},
            ],
        },
        "transformations": [{"id": "organize", "options": {"excludeByName": {"Time": True, "Value": True}}}],
        "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}},
    }


def logs_errors() -> dict:
    return {
        "type": "bargauge",
        "title": "أسطر الأخطاء حسب الخدمة (Loki، ساعة)",
        "description": "يحتاج ملف logs (Loki و Alloy). التفاصيل في صفحة «سجلات المنظومة».",
        "datasource": LOKI,
        "targets": [
            {
                "datasource": LOKI,
                "expr": 'sum by (service) (count_over_time({service=~".+", level=~"error|critical"}[1h]))',
                "legendFormat": "{{service}}",
                "queryType": "instant",
                "refId": "A",
            }
        ],
        "fieldConfig": {"defaults": {"min": 0, "color": {"mode": "continuous-YlRd"}, "unit": "short"}, "overrides": []},
        "options": {
            "displayMode": "gradient",
            "orientation": "horizontal",
            "valueMode": "color",
            "showUnfilled": True,
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        },
    }


def category_overrides() -> list[dict]:
    colors = {"sos": RED, "fire": ORANGE, "flood": SKY, "traffic_accident": AMBER, "medical": GREEN}
    out = []
    for code, name in CATEGORIES.items():
        props: list[dict] = [{"id": "displayName", "value": name}]
        if code in colors:
            props.append({"id": "color", "value": {"mode": "fixed", "fixedColor": colors[code]}})
        out.append({"matcher": {"id": "byName", "options": code}, "properties": props})
    return out


RECEIVED = "ehimaya_reports_received_total"
REQ = "ehimaya_http_requests_total"
DUR = "ehimaya_http_request_duration_seconds_bucket"
INGEST = "ehimaya_report_ingest_seconds_bucket"


# ------------------------------------------------------------------------------------------------ dashboards


SURFACES = {
    "dashboard": "لوحة القيادة",
    "centre_screen": "شاشة المركز",
    "staff_app": "تطبيق الأعوان",
    "survey_app": "تطبيق المسح",
    "portal": "البوابة",
    "citizen_app": "تطبيق المواطن",
}


def admin() -> Board:
    """The system administrator's own screen (Yamen, 2026-12-07: «شاشة مدير النظام خاصة جدا نجد بها حالة النظام وكل
    أداة وحالتها وعدد المتصلين وعدد الحسابات»): D1 to D10 of the approved proposal."""
    b = Board(
        "ehimaya-admin",
        "ء-حماية · شاشة مدير النظام",
        "حالة المنظومة في شاشة واحدة: الخدمات والأدوات، الخادم، المتصلون الآن، الحسابات، الدخول، الحلقات الخلفية، "
        "الطوابير، النسخ الاحتياطي، التنبيهات والأخطاء، البث. لمدير النظام (ومسؤول الأمن لما يخصّه).",
        ["admin"],
    )
    # D1 services and tools
    b.stat = "services"
    b.add(stat("الخدمات العاملة", "sum(up)", color=GREEN, description="عدد الخدمات التي تجيب Prometheus."), 3, 4)
    b.add(stat("خدمات متوقفة", "count(up == 0) or vector(0)", thresholds=steps((None, GREEN), (1, RED)), decimals=0), 3, 4)
    # D3 connected now
    b.stat = "online"
    b.add(stat("المتصلون الآن", "sum(ehimaya_clients_online) or vector(0)", color=BRIGHT["sky"], decimals=0, spark=True, description="الشاشات والهواتف التي زامنت في الدقائق الخمس الأخيرة."), 3, 4)
    # D4 accounts
    b.stat = "accounts"
    b.add(stat("حسابات الأعوان", 'sum(ehimaya_accounts{kind="staff"}) or vector(0)', color=NAVY, decimals=0), 3, 4)
    b.add(stat("حسابات موقوفة", 'sum(ehimaya_accounts{kind="staff_disabled"}) or vector(0)', thresholds=steps((None, TEAL), (1, ORANGE)), decimals=0), 3, 4)
    b.add(stat("حسابات المواطنين", 'sum(ehimaya_accounts{kind=~"citizen_citizen|citizen_organization"}) or vector(0)', color=PURPLE, decimals=0), 3, 4)
    # D5 sign-ins
    b.stat = "logins"
    ev = "keycloak_user_events_total"
    b.add(stat("دخول فاشل (ساعة)", f'sum(increase({ev}{{event="login",error!=""}}[1h])) or vector(0)', thresholds=steps((None, TEAL), (10, ORANGE), (50, RED)), decimals=0, spark=True), 3, 4)
    # D6 loops
    b.stat = "loops"
    b.add(stat("حلقات موقوفة", "count(ehimaya_worker_loop_running == 0) or vector(0)", thresholds=steps((None, GREEN), (1, ORANGE)), decimals=0, description="حلقات العامل التي أوقفها مدير النظام بإيقاف فكرتها."), 3, 4)
    b.stat = "services"
    b.add(up_timeline(), 12, 9)
    b.stat = "online"
    b.add(
        bargauge("المتصلون حسب الواجهة", "sort_desc(sum by (surface) (ehimaya_clients_online))", "{{surface}}", scheme="continuous-BlPu")
        | {"fieldConfig": {"defaults": {"min": 0, "decimals": 0, "color": {"mode": "continuous-BlPu"}}, "overrides": rename(SURFACES)}},
        6,
        9,
    )
    b.add(bargauge("المتصلون حسب الولاية", "sort_desc(topk(12, sum by (gov) (ehimaya_clients_online)))", "{{gov}}", scheme="continuous-GrYlRd"), 6, 9)
    # D2 server
    b.stat = "server"
    pct = steps((None, GREEN), (70, ORANGE), (90, RED))
    b.add(gauge("المعالج", NODE_CPU, unit="percent", thresholds=pct, max_value=100), 4, 6)
    b.add(gauge("الذاكرة", NODE_MEM, unit="percent", thresholds=pct, max_value=100), 4, 6)
    b.add(gauge("أكثر الأقراص امتلاء", NODE_DISK, unit="percent", thresholds=pct, max_value=100), 4, 6)
    b.add(bargauge("أكثر الحاويات استهلاكا للمعالج", f'sort_desc(topk(8, sum by ({SVC}) (rate(container_cpu_usage_seconds_total{{{SVC}!=""}}[5m])) * 100))', f"{{{{{SVC}}}}}", unit="percent", scheme="continuous-GrYlRd", decimals=1), 6, 6)
    b.add(bargauge("أكثر الحاويات استهلاكا للذاكرة", f'sort_desc(topk(8, sum by ({SVC}) (container_memory_working_set_bytes{{{SVC}!=""}})))', f"{{{{{SVC}}}}}", unit="bytes", scheme="continuous-BlPu", decimals=None), 6, 6)
    # D4 accounts by gouvernorat, D5 sign-ins over time
    b.stat = "accounts"
    b.add(bargauge("حسابات الأعوان حسب الولاية", 'sort_desc(topk(12, sum by (gov) (ehimaya_staff_accounts)))', "{{gov}}", scheme="continuous-BlPu"), 6, 8)
    b.stat = "logins"
    b.add(
        timeseries(
            "الدخول الناجح والفاشل",
            [
                target(f'sum(increase({ev}{{event="login",error=""}}[15m])) or vector(0)', "ناجح", ref="A"),
                target(f'sum(increase({ev}{{event="login",error!=""}}[15m])) or vector(0)', "فاشل", ref="B"),
            ],
            bars=True,
            overrides=[
                {"matcher": {"id": "byName", "options": n}, "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
                for n, c in (("ناجح", GREEN), ("فاشل", RED))
            ],
        ),
        6,
        8,
    )
    # D6 loops, D7 queues
    b.stat = "loops"
    loops = {
        "type": "table",
        "title": "الحلقات الخلفية",
        "description": "كل حلقات العامل وحالتها: تعمل، أو موقوفة (فكرتها موقوفة من صفحة الصلاحيات). الموقوفة أولا.",
        "datasource": PROM,
        "targets": [target("max by (loop) (ehimaya_worker_loop_running)", instant=True, fmt="table")],
        "transformations": [
            {"id": "organize", "options": {"excludeByName": {"Time": True}, "renameByName": {"loop": "الحلقة", "Value": "الحالة"}}},
            {"id": "sortBy", "options": {"sort": [{"field": "الحالة"}]}},
        ],
        "fieldConfig": {
            "defaults": {"custom": {"align": "center", "cellOptions": {"type": "auto"}}},
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "الحالة"},
                    "properties": [
                        {"id": "mappings", "value": [{"type": "value", "options": {"0": {"text": "موقوفة", "color": SLATE}, "1": {"text": "تعمل", "color": GREEN}}}]},
                        {"id": "custom.cellOptions", "value": {"type": "color-background", "mode": "basic"}},
                        {"id": "custom.width", "value": 110},
                    ],
                }
            ],
        },
        "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}},
    }
    b.add(loops, 6, 8)
    b.stat = "queues"
    b.add(
        timeseries(
            "الطوابير والإشعارات الفاشلة",
            [
                target("sum by (outbox) (ehimaya_outbox_backlog)", "{{outbox}}", ref="A"),
                target("sum(ehimaya_ai_queue_depth)", "الذكاء الاصطناعي", ref="B"),
                target("sum(increase(ehimaya_notify_failures_total[15m])) or vector(0)", "إشعارات فاشلة", ref="C"),
            ],
        ),
        6,
        8,
    )
    # D8 backups, D10 streams, traffic
    b.stat = "backup"
    b.add(stat("عمر آخر WAL", "time() - max(ehimaya_backup_last_wal_timestamp_seconds)", unit="s", thresholds=steps((None, GREEN), (300, ORANGE), (900, RED)), decimals=0), 4, 5)
    b.add(stat("آخر نسخة أساسية منذ", "time() - max(ehimaya_backup_last_base_timestamp_seconds)", unit="s", thresholds=steps((None, GREEN), (26 * 3600, RED)), decimals=0), 4, 5)
    b.stat = "streams"
    b.add(stat("مسارات بث جاهزة", 'sum(paths{state="ready"}) or vector(0)', color=BRIGHT["teal"], decimals=0, spark=True), 4, 5)
    b.stat = "traffic"
    b.add(stat("طلبات في الثانية", f"sum(rate({REQ}[5m]))", unit="reqps", color=PURPLE, decimals=1, spark=True), 4, 5)
    b.add(stat("زمن الاستقبال p95", f"histogram_quantile(0.95, sum by (le) (rate({INGEST}[5m])))", unit="s", thresholds=steps((None, TEAL), (1, ORANGE), (2, RED)), decimals=2), 4, 5)
    b.add(stat("أخطاء الخادم 5xx", f'100 * (sum(rate({REQ}{{code="5xx"}}[5m])) or vector(0)) / clamp_min(sum(rate({REQ}[5m])), 1e-9)', unit="percent", thresholds=steps((None, GREEN), (0.5, ORANGE), (2, RED)), decimals=2), 4, 5)
    # D9 alerts and log errors
    b.stat = "alerts"
    b.add(alerts_table(), 12, 8)
    b.add(logs_errors(), 12, 8)
    return b


SLATE_COLOR = "#8A94A8"
SLATE = SLATE_COLOR


def intake() -> Board:
    b = Board(
        "ehimaya-intake",
        "ء-حماية · استقبال البلاغات ونداءات الاستغاثة",
        "مسار البلاغ من التطبيق إلى القاعدة: العدد، الزمن مقابل هدف الثانيتين، البلاغات المعلّمة للتحقق.",
        ["intake", "sos"],
    )
    b.stat = "traffic"
    b.add(stat("بلاغات اليوم", f"sum(increase({RECEIVED}[24h])) or vector(0)", color=NAVY, decimals=0, spark=True), 4, 5)
    b.add(stat("SOS اليوم", f'sum(increase({RECEIVED}{{category="sos"}}[24h])) or vector(0)', color=RED, decimals=0, spark=True), 4, 5)
    b.add(stat("بلاغات الساعة", f"sum(increase({RECEIVED}[1h])) or vector(0)", color=BRIGHT["sky"], decimals=0, spark=True), 4, 5)
    b.add(
        stat("معلّمة للتحقق (24 ساعة)", "sum(increase(ehimaya_reports_flagged_total[24h])) or vector(0)", color=ORANGE, decimals=0),
        4,
        5,
    )
    b.add(
        stat(
            "تجاوز ميزانية المجهولين",
            "sum(increase(ehimaya_anonymous_budget_exceeded_total[24h])) or vector(0)",
            color=PURPLE,
            decimals=0,
        ),
        4,
        5,
    )
    b.add(
        gauge(
            "p95 مقابل الهدف (2 ث)",
            f"histogram_quantile(0.95, sum by (le) (rate({INGEST}[5m])))",
            unit="s",
            thresholds=steps((None, GREEN), (1, ORANGE), (2, RED)),
            max_value=3,
        ),
        4,
        5,
    )
    b.add(
        timeseries(
            "زمن الاستقبال: p50 و p95 و p99",
            [
                target(f"histogram_quantile(0.5, sum by (le) (rate({INGEST}[5m])))", "p50", ref="A"),
                target(f"histogram_quantile(0.95, sum by (le) (rate({INGEST}[5m])))", "p95", ref="B"),
                target(f"histogram_quantile(0.99, sum by (le) (rate({INGEST}[5m])))", "p99", ref="C"),
            ],
            unit="s",
            thresholds_line=2,
            palette="palette-classic",
        ),
        12,
        9,
    )
    b.add(
        timeseries(
            "البلاغات حسب الصنف (في الدقيقة)",
            [target(f"sum by (category) (rate({RECEIVED}[5m])) * 60", "{{category}}")],
            bars=True,
            stack=True,
            overrides=category_overrides(),
        ),
        12,
        9,
    )
    b.add(
        bargauge(
            "أسباب التعليم للتحقق (24 ساعة)",
            "sort_desc(sum by (reason) (increase(ehimaya_reports_flagged_total[24h])))",
            "{{reason}}",
            scheme="continuous-YlRd",
        ),
        8,
        8,
    )
    b.add(
        bargauge(
            "الوسائط المحجورة حسب السبب (24 ساعة)",
            "sort_desc(sum by (reason) (increase(ehimaya_media_quarantined_total[24h])))",
            "{{reason}}",
            scheme="continuous-RdYlGr",
        ),
        8,
        8,
    )
    b.add(
        timeseries(
            "أخطاء الاستقبال 5xx",
            [target('sum(rate(ehimaya_http_server_errors_total{area="reports"}[5m])) * 60', "5xx في الدقيقة")],
            overrides=[{"matcher": {"id": "byFrameRefID", "options": "A"}, "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": RED}}]}],
        ),
        8,
        8,
    )
    return b


def api() -> Board:
    b = Board(
        "ehimaya-api",
        "ء-حماية · الواجهة البرمجية والعامل",
        "الطلبات والأخطاء والزمن حسب مجال الواجهة البرمجية، وصناديق الإرسال وطابور الذكاء الاصطناعي والإشعارات.",
        ["api", "worker"],
    )
    b.stat = "traffic"
    b.add(stat("طلبات/ث", f"sum(rate({REQ}[5m]))", unit="reqps", color=BRIGHT["navy"], decimals=1, spark=True), 4, 5)
    b.add(
        stat(
            "نسبة 4xx",
            f'100 * (sum(rate({REQ}{{code="4xx"}}[5m])) or vector(0)) / clamp_min(sum(rate({REQ}[5m])), 1e-9)',
            unit="percent",
            thresholds=steps((None, TEAL), (10, ORANGE), (25, RED)),
            decimals=1,
        ),
        4,
        5,
    )
    b.add(
        stat(
            "نسبة 5xx",
            f'100 * (sum(rate({REQ}{{code="5xx"}}[5m])) or vector(0)) / clamp_min(sum(rate({REQ}[5m])), 1e-9)',
            unit="percent",
            thresholds=steps((None, GREEN), (0.5, ORANGE), (2, RED)),
            decimals=2,
        ),
        4,
        5,
    )
    b.add(
        stat(
            "زمن p95 (كل الطلبات)",
            f"histogram_quantile(0.95, sum by (le) (rate({DUR}[5m])))",
            unit="s",
            thresholds=steps((None, PURPLE), (0.5, ORANGE), (2, RED)),
            decimals=3,
        ),
        4,
        5,
    )
    b.add(
        stat(
            "طابور الذكاء الاصطناعي",
            "max(ehimaya_ai_queue_depth)",
            thresholds=steps((None, TEAL), (50, ORANGE), (200, RED)),
            decimals=0,
        ),
        4,
        5,
    )
    b.add(
        stat(
            "محدّد المعدّل",
            "max(ehimaya_ratelimit_degraded)",
            thresholds=steps((None, GREEN), (1, RED)),
            mappings=[{"type": "value", "options": {"0": {"text": "سليم"}, "1": {"text": "متدهور"}}}],
            description="1 عندما لا يجيب Valkey ويُستعمل العدّاد داخل العملية.",
        ),
        4,
        5,
    )
    b.add(
        timeseries(
            "الطلبات حسب صنف الإجابة",
            [target(f"sum by (code) (rate({REQ}[5m]))", "{{code}}")],
            unit="reqps",
            stack=True,
            overrides=[
                {"matcher": {"id": "byName", "options": c}, "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": col}}]}
                for c, col in (("2xx", GREEN), ("3xx", SKY), ("4xx", ORANGE), ("5xx", RED))
            ],
        ),
        12,
        8,
    )
    b.add(
        {
            "type": "heatmap",
            "title": "توزيع زمن الإجابة",
            "datasource": PROM,
            "targets": [target(f"sum by (le) (increase({DUR}[1m]))", "{{le}}", fmt="heatmap")],
            "fieldConfig": {"defaults": {"custom": {"scaleDistribution": {"type": "linear"}}}, "overrides": []},
            "options": {
                "calculate": False,
                "cellGap": 1,
                "color": {"mode": "scheme", "scheme": "Spectral", "steps": 64, "reverse": True, "exponent": 0.5, "fill": "dark-orange", "scale": "exponential"},
                "yAxis": {"axisPlacement": "left", "unit": "s"},
                "rowsFrame": {"layout": "auto"},
                "legend": {"show": True},
                "tooltip": {"mode": "single", "yHistogram": False, "showColorScale": False},
                "exemplars": {"color": "rgba(255,0,255,0.7)"},
                "filterValues": {"le": 1e-9},
            },
        },
        12,
        8,
    )
    b.add(
        bargauge(
            "أبطأ المجالات (p95)",
            f"topk(12, histogram_quantile(0.95, sum by (le, area) (rate({DUR}[15m]))))",
            "{{area}}",
            unit="s",
            decimals=3,
            thresholds=steps((None, TEAL), (0.5, ORANGE), (2, RED)),
        ),
        8,
        10,
    )
    b.add(
        bargauge(
            "أكثر المجالات طلبا (ساعة)",
            f"topk(12, sum by (area) (increase({REQ}[1h])))",
            "{{area}}",
            scheme="continuous-BlPu",
        ),
        8,
        10,
    )
    b.add(
        timeseries(
            "صناديق الإرسال: الأقدم ينتظر",
            [target("max by (outbox) (ehimaya_outbox_oldest_age_seconds)", "{{outbox}}")],
            unit="s",
            thresholds_line=300,
            description="OutboxBacklog ينطلق بعد 5 دقائق فوق 300 ثانية.",
        ),
        8,
        10,
    )
    b.add(
        timeseries(
            "إخفاقات الإشعارات حسب القناة",
            [target("sum by (channel) (increase(ehimaya_notify_failures_total[15m]))", "{{channel}}")],
            bars=True,
        ),
        12,
        8,
    )
    b.add(
        timeseries(
            "صناديق الإرسال وطابور التحليل",
            [
                target("sum by (outbox) (ehimaya_outbox_backlog)", "{{outbox}}", ref="A"),
                target("max(ehimaya_ai_queue_depth)", "ai", ref="B"),
            ],
        ),
        12,
        8,
    )
    return b


def streams() -> Board:
    b = Board(
        "ehimaya-streams",
        "ء-حماية · البث المباشر (MediaMTX)",
        "المسارات الجاهزة، القرّاء، الجلسات حسب البروتوكول، والحجم الوارد والصادر.",
        ["streams", "mediamtx"],
    )
    b.stat = "streams"
    b.add(stat("مسارات جاهزة", 'sum(paths{state="ready"}) or vector(0)', color=BRIGHT["teal"], decimals=0, spark=True), 6, 5)
    b.add(stat("جلسات WebRTC", "sum(webrtc_sessions) or vector(0)", color=BRIGHT["navy"], decimals=0, spark=True), 6, 5)
    b.add(stat("جلسات RTSP", "sum(rtsp_sessions) or vector(0)", color=PURPLE, decimals=0, spark=True), 6, 5)
    b.add(stat("ناقلات HLS", "sum(hls_muxers) or vector(0)", color=ORANGE, decimals=0, spark=True), 6, 5)
    b.add(
        timeseries(
            "الوارد والصادر",
            [
                target("sum(rate(paths_bytes_received[5m])) * 8", "وارد", ref="A"),
                target("sum(rate(paths_bytes_sent[5m])) * 8", "صادر", ref="B"),
            ],
            unit="bps",
        ),
        12,
        9,
    )
    b.add(
        timeseries(
            "القرّاء لكل مسار",
            [target("sum by (name) (paths_readers)", "{{name}}")],
            stack=True,
        ),
        12,
        9,
    )
    b.add(
        bargauge(
            "أكبر المسارات (الوارد، ساعة)",
            "topk(10, sum by (name) (increase(paths_bytes_received[1h])))",
            "{{name}}",
            unit="bytes",
            scheme="continuous-GrYlRd",
        ),
        12,
        8,
    )
    b.add(
        timeseries(
            "الجلسات حسب البروتوكول",
            [
                target("sum(webrtc_sessions)", "WebRTC", ref="A"),
                target("sum(rtsp_sessions)", "RTSP", ref="B"),
                target("sum(rtmp_conns)", "RTMP", ref="C"),
                target("sum(hls_muxers)", "HLS", ref="D"),
            ],
        ),
        12,
        8,
    )
    return b


KC_HTTP = "http_server_requests_seconds_count"


def identity() -> Board:
    b = Board(
        "ehimaya-identity",
        "ء-حماية · الهوية والدخول (Keycloak)",
        "عمليات الدخول وإخفاقاتها حسب الحيّز، الطلبات، وذاكرة Keycloak وقاعدة بياناته.",
        ["keycloak", "identity"],
    )
    b.stat = "logins"
    ev = "keycloak_user_events_total"
    b.add(stat("دخول ناجح (ساعة)", f'sum(increase({ev}{{event="login",error=""}}[1h])) or vector(0)', color=GREEN, decimals=0, spark=True), 4, 5)
    b.add(
        stat(
            "دخول فاشل (ساعة)",
            f'sum(increase({ev}{{event="login",error!=""}}[1h])) or vector(0)',
            thresholds=steps((None, TEAL), (10, ORANGE), (50, RED)),
            decimals=0,
            spark=True,
        ),
        4,
        5,
    )
    b.add(stat("تجديد الرموز (ساعة)", f'sum(increase({ev}{{event="refresh_token"}}[1h])) or vector(0)', color=SKY, decimals=0, spark=True), 4, 5)
    b.add(stat("طلبات/ث", f"sum(rate({KC_HTTP}[5m]))", unit="reqps", color=PURPLE, decimals=1, spark=True), 4, 5)
    b.add(
        stat(
            "ذاكرة JVM المستعملة",
            'sum(jvm_memory_used_bytes{area="heap"}) / sum(jvm_memory_max_bytes{area="heap"} > 0) * 100',
            unit="percent",
            thresholds=steps((None, NAVY), (75, ORANGE), (90, RED)),
            decimals=0,
        ),
        4,
        5,
    )
    b.add(stat("اتصالات القاعدة النشطة", "sum(agroal_active_count)", color=TEAL, decimals=0, spark=True), 4, 5)
    b.add(
        timeseries(
            "أحداث الدخول حسب الحيّز",
            [target(f'sum by (realm, event) (rate({ev}{{error=""}}[5m])) * 60', "{{realm}} · {{event}}")],
            stack=True,
        ),
        12,
        9,
    )
    b.add(
        bargauge(
            "أسباب إخفاق الدخول (24 ساعة)",
            f'sort_desc(sum by (error) (increase({ev}{{error!=""}}[24h])))',
            "{{error}}",
            scheme="continuous-YlRd",
        ),
        12,
        9,
    )
    b.add(
        timeseries(
            "طلبات Keycloak حسب الصنف",
            [target(f'sum by (outcome) (rate({KC_HTTP}[5m]))', "{{outcome}}")],
            unit="reqps",
            stack=True,
        ),
        12,
        8,
    )
    b.add(
        timeseries(
            "ذاكرة JVM",
            [
                target('sum(jvm_memory_used_bytes{area="heap"})', "heap", ref="A"),
                target('sum(jvm_memory_used_bytes{area="nonheap"})', "non-heap", ref="B"),
            ],
            unit="bytes",
        ),
        12,
        8,
    )
    return b


def backup() -> Board:
    b = Board(
        "ehimaya-backup",
        "ء-حماية · النسخ الاحتياطي",
        "هدف RPO أقل من 5 دقائق (NFR-12): عمر آخر مقطع WAL مؤرشف، آخر نسخة أساسية ليلية، والحجم.",
        ["backup"],
        refresh="1m",
    )
    b.stat = "backup"
    lag = "time() - max(ehimaya_backup_last_wal_timestamp_seconds)"
    base = "time() - max(ehimaya_backup_last_base_timestamp_seconds)"
    b.add(
        gauge(
            "عمر آخر WAL (الهدف 5 دقائق)",
            lag,
            unit="s",
            thresholds=steps((None, GREEN), (180, ORANGE), (300, RED)),
            max_value=600,
        ),
        6,
        7,
    )
    b.add(
        stat(
            "آخر نسخة أساسية منذ",
            base,
            unit="s",
            thresholds=steps((None, BRIGHT["teal"]), (26 * 3600, RED)),
            decimals=1,
            description="BaseBackupMissing بعد 26 ساعة.",
        ),
        6,
        7,
    )
    b.add(stat("النسخ الأساسية المحفوظة", "max(ehimaya_backup_base_count)", color=NAVY, decimals=0), 6, 7)
    b.add(stat("حجم الأرشيف", "max(ehimaya_backup_archive_bytes)", unit="bytes", color=PURPLE, decimals=1), 6, 7)
    b.add(timeseries("عمر آخر WAL عبر الزمن", [target(lag, "WAL")], unit="s", thresholds_line=300), 12, 9)
    b.add(timeseries("حجم الأرشيف عبر الزمن", [target("max(ehimaya_backup_archive_bytes)", "الأرشيف")], unit="bytes"), 12, 9)
    return b


NODE_CPU = '100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])))'
NODE_MEM = "100 * (1 - sum(node_memory_MemAvailable_bytes) / sum(node_memory_MemTotal_bytes))"
NODE_DISK = (
    '100 * max(1 - node_filesystem_avail_bytes{fstype!~"tmpfs|overlay|squashfs"} '
    '/ node_filesystem_size_bytes{fstype!~"tmpfs|overlay|squashfs"})'
)
SVC = "container_label_com_docker_compose_service"


def host() -> Board:
    b = Board(
        "ehimaya-host",
        "ء-حماية · الخادم والحاويات",
        "المعالج والذاكرة والقرص والشبكة للخادم (node-exporter)، واستهلاك كل حاوية (cAdvisor).",
        ["host", "containers"],
    )
    b.stat = "server"
    pct = steps((None, GREEN), (70, ORANGE), (90, RED))
    b.add(stat("الحاويات العاملة", f'count(count by ({SVC}) (container_last_seen{{{SVC}!=""}}))', color=BRIGHT["sky"], decimals=0, text_size=48), 6, 5)
    b.add(stat("المعالج", NODE_CPU, unit="percent", thresholds=pct, decimals=0, spark=True, text_size=48), 6, 5)
    b.add(stat("الذاكرة", NODE_MEM, unit="percent", thresholds=pct, decimals=0, spark=True, text_size=48), 6, 5)
    b.add(stat("أكثر الأقراص امتلاء", NODE_DISK, unit="percent", thresholds=pct, decimals=0, text_size=48), 6, 5)
    b.add(
        {
            "type": "table",
            "title": "الحاويات: المعالج والذاكرة والشبكة",
            "datasource": PROM,
            "targets": [
                target(f'sum by ({SVC}) (rate(container_cpu_usage_seconds_total{{{SVC}!=""}}[5m])) * 100', instant=True, ref="A", fmt="table"),
                target(f'sum by ({SVC}) (container_memory_working_set_bytes{{{SVC}!=""}})', instant=True, ref="B", fmt="table"),
                target(f'sum by ({SVC}) (rate(container_network_receive_bytes_total{{{SVC}!=""}}[5m]))', instant=True, ref="C", fmt="table"),
                target(f'sum by ({SVC}) (rate(container_network_transmit_bytes_total{{{SVC}!=""}}[5m]))', instant=True, ref="D", fmt="table"),
            ],
            "transformations": [
                {"id": "joinByField", "options": {"byField": SVC, "mode": "outer"}},
                {
                    "id": "organize",
                    "options": {
                        "excludeByName": {"Time": True, "Time 1": True, "Time 2": True, "Time 3": True, "Time 4": True},
                        "renameByName": {
                            SVC: "الخدمة",
                            "Value #A": "المعالج %",
                            "Value #B": "الذاكرة",
                            "Value #C": "وارد",
                            "Value #D": "صادر",
                        },
                    },
                },
                {"id": "sortBy", "options": {"sort": [{"field": "المعالج %", "desc": True}]}},
            ],
            "fieldConfig": {
                "defaults": {"custom": {"align": "auto", "cellOptions": {"type": "auto"}}},
                "overrides": [
                    {
                        "matcher": {"id": "byName", "options": "المعالج %"},
                        "properties": [
                            {"id": "unit", "value": "percent"},
                            {"id": "decimals", "value": 1},
                            {"id": "custom.cellOptions", "value": {"type": "gauge", "mode": "gradient", "valueDisplayMode": "text"}},
                            {"id": "color", "value": {"mode": "continuous-GrYlRd"}},
                            {"id": "max", "value": 100},
                        ],
                    },
                    {
                        "matcher": {"id": "byName", "options": "الذاكرة"},
                        "properties": [
                            {"id": "unit", "value": "bytes"},
                            {"id": "custom.cellOptions", "value": {"type": "gauge", "mode": "lcd", "valueDisplayMode": "text"}},
                            {"id": "color", "value": {"mode": "continuous-BlPu"}},
                        ],
                    },
                    {"matcher": {"id": "byName", "options": "وارد"}, "properties": [{"id": "unit", "value": "Bps"}]},
                    {"matcher": {"id": "byName", "options": "صادر"}, "properties": [{"id": "unit", "value": "Bps"}]},
                    {
                        "matcher": {"id": "byName", "options": "الخدمة"},
                        "properties": [
                            {"id": "custom.cellOptions", "value": {"type": "color-background", "mode": "gradient"}},
                            {"id": "color", "value": {"mode": "fixed", "fixedColor": NAVY}},
                            {"id": "custom.width", "value": 170},
                        ],
                    },
                ],
            },
            "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}},
        },
        24,
        10,
    )
    b.add(
        timeseries(
            "أكثر الحاويات استهلاكا للمعالج",
            [target(f'topk(10, sum by ({SVC}) (rate(container_cpu_usage_seconds_total{{{SVC}!=""}}[5m])) * 100)', f"{{{{{SVC}}}}}")],
            unit="percent",
            legend="table",
        ),
        12,
        10,
    )
    b.add(
        timeseries(
            "أكثر الحاويات استهلاكا للذاكرة",
            [target(f'topk(10, sum by ({SVC}) (container_memory_working_set_bytes{{{SVC}!=""}}))', f"{{{{{SVC}}}}}")],
            unit="bytes",
            legend="table",
        ),
        12,
        10,
    )
    b.add(
        timeseries(
            "الخادم: المعالج والذاكرة",
            [target(NODE_CPU, "المعالج", ref="A"), target(NODE_MEM, "الذاكرة", ref="B")],
            unit="percent",
            thresholds_line=90,
        ),
        12,
        8,
    )
    b.add(
        timeseries(
            "الخادم: الشبكة",
            [
                target('sum(rate(node_network_receive_bytes_total{device!~"lo|veth.*|br-.*|docker.*"}[5m])) * 8', "وارد", ref="A"),
                target('sum(rate(node_network_transmit_bytes_total{device!~"lo|veth.*|br-.*|docker.*"}[5m])) * 8', "صادر", ref="B"),
            ],
            unit="bps",
        ),
        12,
        8,
    )
    return b


# ------------------------------------------------------------------------------------------------ rooms and committees
# Folder «ops»: what a room or a committee may see (Yamen, 2026-12-07: «لا نجد لمستعمل قاعة إظهار لحالة الخوادم»):
# reports, SOS and the crisis figures, never a service, a server or an error rate.

DARK_RED = "#7F1D1D"
LEVELS = {
    0: ("لا أزمة معلنة", GREEN),
    1: ("1 · مراقبة", SKY),
    2: ("2 · تأهب", AMBER),
    3: ("3 · تدخل واسع", ORANGE),
    4: ("4 · كارثة كبرى", DARK_RED),
}
OP_LEVELS = {0: ("عادي", GREEN), 1: ("أزمة", ORANGE), 2: ("كارثة", RED)}
AXIS_KINDS = {
    "flood": "فيضان",
    "forest_fire": "حريق غابات",
    "storm": "عاصفة",
    "earthquake": "زلزال",
    "technological": "حادث تكنولوجي",
    "health": "أزمة صحية",
    "other": "أخرى",
}
MEANS = {
    "fire_engine": "شاحنة إطفاء",
    "water_tanker": "صهريج مياه",
    "ambulance": "سيارة إسعاف",
    "rescue_vehicle": "سيارة إنقاذ",
    "heavy_equipment": "معدات ثقيلة",
    "drone": "طائرة مسيّرة",
    "large_extinguisher": "مطفأة كبيرة",
    "boat": "زورق",
    "command_vehicle": "سيارة قيادة",
    "water_bomber": "طائرة إطفاء",
    "helicopter": "مروحية",
    "other": "أخرى",
}
DIRECTIVE_STATES = {"issued": "صادر", "received": "مستلم", "in_progress": "قيد التنفيذ", "done": "منفّذ", "failed": "تعذّر"}
PARTNER_MEANS = {"personnel": "أفراد", "vehicles": "عربات", "aircraft": "طائرات", "boats": "زوارق", "machines": "آليات"}
STATE_COLORS = {"issued": SKY, "received": NAVY, "in_progress": AMBER, "done": GREEN, "failed": RED}


def value_map(table: dict[int, tuple[str, str]]) -> list[dict]:
    return [{"type": "value", "options": {str(k): {"text": t, "color": c, "index": k} for k, (t, c) in table.items()}}]


def level_steps(table: dict[int, tuple[str, str]]) -> dict:
    return steps(*[(None if k == 0 else k, c) for k, (_, c) in sorted(table.items())])


def rename(names: dict[str, str]) -> list[dict]:
    return [{"matcher": {"id": "byName", "options": k}, "properties": [{"id": "displayName", "value": v}]} for k, v in names.items()]


def fig(name: str, sel: str = "") -> str:
    """One figure of the crisis axes, summed over the gouvernorats of the account (and of $gov on a regional board)."""
    selector = "ehimaya_crisis_figure{" + sel + f'figure="{name}"' + "}"
    return f"sum({sc(selector)}) or vector(0)"


def scoped(metric: str, sel: str = "", agg: str = "sum", by: str = "") -> str:
    """agg[ by (...)] of a gouvernorat gauge, kept to the account's gouvernorats."""
    group = f" by ({by})" if by else ""
    return f"{agg}{group} ({sc(f'{metric}{{{sel}}}')})"


def gov_variable() -> dict:
    """The gouvernorat of a regional board: only those of the account looking at it."""
    query = f"query_result(max by (gov) ({sc('ehimaya_crisis_level')}))"
    return {
        "name": "gov",
        "label": "الولاية",
        "type": "query",
        "datasource": PROM,
        "query": {"query": query, "refId": "gov", "qryType": 3},
        "definition": query,
        "regex": '/gov="([^"]+)"/',
        "refresh": 2,
        "sort": 1,
        "hide": 0,
        "includeAll": False,
        "multi": False,
        "current": {},
        "options": [],
    }


def level_panel(title: str, expr: str, table: dict[int, tuple[str, str]], description: str = "") -> dict:
    return stat(title, expr, thresholds=level_steps(table), mappings=value_map(table), decimals=0, description=description, text_size=40)


def alarm(title: str, expr: str, *, warn: str = RED, description: str = "", unit: str = "short") -> dict:
    """A count that is green at 0 and turns warn from 1."""
    return stat(title, expr, thresholds=steps((None, GREEN), (1, warn)), decimals=0, description=description, unit=unit)


def fixed(*pairs: tuple[str, str]) -> list[dict]:
    return [
        {"matcher": {"id": "byName", "options": n}, "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
        for n, c in pairs
    ]


def with_names(panel: dict, names: dict[str, str]) -> dict:
    panel["fieldConfig"]["overrides"] = [*panel["fieldConfig"].get("overrides", []), *rename(names)]
    return panel


def fill_gauge(title: str, part: str, whole: str, description: str, *, high_is_bad: bool = True) -> dict:
    expr = f"100 * ({part}) / clamp_min({whole}, 1)"
    th = steps((None, GREEN), (70, ORANGE), (90, RED)) if high_is_bad else steps((None, RED), (30, ORANGE), (60, GREEN))
    return gauge(title, expr, unit="percent", thresholds=th, max_value=100, description=description)


# --- the sections every committee and room board shares, each under its statistic -----------------------------


def crisis_section(b: Board, sel: str, g: str) -> None:
    b.stat = "crisis_level"
    b.add(
        level_panel(
            "مستوى الأزمة",
            f"max({sc(f'ehimaya_crisis_level{{{g}}}')}) or vector(0)",
            LEVELS,
            description="أعلى مستوى لمحاور الأزمة المفتوحة: 1 مراقبة، 2 تأهب، 3 تدخل واسع (اللجنة الوطنية تتابع)، 4 كارثة كبرى.",
        ),
        5,
        5,
    )
    b.add(level_panel("مستوى التشغيل", f"max({sc(f'ehimaya_crisis_op_level{{{g}}}')}) or vector(0)", OP_LEVELS), 4, 5)
    b.add(stat("المحاور المفتوحة", f"{scoped('ehimaya_crisis_axes', g)} or vector(0)", color=NAVY, decimals=0), 3, 5)


def toll_section(b: Board, sel: str) -> None:
    b.stat = "casualties"
    for title, name, color in (
        ("الوفيات", "deceased", DARK_RED),
        ("إصابات خطيرة", "injured_serious", RED),
        ("نُقلوا إلى المستشفى", "transported", PINK),
        ("أُنقذوا", "rescued", GREEN),
        ("محاصرون", "trapped", PURPLE),
        ("كل الإصابات", "injured", ORANGE),
    ):
        b.add(stat(title, fig(name, sel), color=color, decimals=0, spark=True), 4, 4)
    b.add(
        timeseries(
            "تطوّر الحصيلة البشرية",
            [
                target(fig("deceased", sel), "الوفيات", ref="A"),
                target(fig("injured_serious", sel), "إصابات خطيرة", ref="B"),
                target(fig("injured", sel), "كل الإصابات", ref="C"),
                target(fig("rescued", sel), "أُنقذوا", ref="D"),
                target(fig("trapped", sel), "محاصرون", ref="E"),
            ],
            overrides=fixed(("الوفيات", DARK_RED), ("إصابات خطيرة", RED), ("كل الإصابات", ORANGE), ("أُنقذوا", GREEN), ("محاصرون", PURPLE)),
        ),
        24,
        8,
    )


def evacuation_section(b: Board, sel: str) -> None:
    b.stat = "evacuation"
    b.add(stat("المُجلَون", fig("evacuated", sel), color=BRIGHT["navy"], decimals=0, spark=True), 3, 4)
    b.add(stat("المؤوَون", fig("sheltered", sel), color=TEAL, decimals=0, spark=True), 3, 4)
    b.add(stat("مراكز الإيواء", fig("shelters", sel), color=BRIGHT["sky"], decimals=0), 3, 4)
    b.add(
        fill_gauge(
            "امتلاء مراكز الإيواء",
            fig("sheltered", sel),
            fig("shelter_capacity", sel),
            "المؤوَون إلى طاقة استيعاب مراكز الإيواء المفتوحة: برتقالي من 70%، أحمر من 90%.",
        ),
        3,
        4,
    )


def incidents_section(b: Board, g: str) -> None:
    b.stat = "incidents"
    sel = (g + "," if g else "") + 'state="open"'
    b.add(stat("التدخلات الجارية", f"{scoped('ehimaya_incidents', sel)} or vector(0)", color=AMBER, decimals=0, spark=True), 4, 8)
    p = bargauge("التدخلات الجارية حسب الصنف", f"sort_desc({scoped('ehimaya_incidents', sel, by='category')})", "{{category}}")
    p["fieldConfig"]["overrides"] = category_overrides()
    b.add(p, 8, 8)
    b.add(
        timeseries(
            "تطوّر التدخلات الجارية حسب الصنف",
            [target(scoped("ehimaya_incidents", sel, by="category"), "{{category}}")],
            stack=True,
            overrides=category_overrides(),
            description="التدخلات المفتوحة الآن في كل لحظة، حسب الصنف (ops.incident، نفس مصدر القاعة والخريطة).",
        ),
        12,
        8,
    )


def means_section(b: Board, sel: str, g: str) -> None:
    b.stat = "means"
    b.add(stat("الوسائل المسخّرة على المحاور", fig("resources", sel), color=NAVY, decimals=0, spark=True), 4, 8)
    r = (g + "," if g else "")
    b.add(
        fill_gauge(
            "نسبة الوسائل المسخّرة",
            scoped("ehimaya_resources", r + 'status="assigned"'),
            scoped("ehimaya_resources", g),
            "وسائل وحدات الولاية المسخّرة إلى كل وسائلها: إن تجاوزت 90% فالاحتياط شبه منعدم.",
        ),
        4,
        8,
    )
    p = donut(
        "وسائل الوحدات حسب الحالة",
        scoped("ehimaya_resources", g, by="status"),
        "{{status}}",
        colors={"available": GREEN, "assigned": AMBER, "out_of_service": RED},
        names={"available": "متاحة", "assigned": "مسخّرة", "out_of_service": "خارج الخدمة"},
    )
    b.add(p, 6, 8)
    p = bargauge("الوسائل المسخّرة حسب النوع", f"sort_desc({scoped('ehimaya_crisis_means', g, by='kind')})", "{{kind}}")
    p["fieldConfig"]["overrides"] = rename(MEANS)
    b.add(p, 5, 8)
    p = bargauge(
        "وسائل الهياكل الشريكة",
        f"sort_desc({scoped('ehimaya_crisis_partner_means', g, by='kind')})",
        "{{kind}}",
        scheme="continuous-GrYlRd",
        description="ما تسخّره مقاعد الهياكل الشريكة في خلية الأزمة (آخر تحيين لكل مقعد).",
    )
    p["fieldConfig"]["overrides"] = rename(PARTNER_MEANS)
    b.add(p, 5, 8)


def needs_section(b: Board, sel: str) -> None:
    b.stat = "needs"
    b.add(alarm("الاحتياجات المفتوحة", fig("needs_open", sel), warn=ORANGE), 3, 4)
    b.add(alarm("طلبات الدعم المفتوحة", fig("backup_open", sel), warn=ORANGE, description="طلبات الدعم من ولايات أخرى أو من المستوى الوطني."), 3, 4)


def decisions_section(b: Board, sel: str, g: str) -> None:
    b.stat = "decisions"
    b.add(stat("القرارات الصادرة", fig("decisions", sel), color=NAVY, decimals=0), 3, 4)
    b.add(stat("القرارات المنفّذة", fig("decisions_done", sel), color=GREEN, decimals=0), 3, 4)
    b.add(alarm("قرارات تجاوزت الأجل", f"{scoped('ehimaya_crisis_directives_overdue', g)} or vector(0)"), 3, 4)
    b.add(
        stat(
            "متوسط مدة التنفيذ",
            f"avg({sc(f'ehimaya_crisis_directive_done_seconds{{{g}}}')})",
            unit="s",
            thresholds=steps((None, GREEN), (6 * 3600, ORANGE), (24 * 3600, RED)),
            decimals=0,
            description="من صدور القرار إلى تنفيذه، للقرارات المنفّذة في المحاور المفتوحة.",
        ),
        3,
        4,
    )
    b.add(
        donut(
            "القرارات والتوصيات حسب الحالة",
            scoped("ehimaya_crisis_directives", g, by="status"),
            "{{status}}",
            colors=STATE_COLORS,
            names=DIRECTIVE_STATES,
        ),
        24,
        7,
    )


def follow_section(b: Board, g: str) -> None:
    b.stat = "sitreps"
    b.add(
        alarm(
            "تقارير وضع متأخرة",
            f"{scoped('ehimaya_crisis_sitreps_late', g)} or vector(0)",
            description="تواتر تقرير الوضع حسب المستوى (افتراضيا 1: 24 س، 2: 12 س، 3: 6 س، 4: 2 س).",
        ),
        3,
        4,
    )
    b.stat = "committee_directives"
    b.add(
        alarm(
            "تعليمات اللجنة الوطنية غير المؤكَّدة",
            f"{scoped('ehimaya_committee_directives_pending', g)} or vector(0)",
            warn=ORANGE,
            description="تعليمات اللجان في الأيام السبعة الأخيرة التي لم تؤكّد الولاية استلامها.",
        ),
        3,
        4,
    )


def volunteers_section(b: Board, sel: str, g: str, w: int = 3) -> None:
    b.stat = "volunteers"
    r = (g + "," if g else "")
    b.add(stat("متطوعون جاهزون", f"{scoped('ehimaya_gov_performance', r + 'figure=\"volunteers_ready\"')} or vector(0)", color=BRIGHT["green"], decimals=0, spark=True), w, 4)
    b.add(stat("متطوعون معتمدون", f"{scoped('ehimaya_gov_performance', r + 'figure=\"volunteers_approved\"')} or vector(0)", color=GREEN, decimals=0), w, 4)
    b.add(stat("متطوعون على المحاور", fig("volunteers", sel), color=TEAL, decimals=0), w, 4)


def coastal(metric_sel: str) -> str:
    return f"({metric_sel} and on (code) (ehimaya_gov_coastal == 1))"


def drownings_section(b: Board, g: str, by_gov: bool = False) -> None:
    b.stat = "drownings"
    r = (g + "," if g else "")
    note = "في الولايات الساحلية فقط (ولاية لها شاطئ في سجل الشواطئ). فارغ: ولاية غير ساحلية أو محجوب."
    for title, state, color in (("حوادث الغرق الجارية", "open", BRIGHT["sky"]), ("حوادث الغرق (24 ساعة)", "day", NAVY)):
        expr = f"sum({coastal(sc(f'ehimaya_incidents{{{r}category=\"drowning\",state=\"{state}\"}}'))})"
        p = stat(title, expr, color=color, decimals=0, description=note)
        p["fieldConfig"]["defaults"]["noValue"] = "ولاية غير ساحلية"
        b.add(p, 3, 4)
    if by_gov:
        expr = f"sort_desc(sum by (gov) ({coastal(sc('ehimaya_incidents{category=\"drowning\",state=\"day\"}'))}) > 0)"
        b.add(bargauge("الغرق حسب الولاية الساحلية (24 ساعة)", expr, "{{gov}}", scheme="continuous-BlPu", description=note), 6, 8)


def weather_section(b: Board, g: str, by_gov: bool = False) -> None:
    """The weather of the platform's own grid (the map's and the alert suggestions' source), worst of the account's
    gouvernorats (or of $gov)."""
    b.stat = "weather"
    r = (g + "," if g else "")

    def w(metric: str, agg: str = "max") -> str:
        return f"{agg}({sc(f'ehimaya_weather{{{r}metric=\"{metric}\"}}')})"

    b.add(stat("أعلى حرارة", w("temperature_c"), unit="celsius", thresholds=steps((None, BRIGHT["sky"]), (30, AMBER), (38, ORANGE), (44, RED)), decimals=0, spark=True), 3, 4)
    b.add(stat("أدنى رطوبة", w("humidity_pct", "min"), unit="percent", thresholds=steps((None, RED), (20, ORANGE), (35, GREEN)), decimals=0), 3, 4)
    b.add(stat("أقوى هبّة ريح", w("gust_kmh"), unit="velocitykmh", thresholds=steps((None, GREEN), (60, AMBER), (80, ORANGE), (100, RED)), decimals=0, spark=True), 3, 4)
    b.add(stat("أمطار 24 ساعة", w("rain_24h_mm"), unit="lengthmm", thresholds=steps((None, GREEN), (20, AMBER), (50, ORANGE), (80, RED)), decimals=0, spark=True), 3, 4)
    b.add(stat("مؤشر خطر الحرائق FWI", w("fwi"), thresholds=steps((None, GREEN), (11, AMBER), (21, ORANGE), (33, RED), (50, DARK_RED)), decimals=0, spark=True), 3, 4)
    b.add(
        stat(
            "مستوى جاهزية الحرائق",
            f"max({sc(f'ehimaya_weather_fire_readiness{{{g}}}')}) or vector(0)",
            thresholds=steps((None, GREEN), (2, AMBER), (3, ORANGE), (4, RED), (5, DARK_RED)),
            decimals=0,
            description="مستوى الجاهزية اليومي النافذ (1 إلى 5)، أعلى مستوى في مناطق الولاية.",
        ),
        3,
        4,
    )
    b.add(alarm("اقتراحات إنذار جوية", f"{scoped('ehimaya_weather_alerts', g)} or vector(0)", warn=ORANGE, description="اقتراحات الإنذار التي تنتظر قرارا."), 3, 4)
    b.add(
        stat(
            "مصدر الطقس",
            "max(ehimaya_weather_simulated)",
            mappings=[{"type": "value", "options": {"0": {"text": "رصد حقيقي", "color": GREEN}, "1": {"text": "[SIM] محاكاة", "color": AMBER}}}],
            thresholds=steps((None, GREEN), (1, AMBER)),
            description="[SIM]: الطقس يأتي من المحاكي لا من مزوّد الرصد.",
        ),
        3,
        4,
    )
    if by_gov:
        p = bargauge(
            "مؤشر خطر الحرائق حسب الولاية",
            f"sort_desc(topk(10, max by (gov) ({sc('ehimaya_weather{metric=\"fwi\"}')})))",
            "{{gov}}",
            thresholds=steps((None, GREEN), (11, AMBER), (21, ORANGE), (33, RED), (50, DARK_RED)),
        )
        b.add(p, 8, 8)
        b.add(
            bargauge(
                "أقوى هبّة ريح حسب الولاية",
                f"sort_desc(topk(10, max by (gov) ({sc('ehimaya_weather{metric=\"gust_kmh\"}')})))",
                "{{gov}}",
                unit="velocitykmh",
                thresholds=steps((None, GREEN), (60, AMBER), (80, ORANGE), (100, RED)),
            ),
            8,
            8,
        )
        b.add(
            bargauge(
                "أمطار 24 ساعة حسب الولاية",
                f"sort_desc(topk(10, max by (gov) ({sc('ehimaya_weather{metric=\"rain_24h_mm\"}')})))",
                "{{gov}}",
                unit="lengthmm",
                thresholds=steps((None, GREEN), (20, AMBER), (50, ORANGE), (80, RED)),
            ),
            8,
            8,
        )


def freshness(b: Board) -> None:
    b.stat = "crisis_level"
    b.add(
        stat(
            "آخر احتساب للأرقام",
            "time() - max(ehimaya_crisis_updated_timestamp_seconds)",
            unit="s",
            thresholds=steps((None, GREEN), (120, ORANGE), (600, RED)),
            decimals=0,
            description="تُحتسب الأرقام كل 30 ثانية من محاور الأزمة نفسها التي تقرؤها شاشة القيادة. إن تجاوز 10 دقائق: "
            "حلقة statistics موقوفة أو العامل متوقف.",
        ),
        3,
        4,
    )


def level_timeline(title: str, g: str) -> dict:
    return {
        "type": "state-timeline",
        "title": title,
        "datasource": PROM,
        "targets": [target(f"max by (gov) ({sc(f'ehimaya_crisis_level{{{g}}}')}) > 0", "{{gov}}")],
        "fieldConfig": {
            "defaults": {
                "color": {"mode": "thresholds"},
                "thresholds": level_steps(LEVELS),
                "mappings": value_map(LEVELS),
                "custom": {"fillOpacity": 85, "lineWidth": 0},
            },
            "overrides": [],
        },
        "options": {
            "showValue": "never",
            "mergeValues": True,
            "alignValue": "center",
            "rowHeight": 0.85,
            "legend": {"showLegend": True, "displayMode": "list", "placement": "bottom"},
        },
    }


# --- the boards -----------------------------------------------------------------------------------------------


def operations() -> Board:
    """C: the operations rooms' wall (Yamen, 2026-12-07): reports and SOS, interventions, means, first response,
    reports to verify, drownings, volunteers, gouvernorats in crisis and the weather. No server, no service."""
    b = Board(
        "ehimaya-operations",
        "ء-حماية · العمليات: البلاغات والتدخلات",
        "ما يصل إلى القاعات وما تتابعه: البلاغات ونداءات الاستغاثة، التدخلات الجارية، الوسائل، زمن الاستجابة الأولى، "
        "البلاغات المحتاجة إلى تثبّت، الغرق، المتطوعون، الولايات في أزمة والطقس. لا شيء عن الخوادم أو الخدمات.",
        ["operations", "wall"],
        folder="ops",
    )
    def recv(sel: str, rng: str) -> str:
        return f"sum({sc(f'increase({RECEIVED}{{{sel}}}[{rng}])')}) or vector(0)"

    b.row("البلاغات ونداءات الاستغاثة")
    b.stat = "reports"
    b.add(stat("البلاغات (24 ساعة)", recv("", "24h"), color=NAVY, decimals=0, spark=True), 4, 5)
    b.add(stat("نداءات SOS (24 ساعة)", recv('category="sos"', "24h"), color=RED, decimals=0, spark=True), 4, 5)
    b.add(stat("بلاغات الساعة", recv("", "1h"), color=BRIGHT["sky"], decimals=0, spark=True), 4, 5)
    b.add(stat("SOS الساعة", recv('category="sos"', "1h"), color=PINK, decimals=0, spark=True), 4, 5)
    b.stat = "flagged"
    b.add(
        alarm(
            "بلاغات تحتاج إلى تثبّت",
            f"{scoped('ehimaya_reports_to_verify')} or vector(0)",
            warn=ORANGE,
            description="بلاغات مقبولة وُسمت للتثبّت البشري (تجاوز حصة المجهولين، حدّ احتياطي...) ولم تُعالَج بعد.",
        ),
        4,
        5,
    )
    b.stat = "response_time"
    b.add(
        stat(
            "زمن الاستجابة الأولى",
            f"avg({sc('ehimaya_gov_performance{figure=\"avg_first_response_s\"}')})",
            unit="s",
            thresholds=steps((None, GREEN), (300, ORANGE), (900, RED)),
            decimals=0,
            description="متوسط المدة بين ورود البلاغ وأول ردّ عليه في 24 ساعة (نفس رقم أداء اللجان).",
        ),
        4,
        5,
    )
    b.stat = "reports"
    b.add(
        timeseries(
            "البلاغات حسب الصنف (في الساعة)",
            [target(f"sum by (category) ({sc(f'increase({RECEIVED}[1h])')})", "{{category}}")],
            stack=True,
            bars=True,
            overrides=category_overrides(),
        ),
        12,
        9,
    )
    p = bargauge("البلاغات حسب الصنف (24 ساعة)", f"sort_desc(sum by (category) ({sc(f'increase({RECEIVED}[24h])')}))", "{{category}}")
    p["fieldConfig"]["overrides"] = category_overrides()
    b.add(p, 6, 9)
    b.add(
        donut(
            "حسب نوع المُبلِّغ (24 ساعة)",
            f"sum by (reporter_kind) ({sc(f'increase({RECEIVED}[24h])')})",
            "{{reporter_kind}}",
            colors={"anonymous": PURPLE, "citizen": NAVY, "staff": TEAL},
            names={"anonymous": "مجهول الهوية", "citizen": "مواطن مسجَّل", "staff": "القاعة"},
        ),
        6,
        9,
    )
    b.add(
        timeseries(
            "البلاغات في اليوم (7 أيام)",
            [
                target(f"sum({sc(f'increase({RECEIVED}[1d])')})", "كل البلاغات", ref="A"),
                target(f"sum({sc(f'increase({RECEIVED}{{category=\"sos\"}}[1d])')})", "SOS", ref="B"),
            ],
            bars=True,
            overrides=fixed(("كل البلاغات", NAVY), ("SOS", RED)),
        )
        | {"interval": "1d", "timeFrom": "7d"},
        12,
        8,
    )
    b.stat = "response_time"
    b.add(
        bargauge(
            "زمن الاستجابة الأولى حسب الولاية",
            f"sort_desc(topk(10, max by (gov) ({sc('ehimaya_gov_performance{figure=\"avg_first_response_s\"}')})))",
            "{{gov}}",
            unit="s",
            thresholds=steps((None, GREEN), (300, ORANGE), (900, RED)),
        ),
        12,
        8,
    )
    b.row("التدخلات والوسائل")
    incidents_section(b, "")
    b.stat = "incidents"
    b.add(
        bargauge(
            "التدخلات الجارية حسب الولاية",
            f"sort_desc(topk(10, {scoped('ehimaya_incidents', 'state=\"open\"', by='gov')}) > 0)",
            "{{gov}}",
            scheme="continuous-YlRd",
        ),
        6,
        8,
    )
    b.stat = "means"
    p = donut(
        "الوسائل حسب الحالة",
        scoped("ehimaya_resources", by="status"),
        "{{status}}",
        colors={"available": GREEN, "assigned": AMBER, "out_of_service": RED},
        names={"available": "متاحة", "assigned": "مسخّرة", "out_of_service": "خارج الخدمة"},
    )
    b.add(p, 6, 8)
    for title, state, color in (("وسائل متاحة", "available", GREEN), ("وسائل مسخّرة", "assigned", AMBER)):
        b.add(stat(title, f"{scoped('ehimaya_resources', f'status=\"{state}\"')} or vector(0)", color=color, decimals=0, spark=True), 4, 4)
    b.add(alarm("وسائل خارج الخدمة", f"{scoped('ehimaya_resources', 'status=\"out_of_service\"')} or vector(0)", warn=ORANGE), 4, 4)
    b.row("الولايات في أزمة، الغرق، المتطوعون")
    b.stat = "crisis_level"
    b.add(
        stat(
            "ولايات في أزمة",
            f"count({sc('ehimaya_crisis_level')} > 0) or vector(0)",
            thresholds=steps((None, GREEN), (1, ORANGE), (3, RED)),
            decimals=0,
            description="الولايات التي فيها محور أزمة مفتوح.",
        ),
        3,
        4,
    )
    b.add(level_panel("أعلى مستوى أزمة", f"max({sc('ehimaya_crisis_level')}) or vector(0)", LEVELS), 3, 4)
    drownings_section(b, "", by_gov=True)
    volunteers_section(b, "", "")
    b.stat = "crisis_level"
    p = bargauge(
        "مستوى الأزمة حسب الولاية",
        f"sort_desc(max by (gov) ({sc('ehimaya_crisis_level')}) > 0)",
        "{{gov}}",
        thresholds=level_steps(LEVELS),
        max_value=4,
    )
    p["fieldConfig"]["defaults"]["mappings"] = value_map(LEVELS)
    p["fieldConfig"]["defaults"]["noValue"] = "لا ولاية في أزمة"
    b.add(p, 18, 8)
    b.row("حالة الطقس")
    weather_section(b, "")
    return b


def committee_regional() -> Board:
    """A: the regional committee's summary (its gouvernorat, $gov), approved by Yamen on 2026-12-07."""
    b = Board(
        "ehimaya-committee-regional",
        "ء-حماية · حوصلة اللجنة الجهوية",
        "ما يساعد اللجنة الجهوية على أخذ القرار حسب مستوى الأزمة: المستوى وتطوّره، الحصيلة البشرية، الإجلاء والإيواء، "
        "التدخلات، الوسائل، الاحتياجات، القرارات وآجالها، تقارير الوضع، تعليمات اللجنة الوطنية، المتطوعون، الغرق "
        "والطقس. من محاور الأزمة نفسها التي تقرؤها شاشة القيادة.",
        ["committee", "regional"],
        folder="ops",
    )
    b.variables.append(gov_variable())
    b.time_from = "now-24h"
    sel, g = 'gov="$gov",', 'gov="$gov"'
    b.row("مستوى الأزمة")
    crisis_section(b, sel, g)
    needs_section(b, sel)
    follow_section(b, g)
    freshness(b)
    b.stat = "crisis_level"
    b.add(
        timeseries(
            "مستوى الأزمة ومستوى التشغيل عبر الزمن",
            [
                target(f"max({sc(f'ehimaya_crisis_level{{{g}}}')})", "مستوى الأزمة", ref="A"),
                target(f"max({sc(f'ehimaya_crisis_op_level{{{g}}}')})", "مستوى التشغيل", ref="B"),
            ],
            thresholds_line=3,
            overrides=[
                *fixed(("مستوى الأزمة", ORANGE), ("مستوى التشغيل", PURPLE)),
                {"matcher": {"id": "byType", "options": "number"}, "properties": [{"id": "max", "value": 4}, {"id": "custom.lineInterpolation", "value": "stepAfter"}]},
            ],
        ),
        13,
        7,
    )
    p = donut("المحاور المفتوحة حسب الصنف", scoped("ehimaya_crisis_axes", g, by="kind"), "{{kind}}")
    p["fieldConfig"]["overrides"] = rename(AXIS_KINDS)
    b.add(p, 8, 7)
    b.row("الحصيلة البشرية")
    toll_section(b, sel)
    b.row("الإجلاء والإيواء، الاحتياجات والقرارات")
    evacuation_section(b, sel)
    decisions_section(b, sel, g)
    b.row("التدخلات والوسائل")
    incidents_section(b, g)
    means_section(b, sel, g)
    b.row("المتطوعون والغرق")
    volunteers_section(b, sel, g, w=4)
    drownings_section(b, g)
    b.row("حالة الطقس")
    weather_section(b, g)
    return b


def committee_national() -> Board:
    """B: the national committee's summary (every gouvernorat), approved by Yamen on 2026-12-07."""
    b = Board(
        "ehimaya-committee-national",
        "ء-حماية · حوصلة اللجنة الوطنية",
        "ما يساعد اللجنة الوطنية على أخذ القرار حسب مستوى الأزمة: الولايات بأعلى مستوى فيها، ترتيبها حسب الثقل، الحصيلة "
        "الوطنية وتطوّرها، الإجلاء والإيواء، الوسائل والنقائص ووسائل الهياكل الشريكة، القرارات وآجالها، التعليمات غير "
        "المؤكَّدة، مقارنة الولايات، تطوّر المستوى في كل ولاية والطقس.",
        ["committee", "national"],
        folder="ops",
    )
    b.time_from = "now-24h"
    b.row("الولايات في أزمة")
    b.stat = "crisis_level"
    b.add(level_panel("أعلى مستوى وطني", f"max({sc('ehimaya_crisis_level')}) or vector(0)", LEVELS), 5, 5)
    b.add(stat("ولايات في أزمة", f"count({sc('ehimaya_crisis_level')} > 0) or vector(0)", thresholds=steps((None, GREEN), (1, ORANGE), (3, RED)), decimals=0), 4, 5)
    b.add(
        alarm(
            "ولايات في المستوى 3 أو 4",
            f"count({sc('ehimaya_crisis_level')} >= 3) or vector(0)",
            description="من اختصاص اللجنة الوطنية: تدخل واسع أو كارثة كبرى.",
        ),
        4,
        5,
    )
    b.add(alarm("ولايات في حالة كارثة", f"count({sc('ehimaya_crisis_op_level')} == 2) or vector(0)", warn=DARK_RED), 4, 5)
    b.add(stat("المحاور المفتوحة", f"{scoped('ehimaya_crisis_axes')} or vector(0)", color=NAVY, decimals=0), 3, 5)
    freshness(b)
    b.stat = "crisis_level"
    p = bargauge(
        "الولايات ملوّنة بأعلى مستوى فيها",
        f"sort_desc(max by (gov) ({sc('ehimaya_crisis_level')}) > 0)",
        "{{gov}}",
        thresholds=level_steps(LEVELS),
        max_value=4,
    )
    p["fieldConfig"]["defaults"]["mappings"] = value_map(LEVELS)
    p["fieldConfig"]["defaults"]["noValue"] = "لا ولاية في أزمة"
    b.add(p, 8, 9)
    b.stat = "weight"
    weight = (
        f"sort_desc(topk(10, sum by (gov) ({sc('ehimaya_crisis_figure{figure=\"incidents_open\"}')})"
        f" / clamp_min(sum by (gov) ({sc('ehimaya_crisis_figure{figure=\"resources\"}')}), 1)) > 0)"
    )
    b.add(
        bargauge(
            "ترتيب الولايات حسب الثقل",
            weight,
            "{{gov}}",
            scheme="continuous-YlRd",
            decimals=2,
            description="التدخلات الجارية في المحاور المفتوحة إلى الوسائل المسخّرة (نفس ترتيب شاشة القيادة).",
        ),
        8,
        9,
    )
    b.stat = "crisis_level"
    b.add(level_timeline("مستوى الأزمة حسب الولاية عبر الزمن", ""), 8, 9)
    b.row("الحصيلة الوطنية")
    toll_section(b, "")
    b.row("الإجلاء والإيواء")
    evacuation_section(b, "")
    b.stat = "evacuation"
    b.add(
        bargauge(
            "المُجلَون حسب الولاية",
            f"sort_desc(topk(10, sum by (gov) ({sc('ehimaya_crisis_figure{figure=\"evacuated\"}')})) > 0)",
            "{{gov}}",
        ),
        6,
        8,
    )
    b.add(
        bargauge(
            "امتلاء الإيواء حسب الولاية",
            f"sort_desc(100 * sum by (gov) ({sc('ehimaya_crisis_figure{figure=\"sheltered\"}')})"
            f" / clamp_min(sum by (gov) ({sc('ehimaya_crisis_figure{figure=\"shelter_capacity\"}')}), 1) > 0)",
            "{{gov}}",
            unit="percent",
            max_value=100,
            thresholds=steps((None, GREEN), (70, ORANGE), (90, RED)),
        ),
        6,
        8,
    )
    b.row("الوسائل والنقائص")
    means_section(b, "", "")
    needs_section(b, "")
    b.stat = "needs"
    b.add(
        bargauge(
            "النقائص حسب الولاية: احتياجات وطلبات دعم مفتوحة",
            f"sort_desc(topk(10, sum by (gov) ({sc('ehimaya_crisis_figure{figure=~\"needs_open|backup_open\"}')})) > 0)",
            "{{gov}}",
            scheme="continuous-YlRd",
        ),
        18,
        4,
    )
    b.row("القرارات والتعليمات")
    decisions_section(b, "", "")
    follow_section(b, "")
    b.stat = "committee_directives"
    b.add(
        bargauge(
            "التعليمات غير المؤكَّدة حسب الولاية",
            f"sort_desc({scoped('ehimaya_committee_directives_pending', by='gov')} > 0)",
            "{{gov}}",
            thresholds=steps((None, ORANGE)),
        ),
        12,
        8,
    )
    b.row("مقارنة الولايات")
    live = f"({sc('ehimaya_crisis_level')} > 0 or {sc('ehimaya_crisis_op_level')} > 0)"
    cols = [
        ("A", f"max by (gov) (ehimaya_crisis_level and on (gov) {live})", "المستوى", "crisis_level"),
        ("B", f"max by (gov) (ehimaya_crisis_op_level and on (gov) {live})", "التشغيل", "crisis_level"),
        ("C", f'sum by (gov) (ehimaya_crisis_figure{{figure="incidents_open"}} and on (gov) {live})', "تدخلات جارية", "incidents"),
        ("D", f'sum by (gov) (ehimaya_crisis_figure{{figure="deceased"}} and on (gov) {live})', "وفيات", "casualties"),
        ("E", f'sum by (gov) (ehimaya_crisis_figure{{figure="evacuated"}} and on (gov) {live})', "مُجلَون", "evacuation"),
        ("F", f'sum by (gov) (ehimaya_crisis_figure{{figure="resources"}} and on (gov) {live})', "وسائل", "means"),
        ("G", f'sum by (gov) (ehimaya_crisis_figure{{figure="needs_open"}} and on (gov) {live})', "احتياجات", "needs"),
        ("H", f"sum by (gov) (ehimaya_crisis_directives_overdue and on (gov) {live})", "قرارات متأخرة", "decisions"),
        ("I", f"sum by (gov) (ehimaya_crisis_sitreps_late and on (gov) {live})", "تقارير متأخرة", "sitreps"),
    ]
    colored = {"المستوى": LEVELS, "التشغيل": OP_LEVELS}
    overrides: list[dict] = [
        {"matcher": {"id": "byName", "options": "الولاية"}, "properties": [{"id": "custom.width", "value": 150}]}
    ]
    for name, table in colored.items():
        overrides.append(
            {
                "matcher": {"id": "byName", "options": name},
                "properties": [
                    {"id": "mappings", "value": value_map(table)},
                    {"id": "thresholds", "value": level_steps(table)},
                    {"id": "color", "value": {"mode": "thresholds"}},
                    {"id": "custom.cellOptions", "value": {"type": "color-background", "mode": "basic"}},
                    {"id": "custom.width", "value": 150},
                ],
            }
        )
    for name in ("تدخلات جارية", "مُجلَون", "وسائل"):
        overrides.append(
            {
                "matcher": {"id": "byName", "options": name},
                "properties": [
                    {"id": "custom.cellOptions", "value": {"type": "gauge", "mode": "gradient", "valueDisplayMode": "text"}},
                    {"id": "color", "value": {"mode": "continuous-BlPu"}},
                ],
            }
        )
    for name in ("وفيات", "قرارات متأخرة", "تقارير متأخرة", "احتياجات"):
        overrides.append(
            {
                "matcher": {"id": "byName", "options": name},
                "properties": [
                    {"id": "thresholds", "value": steps((None, "transparent"), (1, RED))},
                    {"id": "color", "value": {"mode": "thresholds"}},
                    {"id": "custom.cellOptions", "value": {"type": "color-text"}},
                ],
            }
        )
    b.add(
        {
            "type": "table",
            "title": "مقارنة الولايات في أزمة: المستوى والحصيلة والمتابعة",
            "datasource": PROM,
            "targets": [target(e, instant=True, ref=r, fmt="table") | {"stat": s} for r, e, _, s in cols],
            "transformations": [
                {"id": "joinByField", "options": {"byField": "gov", "mode": "outer"}},
                {
                    "id": "organize",
                    "options": {
                        "excludeByName": {"Time": True, **{f"Time {i}": True for i in range(1, len(cols) + 1)}},
                        "renameByName": {"gov": "الولاية", **{f"Value #{r}": n for r, _, n, _ in cols}},
                    },
                },
                {"id": "sortBy", "options": {"sort": [{"field": "المستوى", "desc": True}]}},
            ],
            "fieldConfig": {"defaults": {"custom": {"align": "center", "cellOptions": {"type": "auto"}}, "noValue": "0"}, "overrides": overrides},
            "options": {"showHeader": True, "cellHeight": "md", "footer": {"show": False}},
        },
        24,
        9,
    )
    b.row("المتطوعون والغرق")
    volunteers_section(b, "", "", w=4)
    drownings_section(b, "", by_gov=True)
    b.row("حالة الطقس")
    weather_section(b, "", by_gov=True)
    return b


BOARDS = (admin, intake, api, streams, identity, backup, host, operations, committee_regional, committee_national)


def render() -> dict[str, str]:
    """Every dashboard by its file, under the folder of who may open it (tech/ or ops/)."""
    return {f"{b.folder}/{b.uid}.json": json.dumps(b.json(), ensure_ascii=False, indent=2) + "\n" for b in (f() for f in BOARDS)}


def main() -> int:
    files = render()
    if "--check" in sys.argv:
        stale = [n for n, text in files.items() if not (OUT / n).is_file() or (OUT / n).read_text(encoding="utf-8") != text]
        extra = sorted(str(p.relative_to(OUT)) for p in OUT.rglob("*.json") if str(p.relative_to(OUT)) not in files)
        if stale or extra:
            print("infra/grafana/dashboards is not up to date; run python3 infra/grafana/build.py:", stale, extra)
            return 1
        return 0
    for name, text in files.items():
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text(text, encoding="utf-8")
    for p in OUT.rglob("*.json"):
        if str(p.relative_to(OUT)) not in files:
            p.unlink()
    print(f"{len(files)} dashboards written to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
