"""The continuous training, OS16 (additions/40-staff-training): the library by axis (lessons, the bank of questions with
their answers, videos and PDF files), the update held until published, a question under update or withdrawn leaving
the apps at once, the phones' sync, and the axis in the administrator's hands."""

import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.features import ideas, registry
from app.modules.sync import domain as sync
from app.modules.training import domain
from tests.test_crew import Leader
from tests.test_features import revoke, rule

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/training"


def test_the_rules_without_the_database() -> None:
    parents: dict[str, str | None] = {"a": None, "b": "a", "c": "b", "d": None}
    assert domain.subtree(parents, "a") == {"a", "b", "c"}
    assert domain.depth(parents, "c") == 3 and domain.depth(parents, "d") == 1
    assert domain.depth({"x": "y", "y": "x"}, "x") > domain.TOPIC_DEPTH_MAX
    # An axis is live when it and every axis above it are shown.
    assert domain.live_topics(parents, {"a", "c", "d"}) == {"a", "d"}
    assert domain.in_live_topic([], set()) and not domain.in_live_topic(["c"], {"a"})
    score = domain.score(
        [
            {"choice": 1, "correct": 1, "paragraph": 0},
            {"choice": 0, "correct": 2, "paragraph": 3},
            {"choice": None, "correct": 0, "paragraph": 3},
            {"choice": 2, "correct": 2},
            {"choice": 1, "correct": 1},
        ],
        80,
    )
    assert (score.pct, score.passed, score.review) == (60, False, (3,))
    step = domain.cert_step(date(2026, 11, 18), date(2027, 1, 10), 60, 30, 15)
    assert step.assign and not step.remind and not step.alert and step.due == date(2026, 12, 26)
    assert domain.sheet_state("done", date(2026, 11, 1), date(2026, 11, 3), 2, date(2026, 11, 18)) == "done_late"
    assert domain.sheet_state("open", date(2026, 11, 1), None, 0, date(2026, 11, 18)) == "late"
    assert domain.topics_in("حريق سيارة كهربائية وبطارية ليثيوم") == ["ev_fire"]
    assert domain.draw(["q1", "q2", "q3", "q4"], 3, "s") == domain.draw(["q4", "q3", "q2", "q1"], 3, "s")


def test_the_library_rides_the_one_change_feed() -> None:
    """Yamen's standing rule: one piece of information synchronised across the apps. The training tables more than one
    surface shows are in the change feed; a result names the agent's card."""
    for table in ("setting", "topic", "lesson", "question", "media", "campaign", "assignment", "slot"):
        assert ("training", table) in sync.JOURNAL_KINDS
    at = datetime.now(UTC)
    held = sync.journal_item(1, "training", "question", "U", {"id": "q1"}, ["pending"], {}, {}, None, at, "x")
    assert held is not None and held.kind == "training_question" and held.id == "q1" and held.fields == ["pending"]
    result = sync.journal_item(2, "training", "assignment", "U", {"id": "a1"}, [], {"agent_id": "ag"}, {}, 21, at, "x")
    assert result is not None and result.kind == "training_result" and result.id == "ag"
    assert "training_library" in sync.KINDS


def test_the_catalogue_and_the_axis_hold_the_training() -> None:
    import app.main  # noqa: F401 - installs the registry

    reg = registry.get()
    idea = next(i for i in ideas.IDEAS if i.key == "training")
    assert idea.codes == ("OS16",) and "training-watch" in idea.loops
    assert reg.features["training.topics"].page == "training"
    assert reg.features["field_training.quiz"].page == "field_training"


def _trainer(staff: Staff, gouvernorat: int | None = None) -> dict[str, str]:
    return staff(["personnel_officer"], gouvernorat, name="[SIM] فريق التكوين")


async def _question(client: httpx.AsyncClient, h: dict[str, str], topic: str, n: int) -> dict[str, Any]:
    r = await client.post(
        f"{URL}/questions",
        json={
            "text": f"[SIM] سؤال {n} عن الضمادات الضاغطة {uuid.uuid4().hex[:6]}",
            "options": ["الضغط المباشر", "رفع الطرف فقط", "الانتظار"],
            "correct": 0,
            "explanation": "الضغط المباشر يوقف النزيف.",
            "topic_ids": [topic],
        },
        headers=h,
    )
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


async def _library(leader: Leader, etag: str | None = None) -> httpx.Response:
    headers = {**leader.h, **({"If-None-Match": etag} if etag else {})}
    return await leader.client.get("/api/v1/crew/training/library", headers=headers)


