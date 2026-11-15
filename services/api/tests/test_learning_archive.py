"""The trial space of the training centre (docs/learning.md §7): the Office's archive of intervention photos and
videos brought in by intervention, an even sample across the interventions, its manifest for the GPU machine, and
who may do what."""

import json
import uuid
from collections.abc import Callable

import httpx
from sqlalchemy import delete

from app.core.db import get_system_sessionmaker
from app.modules.learning import archive
from app.modules.learning.models import ArchiveBatch
from tests.conftest import FakeStore

Staff = Callable[..., dict[str, str]]
A = "/api/v1/staff/learning/archive"

JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64


def jpeg(n: int) -> bytes:
    """A distinct JPEG-looking file (the bytes only need to pass the magic-number check)."""
    return JPEG + n.to_bytes(4, "big")


async def _wipe() -> None:
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(delete(ArchiveBatch))


async def _batch(client: httpx.AsyncClient, headers: dict[str, str], **overrides: object) -> str:
    body = {
        "task": "fire_smoke",
        "media_kind": "image",
        "intervention": "حريق غابة عين دراهم 2024-07",
        "consent_ref": "مراسلة الديوان 2026/114",
        "gouvernorat_code": 32,
        **overrides,
    }
    r = await client.post(f"{A}/batches", json=body, headers=headers)
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def _upload(
    client: httpx.AsyncClient, headers: dict[str, str], batch_id: str, data: bytes, content_type: str = "image/jpeg"
) -> httpx.Response:
    return await client.post(
        f"{A}/batches/{batch_id}/files", content=data, headers={**headers, "Content-Type": content_type}
    )


def test_the_sample_spreads_over_the_interventions() -> None:
    pools = {uuid.UUID(int=i): [uuid.UUID(int=1000 * i + j) for j in range(40)] for i in range(1, 6)}
    caps = dict.fromkeys(pools, 5)
    picked = archive.plan_sample(pools, caps, 20, seed=7)
    assert len(picked) == len(set(picked)) == 20
    per = {b: sum(1 for p in picked if p in ids) for b, ids in pools.items()}
    assert set(per.values()) == {4}
    # The cap holds even when more is wanted than the interventions may give.
    assert len(archive.plan_sample(pools, caps, 100, seed=7)) == 25
    # Same seed, same sample.
    assert archive.plan_sample(pools, caps, 20, seed=7) == picked


async def test_bring_in_draw_and_export(client: httpx.AsyncClient, staff: Staff, fake_store: FakeStore) -> None:
    await _wipe()
    admin = staff(["sysadmin"], gouvernorat=None)
    fire = [await _batch(client, admin, intervention=f"تدخل {i}") for i in range(4)]
    for b, batch_id in enumerate(fire):
        for n in range(6):
            r = await _upload(client, admin, batch_id, jpeg(100 * b + n))
            assert r.status_code == 200, r.text
            assert r.json()["status"] == "added"
    # The same file is never brought twice, even into another intervention.
    again = await _upload(client, admin, fire[1], jpeg(0))
    assert again.json()["status"] == "duplicate"
    assert sum(k.startswith("archive/fire_smoke/") for k in fake_store.objects) == 24

    video = await _batch(client, admin, task="victims", media_kind="video", intervention="غرق شاطئ")
    assert (await _upload(client, admin, video, MP4, "video/mp4")).json()["status"] == "added"
    # A photo in a video batch, or bytes that are not what they claim, are refused.
    assert (await _upload(client, admin, video, PNG, "image/png")).status_code == 415
    assert (await _upload(client, admin, fire[0], PNG, "image/jpeg")).status_code == 415

    view = (await client.get(A, headers=admin)).json()
    totals = view["totals"]["fire_smoke"]
    assert totals == {
        "interventions": 4,
        "images": 24,
        "videos": 0,
        "sampled": 0,
        "sampled_train": 0,
        "sampled_heldout": 0,
        "sampled_interventions": 0,
    }
    assert view["totals"]["victims"]["videos"] == 1
    vb = next(b for b in view["batches"] if b["id"] == video)
    assert vb["frame_every_s"] == 1  # a video batch gets its frame interval

    r = await client.post(f"{A}/sample", json={"task": "fire_smoke", "size": 10, "per_intervention": 3}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["added"] == 10
    view = (await client.get(A, headers=admin)).json()
    assert all(b["sampled"] <= 3 for b in view["batches"])
    assert view["totals"]["fire_smoke"]["sampled_interventions"] == 4
    # It grows up to the size asked, never past the cap of an intervention.
    r = await client.post(f"{A}/sample", json={"task": "fire_smoke", "size": 50, "per_intervention": 3}, headers=admin)
    assert r.json() == {"task": "fire_smoke", "added": 2, "sampled": 12, "available": 24}

    m = await client.get(f"{A}/sample/fire_smoke", headers=admin)
    assert m.status_code == 200
    manifest = json.loads(m.content)
    assert manifest["files"] == 12 and manifest["interventions"] == 4
    sides = {f["group"]: f["side"] for f in manifest["manifest"]}
    for f in manifest["manifest"]:
        # One intervention, one side; links to the internal store address only.
        assert f["side"] == sides[f["group"]] == archive.side_of(uuid.UUID(f["group"]))
        assert f["url"].startswith("http://s3-internal.test/archive/fire_smoke/")

    assert (await client.delete(f"{A}/sample/fire_smoke", headers=admin)).json()["cleared"] == 12
    assert (await client.delete(f"{A}/batches/{fire[0]}", headers=admin)).status_code == 204
    assert sum(k.startswith(f"archive/fire_smoke/{fire[0]}/") for k in fake_store.objects) == 0
    view = (await client.get(A, headers=admin)).json()
    assert view["totals"]["fire_smoke"]["interventions"] == 3
    await _wipe()


async def test_who_may_do_what(client: httpx.AsyncClient, staff: Staff) -> None:
    await _wipe()
    committee = staff(["central_committee"], gouvernorat=None)
    regional_admin = staff(["sysadmin"], gouvernorat=61)
    operator = staff(["operator"], gouvernorat=None)
    # The central committee reads the counts only.
    assert (await client.get(A, headers=committee)).status_code == 200
    body = {"task": "fire_smoke", "media_kind": "image", "intervention": "x", "consent_ref": "y"}
    assert (await client.post(f"{A}/batches", json=body, headers=committee)).status_code == 403
    assert (await client.get(f"{A}/sample/fire_smoke", headers=committee)).status_code == 403
    # A regional account never sees the archive; an operator neither.
    assert (await client.get(A, headers=regional_admin)).status_code == 403
    assert (await client.get(A, headers=operator)).status_code == 403
    # The consent reference is required.
    ai_admin = staff(["ai_admin"], gouvernorat=None)
    r = await client.post(f"{A}/batches", json={**body, "consent_ref": ""}, headers=ai_admin)
    assert r.status_code == 422
