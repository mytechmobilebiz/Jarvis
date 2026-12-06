"""skeptic r4 derived-copies, F-A (through the flows): a Hermes cut that ends between a base character and its
combining mark (decomposed accents, Vietnamese tone marks), between Hangul jamo, or before a halfwidth voicing mark
keeps W's beginning READABLE outside every group: at the withhold, after Settle, after a later import and on live.

Shape: conversation P holds W (the admin withholds it). Conversation C holds a longer note with W in it (a carrier,
held). An unrelated conversation O read C with session_search (Hermes's read mode cuts each message at 2,000
characters plus '…'), or got a tool_result_storage preview, or a context_compressor summary of a call with W as its
argument; its tool row holds W's beginning, cut by Hermes inside a combining sequence of W. Lines: written by
skr4dc_gen.py with the real Hermes (b1a63506) code (fixture skr4dc_split_texts.json). Controls: the same shapes with
a cut between two characters (held). Synthetic data only.

Copy into command-center/backend/tests/integration/ with the fixture; run with -p no:randomly and own databases."""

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
DATA = json.load(open(os.path.join(HERE, "skr4dc_split_texts.json"), encoding="utf-8"))
HELD = {"held", "certain"}
FILLER = "Step %03d of the export finished without a warning. "


def line(shape: str, w: str, c: int) -> dict:
    return next(r for r in DATA["lines"] if r["shape"] == shape and r["w"] == w and r["c"] == c)


def c_note(r: dict) -> str:
    """skr4dc_gen.py's note in conversation C (read2000): filler, then W, so that Hermes's cut lands r['c'] code
    points into W."""
    head = "".join(FILLER % n for n in range(200))
    return head[: 2000 - r["c"] - 1] + "\n" + r["text"] + "\nEnd of notes."


def build(fx: dict[str, str], prefix: str, r: dict) -> tuple[list[int], int]:
    db = fx["db"]
    p = conversation(db, prefix + "p", T, [("user", "What did the note say?"), ("assistant", r["text"])])
    if r["shape"] == "read2000":
        conversation(db, prefix + "c", T + DAY, [("user", "Keep these notes for me please."),
                                                 ("assistant", c_note(r))])
    o = conversation(db, prefix + "o", T + 2 * DAY, [("user", "What did we note in the other chat?"),
                                                     ("assistant", "")])
    tool = {"read2000": "session_search", "preview": "terminal"}.get(r["shape"], "send_message")
    bj.change(db, "UPDATE messages SET tool_calls = ? WHERE id = ?", json.dumps([{
        "id": "call_dc", "type": "function", "function": {"name": tool, "arguments": "{}"}}]), o[1])
    t = bj.add_row(db, prefix + "o", "tool", r["line"], T + 2 * DAY + 5, tool_call_id="call_dc", tool_name=tool)
    bj.add_row(db, prefix + "o", "assistant", "Done.", T + 2 * DAY + 6)
    return p, t


async def words_shown(sid: str, row: int, w: str) -> int:
    """How many folded characters of W's beginning the stored row shows (0 when withheld)."""
    m = (await message_of(sid, row))[-1]
    if m.withheld:
        return 0
    ww, have = identity.fflat(w), identity.fflat(m.content or "")
    return max((k for k in range(16, len(ww) + 1) if ww[:k] in have), default=0)


async def phases(client, fx, tmp_path, prefix: str, p: list[int], t: int, w: str) -> dict[str, str]:
    seen: dict[str, str] = {}
    await run(fx)
    assert await state(prefix + "o", t) == "readable"  # nothing withheld yet
    await withhold(client, (await message_of(prefix + "p", p[1]))[0].id)
    seen["withhold"] = "%s:%d" % (await state(prefix + "o", t), await words_shown(prefix + "o", t, w))
    await bj.settle(fx)
    seen["settle"] = "%s:%d" % (await state(prefix + "o", t), await words_shown(prefix + "o", t, w))
    await run(fx)
    seen["later import"] = "%s:%d" % (await state(prefix + "o", t), await words_shown(prefix + "o", t, w))
    out = tmp_path / "decisions.json"
    try:
        await imp.decisions_export(str(out))
    except Exception as exc:  # noqa: BLE001 - the export waits while holds are pending
        seen["export"] = "waits: %s" % str(exc)[:80]
        return seen
    await _fresh_production()
    live = await run(fx)
    await imp.decisions_apply(str(out), live["run_id"], actor=ADMIN[0], apply=True)
    await run(fx)
    seen["live"] = "%s:%d" % (await state(prefix + "o", t), await words_shown(prefix + "o", t, w))
    return seen


SPLIT = [("read2000", "de_nfd2", 183), ("read2000", "vi_nfd", 196), ("read2000", "ko_nfd", 202),
         ("preview", "multi_nfd", 161), ("preview", "ja_hw", 91), ("vision50", "vi_nfd", 50)]
PLAIN = [("read2000", "de_nfd2", 191), ("read2000", "de_nfc", 189), ("preview", "multi_nfd", 165)]


@pytest.mark.parametrize("shape,w,c", SPLIT)
async def test_skr4dc_a_hermes_cut_inside_a_combining_sequence_of_w_is_held_outside_every_group(
        client, tmp_path, shape, w, c):
    fx = bj.mini(tmp_path / "fx")
    r = line(shape, w, c)
    assert r["split"]
    prefix = "dc%s%s" % (shape[:2], w[:2])
    p, t = build(fx, prefix, r)
    seen = await phases(client, fx, tmp_path, prefix, p, t, r["text"])
    assert {k: v.split(":")[0] for k, v in seen.items() if k != "export"} == {
        k: "held" for k in seen if k != "export"}, seen


@pytest.mark.parametrize("shape,w,c", PLAIN)
async def test_skr4dc_control_a_hermes_cut_between_two_characters_of_w_is_held(client, tmp_path, shape, w, c):
    fx = bj.mini(tmp_path / "fx")
    r = line(shape, w, c)
    assert not r["split"]
    prefix = "dk%s%s" % (shape[:2], w[:2])
    p, t = build(fx, prefix, r)
    await run(fx)
    await withhold(client, (await message_of(prefix + "p", p[1]))[0].id)
    assert await state(prefix + "o", t) == "held"
    mid = (await message_of(prefix + "o", t))[0].id
    h = (await holds(client))[mid]
    assert h["rule"] == identity.CARRIER_HOLD and identity.CUT in h["relations"], h
