"""0.6.2 option C stabilisation S8 (B7-restore durability, F5 of the S6 triage).

- RECON-69 (13800, 13000): a row of a withheld conversation group that a later backup X changed (Hermes's prune
  placeholder) is held for review at X's import; the admin releases it, decided on X, and the next import of X brings
  X's text back. A restore of a dump taken before X, the removals-only file and the re-import of X must end the same:
  the row shows the text the admin released (X's), never the older text it had before X (before: the stored row was
  kept as stored, 'a withheld conversation's rows never change', and the older text stayed).
Synthetic data only."""

from __future__ import annotations

import pytest

from app.brain import identity
from app.brain import importer as imp

from .. import brain_jarvis as bj
from .test_brain_contract_062 import restore_point  # noqa: F401 - a fixture
from .test_brain_hold_r2_062 import row_id
from .test_brain_later_062 import holds, state
from .test_brain_api import client  # noqa: F401 - a fixture
from .test_brain_restore_live_s1_062 import release
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")

PLACEHOLDER = identity.PRUNE_PLACEHOLDERS[0]


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def text_of(sid: str, row: int) -> str | None:
    found = await message_of(sid, row)
    return found[-1].content if found else None


async def test_s8_a_restore_keeps_the_text_released_on_the_later_backup(client, fx, tmp_path, restore_point):
    """RECON-69: B7 'restore of a backup taken before X, removals, re-import' for a group row JARVIS changed in X and the
    admin released on X: after the restore and the re-import the row is readable with X's text (as before the restore),
    not with the text it had before X."""
    db = fx["db"]
    mark = "zqs8rp69"
    ids = conversation(db, "s8_p", T, [("user", secret(mark)), ("assistant", "Noted."),
                                       ("user", "Read the hosting migration notes for me."),
                                       ("assistant", "I went through the hosting migration notes: nothing is missing.")])
    await run(fx)
    await withhold(client, await row_id("s8_p", ids[0]))
    for r in ids[1:]:  # the admin releases the rows held with their conversation; the next import brings them back
        await release(client, await row_id("s8_p", r))
    await run(fx)
    old = "I went through the hosting migration notes: nothing is missing."
    assert await state("s8_p", ids[3]) == "readable" and await text_of("s8_p", ids[3]) == old
    restore_point.take()  # restore.ps1's dump, before the later backup X
    bj.change(db, "UPDATE messages SET content = ? WHERE id = ?", PLACEHOLDER, ids[3])  # X: JARVIS changed the row
    bj.change(db, "UPDATE messages SET content = ? WHERE id = ?", "Noted, and filed.", ids[1])  # not released below
    bj.add_row(db, "s8_p", "user", "Thanks, that is all.", T + DAY)
    await run(fx)  # X: the changed rows of the group are held for review
    assert await state("s8_p", ids[3]) == "held" and await state("s8_p", ids[1]) == "held"
    await release(client, await row_id("s8_p", ids[3]))  # decided on X
    await run(fx)  # the next import of X brings X's text back
    assert await state("s8_p", ids[3]) == "readable" and await text_of("s8_p", ids[3]) == PLACEHOLDER
    before = {r: (await state("s8_p", r), await text_of("s8_p", r)) for r in ids}
    removals = tmp_path / "removals.json"
    await imp.decisions_export(str(removals), removals_only=True)
    await restore_point.restore()
    await imp.decisions_apply(str(removals), None, actor=None, apply=True, removals_only=True)
    await run(fx)  # re-import X
    after = {r: (await state("s8_p", r), await text_of("s8_p", r)) for r in ids}
    assert after[ids[3]] == ("readable", PLACEHOLDER)  # before RECON-69: ('readable', the older text)
    assert after == before
    assert await state("s8_p", ids[0]) == "certain"
    assert after[ids[1]] == ("held", "")  # a changed row no release decided on X covers stays held, without text
    assert await bj.nowhere(mark) == []
    assert await row_id("s8_p", ids[3]) not in await holds(client)
