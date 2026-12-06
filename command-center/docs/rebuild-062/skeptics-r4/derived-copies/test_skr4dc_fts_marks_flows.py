"""skeptic r4 derived-copies, F-F (through the flows): a session_search result in an unrelated conversation O shows a
withheld W whole (W has its own '>>> ... <<<', a REPL prompt) and is READABLE at the withhold and after a later import;
in W's own conversation the same result is held with evidence 'none'.

Lines: the real Hermes (b1a63506) session_search via skr4dc_gen4.py (fixture skr4dc_marks_texts.json; the hit is a
compaction-style summary in conversation C quoting W after its 4,000th character, so the FTS5 snippet is the result's
only copy of W). Control: the same W without its own marks is held. Synthetic data only.
Copy into tests/integration/ with the fixture."""

from __future__ import annotations

import json
import os

import pytest

from app.brain import identity

from .. import brain_jarvis as bj
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import holds, state
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, withhold

pytestmark = pytest.mark.usefixtures("clean_db")

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "skr4dc_marks_texts.json"), encoding="utf-8"))


def line(w: str, shape: str) -> dict:
    return next(r for r in DATA["lines"] if r["w"] == w and r["shape"] == shape)


def search_row(db: str, sid: str, ts: float, q: str, result: str) -> int:
    conversation(db, sid, ts, [("user", "Did we talk about the %s?" % q), ("assistant", "")])
    rows = bj.add_row(db, sid, "tool", result, ts + 5, tool_call_id="call_s", tool_name="session_search")
    bj.change(db, "UPDATE messages SET tool_calls = ? WHERE session_id = ? AND role = 'assistant'", json.dumps([{
        "id": "call_s", "type": "function",
        "function": {"name": "session_search", "arguments": json.dumps({"query": q})}}]), sid)
    return rows


@pytest.mark.parametrize("w", ["repl", "control_repl"])
async def test_skr4dc_a_session_search_snippet_showing_w_whole_in_an_unrelated_conversation_is_held(client, tmp_path, w):
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    r = line(w, "fts:archive pin")
    p = conversation(db, "mp", T, [("user", "Where is the spare key?"), ("assistant", r["text"])])
    t = search_row(db, "mo", T + 2 * DAY, "archive pin", r["line"])
    await run(fx)
    assert await state("mo", t) == "readable"
    await withhold(client, (await message_of("mp", p[1]))[0].id)
    seen = {"withhold": await state("mo", t)}
    await run(fx)
    seen["later import"] = await state("mo", t)
    assert not [k for k, v in seen.items() if v == "readable"], seen


async def test_skr4dc_the_same_snippet_in_ws_own_conversation_never_says_none(client, tmp_path):
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    r = line("repl", "fts:archive pin")
    p = conversation(db, "mp", T, [("user", "Where is the spare key?"), ("assistant", r["text"]),
                                   ("user", "Did we talk about the archive pin?"), ("assistant", "")])
    bj.change(db, "UPDATE messages SET tool_calls = ? WHERE id = ?", json.dumps([{
        "id": "call_s", "type": "function",
        "function": {"name": "session_search", "arguments": json.dumps({"query": "archive pin"})}}]), p[3])
    t = bj.add_row(db, "mp", "tool", r["line"], T + 10, tool_call_id="call_s", tool_name="session_search")
    await run(fx)
    await withhold(client, (await message_of("mp", p[1]))[0].id)
    m = (await message_of("mp", t))[-1]
    h = (await holds(client))[m.id]
    assert h["relations"] != [identity.NO_RELATION], (h["rule"], h["relations"], h["form"])
