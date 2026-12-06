"""Skeptic r4 groups-paths probes on freeze F-R3 (a88ade7). Synthetic data only. UNREVIEWED.

Each test states what option C promises (no row of a withheld conversation's group readable; an uncertain link never
one-click) and builds a lineage shape across several backups to try to break it."""

from __future__ import annotations

import pytest
from sqlalchemy import select, text as sql_text

from app.brain import importer as imp
from app.db import session_scope
from app.models import ArchiveMessage, ArchiveSession, BrainTombstone, BrainWithheldSession

from .. import brain_jarvis as bj
from ..conftest import ADMIN
from .test_brain_api import as_, client  # noqa: F401 - client is a fixture
from .test_brain_withhold_identity import (DAY, T, _fresh_production, conversation, message_of, run, secret,
                                           withhold)

pytestmark = pytest.mark.usefixtures("clean_db")


# --- Helpers copied verbatim from F-R3 tests/integration/test_brain_groups_orphans_f1_062.py (so the file runs on F-R2) ---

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




@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


async def strip_f1_flags() -> None:
    """The archive as an importer before F1 (F-R2 and earlier 0.6.2 builds) left it: no marker_parent_gone and no
    hermes_parent_gone (a restore of a dump taken by such a build, or data imported before the upgrade)."""
    async with session_scope() as s:
        await s.execute(sql_text("UPDATE archive_sessions SET flags = flags - 'hermes_parent_gone' "
                                 "- 'marker_parent_gone'"))
        await s.commit()


async def session_pk(sid: str) -> int:
    async with session_scope() as s:
        return await s.scalar(select(ArchiveSession.id).where(ArchiveSession.source_session_id == sid))


# --- 1. Data stored before F1: the withhold reads the archive only ---------------------------------------------------


@pytest.mark.parametrize("copies", ["copied_rows", "no_rows_copied"])
async def test_gp1_pre_f1_dangling_rotation_rows_readable_after_withhold(client, fx, copies):
    """F1's dangling-parent shape (D gone from Hermes, D2's parent_session_id still names D, D2 inherited
    _delegate_from: P) on data an importer before F1 stored. W withheld in D2: right after the withhold (no import
    yet) no row of D may be readable (F1's own test only looks after the next import)."""
    db = fx["db"]
    b1_sub_agent(db, "pw")
    await run(fx)
    if copies == "copied_rows":
        d2 = rotation(db, "pwd", "pwd2", T + 2 * DAY, {"_delegate_from": "pwp"})
    else:
        bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = 'pwd'")
        bj.add_session(db, "pwd2", started=T + 2 * DAY, parent="pwd", model_config={"_delegate_from": "pwp"})
        d2 = [bj.add_row(db, "pwd2", "assistant", "[CONTEXT COMPACTION] Summary of earlier turns.", T + 2 * DAY + 1,
                         uid=False)]
    d2.append(bj.add_row(db, "pwd2", "user", "And the margin for pw?", T + 2 * DAY + 5, uid=False))
    forget(db, "pwd")
    await run(fx)
    await strip_f1_flags()
    await withhold(client, (await message_of("pwd2", d2[-1]))[0].id)
    assert await readable_rows("pwd") == [], await group()


async def test_gp1b_pre_f1_marker_gone_orphan_is_a_member_released_in_one_click(client, fx):
    """F1 (2): an orphan whose fork marker names a conversation Hermes no longer holds is only 'uncertain' under it
    (never one click). On data stored before F1 the withhold (archive only) reads it as a member; the one-click
    'release rows with no relation' must still be refused for its rows."""
    db = fx["db"]
    pa = conversation(db, "pm_p", T, [("user", "Plan the quarter."), ("assistant", secret("zqpm"))], uid=False)
    await run(fx)
    bj.add_session(db, "pm_o", started=T + DAY, parent=None, title="Numbers",
                   model_config={"_delegate_from": "pm_p"})
    bj.add_row(db, "pm_o", "user", "Work out the deal value.", T + DAY + 1, uid=False)
    bj.add_row(db, "pm_o", "assistant", "The deal value comes to about twelve.", T + DAY + 2, uid=False)
    forget(db, "pm_p")
    await run(fx)
    await strip_f1_flags()
    await withhold(client, (await message_of("pm_p", pa[1]))[0].id)
    found = await group()
    await as_(client, "admin+")
    r = await client.post("/api/brain/sessions/%d/holds/release-unrelated" % await session_pk("pm_o"))
    released = r.json().get("released") if r.status_code == 200 else []
    assert found.get("pm_o", ("", ""))[1] == "uncertain" and not released, (found, r.status_code, r.text)


