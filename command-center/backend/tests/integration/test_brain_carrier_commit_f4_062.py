"""Fix round 4, step F4 (round-4 arm, fresh seed 13636, h0; RECON-88): a carrier of a withheld text in hand, in a
conversation outside every family, is never committed readable during an import (0.6.2 plan 3.3, C1 'no withheld text
is readable at any moment'; rebuild R3: carriers outside the groups are held per row, review.hold_carriers). The
import wrote such a row readable with its session and committed it at the session's checkpoint; only the central
sweep at the end of the import (review.hold_group_rows -> hold_carriers) held it. A session_search discovery result
(Hermes tools/session_search_tool.py) showing the withheld user message verbatim is the seed's row. The commits are
read with the oracle's watch (tests/property/cc_adapter.watch_start / watch_stop: the last version of every row each
transaction wrote). Synthetic data only."""

from __future__ import annotations

import json

import pytest

from app.brain import identity

from .. import brain_jarvis as bj
from ..property import cc_adapter
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_hold_r2_062 import readable_with, row_id
from .test_brain_later_062 import holds
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


def _discover(shown: str) -> str:
    """A session_search discovery result as Hermes writes it (json.dumps), its bookend showing a user message whole."""
    return json.dumps({"success": True, "mode": "discover", "query": "vendor contract", "detail": "adaptive",
                       "results": [{"session_id": "cm_w", "matched_role": "user", "match_message_id": 1,
                                    "snippet": ">>>vendor<<< >>>contract<<<",
                                    "bookend_start": [{"id": 1, "role": "user", "content": shown}],
                                    "messages": [{"id": 2, "role": "assistant", "content": "Noted."}]}]})


async def _later_carrier(client, fx, mark: str) -> tuple[list[dict], int]:
    """W withheld; a later backup adds a conversation outside every family whose tool row shows W whole; that backup
    is imported with the commits watched."""
    db = fx["db"]
    ids = conversation(db, "cm_w", T, [("user", secret(mark)), ("assistant", "Noted.")])
    await run(fx)
    await withhold(client, await row_id("cm_w", ids[0]))
    conversation(db, "cm_o", T + DAY, [("user", "What did we agree about the vendor?")])
    new = bj.add_row(db, "cm_o", "tool", _discover(secret(mark)), T + DAY + 5, tool_call_id="call_cm1",
                     tool_name="session_search")
    await cc_adapter.watch_start()
    try:
        await run(fx)  # the later backup: W's row is in it (its text in hand)
    finally:
        records = await cc_adapter.watch_stop()
    return records, new


async def test_f4_recon88_a_carrier_outside_every_family_is_never_committed_readable(client, fx):
    """F4:carrier_at_write_off. No transaction of the import commits the carrier readable; it ends held as a carrier
    with its evidence."""
    mark = "zqcm88"
    records, new = await _later_carrier(client, fx, mark)
    leaked = [(r["sid"], r["source_message_id"]) for r in records
              if not r["withheld"] and mark in (r.get("content") or "")]
    assert leaked == [], leaked
    [row] = await message_of("cm_o", new)
    assert row.withheld and row.content == ""
    h = (await holds(client))[row.id]
    assert h["rule"] == identity.CARRIER_HOLD and "contains" in h["relations"], h
    assert await readable_with(mark) == 0 and await bj.nowhere(mark) == []


async def test_f4_control_a_row_outside_every_family_with_no_withheld_words_is_written_readable(client, fx):
    """Control: the same later backup with a discovery result that shows another message: written readable once,
    never held."""
    db = fx["db"]
    ids = conversation(db, "cm_w", T, [("user", secret("zqcm89")), ("assistant", "Noted.")])
    await run(fx)
    await withhold(client, await row_id("cm_w", ids[0]))
    conversation(db, "cm_o", T + DAY, [("user", "What did we agree about the harbour?")])
    other = "The harbour schedule moves to the spring timetable next Monday morning."
    new = bj.add_row(db, "cm_o", "tool", _discover(other), T + DAY + 5, tool_call_id="call_cm2",
                     tool_name="session_search")
    await run(fx)
    [row] = await message_of("cm_o", new)
    assert not row.withheld and other in row.content
