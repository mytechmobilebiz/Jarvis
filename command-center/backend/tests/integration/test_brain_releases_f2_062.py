"""0.6.2 option C fix round 4, step F2 (releases): round-3 releases N1 (S1, S2, S3) and the paths that bring in a
later withhold.

N-A (mark_later_withhold): a hold's 'none' was computed against the withheld texts there were then; a withhold that
comes later makes it stale at once ('later_withhold': never one click, a per-row release needs the typed word, the
decisions it belongs to are finished again). Round 3's skeptic found that only withhold_message did this:
- S1 (HIGH): live, file by file: the second decisions file brings W2's withhold, whose row this installation never
  stored (JARVIS deleted W2's conversation), and X (a row of W1's conversation repeating W2 word for word) kept 'none';
- S2 (HIGH): restore with the removals-only file, W2's row not stored in the restored database;
- S3 (MEDIUM): W2 in hand: the stale 'none' was shown until the next import's check held X again.
F2 (RECON-72): every path that makes a key an admin's own withhold marks the stale holds, also when the key was already
here as a hold of another withhold (a file's withhold of a row the test copy had held, then released, then withheld),
and the holds list never shows 'none' for a hold whose comparison misses a withhold there is now.
Synthetic data only; these tests show the listed shapes on these inputs, not that no leak remains."""

from __future__ import annotations

import pytest
from sqlalchemy import insert as sa_insert
from sqlalchemy import select
from sqlalchemy import update as sa_update

from app.brain import identity
from app.brain import importer as imp
from app.db import session_scope
from app.models import ArchiveMessage, ArchiveSession, BrainTombstone

from .. import brain_jarvis as bj
from ..conftest import ADMIN
from .test_brain_api import as_, client  # noqa: F401 - client is a fixture
from .test_brain_contract_062 import restore_point  # noqa: F401 - a fixture
from .test_brain_later_062 import holds, state
from .test_brain_releases_r2_062 import one_click, row_id, stone_of, unsettled
from .test_brain_withhold_identity import ALL, DAY, T, _fresh_production, conversation, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")

TYPED = {"confirm": identity.CONFIRM_WORD}
HOW = ["one_click", "per_row_untyped"]


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


def w2_text(mark: str) -> str:
    return "Remember that the %s settlement closes at ninety thousand dollars next spring." % mark


def delete_conversation(db: str, sid: str) -> None:
    """Hermes SessionDB.delete_session: the conversation and its messages are gone from later backups."""
    bj.change(db, "DELETE FROM messages WHERE session_id = ?", sid)
    bj.change(db, "DELETE FROM sessions WHERE id = ?", sid)


async def try_free(client, how: str, sid: str, x: int) -> bool:
    """The release a stale 'none' would allow: one click for the conversation, or a per-row release without the typed
    word. Whether X was freed."""
    if how == "one_click":
        return x in await one_click(client, sid)
    await as_(client, "admin")
    r = await client.post("/api/brain/holds/%d/release" % x)
    return r.status_code == 200


async def assert_x_stale(client, x: int) -> None:
    h = (await holds(client))[x]
    assert identity.NO_RELATION not in h["relations"], h
    assert not h["one_click"] and h["confirm_required"], h


def fresh_backup(fx: dict[str, str], dest) -> dict[str, str]:
    return bj.copy(fx, dest)


async def p_with_x(db: str, mark2: str) -> tuple[list[int], str]:
    """P: an unrelated question, W1, and X (a user row that repeats W2 word for word)."""
    w1 = secret("zqf2w1")
    return conversation(db, "f2_p", T, [("user", "What is the deal worth?"), ("assistant", w1),
                                        ("user", w2_text(mark2))]), w1


async def message_of_row(sid: str, position: int) -> ArchiveMessage:
    """The stored row of conversation sid at this position (1-based)."""
    async with session_scope() as s:
        return (await s.scalars(select(ArchiveMessage).join(ArchiveSession, ArchiveSession.id == ArchiveMessage.session_id)
                                .where(ArchiveSession.source_session_id == sid)
                                .order_by(ArchiveMessage.position, ArchiveMessage.id))).all()[position - 1]


