"""ء-حماية / e-Himaya — core API entry point."""

import asyncio
import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import metrics
from app.core.access import ApiError
from app.core.config import get_settings
from app.core.db import dispose_engine, get_system_sessionmaker
from app.core.events import relay_forever, start_bus, stop_bus
from app.core.logging import configure_logging
from app.core.security import feature_guard
from app.modules import models as _models  # noqa: F401  (registers every table for cross-module foreign keys)
from app.modules.access import account_requests, accounts
from app.modules.access.router import router as access_router
from app.modules.access.worker import breakglass_forever
from app.modules.address_warnings.router import crew_router as address_warnings_crew_router
from app.modules.address_warnings.router import me_router as address_warnings_me_router
from app.modules.address_warnings.router import router as address_warnings_router
from app.modules.address_warnings.service import reminders_forever as aw_reminders_forever
from app.modules.ai.dictation import router as dictation_router
from app.modules.ai.pipeline import analyze_forever
from app.modules.ai.router import router as ai_router
from app.modules.analytics.library import router as analytics_library_router
from app.modules.analytics.router import router as analytics_router
from app.modules.analytics.worker import analytics_forever
from app.modules.anomaly.router import router as anomaly_router
from app.modules.appdownload.router import router as appdownload_router
from app.modules.appinfo.feedback import router as appinfo_feedback_router
from app.modules.appinfo.router import router as appinfo_router
from app.modules.audit.journal import router as journal_router
from app.modules.audit.router import router as audit_router
from app.modules.auditor.router import inbox_router as auditor_inbox_router
from app.modules.auditor.router import router as auditor_router
from app.modules.availability.router import router as availability_router
from app.modules.basemap.router import public_router as basemap_public_router
from app.modules.basemap.router import router as basemap_router
from app.modules.basemap.router import tiles_router as basemap_tiles_router
from app.modules.boards.router import router as boards_router
from app.modules.capacity.router import router as capacity_router
from app.modules.capacity.service import reminders_forever as capacity_reminders_forever
from app.modules.capacity.staff_router import crew_router as capacity_crew_router
from app.modules.capacity.staff_router import router as capacity_staff_router
from app.modules.checklist.router import router as checklist_router
from app.modules.checklist.service import checklist_forever
from app.modules.closed.rules import CLOSED_SQLSTATE
from app.modules.coastal.router import public_router as coastal_router
from app.modules.coastal.router import router as coastal_staff_router
from app.modules.coastal.worker import coastal_forever
from app.modules.contact.router import router as contact_router
from app.modules.contact.router import staff_router as contact_staff_router
from app.modules.content.booklets import router as booklets_router
from app.modules.content.guide import router as guide_router
from app.modules.content.router import router as content_router
from app.modules.crisis.buildings_router import crew_router as buildings_crew_router
from app.modules.crisis.buildings_router import router as buildings_router
from app.modules.crisis.router import router as crisis_router
from app.modules.crisis.seats_worker import seats_forever
from app.modules.crisis.worker import crisis_forever
from app.modules.crisis_command.router import router as crisis_command_router
from app.modules.decision.coverage import router as coverage_router
from app.modules.decision.procedures import procedures_forever
from app.modules.decision.router import router as decision_router
from app.modules.devtools.router import router as devtools_router
from app.modules.doctors.committee_router import router as medical_committee_router
from app.modules.doctors.router import router as doctors_router
from app.modules.doctors.staff_router import router as doctors_staff_router
from app.modules.drill.router import router as drill_router
from app.modules.drones.router import internal_router as drones_internal_router
from app.modules.drones.router import router as drones_router
from app.modules.evidence.router import router as evidence_router
from app.modules.evidence.worker import evidence_forever
from app.modules.exports.router import router as exports_router
from app.modules.features import registry as features_registry
from app.modules.features.loops import gated
from app.modules.features.profiles import router as profiles_router
from app.modules.features.router import public_router as features_public_router
from app.modules.features.router import router as features_router
from app.modules.features.systems import router as feature_systems_router
from app.modules.field_drawing.router import crew_router as field_drawing_crew_router
from app.modules.field_drawing.router import router as field_drawing_router
from app.modules.forecast.router import router as forecast_router
from app.modules.forecast.sources_router import router as forecast_sources_router
from app.modules.forecast.sources_service import forecast_sources_forever
from app.modules.geo.router import router as geo_router
from app.modules.health.router import metrics_router
from app.modules.health.router import router as health_router
from app.modules.identity.email import router as identity_email_router
from app.modules.identity.internal import router as identity_internal_router
from app.modules.identity.router import router as identity_router
from app.modules.incident_sites.router import router as incident_sites_router
from app.modules.inspections.router import admin_router as inspections_admin_router
from app.modules.inspections.router import app_router as inspections_app_router
from app.modules.inspections.router import public_router as inspections_public_router
from app.modules.inspections.router import rooms_router as inspections_rooms_router
from app.modules.inspections.router import router as inspections_router
from app.modules.inventory.fleet import router as fleet_router
from app.modules.inventory.kit_router import crew_router as kit_crew_router
from app.modules.inventory.kit_router import router as kit_router
from app.modules.inventory.orders import crew_router as reposition_crew_router
from app.modules.inventory.orders import staff_router as reposition_staff_router
from app.modules.inventory.report import router as fleet_report_router
from app.modules.inventory.router import router as inventory_router
from app.modules.knowledge.indexer import knowledge_forever
from app.modules.knowledge.router import router as knowledge_router
from app.modules.layers.router import public_router as layers_router
from app.modules.layers.router import router as layers_staff_router
from app.modules.learning.router import router as learning_router
from app.modules.learning.worker import learning_forever
from app.modules.liaison.body_app import router as liaison_body_app_router
from app.modules.liaison.body_memory import router as liaison_body_memory_router
from app.modules.liaison.exchange import exchange_forever as liaison_exchange_forever
from app.modules.liaison.partner_router import router as liaison_partner_router
from app.modules.liaison.router import router as liaison_router
from app.modules.life.router import crew_router as life_crew_router
from app.modules.life.router import router as life_router
from app.modules.medical.router import me_router as medical_me_router
from app.modules.medical.router import router as medical_router
from app.modules.modelcards.router import router as modelcards_router
from app.modules.monitoring.router import gate_router as monitoring_gate_router
from app.modules.monitoring.router import router as monitoring_router
from app.modules.monitoring.statistics import statistics_forever
from app.modules.notify.cap_router import public_router as cap_public_router
from app.modules.notify.cap_router import staff_router as cap_staff_router
from app.modules.notify.delivery import deliver_forever
from app.modules.notify.router import router as notify_router
from app.modules.notify.staff_router import router as notify_staff_router
from app.modules.ops.command_router import router as command_router
from app.modules.ops.crew_router import router as crew_router
from app.modules.ops.crew_router import staff_router as crew_staff_router
from app.modules.ops.crew_stream import router as crew_stream_router
from app.modules.ops.field_map import router as field_map_router
from app.modules.ops.field_router import crew_router as field_crew_router
from app.modules.ops.field_router import router as field_router
from app.modules.ops.field_router import staff_router as field_staff_router
from app.modules.ops.gallery import router as gallery_router
from app.modules.ops.router import router as ops_router
from app.modules.ops.unit_log import reminders_forever as unit_log_reminders_forever
from app.modules.ops.unit_log_router import crew_router as unit_log_crew_router
from app.modules.ops.unit_log_router import router as unit_log_router
from app.modules.orgs.cameras import bridges_forever, licenses_forever
from app.modules.orgs.cameras_router import payments_router as orgs_payments_router
from app.modules.orgs.cameras_router import router as orgs_cameras_router
from app.modules.orgs.cameras_router import staff_router as orgs_cameras_staff_router
from app.modules.orgs.field_router import router as orgs_field_router
from app.modules.orgs.prealert import prealerts_forever
from app.modules.orgs.prealert_router import router as orgs_prealert_router
from app.modules.orgs.prealert_router import staff_router as orgs_prealert_staff_router
from app.modules.orgs.prevention_router import router as orgs_prevention_router
from app.modules.orgs.prevention_router import staff_router as orgs_prevention_staff_router
from app.modules.orgs.router import router as orgs_router
from app.modules.orgs.space import router as orgs_space_router
from app.modules.orgs.staff_router import router as orgs_staff_router
from app.modules.par.router import crew_router as par_crew_router
from app.modules.par.router import router as par_router
from app.modules.personnel.router import router as personnel_router
from app.modules.places.router import router as places_router
from app.modules.privacy.retention import retention_forever
from app.modules.privacy.router import router as privacy_router
from app.modules.programmes.router import router as programmes_router
from app.modules.programmes.securing_router import crew_router as securings_crew_router
from app.modules.programmes.securing_router import router as securings_router
from app.modules.programmes.securing_worker import securings_forever
from app.modules.programmes.worker import programmes_forever
from app.modules.references.router import router as references_router
from app.modules.register.router import router as register_router
from app.modules.register.worker import register_forever
from app.modules.reports.callcards_router import router as call_cards_router
from app.modules.reports.jurisdiction import sla_forever
from app.modules.reports.live import hub
from app.modules.reports.live import router as live_router
from app.modules.reports.router import router as reports_router
from app.modules.reports.staff_router import router as staff_router
from app.modules.reports.uploads import router as uploads_router
from app.modules.reports.uploads import verify_forever
from app.modules.rewards.consumer import rewards_forever
from app.modules.rewards.router import router as rewards_router
from app.modules.rewards.staff_router import router as rewards_staff_router
from app.modules.safety.history import router as safety_history_router
from app.modules.safety.history import staff_router as safety_history_staff_router
from app.modules.safety.router import router as safety_router
from app.modules.schedule.exchange import exchange_forever
from app.modules.schedule.exchange_router import crew_router as exchange_crew_router
from app.modules.schedule.exchange_router import router as exchange_router
from app.modules.schedule.router import router as schedule_router
from app.modules.screens.router import device_router as screen_device_router
from app.modules.screens.router import staff_router as screens_router
from app.modules.sensors.router import internal_router as sensors_internal_router
from app.modules.sensors.router import router as sensors_router
from app.modules.sensors.silence import silence_forever
from app.modules.settings import service as platform_settings
from app.modules.settings.router import router as settings_router
from app.modules.snacr.router import router as snacr_router
from app.modules.sqlconsole.router import router as sqlconsole_router
from app.modules.strategies.router import router as strategies_router
from app.modules.streams.camera_events import router as camera_events_router
from app.modules.streams.camera_events import staff_router as camera_events_staff_router
from app.modules.streams.internal import router as streams_internal_router
from app.modules.streams.router import router as streams_router
from app.modules.streams.staff_router import router as streams_staff_router
from app.modules.streams.worker import ingest_forever, streams_forever, vision_images_forever
from app.modules.survey.router import crew_router as survey_crew_router
from app.modules.survey.router import router as survey_router
from app.modules.sync.router import crew_router as sync_crew_router
from app.modules.sync.router import public_router as sync_public_router
from app.modules.sync.router import router as sync_router
from app.modules.sync.worker import sync_forever
from app.modules.syslogs.router import router as syslogs_router
from app.modules.telephony.internal import router as telephony_internal_router
from app.modules.telephony.live import call_transcripts_forever
from app.modules.telephony.staff_router import router as telephony_staff_router
from app.modules.telephony.transcript import router as telephony_transcript_router
from app.modules.telephony.worker import ari_events_forever, endpoints_forever, recordings_forever
from app.modules.towers.router import internal_router as towers_internal_router
from app.modules.towers.router import router as towers_router
from app.modules.tracking.cards_router import router as tracking_cards_router
from app.modules.tracking.fleet_router import router as tracking_fleet_router
from app.modules.tracking.fuel_month_router import router as tracking_fuel_month_router
from app.modules.tracking.router import push_router as tracking_push_router
from app.modules.tracking.router import router as tracking_router
from app.modules.tracking.stops_router import router as tracking_stops_router
from app.modules.tracking.worker import stops_forever, traccar_forever
from app.modules.training.router import crew_router as training_crew_router
from app.modules.training.router import router as training_router
from app.modules.training.service import training_forever
from app.modules.volunteers.router import router as volunteers_router
from app.modules.volunteers.staff_router import router as volunteers_staff_router
from app.modules.weather.readiness_router import router as fire_readiness_router
from app.modules.weather.router import router as weather_router
from app.modules.weather.staff_router import router as weather_staff_router
from app.modules.weather.worker import weather_forever
from app.modules.window.router import router as window_router