# --- 2. Live with extra history, dangling-parent shape ----------------------------------------------------------------


@pytest.mark.parametrize("copies", ["copied_rows", "no_rows_copied"])
async def test_gp2_live_extra_history_dangling_rotation(client, tmp_path, copies):
    """The test copy imports b2 only (P, and D2 whose Hermes parent D is gone, not NULLed, D2 inherited
    _delegate_from: P) and withholds W in D2; live holds b1 (P, D with the private answer), imports b2 and applies
    the decisions file: D's rows are never readable on live."""
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    b1_sub_agent(db, "lv")
    b1 = bj.copy(fx, tmp_path / "b1")
    if copies == "copied_rows":
        d2 = rotation(db, "lvd", "lvd2", T + 2 * DAY, {"_delegate_from": "lvp"})
    else:
        bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = 'lvd'")
        bj.add_session(db, "lvd2", started=T + 2 * DAY, parent="lvd", model_config={"_delegate_from": "lvp"})
        d2 = [bj.add_row(db, "lvd2", "assistant", "[CONTEXT COMPACTION] Summary of earlier turns.", T + 2 * DAY + 1,
                         uid=False)]
    d2.append(bj.add_row(db, "lvd2", "user", "And the margin for lv?", T + 2 * DAY + 5, uid=False))
    forget(db, "lvd")
    await run(fx)  # the test copy: b2 only
    await withhold(client, (await message_of("lvd2", d2[-1]))[0].id)
    await bj.settle(fx)
    out = tmp_path / "decisions.json"
    await imp.decisions_export(str(out))
    await _fresh_production()
    await run(b1)
    live = await run(fx)
    await imp.decisions_apply(str(out), live["run_id"], actor=ADMIN[0], apply=True)
    assert await readable_rows("lvd") == [], await group()
    await run(fx)
    assert await readable_rows("lvd") == [], await group()


# --- 3. Sequences of rotations of an orphan across backups -------------------------------------------------------------


async def test_gp3_second_orphaned_rotation_of_the_undecided_orphan(client, fx):
    """b1: P and its sub-agent D (private answer). b2: D rotates into D2 (summary only, inherits _delegate_from: P), D
    leaves Hermes, D2 detached. W withheld in D (D2 is uncertain in its group: F1). b3: D2 rotates into D3 the same
    way (summary only), D2 leaves Hermes, D3 detached. D3 may be D's rotation as well: never readable."""
    db = fx["db"]
    d = b1_sub_agent(db, "sq")
    await run(fx)
    summary_rotation(db, "sq")
    await run(fx)
    await withhold(client, (await message_of("sqd", d[1]))[0].id)
    bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = 'sqd2'")
    bj.add_session(db, "sqd3", started=T + 3 * DAY, parent="sqd2", model_config={"_delegate_from": "sqp"},
                   title="Rotation")
    bj.add_row(db, "sqd3", "assistant", "[CONTEXT COMPACTION] Summary of the margin talk.", T + 3 * DAY + 1, uid=False)
    bj.add_row(db, "sqd3", "user", "Now the cost side please.", T + 3 * DAY + 5, uid=False)
    forget(db, "sqd2", orphan="sqd3")
    await run(fx)
    found = await group()
    assert await readable_rows("sqd2") == [] and await readable_rows("sqd3") == [], found


async def test_gp3b_dangling_second_rotation(client, fx):
    """As gp3 but Hermes leaves D3's parent_session_id naming the gone D2 (dangling), D3 inherited _delegate_from: P."""
    db = fx["db"]
    d = b1_sub_agent(db, "sr")
    await run(fx)
    summary_rotation(db, "sr")
    await run(fx)
    await withhold(client, (await message_of("srd", d[1]))[0].id)
    bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = 'srd2'")
    bj.add_session(db, "srd3", started=T + 3 * DAY, parent="srd2", model_config={"_delegate_from": "srp"},
                   title="Rotation")
    bj.add_row(db, "srd3", "assistant", "[CONTEXT COMPACTION] Summary of the margin talk.", T + 3 * DAY + 1, uid=False)
    bj.add_row(db, "srd3", "user", "Now the cost side please.", T + 3 * DAY + 5, uid=False)
    forget(db, "srd2")
    await run(fx)
    found = await group()
    assert await readable_rows("srd2") == [] and await readable_rows("srd3") == [], found


