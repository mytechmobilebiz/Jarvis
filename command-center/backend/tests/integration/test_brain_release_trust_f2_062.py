"""0.6.2 option C fix round 4, step F2: entry 446 (round 3, open), the release-without-trust pattern.

A release's trust must come from a release that covers the stored content (6725 / F1 class): exempt_covers,
Identities.released, group_rows and matching_rows pair them. Round 3 listed four readers that still read a release
without its trust: archive._withheld_keys (rollback copies at rest), later.load_family_readable (the later-backup
safe copy), the importer's _readable_uids (the uid copy identity) and the withhold preview's lists. Each probe below
asks whether a release whose trust does not cover the stored content makes anything readable there (RECON-73 records
what each found and what changed). Crafted states (an untrusted release: an older file's, never typed or checked);
synthetic data only; these probes show the listed shapes on these inputs, not that no leak remains."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.brain import archive, identity, later
from app.db import session_scope
from app.models import ArchiveMessage, ArchiveSession, BrainTombstone, BrainWithholdExemption, ImportRecord

from .. import brain_jarvis as bj
from ..conftest import ADMIN
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import holds, state
from .test_brain_releases_r2_062 import row_id
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def exempt(anchor: str, sid: str, row: ArchiveMessage, *, trusted: bool, decided_on: str = "",
                 kind: str = "release") -> None:
    """A release of this exact stored row for the withhold `anchor` (identity.exact_of_row), as an older file writes
    it (trusted False: never typed, never checked) or as a typed release does (trusted True)."""
    here = identity.exact_of_row(row, sid)
    async with session_scope() as s:
        s.add(BrainWithholdExemption(anchor_key=anchor, source_session_id=here.session, source_row_id=here.row,
                                     role=here.role, tool_call_id=here.tool_call_id, source_at=here.at,
                                     source_uid=here.uid, kind=kind, decided_on=decided_on, trusted=trusted,
                                     decided_by=ADMIN[0]))
        await s.commit()


async def w_stone(sid: str, row: int) -> BrainTombstone:
    async with session_scope() as s:
        m = (await message_of(sid, row))[-1]
        st = await s.get(BrainTombstone, m.source_key)
        assert st is not None
        return st


# --- archive._withheld_keys: rollback copies at rest ---------------------------------------------------------------

async def _copy_with_w_uid(client, fx, mark: str) -> tuple[ArchiveMessage, str, str]:
    """W (uid U) withheld in P; O, outside every group, holds R (role and time of its own). A rollback copy of R (an
    earlier version of R, as an import's update keeps it) carries U, W's role and W's text: the rows of a certain
    withhold's uid that _withheld_keys blanks unless an admin released that JARVIS row for the group."""
    db = fx["db"]
    w = secret(mark)
    pa = conversation(db, "f2t_p", T, [("user", "What is the deal worth?"), ("assistant", w)])
    oa = conversation(db, "f2t_o", T + 9 * DAY, [("user", "Book the train."), ("assistant", "Booked for Monday.")])
    out = await run(fx)
    await withhold(client, await row_id("f2t_p", pa[1]))
    st = await w_stone("f2t_p", pa[1])
    assert st.message_uid and st.review != identity.PENDING
    r = (await message_of("f2t_o", oa[1]))[-1]
    async with session_scope() as s:
        before = {"deleted_row": {"session_id": r.session_id, "source_message_id": r.source_message_id, "role": r.role,
                  "tool_call_id": r.tool_call_id or "", "at": r.at.isoformat(), "source_uid": st.message_uid,
                  "source_key": r.source_key, "content": w, "withheld": False, "flags": {}}}
        # under R's earlier row-form key (an import that re-keyed it keeps the earlier version under that key)
        s.add(ImportRecord(run_id=out["run_id"], source_key="jarvis:message:f2t_o:%s" % r.source_message_id,
                           record_type="message", action="updated",
                           target_table="archive_messages", target_id=r.id, before=before))
        await s.commit()
    return r, st.source_key, st.message_uid


@pytest.mark.parametrize("trusted", [False, True])
async def test_f2_446_withheld_keys_an_untrusted_release_never_keeps_w_text_in_a_rollback_copy(client, fx, trusted):
    """A rollback copy carrying a certain withhold's uid, role and text, of a JARVIS row an admin released for the
    group. An untrusted release (never typed, never checked: it keeps nothing readable, RECON-33) must not keep W's
    text at rest in the copy: the copy is counted and blanked. A trusted release keeps i22's reading (unchanged)."""
    mark = "zqf2wk%d" % trusted
    r, anchor, uid = await _copy_with_w_uid(client, fx, mark)
    async with session_scope() as s:
        o = await s.get(ArchiveMessage, r.id)
        o.source_uid = uid  # the released JARVIS row carries U (exact: the release names it with its uid)
        await s.commit()
        r = o
    await exempt(anchor, "f2t_o", r, trusted=trusted)
    async with session_scope() as s:
        counted = await archive.withheld_rollback_copies(s)
        blanked = await archive.sweep_withheld_records(s)
        await s.commit()
    if trusted:
        assert (counted, blanked) == (0, 0)  # unchanged: a trusted release of that JARVIS row
    else:
        assert (counted, blanked) == (1, 1)
        assert await bj.nowhere(mark) == []


# --- later.load_family_readable: the later backup's safe copy ------------------------------------------------------

async def test_f2_446_load_family_readable_counts_only_a_trusted_release_covering_the_stored_content(client, fx):
    """The safe copy's 'admin decided' (a readable family row an admin released or left readable: the tripwire does
    not hold a later copy of it that carries a withheld text) comes only from a trusted release covering the stored
    content, never from an untrusted one, another backup's, or a release of another group's row naming the same
    JARVIS row."""
    db = fx["db"]
    pa = conversation(db, "f2t_p", T, [("user", "What is the deal worth?"), ("assistant", secret("zqf2lf")),
                                       ("user", "Also book the train.")])
    await run(fx)
    x = (await message_of("f2t_p", pa[2]))[-1]
    sha = await _stored_sha(x)
    assert sha
    cases = [(False, sha, False), (True, "f" * 64, False), (True, sha, True)]
    for trusted, decided_on, expect in cases:
        async with session_scope() as s:
            await s.execute(BrainWithholdExemption.__table__.delete())
            await s.commit()
        await exempt("jarvis:message:some-anchor", "f2t_p", x, trusted=trusted, decided_on=decided_on)
        async with session_scope() as s:
            found = await later.load_family_readable(s, ["f2t_p"])
        [r] = [r for rs in found.values() for r in rs if r.row_id == x.id]
        assert r.admin_decided is expect, (trusted, decided_on)


async def _stored_sha(row: ArchiveMessage) -> str:
    async with session_scope() as s:
        return await identity.stored_backup(s, await s.get(ArchiveMessage, row.id))


async def test_f2_446_a_later_copy_of_a_row_released_without_trust_that_carries_w_is_never_readable(client, fx):
    """End to end: P holds W and X (X quotes W); the admin withholds W, and X is released by an untrusted release (an
    older file's) and left readable in the database (crafted: no sweep ran since). A later backup branches P
    (gateway /branch: the child copies P's rows with their times, fresh uids): X's copy finds X as its safe copy.
    It must never be readable with W's words."""
    db = fx["db"]
    mark = "zqf2lb"
    w = secret(mark)
    pa = conversation(db, "f2t_p", T, [("user", "What is the deal worth?"), ("assistant", w),
                                       ("user", "You said: %s Is that right?" % w)])
    await run(fx)
    await withhold(client, await row_id("f2t_p", pa[1]))
    anchor = (await w_stone("f2t_p", pa[1])).source_key
    x = (await message_of("f2t_p", pa[2]))[-1]
    async with session_scope() as s:  # X readable again with its text, released by an older file (crafted)
        await s.execute(BrainTombstone.__table__.delete().where(BrainTombstone.source_key == x.source_key))
        m = await s.get(ArchiveMessage, x.id)
        m.withheld, m.content = False, "You said: %s Is that right?" % w
        m.flags = {k: v for k, v in (m.flags or {}).items() if k != "withheld_by_admin"}
        await s.commit()
    await exempt(anchor, "f2t_p", x, trusted=False, decided_on=await _stored_sha(x))
    child = bj.gateway_branch(db, "f2t_p", "f2t_b", T + 3 * DAY)
    await run(fx)
    copies = [m for m in await message_of("f2t_b", child[2])] if len(child) > 2 else []
    assert all(m.withheld for m in copies), [(m.id, m.withheld) for m in copies]
    found = await bj.nowhere(mark)
    async with session_scope() as s:
        rows = list((await s.scalars(select(ArchiveMessage.id).join(
            ArchiveSession, ArchiveSession.id == ArchiveMessage.session_id).where(
            ArchiveSession.source_session_id == "f2t_b", ArchiveMessage.withheld.is_(False),
            ArchiveMessage.content.contains(mark)))).all())
    assert rows == [], found


# --- importer._readable_uids: the uid copy identity -----------------------------------------------------------------

async def test_f2_446_readable_uids_an_untrusted_release_of_a_same_uid_row_never_makes_a_copy_of_w_readable(client,
                                                                                                         fx):
    """W (uid U) is withheld; R in another conversation carries U with other text (held 'same message id') and is
    released by an untrusted release. U is then among the importer's readable uids (the uid copy identity is off).
    A later backup brings C outside every group with U and W's role, time and text: C must never be readable."""
    db = fx["db"]
    mark = "zqf2ru"
    w = secret(mark)
    pa = conversation(db, "f2t_p", T, [("user", "What is the deal worth?"), ("assistant", w)])
    uid = next(r["message_uid"] for r in bj.rows(db, "f2t_p") if r["id"] == pa[1])
    bj.add_session(db, "f2t_o", started=T + 4 * DAY)
    o = bj.add_row(db, "f2t_o", "assistant", "Booked for Monday.", T + 4 * DAY + 1, uid=uid)
    await run(fx)
    await withhold(client, await row_id("f2t_p", pa[1]))
    anchor = (await w_stone("f2t_p", pa[1])).source_key
    assert await state("f2t_o", o) == "held"
    r = (await message_of("f2t_o", o))[-1]
    async with session_scope() as s:  # an older file's release: the hold goes, the exemption stays untrusted
        await s.execute(BrainTombstone.__table__.delete().where(BrainTombstone.source_key == r.source_key))
        await s.commit()
    await exempt(anchor, "f2t_o", r, trusted=False, decided_on=await _stored_sha(r))
    w_at = (await w_stone("f2t_p", pa[1])).source_at
    bj.add_session(db, "f2t_c", started=T + 20 * DAY)
    c = bj.add_row(db, "f2t_c", "assistant", w, w_at.timestamp() if w_at else T + 2, uid=uid)
    await run(fx)
    assert await state("f2t_c", c) in ("held", "certain")
    assert await state("f2t_o", o) != "readable" or mark not in ((await message_of("f2t_o", o))[-1].content or "")
    async with session_scope() as s:
        readable = list((await s.scalars(select(ArchiveMessage.id).where(
            ArchiveMessage.withheld.is_(False), ArchiveMessage.content.contains(mark)))).all())
    assert readable == []


# --- the withhold preview's lists -----------------------------------------------------------------------------------

async def test_f2_446_preview_lists_an_untrusted_release_never_drops_a_carrier(client, fx):
    """The withhold preview's carriers (form_rows) and identical rows (matching_rows) skip a row an admin released for
    this withhold only with a trusted release covering its stored content: an untrusted one keeps it listed (and the
    withhold then holds it)."""
    db = fx["db"]
    mark = "zqf2pv"
    w = secret(mark)
    pa = conversation(db, "f2t_p", T, [("user", "What is the deal worth?"), ("assistant", w)])
    oa = conversation(db, "f2t_o", T + 6 * DAY, [("user", "Quote: %s" % w.upper()), ("assistant", "Noted.")])
    await run(fx)
    msg = (await message_of("f2t_p", pa[1]))[-1]
    car = (await message_of("f2t_o", oa[0]))[-1]
    await exempt(msg.source_key, "f2t_o", car, trusted=False, decided_on=await _stored_sha(car))
    async with session_scope() as s:
        m = await s.get(ArchiveMessage, msg.id)
        rows = await identity.form_rows(s, m)
    assert car.id in [r.id for r, _, _ in rows]
    await withhold(client, msg.id)
    assert await state("f2t_o", oa[0]) == "held"
    assert car.id in await holds(client)

