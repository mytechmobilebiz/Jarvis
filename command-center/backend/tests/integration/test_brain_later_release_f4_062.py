"""Fix round 4, step F4 (round-4 arm, fresh seed 13503): a release of a hold 'new in a later backup' covers the content
it was compared on (i22 plan 1.2 "a release covers the content it was decided on"; RECON-20 for the group holds;
RECON-84 here). A row new in a later backup B2 of a withheld conversation is held with its evidence on B2; JARVIS then
rewrites that row in place (a lean-mode summary quoting the user's words, Hermes's tool_result_storage output replaced
by its summary); the admin releases the hold after B3 was imported. The release covered B3's content (the newest
backup of the family), which nobody compared: the next import restored it readable. Synthetic data only."""

from __future__ import annotations

import pytest

from app.brain import identity

from .. import brain_jarvis as bj
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_hold_r2_062 import readable_with, row_id
from .test_brain_later_062 import holds
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")

RESULT = "[web_extract] fetched https://example.invalid/harbour: tide tables for the week, 2,146 characters."


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def _held_later(client, fx, mark: str) -> tuple[str, list[int], int]:
    """W withheld in its conversation; B2 adds a tool row with no relation (held 'new in a later backup', 'none')."""
    db = fx["db"]
    ids = conversation(db, "lr_p", T, [("user", secret(mark)), ("assistant", "Noted.")])
    await run(fx)
    await withhold(client, await row_id("lr_p", ids[0]))
    new = bj.add_row(db, "lr_p", "tool", RESULT, T + DAY, tool_call_id="call_lr1", tool_name="web_extract")
    await run(fx)  # B2
    [held] = await message_of("lr_p", new)
    h = (await holds(client))[held.id]
    assert held.withheld and h["rule"] == identity.LATER_HOLD and h["relations"] == [identity.NO_RELATION], h
    return db, ids, held.id


async def test_f4_a_release_of_a_later_backup_hold_covers_the_content_it_was_compared_on(client, fx):
    """F4:release_later_on_evidence_off. B3 rewrites the held row in place with a summary quoting W; the admin then
    releases the hold (its evidence: 'none', computed on B2's tool output). The next import of B3 never makes the
    summary readable: the row is held again with B3's evidence."""
    mark = "zqlr84"
    db, ids, mid = await _held_later(client, fx, mark)
    source = [r for r in bj.rows(db, "lr_p") if r["role"] == "tool"][0]["id"]
    bj.change(db, "UPDATE messages SET content = ? WHERE id = ?",
              "[web_extract] summary: the user said: %s" % secret(mark), source)
    await run(fx)  # B3: the row stays withheld, its hold keeps B2's evidence
    assert (await message_of("lr_p", source))[0].withheld
    assert (await client.post("/api/brain/holds/%d/release" % mid,
                              json={"confirm": identity.CONFIRM_WORD})).status_code == 200
    await run(fx)  # the next import of B3
    [again] = await message_of("lr_p", source)
    assert again.withheld and again.content == "", again.content
    assert again.id in await holds(client)
    assert await readable_with(mark) == 0 and await bj.nowhere(mark) == []


async def test_f4_control_a_released_later_backup_hold_comes_back_with_the_content_it_was_compared_on(client, fx):
    """Control: the admin releases the hold while B2 is the newest backup; the next import of B2 brings the released
    text back (owner Q6, deviation 240)."""
    db, ids, mid = await _held_later(client, fx, "zqlr85")
    assert (await client.post("/api/brain/holds/%d/release" % mid,
                              json={"confirm": identity.CONFIRM_WORD})).status_code == 200
    await run(fx)
    source = [r for r in bj.rows(db, "lr_p") if r["role"] == "tool"][0]["id"]
    [back] = await message_of("lr_p", source)
    assert not back.withheld and back.content == RESULT, (back.withheld, back.content)