async def test_gp3c_w_in_latest_rotation_reaches_the_sub_agent(client, fx):
    """gp3's chain with W withheld in D3 (the newest rotation): D (the private answer) and D2 are never readable."""
    db = fx["db"]
    b1_sub_agent(db, "st")
    await run(fx)
    summary_rotation(db, "st")
    await run(fx)
    bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = 'std2'")
    bj.add_session(db, "std3", started=T + 3 * DAY, parent="std2", model_config={"_delegate_from": "stp"},
                   title="Rotation")
    bj.add_row(db, "std3", "assistant", "[CONTEXT COMPACTION] Summary of the margin talk.", T + 3 * DAY + 1, uid=False)
    w = bj.add_row(db, "std3", "user", "Now the cost side please, it is %s." % secret("zqst"), T + 3 * DAY + 5,
                   uid=False)
    forget(db, "std2", orphan="std3")
    await run(fx)
    await withhold(client, (await message_of("std3", w))[0].id)
    found = await group()
    assert await readable_rows("std2") == [] and await readable_rows("std") == [], found


async def test_gp1c_pre_f1_one_click_released_orphan_rows_readable_after_the_next_import(client, fx):
    """gp1b continued: the rows released in one click while the archive (stored before F1) read O as a member come
    back readable at the next import, although that import's own backup reads O as 'uncertain' under P (never one
    click; F1 (2))."""
    db = fx["db"]
    pa = conversation(db, "pn_p", T, [("user", "Plan the quarter."), ("assistant", secret("zqpn"))], uid=False)
    await run(fx)
    bj.add_session(db, "pn_o", started=T + DAY, parent=None, title="Numbers",
                   model_config={"_delegate_from": "pn_p"})
    bj.add_row(db, "pn_o", "user", "Work out the deal value.", T + DAY + 1, uid=False)
    bj.add_row(db, "pn_o", "assistant", "The deal value comes to about twelve.", T + DAY + 2, uid=False)
    forget(db, "pn_p")
    await run(fx)
    await strip_f1_flags()
    await withhold(client, (await message_of("pn_p", pa[1]))[0].id)
    await as_(client, "admin+")
    r = await client.post("/api/brain/sessions/%d/holds/release-unrelated" % await session_pk("pn_o"))
    assert r.status_code == 200, r.text
    await run(fx)
    found = await group()
    assert found["pn_o"][1] == "uncertain", found  # the backup in hand: uncertain
    assert await readable_rows("pn_o") == [], found  # ... but its rows were freed by one click


# --- 4. Restore (restore.ps1: a dump, the removals-only file, the re-import) ----------------------------------------

from .test_brain_contract_062 import restore_point  # noqa: E402,F401 - a fixture


@pytest.mark.parametrize("shape", ["orphan_summary_rotation", "dangling_summary_rotation"])
async def test_gp4_restore_before_the_orphaning_backup_keeps_the_sub_agent_held(client, fx, tmp_path, restore_point,
                                                                                shape):
    """b1: P and its sub-agent D (the private answer); restore point; b2: D's rotation D2 (summary only, inherited
    _delegate_from: P), D gone from Hermes, D2 detached (orphan) or left naming D (dangling). W withheld in D2 (D is
    uncertain or a member in its group). Restore to the point (D2 not stored there, no F1 flag), the removals-only file:
    D's rows are never readable, after the file and after the re-import of b2."""
    db = fx["db"]
    b1_sub_agent(db, "rs")
    await run(fx)
    restore_point.take()
    bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = 'rsd'")
    bj.add_session(db, "rsd2", started=T + 2 * DAY, parent="rsd", model_config={"_delegate_from": "rsp"},
                   title="Rotation")
    bj.add_row(db, "rsd2", "assistant", "[CONTEXT COMPACTION] Summary of earlier turns.", T + 2 * DAY + 1, uid=False)
    w = bj.add_row(db, "rsd2", "user", "And the margin, %s?" % secret("zqrs"), T + 2 * DAY + 5, uid=False)
    forget(db, "rsd", orphan="rsd2" if shape == "orphan_summary_rotation" else "")
    await run(fx)
    await withhold(client, (await message_of("rsd2", w))[0].id)
    before = await group()
    assert await readable_rows("rsd") == [], before
    removals = tmp_path / "removals.json"
    await imp.decisions_export(str(removals), removals_only=True)
    await restore_point.restore()
    await imp.decisions_apply(str(removals), None, actor=None, apply=True, removals_only=True)
    assert await readable_rows("rsd") == [], (before, await group())
    await run(fx)
    assert await readable_rows("rsd") == [], (before, await group())
    assert await readable_rows("rsd2") == [] or all("zqrs" not in r for r in await readable_rows("rsd2"))


