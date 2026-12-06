"""skeptic r4 derived-copies, F-B (through the flows): a Hermes compaction handoff that carries W only through
Hermes's elision marker (agent/compression_marker.elide) shows W's beginning while the Command Center finds no
relation.

W: a long user message (4,500 characters, a pasted note) in conversation P, withheld by the admin. Hermes compacted
P: its continuation P2 starts with the handoff Hermes writes (real code, skr4dc_gen3.py: the historical task snapshot
repr(W) elided at 1,400 and the verbatim user section elided at 4,000; W's first 3,912 folded characters are shown).
(1) In W's group: P2's handoff row is held with its conversation but its evidence says 'none' (no relation): wrong
evidence for a row that shows 3,912 characters of W (typed word still needed: summary form).
(2) Outside every group: the user pasted the same note into conversation O (held as a carrier: identical) and Hermes
compacted O too: O2's handoff row shows W's first 3,912 characters and is READABLE at the withhold and after Settle.
Synthetic data only. Copy into tests/integration/ with skr4dc_elide_texts.json."""

from __future__ import annotations

import json
import os

import pytest

from app.brain import identity
from app.brain import importer as imp

from .. import brain_jarvis as bj
from ..conftest import ADMIN
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import holds, state
from .test_brain_withhold_identity import DAY, T, _fresh_production, conversation, message_of, run, withhold

pytestmark = pytest.mark.usefixtures("clean_db")

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "skr4dc_elide_texts.json"), encoding="utf-8"))
R = next(r for r in DATA["lines"] if r["shape"] == "summary" and r["w"] == "w4500")


async def shown(sid: str, n: int) -> int:
    m = (await message_of(sid, n))[-1]
    if m.withheld:
        return 0
    ww, have = identity.fflat(R["text"]), identity.fflat(m.content or "")
    return max((k for k in range(16, len(ww) + 1, 8) if ww[:k] in have), default=0)


def build(db: str) -> tuple[list[int], list[int], list[int], list[int]]:
    p = conversation(db, "ep", T, [("user", R["text"]), ("assistant", "Noted.")], end_reason="compression")
    p2 = conversation(db, "ep2", T + 100, [("user", R["line"]), ("assistant", "Continuing from the summary.")],
                      parent="ep")
    o = conversation(db, "eo", T + DAY, [("user", R["text"]), ("assistant", "Noted.")], end_reason="compression")
    o2 = conversation(db, "eo2", T + DAY + 100, [("user", R["line"]), ("assistant", "Continuing.")], parent="eo")
    return p, p2, o, o2


async def test_skr4dc_a_groups_handoff_showing_ws_beginning_through_hermes_elision_never_says_none(client, tmp_path):
    fx = bj.mini(tmp_path / "fx")
    p, p2, o, o2 = build(fx["db"])
    await run(fx)
    await withhold(client, (await message_of("ep", p[0]))[0].id)
    m = (await message_of("ep2", p2[0]))[-1]
    h = (await holds(client))[m.id]
    assert h["rule"] == identity.GROUP_HOLD
    assert h["relations"] != [identity.NO_RELATION], (h["relations"], "W's folded characters in the row:", 3912)


async def test_skr4dc_a_handoff_outside_every_group_showing_ws_beginning_through_hermes_elision_is_held(
        client, tmp_path):
    fx = bj.mini(tmp_path / "fx")
    p, p2, o, o2 = build(fx["db"])
    seen = {}
    await run(fx)
    assert await state("eo2", o2[0]) == "readable"
    await withhold(client, (await message_of("ep", p[0]))[0].id)
    assert await state("eo", o[0]) == "held"  # O's pasted copy: a carrier (identical)
    seen["withhold"] = "%s:%d" % (await state("eo2", o2[0]), await shown("eo2", o2[0]))
    await bj.settle(fx)
    seen["settle"] = "%s:%d" % (await state("eo2", o2[0]), await shown("eo2", o2[0]))
    await run(fx)
    seen["later import"] = "%s:%d" % (await state("eo2", o2[0]), await shown("eo2", o2[0]))
    out = tmp_path / "decisions.json"
    try:
        await imp.decisions_export(str(out))
    except Exception as exc:  # noqa: BLE001
        seen["export"] = "waits: %s" % str(exc)[:80]
    else:
        await _fresh_production()
        live = await run(fx)
        await imp.decisions_apply(str(out), live["run_id"], actor=ADMIN[0], apply=True)
        seen["live applied"] = "%s:%d" % (await state("eo2", o2[0]), await shown("eo2", o2[0]))
        await run(fx)
        seen["live"] = "%s:%d" % (await state("eo2", o2[0]), await shown("eo2", o2[0]))
    assert not [k for k, v in seen.items() if v.startswith("readable")], seen


async def test_skr4dc_the_same_handoff_outside_every_group_stays_readable_while_the_carrier_hold_waits_for_review(
        client, tmp_path):
    """The same shape without Settle's keep: the admin has not yet reviewed O's carrier hold; later imports come in."""
    fx = bj.mini(tmp_path / "fx")
    p, p2, o, o2 = build(fx["db"])
    await run(fx)
    await withhold(client, (await message_of("ep", p[0]))[0].id)
    seen = {}
    for k in ("withhold", "later import 1", "later import 2"):
        if k != "withhold":
            await run(fx)
        seen[k] = "%s:%d" % (await state("eo2", o2[0]), await shown("eo2", o2[0]))
    assert not [k for k, v in seen.items() if v.startswith("readable")], seen
