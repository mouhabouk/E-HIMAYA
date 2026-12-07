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
    "New reports stored (POST /api/v1/reports), by category and reporter kind.",
    ["category", "reporter_kind"],
    registry=REGISTRY,
)
MEDIA_QUARANTINED = Counter(
    "ehimaya_media_quarantined_total",
    "Uploaded media quarantined by the verification worker, by reason.",
    ["reason"],
    registry=REGISTRY,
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
