"""The statistics of the rooms and the committees on Grafana, and who may see them (Yamen, 2026-12-07: «حوصلة احترافية
للجنة الجهوية واللجنة الوطنية حسب مستوى الأزمة» ... «بالاعتماد على grafana» ... «الاحصائيات تظهر حسب دور المستعمل»
... «مدير النظام يقرر ما يظهره لكل دور أو حساب» ... «ولا تنسى إدراج حالة الطقس»; docs/monitoring/grafana.md §7).

No second source: the worker's loop «statistics» reads, every 30 seconds, what the screens of the platform read and
sets the gauges of ``app/core/metrics.py``; Prometheus keeps their history, so Grafana draws how a crisis evolves.

* the crisis axes: their levels, the figures of ``crisis.service.figures`` (the command screen's), the decisions and
  their deadlines, the situation reports due, and the committee directives not acknowledged (``ops.committee``);
* the operating level of each gouvernorat (``ops.levels``);
* the committees' performance rows (``ops.committee._PERFORMANCE``: reports, first response, open interventions,
  volunteers ready, alerts), the interventions by category and the means of the units by status;
* the screens and phones polling the platform (``sync.client``) and the coastal gouvernorats (``coastal.beach``);
* the weather of the platform's own grid (``weather.observation``, the current hour), the fire readiness level in
  force (``weather.readiness_service``) and the weather alert suggestions pending.

Then, for every account that signed in to Grafana (``access.grafana_viewer``), the dashboards and statistics the
permissions catalogue leaves to it (``ehimaya_grafana_allow``) and the gouvernorats of its scope
(``ehimaya_grafana_scope``): each panel of the folder «ops» keeps only those (infra/grafana/build.py, ``guard``).

Only counts leave the database: no name, no number, no text. The loop belongs to the idea GRAF (features/ideas.py):
stopped by the system administrator, it stops, and the dashboards say since when the figures were not computed.
"""

import asyncio
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import metrics
from app.core.security import Principal, Realm, Role
from app.modules.access.keycloak import get_directory
from app.modules.crisis import domain
from app.modules.crisis import service as crisis
from app.modules.crisis.models import Axis, Directive
from app.modules.features import registry
from app.modules.features import service as features
from app.modules.geo.models import Gouvernorat
from app.modules.monitoring.models import GrafanaViewer
from app.modules.monitoring.stats import board_key, boards_for, stat_key, stats_for
from app.modules.ops.committee import _PERFORMANCE
from app.modules.ops.models import Directive as CommitteeDirective
from app.modules.ops.models import DirectiveAck, LevelState, OpLevel
from app.modules.weather import readiness_service
from app.modules.weather.readiness_service import local_now

log = structlog.get_logger(__name__)

INTERVAL_S = 30
NATIONAL = "وطني"
FIGURES = (
    "incidents",
    "incidents_open",
    "deceased",
    "injured",
    "injured_serious",
    "transported",
    "rescued",
    "trapped",
    "evacuated",
    "shelters",
    "shelter_capacity",
    "sheltered",
    "resources",
    "volunteers",
    "needs_open",
    "decisions",
    "decisions_done",
    "decisions_failed",
    "backup_open",
)
PERFORMANCE = (
    "reports",
    "closed",
    "avg_first_response_s",
    "open_incidents",
    "active_assignments",
    "volunteers_approved",
    "volunteers_ready",
    "alerts_active",
)
OP_LEVELS = {OpLevel.NORMAL: 0, OpLevel.CRISIS: 1, OpLevel.DISASTER: 2}
ACK_WINDOW = timedelta(days=7)
# An account that has not signed in to Grafana for this long loses its allowances (Grafana's own session is 1 day).
VIEWER_TTL = timedelta(days=2)
ONLINE = timedelta(minutes=5)

