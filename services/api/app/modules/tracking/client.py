"""A read-only client of the Traccar REST API (6.x): ``Authorization: Bearer <token>``, HTTPS with the certificate
checked, a short timeout. Tests swap the transport with :func:`set_transport`."""

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

TIMEOUT_S = 15.0
_transport: httpx.AsyncBaseTransport | None = None


class TraccarError(Exception):
    """Traccar did not answer, refused the token, or answered something unexpected."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


def set_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


def check_url(url: str) -> str:
    """HTTPS only, no credentials or path in the address (the token travels in the header)."""
    parts = urlsplit(url.strip())
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("traccar_url_https")
    port = f":{parts.port}" if parts.port and parts.port != 443 else ""
    return f"https://{parts.hostname}{port}"


class TraccarClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = check_url(base_url)
        self._headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url, headers=self._headers, timeout=TIMEOUT_S, transport=_transport
            ) as http:
                r = await http.get(path, params=params)
        except httpx.TimeoutException as exc:
            raise TraccarError("timeout") from exc
        except httpx.HTTPError as exc:
            raise TraccarError("unreachable", type(exc).__name__) from exc
        if r.status_code in (401, 403):
            raise TraccarError("token_refused", str(r.status_code))
        if r.status_code != 200:
            raise TraccarError("http_status", str(r.status_code))
        try:
            return r.json()
        except ValueError as exc:
            raise TraccarError("not_json") from exc

    async def server(self) -> dict[str, Any]:
        out = await self._get("/api/server")
        if not isinstance(out, dict):
            raise TraccarError("not_json")
        return out

    async def _list(self, path: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        out = await self._get(path, params)
        if not isinstance(out, list):
            raise TraccarError("not_json")
        return [x for x in out if isinstance(x, dict)]

    async def devices(self) -> list[dict[str, Any]]:
        return await self._list("/api/devices")

    async def groups(self) -> list[dict[str, Any]]:
        return await self._list("/api/groups")

    async def latest(self) -> list[dict[str, Any]]:
        """The latest position of every device the account sees."""
        return await self._list("/api/positions")

    async def route(self, device_id: int, start: datetime, end: datetime) -> list[dict[str, Any]]:
        params = {"deviceId": device_id, "from": _iso(start), "to": _iso(end)}
        return await self._list("/api/positions", params)


def _iso(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
