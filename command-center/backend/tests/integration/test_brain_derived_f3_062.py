"""0.6.2 option C fix round 4, step F3 (derived copies), through the flows: round-3 derived F1 (MEDIUM-HIGH) and F2
(LOW), on the session_search results the vendored Hermes itself writes (f3_hermes_search_texts.json, regenerated and
compared by tests/property/test_hermes_search_f3.py).

F1: conversation P holds W; conversation C holds a long summary quoting W after its 4,000th character; an unrelated
conversation O searched for it with session_search, and its tool row holds the result: the hit message cut at 4,000
characters plus '…' (no W) and the snippet, the result's only copy of W's beginning, with '>>>'/'<<<' around the
search terms (FTS5) or cut without a mark (the substring route's 120-character window). O's tool row must be held
outside every group at the withhold, after Settle, after a later import and on live (round 3: readable everywhere).
F2: an ordinary nested session_search read of unrelated conversations stays readable (never capped and held).
Synthetic data only; these tests show the listed shapes on these inputs, not that no leak remains."""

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
DATA = json.load(open(os.path.join(HERE, "f3_hermes_search_texts.json"), encoding="utf-8"))
HELD = {"held", "certain"}


def masked(snippet: str | None) -> str:
    return identity.fflat((snippet or "").replace(">>>", "").replace("<<<", ""))


def f1_line(variant: str, route: str, *, cut_only: bool = False) -> dict:
    """The first search of this variant whose result holds W's beginning only in its snippet (cut_only: and never W
    whole)."""
    for r in DATA["lines"]:
        w = identity.fflat(r["text"])
        if (r["kind"] == "w" and r["w"] == variant and r["route"] == route and not r["w_in_messages"]
                and any(w[:16] in masked(s) for s in r["snippets"])
                and not (cut_only and any(w in masked(s) for s in r["snippets"]))):
            return r
    raise AssertionError((variant, route))


def summary_quoting(w: str) -> str:
    """hermes_search_gen.summary_quoting: the hit message whose 4,000-character cut ends before W."""
    head = "[CONTEXT COMPACTION] Summary of earlier turns:\n" + "".join(
        "Step %03d of the export finished without a warning. " % n for n in range(90))
    return head + "\n## The user's words, verbatim\n" + w + "\nEnd of summary."


def build(fx: dict[str, str], prefix: str, r: dict) -> tuple[list[int], int]:
    db = fx["db"]
    p = conversation(db, prefix + "p", T, [("user", "Where is the spare key?"), ("assistant", r["text"])])
    conversation(db, prefix + "c", T + DAY, [("user", summary_quoting(r["text"])), ("assistant", "Noted.")])
    o = conversation(db, prefix + "o", T + 2 * DAY, [("user", "What did I note about it in another chat?"),
                                                     ("assistant", "")])
    bj.change(db, "UPDATE messages SET tool_calls = ? WHERE id = ?", json.dumps([{
        "id": "call_f3", "type": "function",
        "function": {"name": "session_search", "arguments": json.dumps({"query": r["query"]})}}]), o[1])
    t = bj.add_row(db, prefix + "o", "tool", r["line"], T + 2 * DAY + 5, tool_call_id="call_f3",
                   tool_name="session_search")
    bj.add_row(db, prefix + "o", "assistant", "Found it in an older chat.", T + 2 * DAY + 6)
    return p, t


async def phases(client, fx: dict[str, str], tmp_path, prefix: str, p: list[int], t: int) -> dict[str, str]:
    """The tool row's state at the withhold, after Settle, after a later import and on live (decisions export, a fresh
    installation, its import of the same backup, the file applied, the next import)."""
    seen: dict[str, str] = {}
    await run(fx)
    assert await state(prefix + "o", t) == "readable"  # nothing withheld yet
    await withhold(client, (await message_of(prefix + "p", p[1]))[0].id)
    seen["withhold"] = await state(prefix + "o", t)
    await bj.settle(fx)
    seen["settle"] = await state(prefix + "o", t)
    await run(fx)
    seen["later import"] = await state(prefix + "o", t)
    out = tmp_path / "decisions.json"
    try:
        await imp.decisions_export(str(out))
    except Exception as exc:  # noqa: BLE001 - the export waits while holds are pending: keep them, as an admin does
        seen["export"] = "waits: %s" % str(exc)[:80]
        return seen
    await _fresh_production()
    live = await run(fx)
    await imp.decisions_apply(str(out), live["run_id"], actor=ADMIN[0], apply=True)
    await run(fx)
    seen["live"] = await state(prefix + "o", t)
    return seen


