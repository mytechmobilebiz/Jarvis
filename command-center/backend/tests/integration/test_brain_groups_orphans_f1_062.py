"""0.6.2 option C, fix round 4 step F1 (groups-paths N1, N2; the test gap sk3_graph_marker_edges_off).

Round 3 skeptic groups-paths (sources/23, sources/30 sections 6 and 7):
- N1, HIGH: an orphaned sub-agent rotation that inherited _delegate_from from an older Hermes; its parent is gone from
  Hermes. With a NULL parent any fork marker counts (round 3 A, as in Hermes), so the rotation is read as delegated and
  copied-history matching (J8) never runs for it; the withheld group's rows stay readable on the test copy and on live.
- N2, MEDIUM: Hermes's schema migration v16 tags such orphans _delegate_from '__orphaned__', with the same effect.
Fix direction (fail closed, within round 3 A): a fork marker of an orphan that names no conversation Hermes holds, or the
'__orphaned__' tag, never switches J8 off; the orphan runs J8 (and joins on a match); where the link cannot be decided
it is 'uncertain' (held, never one-click, the export waits).

Every test asserts what the skeptic asserted: no row of the withheld group is readable (and the group's titles are
hidden). The data comes from an older Hermes with no uids, so no shared uid links the conversations. Synthetic data
only. Groups-paths B, D and N3 (the parent side of O-D1, Hermes v16's first statement that tags a child with its own
parent) are pending owner decisions and are not tested or changed here."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select, text as sql_text

from app.brain import importer as imp
from app.db import session_scope
from app.models import ArchiveMessage, ArchiveSession, BrainWithheldSession

from .. import brain_jarvis as bj
from ..conftest import ADMIN
from .test_brain_api import as_, client  # noqa: F401 - client is a fixture
from .test_brain_withhold_identity import (DAY, T, _fresh_production, applied_with_group_holds, conversation,
                                           message_of, run, secret, withhold)

pytestmark = pytest.mark.usefixtures("clean_db")


def _json(expr: str, path: str) -> str:  # hermes_state_common._sql_json_extract, verbatim
    return "json_extract((CASE WHEN json_valid(%s) THEN %s ELSE json_object() END), '%s')" % (expr, expr, path)


# Hermes's schema migration v16, second statement (hermes_state_schema.py, `current_version < 16`), verbatim but for
# the json helper inlined: an untitled orphan with at most 25 messages, a tool row, no children and no
# _delegate_from / _branched_from is tagged _delegate_from '__orphaned__'.
V16_ORPHAN_TAG = (
    "UPDATE sessions SET model_config = json_set(COALESCE(model_config, '{}'), '$._delegate_from', '__orphaned__') "
    "WHERE parent_session_id IS NULL "
    "AND %s IS NULL AND %s IS NULL "
    "AND title IS NULL AND message_count <= 25 AND EXISTS (SELECT 1 FROM messages m "
    "            WHERE m.session_id = sessions.id AND m.role = 'tool') "
    "AND NOT EXISTS (SELECT 1 FROM sessions ch WHERE ch.parent_session_id = sessions.id)"
    % (_json("model_config", "$._delegate_from"), _json("model_config", "$._branched_from")))


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def group() -> dict[str, tuple[str, str]]:
    async with session_scope() as s:
        return {w.source_session_id: (w.how, w.state)
                for w in (await s.scalars(select(BrainWithheldSession))).all()}


async def readable_rows(sid: str) -> list[str]:
    """The contents of a stored conversation's rows anyone can read."""
    async with session_scope() as s:
        return list((await s.scalars(select(ArchiveMessage.content).join(
            ArchiveSession, ArchiveSession.id == ArchiveMessage.session_id).where(
            ArchiveSession.source_session_id == sid, ArchiveMessage.withheld.is_(False)))).all())


async def stored_title(sid: str) -> str | None:
    async with session_scope() as s:
        return await s.scalar(select(ArchiveSession.title).where(ArchiveSession.source_session_id == sid))


async def assert_held(sid: str) -> None:
    assert await readable_rows(sid) == [], (sid, await group())
    assert not await stored_title(sid), sid


def rotation(db: str, parent: str, child: str, started: float, config: dict, *, title: str | None = "Rotation",
             copy_times: bool = True) -> list[int]:
    """An older Hermes's rotating compression: the parent ends 'compression', the child copies the parent's model_config
    (here its markers) and its rows with their times (no uids)."""
    bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = ?", parent)
    bj.add_session(db, child, started=started, parent=parent, model_config=config, title=title or "")
    if title is None:
        bj.change(db, "UPDATE sessions SET title = NULL WHERE id = ?", child)
    rows = bj._copy_into(db, parent, child, fresh_uid=False)
    if not copy_times:
        bj.change(db, "UPDATE messages SET timestamp = ? WHERE session_id = ?", started + 1, child)
    return rows