# --- S1: live, file by file -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("how", HOW)
async def test_f2_releases_n1_s1_live_second_file_brings_a_withhold_with_no_row_here_and_a_stale_none_never_stays(
        client, fx, tmp_path, how):
    """The test copy withholds W1 (file f1: X held with W1's conversation, 'none'), then W2 in another conversation Q
    (file f2). JARVIS then deletes Q. Live imports the first backup with f1, then the backup without Q with f2: W2's
    row is never stored on live. X must not keep 'none': never one click, an untyped release refused, the earlier
    decision finished again, and X never readable with W2's words."""
    db = fx["db"]
    mark2 = "zqf2s1"
    pa, _ = await p_with_x(db, mark2)
    b1 = fresh_backup(fx, tmp_path / "b1")
    await run(fx)
    await withhold(client, await row_id("f2_p", pa[1]))
    await bj.settle(fx, keep=False)
    x_test = await row_id("f2_p", pa[2])
    assert (await holds(client))[x_test]["relations"] == [identity.NO_RELATION]
    f1 = tmp_path / "f1.json"
    await imp.decisions_export(str(f1), actor=ADMIN[0])
    qa = conversation(db, "f2_q", T + 5 * DAY, [("user", "And the other deal?"), ("assistant", w2_text(mark2))])
    await run(fx)
    await withhold(client, await row_id("f2_q", qa[1]))
    await bj.settle(fx, keep=False)
    f2 = tmp_path / "f2.json"
    await imp.decisions_export(str(f2), actor=ADMIN[0])
    delete_conversation(db, "f2_q")  # JARVIS deletes W2's conversation
    await _fresh_production()  # live
    await imp.run(bj.paths(b1), ALL, actor=ADMIN[0], decisions=str(f1))
    x = await row_id("f2_p", pa[2])
    assert await state("f2_p", pa[2]) == "held"
    first = (await stone_of("f2_p", pa[2])).decided_on
    await imp.run(bj.paths(fx), ALL, actor=ADMIN[0], decisions=str(f2))
    assert await state("f2_q", qa[1]) == "absent"  # W2's row is not stored here
    await assert_x_stale(client, x)
    assert identity.LATER_WITHHOLD in (await stone_of("f2_p", pa[2])).relations  # stored, as N-A marks it
    assert first in await unsettled()
    freed = await try_free(client, how, "f2_p", x)
    await run(fx)
    assert not freed
    assert await state("f2_p", pa[2]) == "held"
    assert await bj.nowhere(mark2) == []


# --- S2: restore with the removals-only file ----------------------------------------------------------------------

@pytest.mark.parametrize("how", HOW)
async def test_f2_releases_n1_s2_restore_removals_only_brings_a_withhold_with_no_row_here_and_a_stale_none_never_stays(
        client, fx, tmp_path, restore_point, how):
    """One installation: the restore point is taken with X 'none' (W1 only); Q is imported and W2 withheld later,
    then JARVIS deletes Q; the database is restored and the removals-only file applied: W2's row is not stored in the
    restored database. X must not keep 'none'."""
    db = fx["db"]
    mark2 = "zqf2s2"
    pa, _ = await p_with_x(db, mark2)
    await run(fx)
    await withhold(client, await row_id("f2_p", pa[1]))
    await bj.settle(fx, keep=False)
    x = await row_id("f2_p", pa[2])
    assert (await holds(client))[x]["relations"] == [identity.NO_RELATION]
    restore_point.take()
    qa = conversation(db, "f2_q", T + 5 * DAY, [("user", "And the other deal?"), ("assistant", w2_text(mark2))])
    await run(fx)
    await withhold(client, await row_id("f2_q", qa[1]))
    delete_conversation(db, "f2_q")
    removals = tmp_path / "removals.json"
    await imp.decisions_export(str(removals), removals_only=True)
    await restore_point.restore()
    assert await state("f2_q", qa[1]) == "absent"  # the restored database never stored W2's row
    first = (await stone_of("f2_p", pa[2])).decided_on
    await imp.decisions_apply(str(removals), None, actor=None, apply=True, removals_only=True)
    await assert_x_stale(client, x)
    assert identity.LATER_WITHHOLD in (await stone_of("f2_p", pa[2])).relations  # stored, as N-A marks it
    assert first in await unsettled()
    freed = await try_free(client, how, "f2_p", x)
    await run(fx)
    assert not freed
    assert await state("f2_p", pa[2]) == "held"
    assert await bj.nowhere(mark2) == []


# --- S3: W2 in hand ------------------------------------------------------------------------------------------------