@pytest.mark.parametrize("variant", ["apostrophe", "umlaut", "line_breaks", "long"])
async def test_f3_f1_session_search_snippet_of_w_with_highlight_marks_is_held_outside_every_group(client, tmp_path,
                                                                                               variant):
    """F1 (skeptic's integration test, line 106): the FTS5 snippet with highlight marks, the result's only copy of
    W's beginning, is held (on its own, a carrier) at the withhold, after Settle, after a later import and on live."""
    fx = bj.mini(tmp_path / "fx")
    r = f1_line(variant, "fts")
    p, t = build(fx, "f3" + variant[:2], r)
    seen = await phases(client, fx, tmp_path, "f3" + variant[:2], p, t)
    assert set(v for k, v in seen.items() if k != "export") <= HELD, seen
    assert "live" in seen, seen


async def test_f3_f1_the_held_snippet_shows_its_relation_and_needs_the_typed_word(client, tmp_path):
    """The hold of the snippet row is a carrier hold whose evidence names the relation (never 'none'): released only
    per row with the typed word."""
    fx = bj.mini(tmp_path / "fx")
    r = f1_line("long", "fts")
    p, t = build(fx, "f3e", r)
    await run(fx)
    await withhold(client, (await message_of("f3ep", p[1]))[0].id)
    mid = (await message_of("f3eo", t))[0].id
    h = (await holds(client))[mid]
    assert h["rule"] == identity.CARRIER_HOLD and h["confirm_required"] and not h["one_click"], h
    assert set(h["relations"]) & {identity.CUT, identity.CONTAINS}, h
    assert (await client.post("/api/brain/holds/%d/release" % mid)).status_code in (400, 422)


@pytest.mark.parametrize("variant", ["apostrophe", "umlaut", "long"])
async def test_f3_f1_a_snippet_window_of_ws_beginning_is_held_outside_every_group(client, tmp_path, variant):
    """F1, the substring route: the 120-character window cut without a mark, holding W's beginning (W itself does not
    fit), is held at the withhold and after the next import."""
    fx = bj.mini(tmp_path / "fx")
    r = f1_line(variant, "like", cut_only=True)
    w = identity.fflat(r["text"])
    assert not any(w in masked(s) for s in r["snippets"])  # only W's beginning, cut
    p, t = build(fx, "f3w" + variant[:2], r)
    await run(fx)
    await withhold(client, (await message_of("f3w%sp" % variant[:2], p[1]))[0].id)
    assert await state("f3w%so" % variant[:2], t) == "held"
    await run(fx)
    assert await state("f3w%so" % variant[:2], t) == "held"


@pytest.mark.parametrize("shape", ["nest:U:5:o4", "nest:U2:5:o4", "nest:U:6:o5", "nest:U2:6:o5"])
async def test_f3_f2_an_unrelated_nested_session_search_read_stays_readable(client, tmp_path, shape):
    """F2 (skeptic's integration test, line 142): a session_search read five or six levels deep of unrelated
    conversations, in a conversation with no link to the withheld one, stays readable at the withhold, after Settle
    and after a later import (it decodes within the caps; it is not held as not_checked)."""
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    line = next(r["line"] for r in DATA["nests"] if r["shape"] == shape)
    w = DATA["ws"]["long"]
    p = conversation(db, "f3np", T, [("user", "Where is the spare key?"), ("assistant", w)])
    conversation(db, "f3no", T + 3 * DAY, [("user", "What did we say in the earlier chat?")])
    t = bj.add_row(db, "f3no", "tool", line, T + 3 * DAY + 5, tool_call_id="call_n", tool_name="session_search")
    seen = {}
    await run(fx)
    await withhold(client, (await message_of("f3np", p[1]))[0].id)
    seen["withhold"] = await state("f3no", t)
    await bj.settle(fx)
    seen["settle"] = await state("f3no", t)
    await run(fx)
    seen["later import"] = await state("f3no", t)
    assert set(seen.values()) == {"readable"}, seen


PREVIEWS = json.load(open(os.path.join(HERE, "f3_hermes_preview_texts.json"), encoding="utf-8"))


@pytest.mark.parametrize("shape", ["line:persisted:WN", "line:inline:WN"])
async def test_f3_m1_cut_per_line_a_preview_holding_ws_first_line_then_other_lines_is_held(client, tmp_path, shape):
    """cut_per_line_off (round-3 survivor), through the flows: an unrelated conversation's terminal tool row holding
    the preview tool_result_storage wrote of a result with only W's first line and then a directory listing is held at
    the withhold and after the next import."""
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    r = next(x for x in PREVIEWS["lines"] if x["shape"] == shape)
    p = conversation(db, "f3lp", T, [("user", "Where is the spare key for the garden shed?"), ("assistant", r["text"])])
    conversation(db, "f3lo", T + 2 * DAY, [("user", "Show me the first line of notes.txt and the folders.")])
    t = bj.add_row(db, "f3lo", "tool", r["line"], T + 2 * DAY + 5, tool_call_id="call_l", tool_name="terminal")
    await run(fx)
    assert await state("f3lo", t) == "readable"
    await withhold(client, (await message_of("f3lp", p[1]))[0].id)
    assert await state("f3lo", t) == "held"
    await run(fx)
    assert await state("f3lo", t) == "held"
