"""Prometheus metrics (B2), exposed on ``GET /metrics`` to a scraper holding ``METRICS_TOKEN``.

A dedicated registry keeps the exposition to what operators need. Counters and histograms are per process
(each API or worker container is scraped on its own); queue depths are read from the database at scrape
time, so any instance reports the shared backlog.
"""

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

REGISTRY = CollectorRegistry(auto_describe=True)

REPORT_INGEST_SECONDS = Histogram(
    "ehimaya_report_ingest_seconds",
    "Time to receive and store a new report (POST /api/v1/reports), by reporter kind.",
    ["reporter_kind"],
    buckets=(0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0),
    registry=REGISTRY,
)
OUTBOX_BACKLOG = Gauge(
    "ehimaya_outbox_backlog",
    "Rows waiting in an outbox (events: NATS relay, notify: individual pushes and e-mails).",
    ["outbox"],
    registry=REGISTRY,
)
OUTBOX_OLDEST_AGE_SECONDS = Gauge(
    "ehimaya_outbox_oldest_age_seconds",
    "Age of the oldest row waiting in an outbox; 0 when empty.",
    ["outbox"],
    registry=REGISTRY,
)
AI_QUEUE_DEPTH = Gauge(
    "ehimaya_ai_queue_depth",
    "Reports waiting for (or in) their AI analysis.",
    registry=REGISTRY,
)
NOTIFY_FAILURES = Counter(
    "ehimaya_notify_failures_total",
    "Notification sends that failed, by channel (push, sms, email).",
    ["channel"],
    registry=REGISTRY,
)
RATELIMIT_DEGRADED = Gauge(
    "ehimaya_ratelimit_degraded",
    "1 while Valkey is unreachable and the in-process fallback limiter is used.",
    registry=REGISTRY,
)
SESSION_CHECK_DEGRADED = Counter(
    "ehimaya_session_check_degraded_total",
    "Authenticated requests whose session revocation check was skipped because Valkey was unreachable.",
    registry=REGISTRY,
)
HTTP_SERVER_ERRORS = Counter(
    "ehimaya_http_server_errors_total",
    "Responses with a 5xx status (or an unhandled exception), by area: reports (citizen intake) or other.",
    ["area"],
    registry=REGISTRY,
)
RATELIMIT_BACKEND_ERRORS = Counter(
    "ehimaya_ratelimit_backend_errors_total",
    "Valkey errors seen by the rate limiter.",
    registry=REGISTRY,
)
ANON_BUDGET_EXCEEDED = Counter(
    "ehimaya_anonymous_budget_exceeded_total",
    "Anonymous reports accepted beyond the global anonymous budget (flagged for verification).",
    registry=REGISTRY,
)
REPORTS_FLAGGED = Counter(
    "ehimaya_reports_flagged_total",
    "Reports accepted but flagged for human verification, by reason.",
    ["reason"],
    registry=REGISTRY,
)
# The monitoring dashboards (Grafana, infra/grafana): every answer, by area of the API (the first segments of its
# route template, never the path itself), method and status class; and how long the answers took.
HTTP_REQUESTS = Counter(
    "ehimaya_http_requests_total",
    "Answers of the API, by area (route group), method and status class (2xx, 3xx, 4xx, 5xx).",
    ["area", "method", "code"],
    registry=REGISTRY,
)
HTTP_REQUEST_SECONDS = Histogram(
    "ehimaya_http_request_duration_seconds",
    "Time to answer a request, by area (route group).",
    ["area"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
    registry=REGISTRY,
)
REPORTS_RECEIVED = Counter(
    "ehimaya_reports_received_total",
    "New reports stored (POST /api/v1/reports), by category, reporter kind and gouvernorat code (0 while unplaced).",
    ["category", "reporter_kind", "code"],
    registry=REGISTRY,
)
MEDIA_QUARANTINED = Counter(
    "ehimaya_media_quarantined_total",
    "Uploaded media quarantined by the verification worker, by reason.",
    ["reason"],
    registry=REGISTRY,
)

# The committees' summary (Yamen, 2026-12-07: «حوصلة احترافية للجنة الجهوية واللجنة الوطنية حسب مستوى الأزمة»,
# Grafana boards ehimaya-committee-*): the worker's loop «crisis-metrics» (app/modules/monitoring/crisis.py) reads the
# open crisis axes through the same functions as the command screen (crisis/service.figures) and sets these gauges.
# Labels are bounded: the 24 gouvernorats (code, Arabic name; code 0 «وطني» for a national axis without one), the
# four levels, the axis kinds, the figure names, the resource kinds and the directive statuses. No person, no text.
_GOV = ["code", "gov"]
CRISIS_LEVEL = Gauge(
    "ehimaya_crisis_level",
    "Highest level (1 watch, 2 alert, 3 wide intervention, 4 major disaster) of the open crisis axes of a gouvernorat; "
    "0 when none.",
    _GOV,
    registry=REGISTRY,
)
CRISIS_OP_LEVEL = Gauge(
    "ehimaya_crisis_op_level",
    "Operating level of a gouvernorat (ops/levels.py): 0 normal, 1 crisis, 2 disaster.",
    _GOV,
    registry=REGISTRY,
)
CRISIS_AXES = Gauge(
    "ehimaya_crisis_axes",
    "Open crisis axes, by gouvernorat, level and kind.",
    [*_GOV, "level", "kind"],
    registry=REGISTRY,
)
CRISIS_FIGURE = Gauge(
    "ehimaya_crisis_figure",
    "Live figures of the open crisis axes of a gouvernorat (casualties, evacuated, shelters, means, needs, decisions).",
    [*_GOV, "figure"],
    registry=REGISTRY,
)
CRISIS_MEANS = Gauge(
    "ehimaya_crisis_means",
    "Means engaged on the open axes of a gouvernorat, by kind.",
    [*_GOV, "kind"],
    registry=REGISTRY,
)
CRISIS_DIRECTIVES = Gauge(
    "ehimaya_crisis_directives",
    "Recommendations and decisions of the open axes, by issuer (governor, minister, committee) and status.",
    [*_GOV, "issuer", "status"],
    registry=REGISTRY,
)
CRISIS_DIRECTIVES_OVERDUE = Gauge(
    "ehimaya_crisis_directives_overdue",
    "Decisions of the open axes past their deadline and not done.",
    _GOV,
    registry=REGISTRY,
)
CRISIS_PARTNER_MEANS = Gauge(
    "ehimaya_crisis_partner_means",
    "Means the partner bodies' seats engage on the open axes of a gouvernorat (persons, vehicles, aircraft, boats, "
    "machines).",
    [*_GOV, "kind"],
    registry=REGISTRY,
)
CRISIS_DIRECTIVE_DONE_SECONDS = Gauge(
    "ehimaya_crisis_directive_done_seconds",
    "Mean time from issue to done of the decisions done on the open axes of a gouvernorat.",
    _GOV,
    registry=REGISTRY,
)
CRISIS_SITREPS_LATE = Gauge(
    "ehimaya_crisis_sitreps_late", "Open axes whose next situation report is past due.", _GOV, registry=REGISTRY
)
COMMITTEE_DIRECTIVES_PENDING = Gauge(
    "ehimaya_committee_directives_pending",
    "Committee directives of the last 7 days the gouvernorat has not acknowledged yet.",
    _GOV,
    registry=REGISTRY,
)
# The rooms' statistics of the same loop (folder «ops» of Grafana): interventions by category, the screens and phones
# polling the platform, the volunteers' register, and which gouvernorats have a beach (the coastal ones).
INCIDENTS = Gauge(
    "ehimaya_incidents",
    "Interventions by gouvernorat and category: open now (state=open) and opened in the last 24 hours (state=day).",
    [*_GOV, "category", "state"],
    registry=REGISTRY,
)
CLIENTS_ONLINE = Gauge(
    "ehimaya_clients_online",
    "Screens and phones that polled the platform in the last 5 minutes (sync.client), by gouvernorat and surface.",
    [*_GOV, "surface"],
    registry=REGISTRY,
)
GOV_PERFORMANCE = Gauge(
    "ehimaya_gov_performance",
    "The committees' performance figures of a gouvernorat (ops/committee.py, last 24 hours): reports, closed, "
    "avg_first_response_s, open_incidents, active_assignments, volunteers_approved, volunteers_ready, alerts_active.",
    [*_GOV, "figure"],
    registry=REGISTRY,
)
REPORTS_TO_VERIFY = Gauge(
    "ehimaya_reports_to_verify",
    "Reports still received or in progress that were flagged for human verification (needs_verification).",
    _GOV,
    registry=REGISTRY,
)
RESOURCES = Gauge(
    "ehimaya_resources", "Means of the units of a gouvernorat by status.", [*_GOV, "status"], registry=REGISTRY
)
# The weather of the platform's own grid (weather module, the source of the map and of the alert suggestions):
# per gouvernorat, the current hour's worst value over its grid points.
WEATHER = Gauge(
    "ehimaya_weather",
    "Current weather of a gouvernorat, worst of its grid points: temperature_c, humidity_pct (lowest), wind_kmh, "
    "gust_kmh, rain_24h_mm, fwi.",
    [*_GOV, "metric"],
    registry=REGISTRY,
)
WEATHER_FIRE_READINESS = Gauge(
    "ehimaya_weather_fire_readiness",
    "Daily fire readiness level in force in a gouvernorat (highest of its zones); 0 when none.",
    _GOV,
    registry=REGISTRY,
)
WEATHER_ALERTS = Gauge(
    "ehimaya_weather_alerts", "Weather alert suggestions pending, by hazard.", [*_GOV, "hazard"], registry=REGISTRY
)
WEATHER_SIMULATED = Gauge(
    "ehimaya_weather_simulated", "1 while the weather comes from the simulator ([SIM]).", registry=REGISTRY
)
GOV_COASTAL = Gauge(
    "ehimaya_gov_coastal",
    "1 for a gouvernorat with at least one beach of the coastal register.",
    _GOV,
    registry=REGISTRY,
)
# Who may see what inside Grafana itself (Yamen, 2026-12-07: «مدير النظام يقرر ما يظهره لكل دور أو حساب»): for every
# account that signed in to Grafana, the statistics the permissions catalogue leaves to it (grafana.stat_*) and the
# gouvernorats of its scope. Every panel of the folder «ops» keeps only what these allow (${__user.login}).
GRAFANA_ALLOW = Gauge(
    "ehimaya_grafana_allow",
    "1 for a statistic of a dashboard the catalogue leaves to a Grafana account.",
    ["login", "board", "stat"],
    registry=REGISTRY,
)
GRAFANA_SCOPE = Gauge(
    "ehimaya_grafana_scope",
    "1 for a gouvernorat in the scope of a Grafana account (every one, and code 0, for a national account).",
    ["login", "code"],
    registry=REGISTRY,
)
# The system administrator's screen (folder «tech»): the background loops and the accounts.
WORKER_LOOP_RUNNING = Gauge(
    "ehimaya_worker_loop_running",
    "1 while a background loop of the worker runs, 0 while its axis is stopped by the system administrator.",
    ["loop"],
    registry=REGISTRY,
)
ACCOUNTS = Gauge(
    "ehimaya_accounts",
    "Accounts of the platform: staff and staff_disabled (Keycloak, staff realm), and the citizens' accounts by kind.",
    ["kind"],
    registry=REGISTRY,
)
STAFF_ACCOUNTS = Gauge(
    "ehimaya_staff_accounts",
    "Staff accounts of a gouvernorat (Keycloak attribute gouvernorat_code).",
    _GOV,
    registry=REGISTRY,
)
CRISIS_UPDATED = Gauge(
    "ehimaya_crisis_updated_timestamp_seconds", "When the crisis gauges were last computed.", registry=REGISTRY
)
CRISIS_GAUGES = (
    CRISIS_LEVEL,
    CRISIS_OP_LEVEL,
    CRISIS_AXES,
    CRISIS_FIGURE,
    CRISIS_MEANS,
    CRISIS_DIRECTIVES,
    CRISIS_DIRECTIVES_OVERDUE,
    CRISIS_PARTNER_MEANS,
    CRISIS_DIRECTIVE_DONE_SECONDS,
    CRISIS_SITREPS_LATE,
    COMMITTEE_DIRECTIVES_PENDING,
    INCIDENTS,
    CLIENTS_ONLINE,
    GOV_PERFORMANCE,
    REPORTS_TO_VERIFY,
    RESOURCES,
    GOV_COASTAL,
    WEATHER,
    WEATHER_FIRE_READINESS,
    WEATHER_ALERTS,
    GRAFANA_ALLOW,
    GRAFANA_SCOPE,
    ACCOUNTS,
    STAFF_ACCOUNTS,
)

_QUEUES_SQL = """
SELECT 'events' AS name, count(*) AS n, coalesce(extract(epoch FROM now() - min(created_at)), 0) AS age
  FROM events.outbox WHERE published_at IS NULL
UNION ALL
SELECT 'notify', count(*), coalesce(extract(epoch FROM now() - min(created_at)), 0)
  FROM notify.outbox WHERE status = 'pending'
UNION ALL
SELECT 'ai', count(*), 0 FROM ai.analysis WHERE state IN ('pending', 'running')
"""


_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
_GROUPED = {"staff", "admin", "public", "field", "crew"}


def area_of(route: str) -> str:
    """The area of a route template: ``/api/v1/staff/crisis/{id}`` → ``staff/crisis``, ``/api/v1/reports`` →
    ``reports``, ``/health/live`` → ``health``. Bounded by the routes of the code (an unknown path is ``unmatched``)."""
    if route == "unmatched":
        return route
    parts = [p for p in route.split("/") if p and not p.startswith("{")]
    if parts[:2] == ["api", "v1"]:
        parts = parts[2:]
    if not parts:
        return "root"
    if parts[0].lstrip("@") in _GROUPED and len(parts) > 1:
        return f"{parts[0].lstrip('@')}/{parts[1]}"
    return parts[0].lstrip("@")


def method_of(method: str) -> str:
    return method if method in _METHODS else "other"


async def refresh_queues(session: AsyncSession) -> None:
    """Read the shared queue depths (called on each scrape)."""
    for name, count, age in (await session.execute(text(_QUEUES_SQL))).all():
        if name == "ai":
            AI_QUEUE_DEPTH.set(count)
        else:
            OUTBOX_BACKLOG.labels(outbox=name).set(count)
            OUTBOX_OLDEST_AGE_SECONDS.labels(outbox=name).set(float(age))