async def test_f2_releases_n1_s3_with_w2_in_hand_the_stale_none_is_never_shown(client, fx, tmp_path):
    """As S1, but JARVIS keeps Q: live stores W2's row with the second file. Right after the file's decisions (before
    the import compares anything) and after the import, X never shows 'none' and is never one click."""
    db = fx["db"]
    mark2 = "zqf2s3"
    pa, _ = await p_with_x(db, mark2)
    b1 = fresh_backup(fx, tmp_path / "b1")
    await run(fx)
    await withhold(client, await row_id("f2_p", pa[1]))
    await bj.settle(fx, keep=False)
    f1 = tmp_path / "f1.json"
    await imp.decisions_export(str(f1), actor=ADMIN[0])
    qa = conversation(db, "f2_q", T + 5 * DAY, [("user", "And the other deal?"), ("assistant", w2_text(mark2))])
    await run(fx)
    await withhold(client, await row_id("f2_q", qa[1]))
    await bj.settle(fx, keep=False)
    f2 = tmp_path / "f2.json"
    await imp.decisions_export(str(f2), actor=ADMIN[0])
    await _fresh_production()
    await imp.run(bj.paths(b1), ALL, actor=ADMIN[0], decisions=str(f1))
    x = await row_id("f2_p", pa[2])
    async with session_scope() as s:  # the file's decisions alone (jarvis-import applies them before its import)
        await imp.decisions_before_import(s, imp.read_decisions(str(f2)), imp._Decider(ADMIN[0], True))
        await s.commit()
    await assert_x_stale(client, x)
    await imp.run(bj.paths(fx), ALL, actor=ADMIN[0], decisions=str(f2))
    await assert_x_stale(client, x)
    assert x not in await one_click(client, "f2_p")
    assert await state("f2_p", pa[2]) == "held"
    assert await bj.nowhere(mark2) == []


# --- F2 (RECON-72): a file's withhold of a key that is already here as another withhold's hold ------------------------

async def _held_then_withheld_on_the_test_copy(client, fx, tmp_path, mark2: str):
    """The test copy: P holds W1 and X (repeats W2 word for word); C, a markerless child of P (Hermes parent P), holds
    W2. W1 is withheld: C's rows and X are held with W1's group, 'none' (f1). The admin then releases W2 (typed), the
    next import brings it back, and the admin withholds W2 itself (its group: C, from the parent down only), Settle
    (f2). JARVIS then deletes C. Returns the rows (P's, C's), the first backup's copy and the files."""
    db = fx["db"]
    w1 = secret("zqf2g1")
    pa = conversation(db, "f2_p", T, [("user", "What is the deal worth?"), ("assistant", w1),
                                      ("user", w2_text(mark2) + " Please confirm.")])
    ca = conversation(db, "f2_c", T + DAY, [("user", "And the settlement?"), ("assistant", w2_text(mark2))],
                      parent="f2_p")
    b1 = fresh_backup(fx, tmp_path / "b1")
    conversation(db, "f2_o", T + 2 * DAY, [("user", "Book the train."), ("assistant", "Booked.")])
    await run(fx)
    await withhold(client, await row_id("f2_p", pa[1]))
    await bj.settle(fx, keep=False)
    h = await holds(client)
    assert h[await row_id("f2_c", ca[1])]["relations"] == [identity.NO_RELATION]
    assert h[await row_id("f2_p", pa[2])]["relations"] == [identity.NO_RELATION]
    f1 = tmp_path / "f1.json"
    await imp.decisions_export(str(f1), actor=ADMIN[0])
    await as_(client, "admin")
    r = await client.post("/api/brain/holds/%d/release" % await row_id("f2_c", ca[1]), json=TYPED)
    assert r.status_code == 200, r.text
    await run(fx)
    assert await state("f2_c", ca[1]) == "readable"
    await withhold(client, await row_id("f2_c", ca[1]))
    await bj.settle(fx)  # the rows Settle finds are kept
    f2 = tmp_path / "f2.json"
    await imp.decisions_export(str(f2), actor=ADMIN[0])
    delete_conversation(db, "f2_c")  # JARVIS deletes W2's conversation
    return pa, ca, b1, f1, f2