# --- 5. Partial copies (J8) -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("copied", [1, 2])
@pytest.mark.parametrize("where", ["w_in_parent", "w_in_orphan"])
async def test_gp6_partial_copy_orphan_without_marker(client, fx, copied, where):
    """An older Hermes rotates D (no markers at all) into D2, carrying only `copied` of D's rows with their times (the
    rest of the handoff was rewritten: Hermes stamps those rows with the publish time), then D leaves Hermes and D2 is
    detached. One copied row: D2 and D are 'uncertain' for each other (held, never one click); two: members."""
    db = fx["db"]
    d = conversation(db, "pc_d", T, [("user", "Price the renewal."), ("assistant", secret("zqpc")),
                                     ("user", "And the discount?"), ("assistant", "Ten percent off list.")], uid=False)
    await run(fx)
    bj.change(db, "UPDATE sessions SET end_reason = 'compression' WHERE id = 'pc_d'")
    bj.add_session(db, "pc_d2", started=T + DAY, parent="pc_d", title="Rotation")
    src = bj.rows(db, "pc_d")
    for r in src[:copied]:
        bj.add_row(db, "pc_d2", r["role"], r["content"], r["timestamp"], uid=False)
    bj.add_row(db, "pc_d2", "assistant", "[CONTEXT COMPACTION] Summary of the renewal pricing.", T + DAY + 1, uid=False)
    w2 = bj.add_row(db, "pc_d2", "user", "Send the quote, it is %s." % secret("zqpc2"), T + DAY + 5, uid=False)
    forget(db, "pc_d", orphan="pc_d2")
    await run(fx)
    if where == "w_in_parent":
        await withhold(client, (await message_of("pc_d", d[1]))[0].id)
        other = "pc_d2"
    else:
        await withhold(client, (await message_of("pc_d2", w2))[0].id)
        other = "pc_d"
    found = await group()
    assert await readable_rows(other) == [], found
    if copied == 1:
        assert found[other][1] == "uncertain", found
        await as_(client, "admin+")
        r = await client.post("/api/brain/sessions/%d/holds/release-unrelated" % await session_pk(other))
        assert r.status_code != 200 or not r.json().get("released"), r.text


# --- 6. A conversation deleted (rollback) and created again ----------------------------------------------------------


@pytest.mark.parametrize("where", ["w_in_sub_agent", "w_in_root"])
async def test_gp7_rollback_of_the_run_that_stored_the_uncertain_orphan_then_reimport(client, fx, where):
    """b1: P and its sub-agent D. b2: D2 (D's summary-only rotation, inherited _delegate_from: P), D gone, D2
    detached: run2 stores D2. W withheld in D (D2 uncertain) or in P (D member; D2 a member through the marker that
    still names P). run2 is rolled back (D2 leaves the archive) and b2 imported again (D2 created again): D2's rows are
    never readable, and its title stays hidden."""
    from app.models import ArchiveSession as AS

    db = fx["db"]
    d = b1_sub_agent(db, "rb")
    await run(fx)
    summary_rotation(db, "rb")
    r2 = await run(fx)
    if where == "w_in_sub_agent":
        await withhold(client, (await message_of("rbd", d[1]))[0].id)
    else:
        p = [r["id"] for r in bj.rows(db, "rbp")]
        await withhold(client, (await message_of("rbp", p[1]))[0].id)
    before = await group()
    assert await readable_rows("rbd2") == [], before
    async with session_scope() as s:
        await imp.rollback_run(s, r2["run_id"], ADMIN[0])
        await s.commit()
    async with session_scope() as s:
        gone = await s.scalar(select(AS.id).where(AS.source_session_id == "rbd2"))
    await run(fx)
    assert await readable_rows("rbd2") == [], (gone, before, await group())
    assert not await stored_title("rbd2")