_INCIDENTS = text(
    """
    SELECT coalesce(gouvernorat_code, 0) AS code, category,
           count(*) FILTER (WHERE status = 'open') AS open,
           count(*) FILTER (WHERE opened_at >= :since) AS day
    FROM ops.incident
    WHERE status = 'open' OR opened_at >= :since
    GROUP BY 1, 2
    """
)
_RESOURCES = text(
    """
    SELECT u.gouvernorat_code AS code, r.status, count(*) AS n
    FROM ops.resource r JOIN ops.unit u ON u.id = r.unit_id
    GROUP BY 1, 2
    """
)
_TO_VERIFY = text(
    """
    SELECT coalesce(gouvernorat_code, 0) AS code, count(*) AS n
    FROM reports.report
    WHERE needs_verification AND status IN ('received', 'in_progress')
    GROUP BY 1
    """
)
_ONLINE = text(
    """
    SELECT coalesce(gouvernorat_code, 0) AS code, surface, count(*) AS n
    FROM sync.client WHERE last_seen >= :since GROUP BY 1, 2
    """
)
_COASTAL = text(
    """
    SELECT DISTINCT f.gouvernorat_code AS code
    FROM coastal.beach b JOIN geo.layer_feature f ON f.id = b.feature_id
    WHERE f.gouvernorat_code IS NOT NULL
    """
)
# The current hour of every grid point, worst value per gouvernorat (humidity: the lowest).
_WEATHER = text(
    """
    SELECT p.gouvernorat_code AS code,
           max(o.temperature_c) AS temperature_c,
           min(o.relative_humidity_pct) AS humidity_pct,
           max(o.wind_speed_kmh) AS wind_kmh,
           max(o.wind_gust_kmh) AS gust_kmh,
           max(o.precipitation_24h_mm) AS rain_24h_mm,
           max(o.fwi) AS fwi,
           bool_or(p.simulated) AS simulated
    FROM weather.grid_point p
    JOIN weather.observation o ON o.point_id = p.id AND o.at = date_trunc('hour', CAST(:now AS timestamptz))
    WHERE p.gouvernorat_code IS NOT NULL
    GROUP BY 1
    """
)
_WEATHER_ALERTS = text(
    """
    SELECT g AS code, s.metric, count(*) AS n
    FROM weather.alert_suggestion s, unnest(s.gouvernorat_codes) AS g
    WHERE s.status = 'pending' AND s.valid_until > CAST(:now AS timestamptz)
    GROUP BY 1, 2
    """
)
WEATHER_METRICS = ("temperature_c", "humidity_pct", "wind_kmh", "gust_kmh", "rain_24h_mm", "fwi")


class Labels:
    def __init__(self, names: dict[int, str]) -> None:
        self.names = names

    def __call__(self, code: int | None) -> dict[str, str]:
        c = code or 0
        return {"code": str(c), "gov": self.names.get(c, str(c)) if c else NATIONAL}