def forget(db: str, sid: str, *, orphan: str = "") -> None:
    """Hermes deletes a conversation; its children are detached (parent NULL), as delete_moved_session,
    session_recovery's _reconcile and lost-and-found's dangling-parent repair leave them."""
    bj.change(db, "DELETE FROM messages WHERE session_id = ?", sid)
    bj.change(db, "DELETE FROM sessions WHERE id = ?", sid)
    if orphan:
        bj.change(db, "UPDATE sessions SET parent_session_id = NULL WHERE id = ?", orphan)


def b1_sub_agent(db: str, prefix: str, marker: str = "_delegate_from") -> list[int]:
    """b1: P and its sub-agent D (the private answer), an older Hermes without uids."""
    conversation(db, prefix + "p", T, [("user", "Plan the quarter."), ("assistant", "Delegating the numbers.")],
                 uid=False)
    return conversation(db, prefix + "d", T + DAY, [("user", "Work out the deal value."),
                                                    ("assistant", secret("zq" + prefix))],
                        uid=False, parent=prefix + "p", model_config={marker: prefix + "p"})


def b2_orphaned_rotation(db: str, prefix: str, marker: str = "_delegate_from", **kw) -> list[int]:
    """b2: Hermes rotates D into D2 (D2 inherits D's marker naming P, no _compressed_from), then D leaves Hermes and D2
    is detached (parent NULL). D2 is first seen already orphaned: no D-D2 link was ever recorded."""
    d2 = rotation(db, prefix + "d", prefix + "d2", T + 2 * DAY, {marker: prefix + "p"}, **kw)
    d2.append(bj.add_row(db, prefix + "d2", "user", "And the margin for %s?" % prefix, T + 2 * DAY + 5, uid=False))
    forget(db, prefix + "d", orphan=prefix + "d2")
    return d2


# --- N1 (HIGH): the orphaned rotation with the inherited delegate marker -----------------------------------------------


@pytest.mark.parametrize("where", ["w_in_orphaned_rotation", "w_in_stored_parent"])
async def test_f1_n1_orphaned_rotation_inherited_delegate_rows_held(client, fx, where):
    """N1 (skeptic's test, line 135): with W in either D or the orphaned rotation D2, no row of the other is readable."""
    db = fx["db"]
    d = b1_sub_agent(db, "n1a")
    await run(fx)
    d2 = b2_orphaned_rotation(db, "n1a")
    await run(fx)
    sid, row, other = (("n1ad2", d2[-1], "n1ad") if where == "w_in_orphaned_rotation" else ("n1ad", d[1], "n1ad2"))
    await withhold(client, (await message_of(sid, row))[0].id)
    await assert_held(other)


@pytest.mark.parametrize("marker", ["_delegate_from", "_branched_from", "_reset_from"])
@pytest.mark.parametrize("p_in_hermes", [True, False])
async def test_f1_n1_orphan_fork_marker_withhold_before_the_orphaning_backup(client, fx, marker, p_in_hermes):
    """N1 through the later-backup path: W in D is withheld on b1; b2 brings D2, D's orphaned rotation carrying D's
    fork marker (naming P), and maybe without P (Hermes deleted it too: the marker names no conversation Hermes
    holds). D2's rows (copies of D's head and its new turn) are never readable."""
    db = fx["db"]
    d = b1_sub_agent(db, "n1b", marker)
    await run(fx)
    await withhold(client, (await message_of("n1bd", d[1]))[0].id)
    b2_orphaned_rotation(db, "n1b", marker)
    if not p_in_hermes:
        forget(db, "n1bp")
    await run(fx)
    await assert_held("n1bd2")


async def test_f1_n1_live_with_extra_history_holds_the_stored_parent(client, tmp_path):
    """N1b (skeptic's test, line 153): the test copy imports b2 only (P and the orphaned D2) and withholds W in D2;
    live holds the earlier history b1 (P and D), then imports b2 and applies the decisions file: D's rows are held."""
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    b1_sub_agent(db, "n1l")
    b1 = bj.copy(fx, tmp_path / "b1")
    d2 = b2_orphaned_rotation(db, "n1l")
    await run(fx)  # the test copy: b2 only
    await withhold(client, (await message_of("n1ld2", d2[-1]))[0].id)
    await bj.settle(fx)
    out = tmp_path / "decisions.json"
    await imp.decisions_export(str(out))
    await _fresh_production()
    await run(b1)  # live: the earlier history
    live = await run(fx)
    applied = (await imp.decisions_apply(str(out), live["run_id"], actor=ADMIN[0], apply=True))["removals"]
    assert applied_with_group_holds(applied, out, {"withheld": 1}), applied
    await run(fx)
    await assert_held("n1ld")


