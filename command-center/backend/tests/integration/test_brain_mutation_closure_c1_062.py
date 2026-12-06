"""0.6.2 option C, consolidation of fix round 4 (rebuild C1): closing tests for mutation-matrix rows that survived on the
round-4 code (progress/C1-mutation/MATRIX.md). Each test fails with its row's mutant on a scratch copy and passes on
the head; the mutants are in progress/C1-mutation/c1rows.py. Synthetic data only."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.brain import identity, review
from app.db import session_scope
from app.models import ArchiveMessage, ArchiveSession, BrainWithholdExemption

from .. import brain_jarvis as bj
from ..conftest import ADMIN
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import holds, state
from .test_brain_releases_r2_062 import OTHER, _released_row, _set_exemptions
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def test_c1_rel3_imp_mark_an_imports_check_marks_only_the_release_of_the_backup_it_checked(client, fx):
    """rel3:imp_mark_any_backup (round-3 matrix row, 6725 / F1 class): the import writes X's row again (its stored row
    is gone) and checks its content with every withheld text in hand: no relation. Of X's two unchecked releases
    only the one decided on this very backup becomes trusted; the one decided on another backup stays untrusted (the
    importer's own mark, rebuild R4 imp_mark, besides the sweep's: test_rel3_6725_a_check_of_one_backups_content_...)."""
    x, sid, anchor, sha = await _released_row(client, fx)
    await _set_exemptions(anchor, x, sid, [(sha, False), (OTHER, False)])
    async with session_scope() as s:
        await s.delete(await s.get(ArchiveMessage, x.id))
        await s.commit()
    await run(fx)
    async with session_scope() as s:
        marks = {e.decided_on: e.trusted for e in (await s.scalars(select(BrainWithholdExemption))).all()}
        again = (await s.scalars(select(ArchiveMessage).where(ArchiveMessage.source_key == x.source_key))).all()
    assert marks == {sha: True, OTHER: False}
    assert [m.withheld for m in again] == [False]  # X readable again: its own backup's release, now checked


async def test_c1_settle_reads_a_group_member_whose_rows_no_hold_binds(client, fx):
    """r1:settle_groups_off (COMPENSATED; its double with hgr:sweep_off): Settle's scope takes every conversation of
    the withhold's group, also one no stone binds yet. A delegated sub-agent's independent row, not held at the
    withhold (the sweep off), is held when Settle finishes the decision; with the sweep on it is held at once."""
    db = fx["db"]
    w = secret("zqc1s")
    pa = conversation(db, "c1s_p", T, [("user", "What is the deal worth?"), ("assistant", w)])
    da = conversation(db, "c1s_d", T + DAY, [("user", "Book the train to Leeds, please."), ("assistant", "Booked.")],
                      parent="c1s_p", model_config={"_delegate_from": "c1s_p"})
    await run(fx)
    await withhold(client, (await message_of("c1s_p", pa[1]))[0].id)
    await bj.settle(fx, keep=False)
    assert await state("c1s_d", da[0]) == "held"
    assert await state("c1s_d", da[1]) == "held"


async def test_c1_b6_a_confirmed_release_neither_typed_nor_checked_is_never_trusted(client, fx):
    """r4:b6_client_trust (EQUIVALENT on today's callers, pinned here): review.release_hold() called with
    confirmed=True and neither the typed word nor a check ('none' against every text now) leaves the release untrusted:
    its trust comes from the server's typed word or a check, never from a caller's flag (rebuild R4, B6). Today every
    confirmed caller (decisions-apply) passes trusted= itself."""
    db = fx["db"]
    w = secret("zqc1b")
    pa = conversation(db, "c1b_p", T, [("user", "What is the deal worth?"), ("assistant", w),
                                        ("user", "Repeat it: %s" % w)])
    await run(fx)
    await withhold(client, (await message_of("c1b_p", pa[1]))[0].id)
    x = (await message_of("c1b_p", pa[2]))[-1]
    h = (await holds(client))[x.id]
    assert not h["one_click"] and identity.CONTAINS in h["relations"], h
    async with session_scope() as s:
        msg = await s.get(ArchiveMessage, x.id)
        sess = await s.scalar(select(ArchiveSession).where(ArchiveSession.source_session_id == "c1b_p"))
        await review.release_hold(s, msg, sess, actor=ADMIN[0], confirmed=True)
        await s.commit()
    async with session_scope() as s:
        found = (await s.scalars(select(BrainWithholdExemption).where(
            BrainWithholdExemption.source_session_id == "c1b_p"))).all()
    assert found and not any(e.trusted for e in found), [(e.decided_on, e.trusted) for e in found]