log = structlog.get_logger()
_REQUEST_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")
# JSON API: nothing may be rendered, framed or scripted from its responses (A3).
_API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}
# Swagger UI and ReDoc (development only) load their scripts from a CDN: no CSP on those pages.
_DOCS_PATHS = ("/docs", "/redoc")

WorkerLoop = Callable[[async_sessionmaker[AsyncSession]], Coroutine[Any, Any, None]]
# Background loops run by the worker role (PROCESS_ROLE=worker|all). Each one must be safe to run in
# several processes at once (row locks with SKIP LOCKED, leases or advisory locks). Modules add theirs here.
WORKER_LOOPS: list[tuple[str, WorkerLoop]] = [
    ("outbox-relay", relay_forever),
    ("media-verify", verify_forever),
    ("ai-analysis", analyze_forever),
    ("notify-delivery", deliver_forever),
    ("retention", retention_forever),
    ("stream-segments", ingest_forever),
    ("stream-lifecycle", streams_forever),
    ("vision-images", vision_images_forever),
    ("weather-grid", weather_forever),
    ("coastal", coastal_forever),
    ("programmes", programmes_forever),
    ("securings-watch", securings_forever),
    ("crisis", crisis_forever),
    ("crisis-seats", seats_forever),
    ("register", register_forever),
    ("procedures-index", procedures_forever),
    ("telephony-events", ari_events_forever),
    ("telephony-recordings", recordings_forever),
    ("telephony-endpoints", endpoints_forever),
    ("call-transcripts", call_transcripts_forever),
    ("knowledge", knowledge_forever),
    ("analytics", analytics_forever),
    ("rewards", rewards_forever),
    ("sla-escalation", sla_forever),
    ("breakglass", breakglass_forever),
    ("evidence", evidence_forever),
    ("plan-checklist", checklist_forever),
    ("learning", learning_forever),
    ("shift-exchange", exchange_forever),
    ("org-prealerts", prealerts_forever),
    ("camera-licenses", licenses_forever),
    ("camera-bridges", bridges_forever),
    ("address-warning-reminders", aw_reminders_forever),
    ("unit-log-reminders", unit_log_reminders_forever),
    ("hospital-capacity-reminders", capacity_reminders_forever),
    ("forecast-sources", forecast_sources_forever),
    ("data-sync", sync_forever),
    ("training-watch", training_forever),
    ("tracking-traccar", traccar_forever),
    ("tracking-stops", stops_forever),
    ("liaison-exchange", liaison_exchange_forever),
    ("device-silence", silence_forever),
    ("statistics", statistics_forever),
]
# Paths a worker-role process still serves: probes and the metrics scrape, never SOS traffic.
_WORKER_PATHS = ("/health/", "/metrics")
# Probes and scrapes: no access log line (they would drown the rest).
_QUIET_PATHS = ("/health/", "/metrics")