# --- N2 (MEDIUM): Hermes v16's '__orphaned__' tag ----------------------------------------------------------------------


def v16_rotation(db: str, prefix: str, *, compressed_from: bool = False, copy_times: bool = True) -> tuple[list[int],
                                                                                                           list[int]]:
    """C (with a tool row) stored by b1; Hermes rotates it into the untitled C2 (copies its rows), deletes C (C2 is
    detached) and runs migration v16, whose second statement tags C2 _delegate_from '__orphaned__'."""
    c = conversation(db, prefix + "c", T, [("user", "Check the server."), ("assistant", secret("zq" + prefix)),
                                           ("tool", "uptime 12 days")], uid=False)
    config = {"_compressed_from": prefix + "c"} if compressed_from else {}
    c2 = rotation(db, prefix + "c", prefix + "c2", T + DAY, config, title=None, copy_times=copy_times)
    c2.append(bj.add_row(db, prefix + "c2", "user", "And the disk for %s?" % prefix, T + DAY + 5, uid=False))
    bj.change(db, "UPDATE sessions SET message_count = (SELECT count(*) FROM messages m WHERE m.session_id = "
                  "sessions.id)")
    return c, c2


@pytest.mark.parametrize("where", ["w_in_orphaned_rotation", "w_in_stored_parent"])
async def test_f1_n2_hermes_v16_orphan_tag_rows_held(client, fx, where):
    """N2 (skeptic's test, line 195): Hermes v16's own SQL tags the orphaned rotation C2; no row of the other
    conversation of W's group is readable."""
    db = fx["db"]
    c, c2 = v16_rotation(db, "n2a")
    bj.change(db, "DELETE FROM messages WHERE session_id = 'n2ac2'")
    bj.change(db, "DELETE FROM sessions WHERE id = 'n2ac2'")
    await run(fx)  # b1: C only
    c, c2 = v16_rotation_again(db, "n2a")
    forget(db, "n2ac", orphan="n2ac2")
    bj.change(db, V16_ORPHAN_TAG)
    assert "__orphaned__" in str(bj.sqlite(db).execute("SELECT model_config FROM sessions WHERE id = 'n2ac2'")
                                 .fetchone()[0])
    await run(fx)
    sid, row, other = (("n2ac2", c2[-1], "n2ac") if where == "w_in_orphaned_rotation" else ("n2ac", c[1], "n2ac2"))
    await withhold(client, (await message_of(sid, row))[0].id)
    await assert_held(other)


def v16_rotation_again(db: str, prefix: str) -> tuple[list[int], list[int]]:
    c = [r["id"] for r in bj.rows(db, prefix + "c")]
    c2 = rotation(db, prefix + "c", prefix + "c2", T + DAY, {}, title=None)
    c2.append(bj.add_row(db, prefix + "c2", "user", "And the disk for %s?" % prefix, T + DAY + 5, uid=False))
    bj.change(db, "UPDATE sessions SET message_count = (SELECT count(*) FROM messages m WHERE m.session_id = "
                  "sessions.id)")
    return c, c2


async def test_f1_n2_v16_tag_withhold_before_the_tagging_backup(client, fx):
    """N2 through the later-backup path: W in C is withheld on b1; b2 brings the v16-tagged orphaned rotation C2."""
    db = fx["db"]
    c = conversation(db, "n2bc", T, [("user", "Check the server."), ("assistant", secret("zqn2b")),
                                     ("tool", "uptime 12 days")], uid=False)
    await run(fx)
    await withhold(client, (await message_of("n2bc", c[1]))[0].id)
    v16_rotation_again(db, "n2b")
    forget(db, "n2bc", orphan="n2bc2")
    bj.change(db, V16_ORPHAN_TAG)
    await run(fx)
    await assert_held("n2bc2")


# --- Undecidable links: uncertain, never readable (F1, RECON-71) -----------------------------------------------------


