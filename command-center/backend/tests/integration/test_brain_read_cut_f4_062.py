"""Fix round 4, step F4 (round-4 arm, fresh seed 13629, both live-history arms; RECON-87, open owner point): a
session_search read (Hermes tools/session_search_tool.py, mode 'read') whose full result carries the withheld words
only past the 4,000 characters the Command Center stores of a tool result (importer.clean_message: TOOL_OUT; the
stored text ends with the cut note, the full text stays in the JARVIS backup). The carrier scan
(review.hold_carriers) compares the stored text, which holds none of the withheld words, so the row stays readable;
the oracle's B2 judges the full backup row (D-54 kept B2 on the full row) and reports it. Synthetic data only."""

from __future__ import annotations

import json

import pytest

from .. import brain_jarvis as bj
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_hold_r2_062 import readable_with, row_id
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, secret, withhold

pytestmark = pytest.mark.usefixtures("clean_db")


@pytest.fixture
def fx(tmp_path) -> dict[str, str]:
    return bj.mini(tmp_path / "fx")


def _read_result(shown: list[str]) -> str:
    """A session_search read result as Hermes writes it (json.dumps of the shaped messages)."""
    return json.dumps({"success": True, "mode": "read", "session_id": "rc_w", "message_count": len(shown),
                       "truncated": False,
                       "messages": [{"id": i + 1, "role": "assistant", "content": t} for i, t in enumerate(shown)]})


@pytest.mark.xfail(strict=True, reason="RECON-87 (open owner point): the carrier scan reads the stored 4,000-character "
                                       "cut of a tool result; withheld words only past the cut leave the row readable")
async def test_f4_recon87_a_session_search_read_carrying_w_past_the_stored_cut_is_held(client, fx):
    """W withheld in rc_w; a later backup adds, in another conversation, a session_search read of rc_w whose shown
    messages put W's words past character 4,000. Fail-closed reading: the row is held (its full text carries W)."""
    mark = "zqrc87"
    db = fx["db"]
    ids = conversation(db, "rc_w", T, [("user", secret(mark)), ("assistant", "Noted.")])
    conversation(db, "rc_r", T, [("user", "What did we say about the harbour schedule?")])
    await run(fx)
    await withhold(client, await row_id("rc_w", ids[0]))
    filler = ["Tide tables for the week, row %02d: high water at the usual hour, nothing unusual in it." % n
              for n in range(60)]
    body = _read_result(filler + [secret(mark)])
    assert body.find(mark) > 4_200
    new = bj.add_row(db, "rc_r", "tool", body, T + DAY, tool_call_id="call_rc1", tool_name="session_search")
    await run(fx)  # the later backup
    [row] = await message_of("rc_r", new)
    assert await readable_with(mark) == 0 and await bj.nowhere(mark) == []  # the stored text holds none of W
    assert row.withheld, (row.withheld, len(row.content or ""))


async def test_f4_control_a_session_search_read_carrying_w_before_the_cut_is_held(client, fx):
    """Control: the same read with W's words inside the stored 4,000 characters is held (a carrier, plan 4.3)."""
    mark = "zqrc88"
    db = fx["db"]
    ids = conversation(db, "rc_w", T, [("user", secret(mark)), ("assistant", "Noted.")])
    conversation(db, "rc_r", T, [("user", "What did we say about the harbour schedule?")])
    await run(fx)
    await withhold(client, await row_id("rc_w", ids[0]))
    body = _read_result(["Tide tables for the week: nothing unusual in it.", secret(mark)])
    new = bj.add_row(db, "rc_r", "tool", body, T + DAY, tool_call_id="call_rc2", tool_name="session_search")
    await run(fx)
    [row] = await message_of("rc_r", new)
    assert row.withheld and row.content == "", (row.withheld, row.content)
    assert await readable_with(mark) == 0
