"""skeptic r4 derived-copies, F-C (through the flows): Hermes's own redaction inside a copy of W hides the copy.

W carries a credential-looking span (a GitHub token, 'OPENAI_API_KEY=...', 'PASSWORD=...'). The Command Center
stores W cleaned ('[REDACTED:<kind>]') and compares cleaned texts. Hermes masks the same span its own way before it
writes a copy: redact_terminal_output ('ghp_ab...6789'), the compaction handoff's _redact_compaction_text
('OPENAI_API_KEY=***', 'PASSWORD=***'). The copy then differs from W in that span only: no 'identical' or
'contains'; the head before the mask is no cut (no cut mark, or its last 8 characters are not W's); the rest is a
middle piece. Every other word of W stays readable in the copy. Lines: the real Hermes (b1a63506) functions, via
skr4dc_gen2.py (fixture skr4dc_elide_redact_texts.json). Synthetic data only.
(1) Outside every group: P's agent saved the note to a file; an unrelated conversation O ran `cat notes.txt` (the
terminal result Hermes redacts): O's tool row is READABLE after the withhold and after later imports.
(2) In W's group: P2's compaction handoff quotes W with Hermes's mask: held with its conversation, evidence 'none'.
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
DATA = json.load(open(os.path.join(HERE, "skr4dc_elide_redact_texts.json"), encoding="utf-8"))


def line(shape: str, w: str) -> dict:
    return next(r for r in DATA["lines"] if r["shape"] == shape and r["w"] == w)


async def words_of_w(sid: str, n: int, w: str) -> list[str]:
    """W's words (fwords) the stored row shows, when it is readable."""
    m = (await message_of(sid, n))[-1]
    if m.withheld:
        return []
    have = " %s " % identity.fwords(m.content or "")
    return [x for x in identity.fwords(w).split() if " %s " % x in have]


async def test_skr4dc_a_terminal_cat_of_ws_note_redacted_by_hermes_is_held_outside_every_group(client, tmp_path):
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    r = line("terminal_output", "gh_token")
    p = conversation(db, "rp", T, [("user", r["text"]), ("assistant", "Saved it to notes.txt.")])
    o = conversation(db, "ro", T + 2 * DAY, [("user", "Show me notes.txt."), ("assistant", "")])
    bj.change(db, "UPDATE messages SET tool_calls = ? WHERE id = ?", json.dumps([{
        "id": "call_cat", "type": "function",
        "function": {"name": "terminal", "arguments": json.dumps({"command": "cat notes.txt"})}}]), o[1])
    t = bj.add_row(db, "ro", "tool", r["line"], T + 2 * DAY + 5, tool_call_id="call_cat", tool_name="terminal")
    await run(fx)
    assert await state("ro", t) == "readable"
    await withhold(client, (await message_of("rp", p[0]))[0].id)
    seen = {"withhold": (await state("ro", t), await words_of_w("ro", t, r["text"]))}
    await run(fx)
    seen["later import"] = (await state("ro", t), await words_of_w("ro", t, r["text"]))
    assert not [k for k, v in seen.items() if v[0] == "readable"], seen


@pytest.mark.parametrize("w", ["env_key", "pw_assign", "gh_token"])
async def test_skr4dc_a_groups_handoff_quoting_w_with_hermes_redaction_never_says_none(client, tmp_path, w):
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    r = line("handoff_verbatim_redacted", w)
    handoff = "[CONTEXT COMPACTION — REFERENCE ONLY] Earlier turns were compacted into the summary below." + r["line"]
    p = conversation(db, "hp", T, [("user", r["text"]), ("assistant", "Noted.")], end_reason="compression")
    p2 = conversation(db, "hp2", T + 100, [("user", handoff), ("assistant", "Continuing.")], parent="hp")
    await run(fx)
    await withhold(client, (await message_of("hp", p[0]))[0].id)
    m = (await message_of("hp2", p2[0]))[-1]
    h = (await holds(client))[m.id]
    assert h["relations"] != [identity.NO_RELATION], (h["rule"], h["relations"], h["form"])