def summary_rotation(db: str, prefix: str, marker: str = "_delegate_from") -> list[int]:
    """b2: Hermes rotates D into D2, which inherits D's marker naming P but copies none of D's rows (everything went
    into the summary), then D leaves Hermes and D2 is detached: nothing but the marker says where D2 came from."""
    bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = ?", prefix + "d")
    bj.add_session(db, prefix + "d2", started=T + 2 * DAY, parent=prefix + "d", model_config={marker: prefix + "p"},
                   title="Rotation")
    rows = [bj.add_row(db, prefix + "d2", "assistant", "[CONTEXT COMPACTION] Summary of earlier turns.",
                       T + 2 * DAY + 1, uid=False),
            bj.add_row(db, prefix + "d2", "user", "And the margin for %s?" % prefix, T + 2 * DAY + 5, uid=False)]
    forget(db, prefix + "d", orphan=prefix + "d2")
    return rows


@pytest.mark.parametrize("p_in_hermes", [True, False])
@pytest.mark.parametrize("where", ["w_in_stored_sub_agent", "w_in_orphaned_rotation"])
async def test_f1_n1_an_orphaned_rotation_that_copied_no_rows_is_held_uncertain(client, fx, where, p_in_hermes):
    """N1 where copied history cannot decide (the rotation copied no row of D): D2 is read as a sub-agent of P from
    its inherited marker only; it may be D's rotation, so D and D2 are uncertain in each other's groups (held, never
    one-click, the export waits). P itself, the marker-named parent, is never held by it (pending B/D)."""
    db = fx["db"]
    d = b1_sub_agent(db, "nc")
    await run(fx)
    if where == "w_in_stored_sub_agent":
        await withhold(client, (await message_of("ncd", d[1]))[0].id)
    d2 = summary_rotation(db, "nc")
    if not p_in_hermes:
        forget(db, "ncp")
    await run(fx)
    if where == "w_in_orphaned_rotation":
        await withhold(client, (await message_of("ncd2", d2[-1]))[0].id)
    other = "ncd2" if where == "w_in_stored_sub_agent" else "ncd"
    found = await group()
    assert await readable_rows(other) == [], found
    assert found[other][1] == "uncertain", found
    assert "ncp" not in found and await readable_rows("ncp"), found


@pytest.mark.parametrize("when", ["withhold_before", "withhold_after"])
@pytest.mark.parametrize("tag", ["inherited_delegate", "v16_orphan_tag"])
async def test_f1_an_orphan_whose_fork_marker_names_no_conversation_hermes_holds_is_uncertain_under_it(
        client, fx, tag, when):
    """W in P, which Hermes deleted since (JARVIS keeps it); the orphan O names P in its fork marker (an inherited
    marker or a real sub-agent: nothing Hermes holds decides it). O is uncertain in P's group (held, never one-click),
    not a member whose rows one click could free. With v16's tag the marker names no conversation: O has no link to
    P but its copied history (J8, here none), so it stays outside P's group."""
    db = fx["db"]
    pa = conversation(db, "mg_p", T, [("user", "Plan the quarter."), ("assistant", secret("zqmg"))], uid=False)
    await run(fx)
    if when == "withhold_before":
        await withhold(client, (await message_of("mg_p", pa[1]))[0].id)
    bj.add_session(db, "mg_o", started=T + DAY, parent=None, title=None,
                   model_config={"_delegate_from": "mg_p"} if tag == "inherited_delegate" else {})
    bj.add_row(db, "mg_o", "user", "Work out the deal value.", T + DAY + 1, uid=False)
    bj.add_row(db, "mg_o", "tool", "deal value: computed", T + DAY + 2, uid=False)
    bj.change(db, "UPDATE sessions SET message_count = 2 WHERE id = 'mg_o'")
    if tag == "v16_orphan_tag":
        bj.change(db, V16_ORPHAN_TAG)
    forget(db, "mg_p")
    await run(fx)
    if when == "withhold_after":  # read without the backup in hand: the importer's flag says Hermes lost P
        await withhold(client, (await message_of("mg_p", pa[1]))[0].id)
    found = await group()
    if tag == "inherited_delegate":
        assert found["mg_o"] == ("delegated", "uncertain"), found
        assert await readable_rows("mg_o") == []
    else:
        assert "mg_o" not in found, found