async def crisis_gauges(session: AsyncSession, lab: Labels, at: datetime) -> None:
    axes = list(await session.scalars(select(Axis).where(Axis.status == "open")))
    by_gov: dict[int, list[Axis]] = defaultdict(list)
    for a in axes:
        by_gov[a.gouvernorat_code or 0].append(a)
    levels = {row.gouvernorat_code: row.level for row in await session.scalars(select(LevelState))}

    directives: dict[int, dict[tuple[str, str], int]] = defaultdict(lambda: defaultdict(int))
    overdue: dict[int, int] = defaultdict(int)
    done_s: dict[int, list[float]] = defaultdict(list)
    gov_of_axis = {a.id: a.gouvernorat_code or 0 for a in axes}
    if axes:
        rows = await session.execute(
            select(
                Directive.axis_id,
                Directive.issuer_role,
                Directive.status,
                Directive.due_at,
                Directive.issued_at,
                Directive.done_at,
            ).where(Directive.axis_id.in_(list(gov_of_axis)))
        )
        for axis_id, issuer, state, due, issued, done in rows.all():
            code = gov_of_axis[axis_id]
            directives[code][(issuer, state)] += 1
            if done is not None and issued is not None:
                done_s[code].append((done - issued).total_seconds())
            if due is not None and due < at and state not in domain.FINAL_STATUSES:
                overdue[code] += 1

    pending: dict[int, int] = defaultdict(int)
    recent = (
        await session.execute(
            select(CommitteeDirective.id, CommitteeDirective.gouvernorat_codes).where(
                CommitteeDirective.issued_at >= at - ACK_WINDOW
            )
        )
    ).all()
    if recent:
        acked = set(
            (
                await session.execute(
                    select(DirectiveAck.directive_id, DirectiveAck.gouvernorat_code).where(
                        DirectiveAck.directive_id.in_([r[0] for r in recent])
                    )
                )
            ).all()
        )
        for directive_id, codes in recent:
            for code in codes or lab.names:
                if (directive_id, code) not in acked:
                    pending[code] += 1

    figures = {code: await crisis.figures(session, [a.id for a in mine]) for code, mine in by_gov.items()}
    for code in [*sorted(lab.names), *([0] if 0 in by_gov else [])]:
        g = lab(code)
        mine = by_gov.get(code, [])
        metrics.CRISIS_LEVEL.labels(**g).set(max((a.level for a in mine), default=0))
        if code:
            metrics.CRISIS_OP_LEVEL.labels(**g).set(OP_LEVELS.get(levels.get(code, OpLevel.NORMAL), 0))
            metrics.COMMITTEE_DIRECTIVES_PENDING.labels(**g).set(pending.get(code, 0))
        counts: dict[tuple[int, str], int] = defaultdict(int)
        for a in mine:
            counts[(a.level, a.kind)] += 1
        for (level, kind), n in counts.items():
            metrics.CRISIS_AXES.labels(**g, level=str(level), kind=kind).set(n)
        f = figures.get(code)
        for name in FIGURES:
            metrics.CRISIS_FIGURE.labels(**g, figure=name).set(getattr(f, name) if f else 0)
        for kind, n in (f.resources_by_kind if f else {}).items():
            metrics.CRISIS_MEANS.labels(**g, kind=kind).set(n)
        for (issuer, state), n in directives.get(code, {}).items():
            metrics.CRISIS_DIRECTIVES.labels(**g, issuer=issuer, status=state).set(n)
        metrics.CRISIS_DIRECTIVES_OVERDUE.labels(**g).set(overdue.get(code, 0))
        for kind, n in (f.partner_means if f else {}).items():
            metrics.CRISIS_PARTNER_MEANS.labels(**g, kind=kind).set(n)
        if done_s.get(code):
            metrics.CRISIS_DIRECTIVE_DONE_SECONDS.labels(**g).set(sum(done_s[code]) / len(done_s[code]))
        metrics.CRISIS_SITREPS_LATE.labels(**g).set(
            sum(1 for a in mine if a.next_sitrep_at is not None and a.next_sitrep_at < at)
        )


async def room_gauges(session: AsyncSession, lab: Labels, at: datetime) -> None:
    for row in (await session.execute(_PERFORMANCE, {"scope": None, "since": at - timedelta(hours=24)})).all():
        for name in PERFORMANCE:
            value = getattr(row, "avg_first" if name == "avg_first_response_s" else name)
            if value is not None:
                metrics.GOV_PERFORMANCE.labels(**lab(row.code), figure=name).set(float(value))
    for code, category, open_n, day_n in (await session.execute(_INCIDENTS, {"since": at - timedelta(hours=24)})).all():
        metrics.INCIDENTS.labels(**lab(code), category=category, state="open").set(open_n)
        metrics.INCIDENTS.labels(**lab(code), category=category, state="day").set(day_n)
    for code, state, n in (await session.execute(_RESOURCES)).all():
        metrics.RESOURCES.labels(**lab(code), status=state).set(n)
    for code, n in (await session.execute(_TO_VERIFY)).all():
        metrics.REPORTS_TO_VERIFY.labels(**lab(code)).set(n)
    for code, surface, n in (await session.execute(_ONLINE, {"since": at - ONLINE})).all():
        metrics.CLIENTS_ONLINE.labels(**lab(code), surface=surface).set(n)
    for (code,) in (await session.execute(_COASTAL)).all():
        metrics.GOV_COASTAL.labels(**lab(code)).set(1)


async def weather_gauges(session: AsyncSession, lab: Labels, at: datetime) -> None:
    simulated = False
    for row in (await session.execute(_WEATHER, {"now": at})).all():
        simulated = simulated or bool(row.simulated)
        for name in WEATHER_METRICS:
            value = getattr(row, name)
            if value is not None:
                metrics.WEATHER.labels(**lab(row.code), metric=name).set(float(value))
    metrics.WEATHER_SIMULATED.set(1 if simulated else 0)
    for code, metric, n in (await session.execute(_WEATHER_ALERTS, {"now": at})).all():
        metrics.WEATHER_ALERTS.labels(**lab(code), hazard=metric).set(n)
    day = local_now(at).date()
    for code in sorted(lab.names):
        p = await readiness_service.in_force(session, code, day)
        levels = readiness_service.decided_levels(p).values() if p is not None else ()
        metrics.WEATHER_FIRE_READINESS.labels(**lab(code)).set(max(levels, default=0))


