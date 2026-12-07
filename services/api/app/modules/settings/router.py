"""National settings (phase 9 §2): read by every staff member, changed by the central room only, per key."""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import CurrentPrincipal, Principal
from app.modules.access import keycloak
from app.modules.features import service as features
from app.modules.settings import domain, service, thresholds
from app.modules.settings.models import PlatformSetting

router = APIRouter(prefix="/api/v1/staff/settings", tags=["staff", "settings"])
Session = Annotated[AsyncSession, Depends(get_session)]
IDLE_FEATURE = "settings.idle_timeout"


async def _staff(principal: CurrentPrincipal) -> Principal:
    if not principal.is_staff or not principal.roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")
    return principal


Staff = Annotated[Principal, Depends(_staff)]


class SettingOut(BaseModel):
    key: str
    value: Any
    version: int
    updated_by_name: str | None
    updated_at: datetime | None
    editable: bool
    # Set when the change was saved but not carried everywhere (``keycloak_not_applied`` for the idle timeout).
    warning: str | None = None


class ThresholdSpec(BaseModel):
    name: str
    group: str
    unit: str
    default: int
    low: int
    high: int


class SettingsOut(BaseModel):
    items: list[SettingOut]
    # Phase N: what each operational threshold means, for the editor of ``operations.thresholds``.
    thresholds: list[ThresholdSpec] = []


class SettingIn(BaseModel):
    value: Any
    version: int = Field(ge=0)
    reason: str = Field(min_length=5, max_length=500)


def _out(row: PlatformSetting, principal: Principal) -> SettingOut:
    return SettingOut(
        key=row.key,
        value=row.value,
        version=row.version,
        updated_by_name=row.updated_by_name,
        updated_at=row.updated_at,
        editable=service.editable(principal, row.key),
    )


@router.get("", response_model=SettingsOut)
async def list_settings(principal: Staff, session: Session) -> SettingsOut:
    return SettingsOut(
        items=[_out(row, principal) for row in await service.rows(session)],
        thresholds=[
            ThresholdSpec(name=name, group=s.group, unit=s.unit, default=s.default, low=s.low, high=s.high)
            for name, s in thresholds.SPECS.items()
        ],
    )


@router.put("/{key}", response_model=SettingOut)
async def put_setting(
    principal: Staff,
    session: Session,
    body: SettingIn,
    key: Annotated[str, Path(max_length=100)],
) -> SettingOut:
    if key == domain.MENU_ORDER and not any(
        [await features.as_for(principal, k) is not None for k in ("menu_order.edit", "systems.edit")]
    ):
        # The menu order is saved by the menu page and by the systems page (their look): one of their keys is needed.
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)
    if key == domain.STAFF_IDLE_MINUTES and await features.as_for(principal, IDLE_FEATURE) is None:
        # The idle timeout is its own tab of the settings page, revealed or withheld from the permissions page.
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)
    row = await service.update(session, principal, key, body.value, body.version, body.reason.strip())
    await session.commit()
    service.invalidate(key)
    out = _out(row, principal)
    if key == domain.STAFF_IDLE_MINUTES:
        # The dashboard applies the value in any case; Keycloak also ends a session left without a dashboard open.
        if await keycloak.apply_session_idle(int(row.value) * 60) != "applied":
            out.warning = "keycloak_not_applied"
    return out