@pytest.mark.parametrize("copies", ["copied_rows", "no_rows_copied"])
@pytest.mark.parametrize("where", ["w_in_rotation", "w_in_stored_sub_agent"])
async def test_f1_n1_a_dangling_parent_rotation_with_an_inherited_delegate_marker_is_held_with_its_parent(
        client, fx, where, copies):
    """N1's sibling shape (the parent is gone from Hermes, not NULLed): D leaves Hermes while its rotation D2 keeps
    parent_session_id = D. D2's inherited _delegate_from: P names another conversation than its parent, and with D's own
    markers gone nothing tells the inherited marker from a real fork: D2 is read as delegated with two parents (round 3
    A), so on 519e63f J8 never ran and, with W in D2, D's rows (the private answer) stayed readable."""
    db = fx["db"]
    d = b1_sub_agent(db, "dg")
    await run(fx)
    if copies == "copied_rows":
        d2 = rotation(db, "dgd", "dgd2", T + 2 * DAY, {"_delegate_from": "dgp"})
    else:
        bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = 'dgd'")
        bj.add_session(db, "dgd2", started=T + 2 * DAY, parent="dgd", model_config={"_delegate_from": "dgp"})
        d2 = [bj.add_row(db, "dgd2", "assistant", "[CONTEXT COMPACTION] Summary of earlier turns.", T + 2 * DAY + 1,
                         uid=False)]
    d2.append(bj.add_row(db, "dgd2", "user", "And the margin for dg?", T + 2 * DAY + 5, uid=False))
    forget(db, "dgd")  # parent_session_id of D2 still names D
    await run(fx)
    sid, row, other = ("dgd2", d2[-1], "dgd") if where == "w_in_rotation" else ("dgd", d[1], "dgd2")
    await withhold(client, (await message_of(sid, row))[0].id)
    found = await group()
    assert await readable_rows(other) == [], found
    assert "dgp" not in found, found


async def test_f1_data_stored_before_f1_the_backup_in_hand_supplies_the_dangling_parent(client, fx):
    """Data an importer before F1 stored (no flags.hermes_parent_gone): the withhold reads the archive only and cannot
    tell the dangling parent; the next import's backup in hand does, in the very run (groups.build), and D's rows are
    held."""
    db = fx["db"]
    b1_sub_agent(db, "pf")
    await run(fx)
    d2 = rotation(db, "pfd", "pfd2", T + 2 * DAY, {"_delegate_from": "pfp"})
    d2.append(bj.add_row(db, "pfd2", "user", "And the margin for pf?", T + 2 * DAY + 5, uid=False))
    forget(db, "pfd")
    await run(fx)
    async with session_scope() as s:
        await s.execute(sql_text("UPDATE archive_sessions SET flags = flags - 'hermes_parent_gone'"))
        await s.commit()
    await withhold(client, (await message_of("pfd2", d2[-1]))[0].id)
    await run(fx)
    assert await readable_rows("pfd") == [], await group()


# --- sk3_graph_marker_edges_off: the backup's marker edge as the only link --------------------------------------------


async def test_f1_sk3_a_v16_tagged_rotation_with_compressed_from_is_linked_by_its_marker_edge(client, fx):
    """The graph's marker edges (groups.build: every marker of the backup in hand names a conversation it came from).
    A newer Hermes rotation C2 of C carries _compressed_from: C, copies none of C's rows, loses its parent (C deleted)
    and is tagged by v16 (_delegate_from '__orphaned__', read first: any fork marker counts with no parent). The only
    link from C2 to C is its _compressed_from marker edge (two parents: uncertain); W in C2: C's rows are held."""
    db = fx["db"]
    conversation(db, "me2_c", T, [("user", "Check the server."), ("assistant", "All services are up."),
                                  ("tool", "uptime 12 days")], uid=False)
    await run(fx)  # b1: C
    bj.add_session(db, "me2_c2", started=T + DAY, parent="me2_c", model_config={"_compressed_from": "me2_c"},
                   title=None)
    rows = [bj.add_row(db, "me2_c2", "assistant", "[CONTEXT COMPACTION] Summary of earlier turns.", T + DAY + 1,
                       uid=False),
            bj.add_row(db, "me2_c2", "tool", "disk 40% used", T + DAY + 2, uid=False),
            bj.add_row(db, "me2_c2", "assistant", secret("zqme2"), T + DAY + 3, uid=False)]
    bj.change(db, "UPDATE sessions SET message_count = 3, end_reason = 'compression' WHERE id IN ('me2_c', 'me2_c2')")
    forget(db, "me2_c", orphan="me2_c2")
    bj.change(db, V16_ORPHAN_TAG)
    assert "__orphaned__" in str(bj.sqlite(db).execute("SELECT model_config FROM sessions WHERE id = 'me2_c2'")
                                 .fetchone()[0])
    await run(fx)
    async with session_scope() as s:
        await s.execute(sql_text("TRUNCATE brain_session_links"))  # only the backup in hand links them
        await s.commit()
    await withhold(client, (await message_of("me2_c2", rows[-1]))[0].id)
    await run(fx)  # the backup in hand: its marker edge links C2 to C before any link is recorded again
    found = await group()
    assert "me2_c" in found, found
    assert await readable_rows("me2_c") == [], found
