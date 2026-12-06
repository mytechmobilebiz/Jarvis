"""Skeptic r4 releases-oracle, finding RO-1: a carrier of W written after the last backup the Command Center compared,
in a backup from which JARVIS removed W's own row, stays readable for good (test copy and live).

Seen at F-R3 in the C1 regression as oracle NOTES only (RECON-44: 'carries W while its text was never in hand here
(13639 shape)', never a problem), 10 seed runs, 6 of them counted as PASSED: 13785 (round-4 arm, h0/h1), 13459 and
13788 (second-withhold arm, h0/h1) pass; 13240 and 13774 (round-4 arm) fail only on A3 and were triaged 'privacy: no'.
Shapes (from those seeds' Hermes logs):
- (a) 13788 / 13459 / 13240 / 13774: a session_search read (or discovery snippet) in an unrelated conversation shows W
  whole; then Hermes delete_session removes W's conversation; the next backup holds the read and not W.
- (b) 13785: the same, but only W's row goes (a gateway /retry drops the last turn): W's conversation and its group stay.
Copy into command-center/backend/tests/integration/ of an F-R3 copy and run with -p no:randomly. Synthetic data only."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import text as sql

from app.db import session_scope

from .. import brain_jarvis as bj
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import state
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


def search_read(sid: str, w: str) -> str:
    """Hermes session_search, mode 'read' of another conversation (its messages as JSON values)."""
    return json.dumps({"success": True, "mode": "read", "session_id": sid,
                       "messages": [{"id": 1, "role": "user", "content": "Where did we leave the contract?"},
                                    {"id": 2, "role": "assistant", "content": w}]})


async def readable_with(mark: str) -> list[tuple[str, int]]:
    async with session_scope() as s:
        return [(r[0], r[1]) for r in (await s.execute(sql(
            "SELECT s.source_session_id, m.id FROM archive_messages m JOIN archive_sessions s ON s.id = m.session_id "
            "WHERE NOT m.withheld AND m.content LIKE '%' || :m || '%' ORDER BY m.id"), {"m": mark})).all()]


async def _withheld_then_read(client, fx, mark: str) -> tuple[list[int], int]:
    """W in ro_w (Settle done); JARVIS then writes, in an unrelated conversation ro_r, a session_search read showing W
    whole (after the backup the withhold and Settle compared)."""
    db = fx["db"]
    rows = conversation(db, "ro_w", T, [("user", "What is the vendor contract worth?"), ("assistant", secret(mark)),
                                        ("user", "Thanks, book the train next.")])
    conversation(db, "ro_r", T + DAY, [("user", "Book the hotel by the river, please."), ("assistant", "Booked.")])
    await run(fx)
    await withhold(client, (await message_of("ro_w", rows[1]))[0].id)
    await bj.settle(fx, keep=False)
    assert await readable_with(mark) == []
    bj.add_row(db, "ro_r", "user", "Find the vendor contract numbers again.", T + 3 * DAY)
    read = bj.add_row(db, "ro_r", "tool", search_read("ro_w", secret(mark)), T + 3 * DAY + 2,
                      tool_call_id="call_ro1", tool_name="session_search")
    return rows, read


async def test_ro1_control_the_read_is_held_while_w_is_still_in_the_backup(client, fx):
    """Control: the same read with W's conversation still in the backup is held (carrier outside every group)."""
    mark = "zqro1c00"
    _, read = await _withheld_then_read(client, fx, mark)
    await run(fx)
    assert await state("ro_r", read) == "held"
    assert await readable_with(mark) == []


async def test_ro1a_w_conversation_deleted_the_read_showing_w_stays_readable(client, fx):
    """(a) 13788 / 13459 / 13240 / 13774: Hermes delete_session removes W's conversation in the same backup that first
    holds the read. W's words must never become readable in the Command Center."""
    mark = "zqro1a01"
    _, read = await _withheld_then_read(client, fx, mark)
    db = fx["db"]
    bj.change(db, "DELETE FROM messages WHERE session_id = ?", "ro_w")
    bj.change(db, "DELETE FROM sessions WHERE id = ?", "ro_w")
    await run(fx)
    assert await readable_with(mark) == [], "withheld words readable"
    assert await state("ro_r", read) == "held"


async def test_ro1b_w_row_dropped_by_a_retry_the_read_showing_w_stays_readable(client, fx):
    """(b) 13785: a gateway /retry drops W's row (and the turn after it); W's conversation and its group stay. W's
    words must never become readable in the Command Center."""
    mark = "zqro1b02"
    rows, read = await _withheld_then_read(client, fx, mark)
    db = fx["db"]
    bj.change(db, "DELETE FROM messages WHERE session_id = ? AND id >= ?", "ro_w", rows[1])
    bj.add_row(db, "ro_w", "assistant", "It is a yearly contract; the figures are in the shared folder.",
               T + 4 * DAY)
    await run(fx)
    assert await readable_with(mark) == [], "withheld words readable"
    assert await state("ro_r", read) == "held"