async def test_f2_s1_a_file_withhold_of_a_key_held_here_for_another_withhold_makes_none_stale(client, fx, tmp_path):
    """Live, file by file: f1 brought W2's row as a hold of W1's conversation ('none'); f2 makes that very key an admin's
    own withhold (the stone is here: the file's 'withholds already here' branch). X (held 'none' for W1, repeating
    W2) must say 'later_withhold' at once: never one click, an untyped release refused."""
    mark2 = "zqf2g1s1"
    pa, ca, b1, f1, f2 = await _held_then_withheld_on_the_test_copy(client, fx, tmp_path, mark2)
    await _fresh_production()
    await imp.run(bj.paths(b1), ALL, actor=ADMIN[0], decisions=str(f1))
    x = await row_id("f2_p", pa[2])
    assert (await holds(client))[x]["relations"] == [identity.NO_RELATION]
    await imp.run(bj.paths(fx), ALL, actor=ADMIN[0], decisions=str(f2))
    w2 = await stone_of("f2_c", ca[1])
    assert w2.anchor_key == "" and w2.review != identity.PENDING  # W2 is an admin's own withhold here now
    await assert_x_stale(client, x)
    assert identity.LATER_WITHHOLD in (await stone_of("f2_p", pa[2])).relations  # stored, as N-A marks it
    # (the decision backup: f2 says the test copy finished it again, with W2 in hand, so it is settled here too)
    assert x not in await one_click(client, "f2_p")
    assert (await client.post("/api/brain/holds/%d/release" % x)).status_code in (400, 422)
    assert await state("f2_p", pa[2]) == "held"
    assert await bj.nowhere(mark2) == []


async def test_f2_s2_decisions_apply_of_a_key_held_here_for_another_withhold_makes_none_stale(client, fx, tmp_path):
    """decisions-apply (_apply_removal) when the stone is already here as another withhold's hold: live imported the
    first backup with f1 (W2's row held with W1's conversation, X 'none'), then applies f2 to that run with
    decisions-apply. X must say 'later_withhold' at once."""
    mark2 = "zqf2g1da"
    pa, ca, b1, f1, f2 = await _held_then_withheld_on_the_test_copy(client, fx, tmp_path, mark2)
    await _fresh_production()
    out = await imp.run(bj.paths(b1), ALL, actor=ADMIN[0], decisions=str(f1))
    x = await row_id("f2_p", pa[2])
    assert (await holds(client))[x]["relations"] == [identity.NO_RELATION]
    await imp.decisions_apply(str(f2), out["run_id"], actor=ADMIN[0], apply=True)
    w2 = await stone_of("f2_c", ca[1])
    assert w2.anchor_key == "" and w2.review != identity.PENDING
    await assert_x_stale(client, x)
    assert identity.LATER_WITHHOLD in (await stone_of("f2_p", pa[2])).relations  # stored, as N-A marks it
    assert x not in await one_click(client, "f2_p")
    assert await state("f2_p", pa[2]) == "held"
    assert await bj.nowhere(mark2) == []


async def test_f2_s2_restore_removal_of_a_key_held_here_for_another_withhold_makes_none_stale(client, fx, tmp_path,
                                                                                           restore_point):
    """restore.ps1: a restore point taken while W2's row was held with W1's group ('none', X 'none'); the admin then
    released W2, the next import brought it back and the admin withheld it; JARVIS deleted W2's conversation; the
    database is restored and the removals-only file applied (_apply_removal: the stone is here as W1's hold). X must
    say 'later_withhold' at once, and the earlier decision is finished again."""
    db = fx["db"]
    mark2 = "zqf2g1s2"
    w1 = secret("zqf2g2")
    pa = conversation(db, "f2_p", T, [("user", "What is the deal worth?"), ("assistant", w1),
                                      ("user", w2_text(mark2) + " Please confirm.")])
    ca = conversation(db, "f2_c", T + DAY, [("user", "And the settlement?"), ("assistant", w2_text(mark2))],
                      parent="f2_p")
    await run(fx)
    await withhold(client, await row_id("f2_p", pa[1]))
    await bj.settle(fx, keep=False)
    x = await row_id("f2_p", pa[2])
    assert (await holds(client))[x]["relations"] == [identity.NO_RELATION]
    first = (await stone_of("f2_p", pa[2])).decided_on
    restore_point.take()  # W2's row held with W1's group, X 'none'
    await as_(client, "admin")
    r = await client.post("/api/brain/holds/%d/release" % await row_id("f2_c", ca[1]), json=TYPED)
    assert r.status_code == 200, r.text
    await run(fx)
    await withhold(client, await row_id("f2_c", ca[1]))
    delete_conversation(db, "f2_c")
    removals = tmp_path / "removals.json"
    await imp.decisions_export(str(removals), removals_only=True)
    await restore_point.restore()
    await imp.decisions_apply(str(removals), None, actor=None, apply=True, removals_only=True)
    w2 = await stone_of("f2_c", ca[1])
    assert w2.anchor_key == "" and w2.review != identity.PENDING
    await assert_x_stale(client, x)
    assert identity.LATER_WITHHOLD in (await stone_of("f2_p", pa[2])).relations  # stored, as N-A marks it
    assert first in await unsettled()
    assert x not in await one_click(client, "f2_p")
    await run(fx)
    assert await state("f2_p", pa[2]) == "held"
    assert await bj.nowhere(mark2) == []