def _route_of(request: Request) -> str:
    route = request.scope.get("route")
    return str(getattr(route, "path", None) or "unmatched")


def start_worker_loops(sessionmaker: async_sessionmaker[AsyncSession]) -> list[asyncio.Task[None]]:
    # A loop of an axis (features/ideas.py) stops while the administrator stops its axis for everyone.
    return [asyncio.create_task(gated(name, loop)(sessionmaker), name=name) for name, loop in WORKER_LOOPS]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    log.info("api.start", version=app.version, process_role=settings.process_role)
    bus = await start_bus()
    bus.add_listener(hub.on_event)
    bus.add_listener(platform_settings.on_event)
    workers: list[asyncio.Task[None]] = []
    if settings.background_workers and settings.process_role in ("worker", "all"):
        # Worker loops act for no principal: system database scope (row-level security, phase 9 §9.1).
        workers = start_worker_loops(get_system_sessionmaker())
    try:
        yield
    finally:
        for task in workers:
            task.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        await stop_bus()
        await dispose_engine()
        log.info("api.stop")


# Version of the HTTP contract (docs/api/README.md): /api/v1 only grows; the minor number follows the phase.
API_VERSION = "1.10.0"


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.api_log_level)

    production = settings.app_env == "production"
    app = FastAPI(
        title="ء-حماية / e-Himaya API",
        version=API_VERSION,
        lifespan=lifespan,
        # Interactive documentation and the schema are development aids; production does not publish them.
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
        # Phase 5: the windows of the citizen app and of the portal the administrator closed, on every route.
        dependencies=[Depends(feature_guard)],
    )
    headers = dict(_SECURITY_HEADERS)
    if production:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    if settings.api_cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.api_cors_origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=[
                "Authorization",
                "Content-Type",
                "Accept-Language",
                "X-Request-ID",
                "X-Device-Key",
                "X-Screen-Token",
                "X-Pairing-Secret",
            ],
            # Anonymous report quota (phase 9 §3), read by the app after each report.
            expose_headers=["X-Anon-Quota-Limit", "X-Anon-Quota-Remaining"],
            max_age=600,
        )

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError) -> JSONResponse:
        # Errors naming more than a code, e.g. 409 already_claimed with the claiming room.
        return JSONResponse({"detail": exc.detail, **exc.extra}, status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(DBAPIError)
    async def closed_record(request: Request, exc: DBAPIError) -> Response:
        # A closed record is closed for every surface (app/modules/closed/rules.py): the database refuses the change.
        if getattr(exc.orig, "sqlstate", None) == CLOSED_SQLSTATE:
            return JSONResponse({"detail": "closed_record"}, status_code=status.HTTP_409_CONFLICT)
        raise exc

    @app.middleware("http")
    async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if _REQUEST_ID.match(incoming) else uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id, path=request.url.path)
        if settings.process_role == "worker" and not request.url.path.startswith(_WORKER_PATHS):
            response: Response = JSONResponse({"detail": "worker_process"}, status_code=503)
        else:
            area = "reports" if request.url.path.startswith("/api/v1/reports") else "other"
            started = time.perf_counter()
            try:
                response = await call_next(request)
            except Exception:
                metrics.HTTP_SERVER_ERRORS.labels(area=area).inc()
                log.exception("http.unhandled", method=request.method, route=_route_of(request))
                raise
            if response.status_code >= 500:
                metrics.HTTP_SERVER_ERRORS.labels(area=area).inc()
            if not request.url.path.startswith(_QUIET_PATHS):
                # The monitoring dashboards (infra/grafana): rate, errors and duration by area of the API.
                group = metrics.area_of(_route_of(request))
                metrics.HTTP_REQUESTS.labels(
                    area=group, method=metrics.method_of(request.method), code=f"{response.status_code // 100}xx"
                ).inc()
                metrics.HTTP_REQUEST_SECONDS.labels(area=group).observe(time.perf_counter() - started)
            if not request.url.path.startswith(_QUIET_PATHS):
                # One line per request (the logs window, docs/phase-h/design-h5.md §1): the route template, never
                # the path itself (it may hold an identifier) nor the query string.
                status_code = response.status_code
                emit = log.error if status_code >= 500 else log.warning if status_code >= 400 else log.info
                emit(
                    "http.request",
                    method=request.method,
                    route=_route_of(request),
                    status=status_code,
                    duration_ms=round((time.perf_counter() - started) * 1000, 1),
                )
        response.headers["X-Request-ID"] = request_id
        response.headers.update(headers)
        # Answers carry personal data: no browser or proxy keeps them unless an endpoint says otherwise (ASVS V8.2.1).
        response.headers.setdefault("Cache-Control", "no-store")
        if not request.url.path.startswith(_DOCS_PATHS) or production:
            response.headers["Content-Security-Policy"] = _API_CSP
        return response

    routers = (
        health_router,
        metrics_router,
        geo_router,
        identity_router,
        identity_email_router,
        reports_router,
        staff_router,
        call_cards_router,
        ops_router,
        command_router,
        volunteers_router,
        volunteers_staff_router,
        doctors_router,
        doctors_staff_router,
        medical_committee_router,
        medical_router,
        medical_me_router,
        notify_router,
        notify_staff_router,
        cap_public_router,
        cap_staff_router,
        content_router,
        guide_router,
        booklets_router,
        contact_router,
        contact_staff_router,
        safety_router,
        safety_history_router,
        safety_history_staff_router,
        orgs_router,
        orgs_space_router,
        orgs_staff_router,
        orgs_prevention_router,
        orgs_prevention_staff_router,
        orgs_prealert_router,
        orgs_prealert_staff_router,
        orgs_cameras_router,
        orgs_cameras_staff_router,
        orgs_payments_router,
        orgs_field_router,
        ai_router,
        dictation_router,
        exports_router,
        live_router,
        uploads_router,
        streams_router,
        streams_staff_router,
        streams_internal_router,
        camera_events_router,
        camera_events_staff_router,
        audit_router,
        journal_router,
        syslogs_router,
        monitoring_router,
        monitoring_gate_router,
        sqlconsole_router,
        devtools_router,
        privacy_router,
        weather_router,
        weather_staff_router,
        fire_readiness_router,
        forecast_sources_router,
        forecast_router,
        decision_router,
        telephony_transcript_router,
        telephony_staff_router,
        telephony_internal_router,
        knowledge_router,
        analytics_router,
        analytics_library_router,
        rewards_router,
        rewards_staff_router,
        settings_router,
        access_router,
        evidence_router,
        appinfo_router,
        appinfo_feedback_router,
        crew_router,
        crew_stream_router,
        gallery_router,
        crew_staff_router,
        field_router,
        field_staff_router,
        field_crew_router,
        layers_router,
        layers_staff_router,
        coastal_router,
        coastal_staff_router,
        programmes_router,
        securings_router,
        crisis_router,
        unit_log_router,
        incident_sites_router,
        screens_router,
        screen_device_router,
        auditor_router,
        auditor_inbox_router,
        capacity_staff_router,
        buildings_router,
        register_router,
        exchange_router,
        exchange_crew_router,
        survey_router,
        survey_crew_router,
        sync_router,
        sync_crew_router,
        sync_public_router,
        schedule_router,
        inventory_router,
        fleet_router,
        fleet_report_router,
        kit_router,
        kit_crew_router,
        coverage_router,
        reposition_staff_router,
        reposition_crew_router,
        profiles_router,
        personnel_router,
        inspections_router,
        inspections_rooms_router,
        inspections_admin_router,
        inspections_app_router,
        inspections_public_router,
        address_warnings_router,
        address_warnings_crew_router,
        address_warnings_me_router,
        liaison_router,
        liaison_partner_router,
        liaison_body_app_router,
        liaison_body_memory_router,
        life_router,
        life_crew_router,
        basemap_router,
        basemap_tiles_router,
        basemap_public_router,
        appdownload_router,
        identity_internal_router,
        sensors_router,
        sensors_internal_router,
        towers_router,
        towers_internal_router,
        places_router,
        availability_router,
        snacr_router,
        references_router,
        strategies_router,
        drones_router,
        drones_internal_router,
        checklist_router,
        modelcards_router,
        anomaly_router,
        learning_router,
    )
    for router in routers:
        app.include_router(router)
    app.include_router(account_requests.router)
    app.include_router(accounts.router)
    app.include_router(features_router)
    app.include_router(feature_systems_router)
    app.include_router(boards_router)
    app.include_router(features_public_router)
    app.include_router(window_router)
    app.include_router(drill_router)
    app.include_router(par_router)
    app.include_router(par_crew_router)
    app.include_router(buildings_crew_router)
    app.include_router(unit_log_crew_router)
    app.include_router(securings_crew_router)
    app.include_router(capacity_crew_router)
    app.include_router(capacity_router)
    app.include_router(field_map_router)
    app.include_router(field_drawing_router)
    app.include_router(field_drawing_crew_router)
    app.include_router(training_router)
    app.include_router(training_crew_router)
    app.include_router(tracking_router)
    app.include_router(tracking_push_router)
    app.include_router(tracking_fleet_router)
    app.include_router(tracking_fuel_month_router)
    app.include_router(tracking_cards_router)
    app.include_router(tracking_stops_router)
    app.include_router(crisis_command_router)
    features_registry.install(app.routes)
    return app


app = create_app()
