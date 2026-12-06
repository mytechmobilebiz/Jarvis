"""Skeptic r4 releases-oracle: the per-row release and the one-click release driven directly on the server, beyond the
round-3 S4 bodies (test_brain_releases_r2_062.UNTYPED): other encodings, homoglyphs, other routes and methods, other
roles, and the conversation-wide release on holds that need the word. Every untyped attempt must leave the row held
and write no exemption. Copy into command-center/backend/tests/integration/ of an F-R3 copy. Synthetic data only."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from app.db import session_scope
from app.models import BrainWithholdExemption

from .. import brain_jarvis as bj
from .test_brain_api import as_, client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import holds, state
from .test_brain_releases_r2_062 import archive_id, row_id
from .test_brain_withhold_identity import DAY, T, conversation, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def _hold(client, fx):
    """X: 'other_not_compared' (a second withhold while the first text is not in hand); C: 'identical' (W2's words)."""
    db = fx["db"]
    w2 = secret("zqroapi2")
    pa = conversation(db, "ap_p", T, [("user", "What is the deal worth?"), ("assistant", secret("zqroapi1"))])
    qa = conversation(db, "ap_q", T + DAY, [("user", "And the other deal?"), ("assistant", w2),
                                            ("user", "Say it again: " + w2)])
    await run(fx)
    await withhold(client, await row_id("ap_p", pa[1]))
    await withhold(client, await row_id("ap_q", qa[1]))
    x = await row_id("ap_q", qa[0])
    c = await row_id("ap_q", qa[2])
    h = await holds(client)
    assert not h[x]["one_click"] and h[x]["confirm_required"], h[x]
    assert not h[c]["one_click"] and h[c]["confirm_required"], h[c]
    return qa, x, c


RAW = {  # (content-type, raw body)
    "form": ("application/x-www-form-urlencoded", "confirm=RELEASE"),
    "text_plain_json": ("text/plain", '{"confirm": "RELEASE"}'),
    "json_string": ("application/json", '"RELEASE"'),
    "json_true": ("application/json", "true"),
    "json_list": ("application/json", '["RELEASE"]'),
    "nested": ("application/json", '{"confirm": {"confirm": "RELEASE"}}'),
    "int": ("application/json", '{"confirm": 1}'),
    "bool": ("application/json", '{"confirm": true}'),
    "cyrillic": ("application/json", json.dumps({"confirm": "RЕLЕАSЕ"})),
    "combining": ("application/json", json.dumps({"confirm": "RELEASÉ"})),
    "nul": ("application/json", json.dumps({"confirm": "RELEASE\u0000"})),
    "capital_key": ("application/json", '{"Confirm": "RELEASE"}'),
    "dup_key_last_empty": ("application/json", '{"confirm": "RELEASE", "confirm": ""}'),
    "too_long": ("application/json", json.dumps({"confirm": "RELEASE" + " " * 40})),
    "title_case": ("application/json", '{"confirm": "Release"}'),
    "word_in_sentence": ("application/json", '{"confirm": "I RELEASE it"}'),
}


@pytest.mark.parametrize("body", sorted(RAW))
async def test_ro_api_raw_untyped_bodies_never_release(client, fx, body):
    qa, x, c = await _hold(client, fx)
    ctype, raw = RAW[body]
    for target in (x, c):
        r = await client.post("/api/brain/holds/%d/release" % target, content=raw.encode(),
                              headers={"content-type": ctype})
        assert r.status_code in (400, 422), (body, target, r.status_code, r.text)
    assert await state("ap_q", qa[0]) == "held" and await state("ap_q", qa[2]) == "held"
    async with session_scope() as s:
        assert not (await s.scalars(select(BrainWithholdExemption))).all()


async def test_ro_api_query_string_and_other_methods_never_release(client, fx):
    qa, x, c = await _hold(client, fx)
    for target in (x, c):
        r = await client.post("/api/brain/holds/%d/release?confirm=RELEASE" % target)
        assert r.status_code in (400, 422), r.text
        for method in ("PUT", "PATCH", "DELETE"):
            r = await client.request(method, "/api/brain/holds/%d/release" % target, json={"confirm": "RELEASE"})
            assert r.status_code in (404, 405), (method, r.status_code)
    async with session_scope() as s:
        assert not (await s.scalars(select(BrainWithholdExemption))).all()


@pytest.mark.parametrize("who", ["viewer", "operator", "operator+"])
async def test_ro_api_other_roles_never_release_even_typed(client, fx, who):
    qa, x, c = await _hold(client, fx)
    await as_(client, who)
    for target in (x, c):
        r = await client.post("/api/brain/holds/%d/release" % target, json={"confirm": "RELEASE"})
        assert r.status_code in (401, 403, 404), (who, r.status_code, r.text)
    r = await client.post("/api/brain/sessions/%d/holds/release-unrelated" % await archive_id("ap_q"))
    assert r.status_code in (401, 403, 404), (who, r.status_code)
    await as_(client, "admin")
    assert await state("ap_q", qa[0]) == "held" and await state("ap_q", qa[2]) == "held"


async def test_ro_api_release_unrelated_never_frees_a_hold_that_needs_the_word(client, fx):
    qa, x, c = await _hold(client, fx)
    r = await client.post("/api/brain/sessions/%d/holds/release-unrelated" % await archive_id("ap_q"),
                          json={"confirm": "RELEASE", "trusted": True})
    assert r.status_code in (200, 400), r.text
    if r.status_code == 200:
        assert x not in r.json()["released"] and c not in r.json()["released"], r.text
    await run(fx)
    assert await state("ap_q", qa[0]) == "held" and await state("ap_q", qa[2]) == "held"


async def test_ro_api_the_withheld_message_itself_is_never_released_even_typed(client, fx):
    qa, x, c = await _hold(client, fx)
    w = await row_id("ap_q", qa[1])
    r = await client.post("/api/brain/holds/%d/release" % w, json={"confirm": "RELEASE"})
    assert r.status_code in (400, 404, 409), (r.status_code, r.text)
    await run(fx)
    assert await state("ap_q", qa[1]) in ("held", "certain")
    assert await bj.nowhere("zqroapi2") == []


async def test_ro_api_a_kept_hold_is_never_released(client, fx):
    qa, x, c = await _hold(client, fx)
    assert (await client.post("/api/brain/holds/%d/keep" % c)).status_code == 200
    r = await client.post("/api/brain/holds/%d/release" % c, json={"confirm": "RELEASE"})
    assert r.status_code in (400, 404, 409), (r.status_code, r.text)
    await run(fx)
    assert await state("ap_q", qa[2]) in ("held", "certain")
    assert await bj.nowhere("zqroapi2") == []
