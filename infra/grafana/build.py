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
    def __init__(self, uid: str, title: str, description: str, tags: list[str], refresh: str = "30s") -> None:
        self.uid, self.title, self.description, self.tags, self.refresh = uid, title, description, tags, refresh
        self.panels: list[dict[str, Any]] = []
        self.y = 0
        self.x = 0
        self.row_h = 0

    def add(self, panel: dict[str, Any], w: int, h: int) -> None:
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
        ]
        return {
            "uid": self.uid,
            "title": self.title,
            "description": self.description,
            "tags": ["e-himaya", *self.tags],
            "editable": False,
            "graphTooltip": 1,
            "refresh": self.refresh,
            "schemaVersion": 41,
            "time": {"from": "now-6h", "to": "now"},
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
                    "tags": ["e-himaya"],
                    "asDropdown": True,
                    "includeVars": False,
                    "keepTime": True,
                }
            ],
            "panels": self.panels,
            "version": 1,
        }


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


def pulse() -> Board:
    b = Board(
        "ehimaya-pulse",
        "ء-حماية · نبض المنظومة",
        "صحة الاستقبال والخدمات في شاشة واحدة: لوحة القيادة، شاشة قاعة العمليات، شاشات الحائط. أرقام إجمالية فقط.",
        ["pulse", "wall"],
    )
    b.add(stat("الخدمات العاملة", "sum(up)", color=GREEN, description="عدد الخدمات التي تجيب Prometheus."), 3, 4)
    b.add(
        stat(
            "خدمات متوقفة",
            "count(up == 0) or vector(0)",
            thresholds=steps((None, GREEN), (1, RED)),
            description="خدمة لا تجيب منذ آخر جمع (التنبيه InstanceDown بعد دقيقتين).",
        ),
        3,
        4,
    )
    b.add(stat("البلاغات (24 ساعة)", f"sum(increase({RECEIVED}[24h])) or vector(0)", color=NAVY, decimals=0), 3, 4)
    b.add(
        stat("نداءات SOS (24 ساعة)", f'sum(increase({RECEIVED}{{category="sos"}}[24h])) or vector(0)', color=RED, decimals=0),
        3,
        4,
    )
    b.add(stat("طلبات في الثانية", f"sum(rate({REQ}[5m]))", unit="reqps", color=PURPLE, decimals=1), 3, 4)
    b.add(
        stat(
            "زمن الاستقبال p95",
            f"histogram_quantile(0.95, sum by (le) (rate({INGEST}[5m])))",
            unit="s",
            thresholds=steps((None, TEAL), (1, ORANGE), (2, RED)),
            decimals=2,
            description="NFR-01: البلاغ يُستقبل ويُحفظ في أقل من ثانيتين عند p95.",
        ),
        3,
        4,
    )
    b.add(
        stat(
            "أخطاء الخادم 5xx",
            f'100 * (sum(rate({REQ}{{code="5xx"}}[5m])) or vector(0)) / clamp_min(sum(rate({REQ}[5m])), 1e-9)',
            unit="percent",
            thresholds=steps((None, GREEN), (0.5, ORANGE), (2, RED)),
            decimals=2,
        ),
        3,
        4,
    )
    b.add(
        stat(
            "في الانتظار",
            "sum(ehimaya_outbox_backlog) + sum(ehimaya_ai_queue_depth)",
            thresholds=steps((None, SKY), (100, ORANGE), (1000, RED)),
            decimals=0,
            description="صناديق الإرسال (الأحداث والإشعارات) وتحليل الذكاء الاصطناعي.",
        ),
        3,
        4,
    )
    b.add(
        timeseries(
            "البلاغات الواردة حسب الصنف (في الدقيقة)",
            [target(f"sum by (category) (rate({RECEIVED}[5m])) * 60", "{{category}}")],
            stack=True,
            bars=False,
            overrides=category_overrides(),
        ),
        12,
        9,
    )
    b.add(
        bargauge(
            "البلاغات حسب الصنف (24 ساعة)",
            f"sort_desc(sum by (category) (increase({RECEIVED}[24h])))",
            "{{category}}",
            scheme="continuous-BlPu",
        )
        | {"fieldConfig": {"defaults": {"min": 0, "decimals": 0, "color": {"mode": "continuous-BlPu"}}, "overrides": category_overrides()}},
        6,
        9,
    )
    b.add(
        donut(
            "حسب نوع المُبلِّغ (24 ساعة)",
            f"sum by (reporter_kind) (increase({RECEIVED}[24h]))",
            "{{reporter_kind}}",
            colors={"anonymous": PURPLE, "citizen": NAVY, "staff": TEAL},
            names={"anonymous": "مجهول الهوية", "citizen": "مواطن مسجَّل", "staff": "القاعة"},
        ),
        6,
        9,
    )
    b.add(
        timeseries(
            "الطلبات حسب مجال الواجهة البرمجية",
            [target(f"topk(8, sum by (area) (rate({REQ}[5m])))", "{{area}}")],
            unit="reqps",
            stack=True,
        ),
        12,
        8,
    )
    b.add(
        timeseries(
            "زمن الإجابة p95 حسب المجال",
            [target(f"topk(6, histogram_quantile(0.95, sum by (le, area) (rate({DUR}[5m]))))", "{{area}}")],
            unit="s",
            thresholds_line=2,
        ),
        12,
        8,
    )
    b.add(up_timeline(), 12, 8)
    b.add(alerts_table(), 6, 8)
    b.add(logs_errors(), 6, 8)
    return b


SLATE_COLOR = "#8A94A8"


def intake() -> Board:
    b = Board(
        "ehimaya-intake",
        "ء-حماية · استقبال البلاغات ونداءات الاستغاثة",
        "مسار البلاغ من التطبيق إلى القاعدة: العدد، الزمن مقابل هدف الثانيتين، البلاغات المعلّمة للتحقق.",
        ["intake", "sos"],
    )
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


BOARDS = (pulse, intake, api, streams, identity, backup, host)


def render() -> dict[str, str]:
    return {f"{b.uid}.json": json.dumps(b.json(), ensure_ascii=False, indent=2) + "\n" for b in (f() for f in BOARDS)}


def main() -> int:
    files = render()
    if "--check" in sys.argv:
        stale = [n for n, text in files.items() if not (OUT / n).is_file() or (OUT / n).read_text(encoding="utf-8") != text]
        extra = sorted(p.name for p in OUT.glob("*.json") if p.name not in files)
        if stale or extra:
            print("infra/grafana/dashboards is not up to date; run python3 infra/grafana/build.py:", stale, extra)
            return 1
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8")
    for p in OUT.glob("*.json"):
        if p.name not in files:
            p.unlink()
    print(f"{len(files)} dashboards written to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
