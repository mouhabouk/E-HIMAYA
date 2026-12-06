"""Awareness booklets (Yamen 2026-12-06, additions/47-community-booklet): the printed booklets the citizen app and the
portal offer, each one in the system administrator's hands; a hidden booklet leaves the list and its download closes,
for anonymous callers too."""

from typing import Any

import httpx

from app.modules.content.booklets import BOOKLETS, MEDIA
from tests.test_features import Staff, revoke, rule


def test_every_booklet_is_shipped_and_held_by_a_button() -> None:
    import app.main  # noqa: F401 - installs the registry
    from app.modules.features import registry

    reg = registry.get()
    for b in BOOKLETS:
        assert b.path("pdf").read_bytes()[:5] == b"%PDF-", b.key
        assert b.path("docx").read_bytes()[:2] == b"PK", b.key  # the Word edition, from the same source
        feature = reg.features[b.feature]
        assert feature.kind == "button" and feature.parent == "citizen_booklets"
        assert reg.match("GET", f"/@public/booklets/{b.key}")[0].key == b.feature
        assert {"ar", "fr", "en"} <= set(b.title) == set(b.summary) == set(b.audience)


async def test_the_list_and_the_downloads(client: httpx.AsyncClient, citizen: Any) -> None:
    for headers in ({}, citizen):
        r = await client.get("/api/v1/booklets", headers=headers)
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        assert [i["key"] for i in items] == [b.key for b in BOOKLETS]
        assert all(i["size_bytes"] > 10_000 and i["pages"] > 0 for i in items)
    for item in items:
        r = await client.get(item["url"])
        assert r.status_code == 200
        assert r.headers["content-type"] == "application/pdf"
        assert r.content[:5] == b"%PDF-"
        r = await client.get(item["word_url"])
        assert r.status_code == 200 and r.headers["content-type"] == MEDIA["docx"]
        assert r.content[:2] == b"PK" and item["word_size_bytes"] == len(r.content)


async def test_one_booklet_hidden_for_everyone(client: httpx.AsyncClient, staff: Staff, citizen: Any) -> None:
    r = await rule(
        client, staff, feature_key="citizen_booklets.facilitator", effect="hide", target_kind="everyone", target="*"
    )
    assert r.status_code == 201, r.text
    hidden = r.json()
    try:
        for headers in ({}, citizen):
            keys = [i["key"] for i in (await client.get("/api/v1/booklets", headers=headers)).json()["items"]]
            assert keys == ["community"]
            for url in ("/api/v1/booklets/facilitator", "/api/v1/booklets/facilitator?format=docx"):
                r = await client.get(url, headers=headers)
                assert r.status_code == 403 and r.json()["detail"] == "feature_hidden"
            assert (await client.get("/api/v1/booklets/community", headers=headers)).status_code == 200
        assert "citizen_booklets.facilitator" in (await client.get("/api/v1/app/features")).json()["hidden"]
    finally:
        await revoke(client, staff, hidden["id"])
    keys = [i["key"] for i in (await client.get("/api/v1/booklets")).json()["items"]]
    assert keys == ["community", "facilitator"]


async def test_the_axis_stopped_closes_the_booklets(client: httpx.AsyncClient, staff: Staff) -> None:
    r = await rule(
        client, staff, feature_key="idea.awareness_booklets", effect="hide", target_kind="everyone", target="*"
    )
    assert r.status_code == 201, r.text
    stopped = r.json()
    try:
        assert (await client.get("/api/v1/booklets")).json()["detail"] == "feature_hidden"
        assert (await client.get("/api/v1/booklets/community")).status_code == 403
        assert "citizen_booklets" in (await client.get("/api/v1/app/features")).json()["hidden"]
        # The rest of the emergency centre stays open.
        assert (await client.get("/api/v1/emergency-guide")).status_code == 200
    finally:
        await revoke(client, staff, stopped["id"])
    assert (await client.get("/api/v1/booklets/community")).status_code == 200
