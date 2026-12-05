"""The shaded words of a citizen's text (Yamen 2026-12-05): the staff answers never carry them, both kinds are shaded,
and one word is read, or the text printed without shading, only by a reader the system administrator granted it,
every time audited."""

import uuid
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.moderation.service import SHADE, masks, shade, word_at
from tests.conftest import accept_charter, report_body

TEXT = "يا كلب، قال لي باش نقتلك والنار تكبر"
URL = "/api/v1/staff"


def test_shade_keeps_the_length_and_hides_both_kinds() -> None:
    shaded = shade(TEXT)
    assert shaded is not None and len(shaded) == len(TEXT)
    assert "كلب" not in shaded and "نقتلك" not in shaded and "والنار تكبر" in shaded
    for start, end, _ in masks(TEXT):
        assert shaded[start:end] == SHADE * (end - start)
    assert shade("😀 fuck 😀") == "😀 " + SHADE * 4 + " 😀"
    assert shade("النار تكبر") == "النار تكبر" and shade(None) is None
    (first, _, kind), (second, _, flag) = masks(TEXT)
    assert word_at(TEXT, first) == ("يا كلب", kind) and kind == "hide"
    assert word_at(TEXT, second) == ("باش نقتلك", flag) and flag == "flag"
    assert word_at(TEXT, 1) is None


async def _grant(client: httpx.AsyncClient, staff: Any, key: str, sub: str) -> None:
    body = {"feature_key": key, "effect": "grant", "target_kind": "user", "target": sub, "reason": "[SIM] رئيس القاعة"}
    r = await client.post(f"{URL}/features/rules", json=body, headers=staff(["sysadmin"], gouvernorat=None))
    assert r.status_code == 201, r.text


async def test_reveal_and_print_only_when_granted(
    client: httpx.AsyncClient, citizen: dict[str, str], staff: Any, session: AsyncSession
) -> None:
    await accept_charter(client, citizen)
    r = await client.post("/api/v1/reports", json=report_body(text=TEXT), headers=citizen)
    assert r.status_code == 201, r.text
    report_id = r.json()["id"]
    head = f"room-head-{uuid.uuid4()}"
    agent, room_head = staff(["operator"]), staff(["operator"], sub=head)

    detail = (await client.get(f"{URL}/reports/{report_id}", headers=agent)).json()
    assert "كلب" not in detail["text"] and "نقتلك" not in detail["text"]
    assert [kind for _, _, kind in detail["text_masks"]] == ["hide", "flag"]
    listed = (await client.get(f"{URL}/reports", params={"limit": 500}, headers=agent)).json()["items"]
    assert all("نقتلك" not in (item["text"] or "") for item in listed)

    start = detail["text_masks"][1][0]
    reveal = {"field": "text", "start": start}
    # Nobody reads a word, nor prints the text clear, until the administrator grants it.
    for who in (agent, room_head):
        r = await client.post(f"{URL}/reports/{report_id}/masked-word", json=reveal, headers=who)
        assert r.status_code == 403
        assert (await client.post(f"{URL}/reports/{report_id}/clear-text", headers=who)).status_code == 403

    await _grant(client, staff, "reports.reveal_word", head)
    r = await client.post(f"{URL}/reports/{report_id}/masked-word", json=reveal, headers=room_head)
    assert r.status_code == 200, r.text
    assert r.json() == {"word": "باش نقتلك", "kind": "flag"}
    bad = {"field": "text", "start": start + 1}
    assert (await client.post(f"{URL}/reports/{report_id}/masked-word", json=bad, headers=room_head)).status_code == 404
    # The others still may not, and printing stays shaded for the room head too.
    assert (await client.post(f"{URL}/reports/{report_id}/masked-word", json=reveal, headers=agent)).status_code == 403
    assert (await client.post(f"{URL}/reports/{report_id}/clear-text", headers=room_head)).status_code == 403

    await _grant(client, staff, "reports.print_clear", head)
    r = await client.post(f"{URL}/reports/{report_id}/clear-text", headers=room_head)
    assert r.status_code == 200, r.text
    assert r.json()["text"] == TEXT

    rows = (
        await session.execute(
            text("SELECT action, details FROM audit.log WHERE target = :t AND action LIKE 'report.%' ORDER BY id"),
            {"t": f"report:{report_id}"},
        )
    ).all()
    actions = [a for a, _ in rows]
    assert "report.reveal_word" in actions and "report.print_clear" in actions
    revealed = next(d for a, d in rows if a == "report.reveal_word")
    assert revealed["kind"] == "flag" and "نقتلك" not in str(revealed)