async def _library_pushes(session: AsyncSession, token: str) -> int:
    return int(
        await session.scalar(
            text(
                "SELECT count(*) FROM notify.outbox WHERE channel = 'staff_push' AND address = :t"
                " AND payload->'data'->>'what' = 'library'"
            ),
            {"t": token},
        )
        or 0
    )


async def test_axes_lessons_held_updates_and_the_phones(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    h = _trainer(staff)
    topics = (await client.get(f"{URL}/topics", headers=h)).json()
    first_aid = next(t for t in topics if t["key"] == "first_aid")
    bleeding = next(t for t in topics if t["key"] == "bleeding")
    assert bleeding["parent_id"] == first_aid["id"] and bleeding["depth"] == 2

    # The training team adds an axis under «النزيف»; a fourth level and a loop are refused.
    r = await client.post(
        f"{URL}/topics",
        json={"name_ar": f"[SIM] الضمادات الضاغطة {uuid.uuid4().hex[:4]}", "parent_id": bleeding["id"]},
        headers=h,
    )
    assert r.status_code == 201, r.text
    axis = r.json()
    assert axis["depth"] == 3
    deep = await client.post(f"{URL}/topics", json={"name_ar": "[SIM] عميق", "parent_id": axis["id"]}, headers=h)
    assert deep.json()["detail"] == "topic_too_deep"
    loop = await client.patch(
        f"{URL}/topics/{first_aid['id']}", json={"name_ar": first_aid["name_ar"], "parent_id": axis["id"]}, headers=h
    )
    assert loop.json()["detail"] == "topic_too_deep"
    # A regional account writes its own gouvernorat only.
    regional = _trainer(staff, 61)
    assert (
        await client.patch(f"{URL}/topics/{axis['id']}", json={"name_ar": "x x"}, headers=regional)
    ).status_code == 403

    qs = [await _question(client, h, axis["id"], n) for n in range(3)]
    lesson = await client.post(
        f"{URL}/lessons",
        json={
            "title": "[SIM] إيقاف النزيف بالضغط",
            "paragraphs": [{"title": "الضغط المباشر", "body": "اضغط على الجرح بضمادة نظيفة."}],
            "topic_ids": [axis["id"]],
        },
        headers=h,
    )
    assert lesson.status_code == 201, lesson.text
    lid = lesson.json()["id"]
    r = await client.put(f"{URL}/lessons/{lid}/questions", json={"question_ids": [q["id"] for q in qs]}, headers=h)
    assert r.status_code == 200, r.text
    r = await client.post(f"{URL}/lessons/{lid}/publish", headers=h)
    assert r.status_code == 200, r.text and r.json()["state"] == "published"

    # The axis holds what was put in it, and the filter of the library follows the branch.
    in_axis = {t["id"]: t for t in (await client.get(f"{URL}/topics", headers=h)).json()}[axis["id"]]
    assert (in_axis["lessons"], in_axis["questions"]) == (1, 3)
    under = (await client.get(f"{URL}/lessons", params={"topic": first_aid["id"]}, headers=h)).json()
    assert lid in [x["id"] for x in under]

    token = f"fcm-training-{uuid.uuid4().hex[:8]}"
    leader = Leader(client, staff)
    await leader.register(push_token=token)
    r = await _library(leader)
    assert r.status_code == 200, r.text
    etag, lib = r.headers["etag"], r.json()
    mine = next(le for le in lib["lessons"] if le["id"] == lid)
    assert mine["quiz_open"] and len(mine["questions"]) == 3 and mine["topic_ids"] == [axis["id"]]
    assert axis["id"] in [t["id"] for t in lib["topics"]]
    assert (await _library(leader, etag)).status_code == 304

    # A question under update leaves the apps at once (silent push), and comes back when its update is published.
    pushes = await _library_pushes(session, token)
    body = {
        "text": qs[0]["text"] + " (محيّن)",
        "options": ["الضغط المباشر", "الانتظار"],
        "correct": 0,
        "topic_ids": [axis["id"]],
    }
    r = await client.patch(f"{URL}/questions/{qs[0]['id']}", json=body, headers=h)
    assert r.status_code == 200 and r.json()["pending"] is not None and r.json()["version"] == 1
    assert await _library_pushes(session, token) == pushes + 1
    r = await _library(leader, etag)
    assert r.status_code == 200
    held = next(le for le in r.json()["lessons"] if le["id"] == lid)
    assert qs[0]["id"] not in [q["id"] for q in held["questions"]] and not held["quiz_open"]
    row = next(x for x in (await client.get(f"{URL}/lessons", headers=h)).json() if x["id"] == lid)
    assert row["quiz_short"] and row["usable_questions"] == 2
    sync = (await client.get(f"{URL}/sync", headers=h)).json()
    assert sync["held_questions"] >= 1 and sync["short_lessons"] >= 1
    r = await client.post(f"{URL}/questions/{qs[0]['id']}/publish", headers=h)
    assert r.status_code == 200 and r.json()["pending"] is None and r.json()["version"] == 2
    back = next(le for le in (await _library(leader)).json()["lessons"] if le["id"] == lid)
    assert body["text"] in [q["text"] for q in back["questions"]] and back["quiz_open"]

    # A withdrawn question leaves the apps the same way.
    r = await client.post(
        f"{URL}/questions/{qs[1]['id']}/visibility", json={"visibility": "withdrawn", "reason": "[SIM] خطأ"}, headers=h
    )
    assert r.status_code == 200
    gone = next(le for le in (await _library(leader)).json()["lessons"] if le["id"] == lid)
    assert qs[1]["id"] not in [q["id"] for q in gone["questions"]]
    await client.post(
        f"{URL}/questions/{qs[1]['id']}/visibility", json={"visibility": "shown", "reason": "[SIM] صُحّح"}, headers=h
    )

    # An update of a published lesson waits: the agents keep the published version until «نشر التحيين».
    r = await client.patch(
        f"{URL}/lessons/{lid}",
        json={
            "title": "[SIM] إيقاف النزيف (محيّن)",
            "paragraphs": [{"title": "الضغط", "body": "نص جديد"}],
            "topic_ids": [axis["id"]],
        },
        headers=h,
    )
    assert r.status_code == 200 and r.json()["pending"]["title"] == "[SIM] إيقاف النزيف (محيّن)"
    assert r.json()["title"] == "[SIM] إيقاف النزيف بالضغط"
    still = next(le for le in (await _library(leader)).json()["lessons"] if le["id"] == lid)
    assert still["title"] == "[SIM] إيقاف النزيف بالضغط"
    r = await client.post(f"{URL}/lessons/{lid}/publish", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["title"] == "[SIM] إيقاف النزيف (محيّن)" and r.json()["pending"] is None and r.json()["version"] == 2
    assert (await client.post(f"{URL}/lessons/{lid}/publish", headers=h)).json()["detail"] == "nothing_to_publish"

    # Hiding the axis hides its branch from the agents' library; the phone is in step.
    r = await client.post(
        f"{URL}/topics/{bleeding['id']}/visibility", json={"visibility": "hidden", "reason": "[SIM] مراجعة"}, headers=h
    )
    assert r.status_code == 200
    try:
        lib = (await _library(leader)).json()
        assert lid not in [le["id"] for le in lib["lessons"]]
        assert axis["id"] not in [t["id"] for t in lib["topics"]]
        sync = (await client.get(f"{URL}/sync", headers=h)).json()
        assert sync["devices_current"] >= 1 and sync["revision"] == lib["revision"]
    finally:
        await client.post(
            f"{URL}/topics/{bleeding['id']}/visibility",
            json={"visibility": "shown", "reason": "[SIM] انتهى"},
            headers=h,
        )

    # An axis with content is not deleted (withdraw it); an empty one is.
    assert (await client.delete(f"{URL}/topics/{axis['id']}", headers=h)).json()["detail"] == "topic_not_empty"
    empty = (await client.post(f"{URL}/topics", json={"name_ar": "[SIM] محور فارغ"}, headers=h)).json()
    assert (await client.delete(f"{URL}/topics/{empty['id']}", headers=h)).status_code == 204


@pytest.mark.parametrize("key", ["training.topics", "idea.training"])
async def test_the_administrator_hides_the_training(client: httpx.AsyncClient, staff: Staff, key: str) -> None:
    h = _trainer(staff)
    r = await rule(client, staff, feature_key=key, effect="hide", target_kind="everyone", target="*")
    assert r.status_code == 201, r.text
    try:
        refused = await client.post(f"{URL}/topics", json={"name_ar": "[SIM] محجوب"}, headers=h)
        assert refused.json()["detail"] == "feature_hidden"
        listed = await client.get(f"{URL}/topics", headers=h)
        assert (listed.status_code == 200) == (key == "training.topics")
    finally:
        await revoke(client, staff, r.json()["id"])
    assert (await client.get(f"{URL}/topics", headers=h)).status_code == 200


async def test_the_starter_library_is_added_once(session: AsyncSession) -> None:
    from app.modules.training import sim

    first = await sim.seed_library(session)
    again = await sim.seed_library(session)
    await session.commit()
    assert again == {"lessons": 0, "questions": 0}
    assert first["questions"] == 3 * first["lessons"]
    titles = set(
        await session.scalars(
            text("SELECT title FROM training.lesson WHERE title LIKE '[SIM] %' AND created_by = 'system'")
        )
    )
    assert len(titles) >= sim.summary()["axes"]