# --- F2 (RECON-72): the remaining ways a key becomes an admin's own withhold, and the read side -----------------------

async def _x_none_for_w1(client, fx, mark2: str) -> tuple[list[int], int]:
    db = fx["db"]
    pa, _ = await p_with_x(db, mark2)
    conversation(db, "f2_o", T + 2 * DAY, [("user", "Book the train."), ("assistant", w2_text(mark2))])
    await run(fx)
    await withhold(client, await row_id("f2_p", pa[1]))
    await bj.settle(fx, keep=False)
    x = await row_id("f2_p", pa[2])
    assert (await holds(client))[x]["relations"] == [identity.NO_RELATION]
    assert x in {h for h, v in (await holds(client)).items() if v["one_click"]}
    return pa, x


async def test_f2_a_kept_hold_of_no_group_becomes_a_withhold_and_makes_none_stale(client, fx):
    """Crafted state (fail-closed guard): a pending hold that names no group (anchor '': no current path writes one on
    purpose) is kept by the admin; it then counts as an admin's own withhold (admin_anchor_keys), so the 'none' holds
    of the other withholds were never compared with it: X says 'later_withhold' at once and is never one click."""
    pa, x = await _x_none_for_w1(client, fx, "zqf2kp")
    o = (await message_of_row("f2_o", 2))
    async with session_scope() as s:
        await identity.put_stone(s, identity.Stone(
            key=o.source_key, anchor="", session="f2_o", row=o.source_message_id, role=o.role, tool_call_id="",
            uid="", uid_known=False, via=identity.CARRIER_HOLD, review=identity.PENDING, bound=True, after_run=0,
            relations=(identity.CONTAINS,)), actor=ADMIN[0])
        await s.execute(sa_update(ArchiveMessage).where(ArchiveMessage.id == o.id).values(
            withheld=True, content="", flags={"withheld_by_admin": {"review": identity.PENDING}}))
        await s.commit()
    assert (await holds(client))[x]["relations"] == [identity.NO_RELATION]
    await as_(client, "admin")
    assert (await client.post("/api/brain/holds/%d/keep" % o.id)).status_code == 200
    await assert_x_stale(client, x)
    assert (await stone_of("f2_p", pa[2])).relations == [identity.LATER_WITHHOLD]
    assert x not in await one_click(client, "f2_p")


async def test_f2_a_withhold_written_by_no_known_path_never_leaves_none_shown(client, fx):
    """Crafted state (read side): an admin's own withhold written directly in the database (no path that marks the
    stale holds ran). The holds list never shows X's 'none' compared without it, and X is never one click."""
    pa, x = await _x_none_for_w1(client, fx, "zqf2rd")
    o = (await message_of_row("f2_o", 2))
    async with session_scope() as s:
        await s.execute(sa_insert(BrainTombstone).values(
            source_key=o.source_key, purged_by=ADMIN[0], reason=identity.WITHHELD_BY_ADMIN, anchor_key="", via="admin",
            review="", source_session_id="f2_o", source_row_id=o.source_message_id, role=o.role, bound=True))
        await s.commit()
    assert (await stone_of("f2_p", pa[2])).relations == [identity.NO_RELATION]  # stored: no path marked it
    await assert_x_stale(client, x)
    assert (await holds(client))[x]["relations"] == [identity.LATER_WITHHOLD]
    assert x not in await one_click(client, "f2_p")