_ACCOUNT_KINDS = text("SELECT kind::text, count(*) FROM identity.account GROUP BY 1")
ACCOUNTS_EVERY_S = 300.0
_accounts: dict[str, object] = {"at": 0.0, "kinds": {}, "by_gov": {}}


async def account_gauges(session: AsyncSession, lab: Labels) -> None:
    """The accounts of the platform: the citizens' from the database, the staff's from Keycloak every 5 minutes."""
    kinds: dict[str, float] = {f"citizen_{k}": float(n) for k, n in (await session.execute(_ACCOUNT_KINDS)).all()}
    if time.monotonic() - float(_accounts["at"]) >= ACCOUNTS_EVERY_S:  # type: ignore[arg-type]
        directory = get_directory()
        staff: dict[str, float] = {}
        by_gov: dict[int, float] = {}
        if directory is not None and hasattr(directory, "count_accounts"):
            try:
                total = await directory.count_accounts()
                disabled = await directory.count_accounts(enabled=False)
                if total is not None:
                    staff["staff"] = float(total)
                if disabled is not None:
                    staff["staff_disabled"] = float(disabled)
                for code in sorted(lab.names):
                    n = await directory.count_accounts(gouvernorat_code=code)
                    if n is not None:
                        by_gov[code] = float(n)
            except Exception:
                log.warning("statistics.keycloak_unreachable", exc_info=True)
        _accounts.update(at=time.monotonic(), kinds=staff, by_gov=by_gov)
    for kind, n in {**kinds, **_accounts["kinds"]}.items():  # type: ignore[dict-item]
        metrics.ACCOUNTS.labels(kind=kind).set(n)
    for code, n in _accounts["by_gov"].items():  # type: ignore[attr-defined]
        metrics.STAFF_ACCOUNTS.labels(**lab(code)).set(n)


def principal_of(viewer: GrafanaViewer) -> Principal:
    roles = frozenset(r for r in (Role.__members__.get(v.upper()) for v in viewer.roles) if r is not None)
    return Principal(viewer.subject, Realm.STAFF, roles, viewer.gouvernorat_code)


async def allowances(session: AsyncSession, lab: Labels, at: datetime) -> None:
    """For every account seen in Grafana lately: the dashboards x statistics the catalogue leaves to it, and the
    gouvernorats of its scope."""
    viewers = list(await session.scalars(select(GrafanaViewer).where(GrafanaViewer.signed_in_at >= at - VIEWER_TTL)))
    if not viewers:
        return
    reg = registry.get()
    rules = await features.rules_in_force()
    for viewer in viewers:
        principal = principal_of(viewer)

        def shown(key: str, principal: Principal = principal) -> bool:
            return not features.decide(principal, reg.chain(key), "GET", rules, at).hidden

        for board in boards_for(principal):
            if not shown(board_key(board.uid)):
                continue
            for stat in stats_for(principal):
                if shown(stat_key(stat)):
                    metrics.GRAFANA_ALLOW.labels(login=viewer.login, board=board.uid, stat=stat).set(1)
        codes = [0, *sorted(lab.names)] if principal.is_national else [principal.gouvernorat_code or -1]
        for code in codes:
            metrics.GRAFANA_SCOPE.labels(login=viewer.login, code=str(code)).set(1)


async def snapshot(session: AsyncSession, now: datetime | None = None) -> None:
    """Compute every gauge of the rooms', the committees' and the weather's statistics, and the allowances."""
    at = now or datetime.now(UTC)
    lab = Labels(dict((await session.execute(select(Gouvernorat.code, Gouvernorat.name_ar))).all()))
    for gauge in metrics.CRISIS_GAUGES:
        gauge.clear()
    await crisis_gauges(session, lab, at)
    await room_gauges(session, lab, at)
    await weather_gauges(session, lab, at)
    await account_gauges(session, lab)
    await allowances(session, lab, at)
    metrics.CRISIS_UPDATED.set(time.time())


async def statistics_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            async with sessionmaker() as session:
                await snapshot(session)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("statistics.failed")
        await asyncio.sleep(INTERVAL_S)
