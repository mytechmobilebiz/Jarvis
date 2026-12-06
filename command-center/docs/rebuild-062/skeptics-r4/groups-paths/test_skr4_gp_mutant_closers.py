"""Skeptic r4 groups-paths: closing tests for surviving mutants (F-R3 a88ade7). Synthetic data only. UNREVIEWED."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.brain import groups, identity, review
from app.db import session_scope
from app.models import ArchiveMessage, BrainWithholdExemption

from .. import brain_jarvis as bj
from ..conftest import ADMIN
from .test_brain_api import as_, client  # noqa: F401 - client is a fixture
from .test_brain_hold_r2_062 import join, row_id
from .test_brain_later_062 import state
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def release(client, message_id: int) -> None:
    await as_(client, "admin")
    r = await client.post("/api/brain/holds/%d/release" % message_id, json={"confirm": identity.CONFIRM_WORD})
    assert r.status_code == 200, r.text


async def sweep() -> None:
    async with session_scope() as s:
        await review.hold_group_rows(s, actor=ADMIN[0], cause="test")
        await s.commit()


async def text_of(sid: str, row: int) -> tuple[bool, str]:
    m = (await message_of(sid, row))[-1]
    return m.withheld, m.content or ""


@pytest.mark.parametrize("how", ["changed_in_place", "untrusted_release"])
async def test_gp5_a_released_uncertain_row_is_held_again_when_the_release_does_not_cover_it(client, fx, how):
    """hold_uncertain skips a row of an uncertain conversation only for a TRUSTED release that covers the STORED
    content (groups._released; rebuild R4 F1 trust pairing). (a) the admin released the row (typed word) on b1; a later
    backup changed the row in place (other private text, nothing of W): the release covers b1's content only, so the
    new content is held (never readable). (b) the release is not trusted (an older file's): the row stays held."""
    db = fx["db"]
    pa = conversation(db, "g5_w", T, [("user", "What is the deal worth?"), ("assistant", secret("zqg5"))])
    ua = conversation(db, "g5_u", T + DAY, [("user", "Draft the follow-up mail."),
                                            ("assistant", "Drafted the follow-up mail for the board.")])
    await run(fx)
    w = (await message_of("g5_w", pa[1]))[0]
    await withhold(client, w.id)
    await join("g5_u", w.source_key, state_=groups.UNCERTAIN)
    await sweep()
    assert await state("g5_u", ua[1]) == "held"
    await release(client, await row_id("g5_u", ua[1]))
    if how == "untrusted_release":
        async with session_scope() as s:
            for e in (await s.scalars(select(BrainWithholdExemption).where(
                    BrainWithholdExemption.source_session_id == "g5_u"))).all():
                e.trusted = False
            await s.commit()
        await run(fx)
        await sweep()
        assert (await text_of("g5_u", ua[1]))[0], await text_of("g5_u", ua[1])
        return
    await run(fx)  # b1 again: the released text comes back
    assert await text_of("g5_u", ua[1]) == (False, "Drafted the follow-up mail for the board.")
    private = "Drafted the follow-up mail; the board's private bonus pool is 2.4 million this year."
    bj.change(db, "UPDATE messages SET content = ? WHERE id = ?", private, ua[1])  # b2 changes the row in place
    await run(fx)
    await sweep()
    held, content = await text_of("g5_u", ua[1])
    assert held and private not in content, (held, content)
