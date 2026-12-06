"""skeptic r4 derived-copies, F-E (the Command Center's own stored cut): a stored text cut INSIDE W keeps W's
beginning readable, unrelated.

importer.clean_message stores a tool result cut to 4,000 characters (mapping.cut: at a space near the limit, plus
'\\n[… cut: the full text is in the JARVIS backup]'), a user/assistant row at 50,000, a tool call's arguments at 500.
When the cut lands inside W, the stored text ends with W's beginning, then '\\n[…'. The '…' is a cut mark, but the
'[' the note puts before it is the last character of the text in front of the mark, so identity._suffix_prefix finds
no beginning of W (the oracle's too; RECON-87 records only the shape where W lies wholly past the cut and nothing of
it is stored). The carrier scan compares the stored text: the row stays readable with W's beginning.
(1) an unrelated conversation's terminal result (4,500 characters, a log with W in it from character 3,800);
(2) an unrelated conversation's tool call whose arguments hold a long W (stored cut at 500).
Control: the same terminal result with W before the cut (held). Copy into tests/integration/. Synthetic data only."""

from __future__ import annotations

import json

import pytest

from app.brain import identity

from .. import brain_jarvis as bj
from .test_brain_api import client  # noqa: F401 - client is a fixture
from .test_brain_later_062 import state
from .test_brain_withhold_identity import DAY, T, conversation, message_of, run, withhold

pytestmark = pytest.mark.usefixtures("clean_db")

W = ("Der Schlüssel für das Gartenhaus liegt unter dem dritten Blumentopf links hinter der Garage, sag es bitte "
     "niemandem, auch nicht Jürgen oder Björn, bis die Prüfung im Frühjahr vorbei ist.")
LONG_W = " ".join([W] * 2 + ["Und die Kombination für den Tresor im Keller lautet Möwe fünf fünf eins zwei."] * 4)


async def shown(sid: str, n: int, w: str, field: str = "content") -> int:
    m = (await message_of(sid, n))[-1]
    if m.withheld:
        return 0
    have = identity.fflat(m.content if field == "content" else json.dumps(m.tool_calls, ensure_ascii=False))
    ww = identity.fflat(w)
    return max((k for k in range(16, len(ww) + 1) if ww[:k] in have), default=0)


@pytest.mark.parametrize("start,expect_cut", [(3800, True), (3600, False)])
async def test_skr4dc_a_tool_result_stored_cut_inside_w_is_held(client, tmp_path, start, expect_cut):
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    log = ("Step %03d of the export finished. " * 200)[:start] + W + " Ende der Ausgabe." * 40
    p = conversation(db, "sp", T, [("user", W), ("assistant", "Noted.")])
    o = conversation(db, "so", T + DAY, [("user", "Show me the export log."), ("assistant", "")])
    bj.change(db, "UPDATE messages SET tool_calls = ? WHERE id = ?", json.dumps([{
        "id": "call_log", "type": "function",
        "function": {"name": "terminal", "arguments": json.dumps({"command": "cat export.log"})}}]), o[1])
    t = bj.add_row(db, "so", "tool", log, T + DAY + 5, tool_call_id="call_log", tool_name="terminal")
    await run(fx)
    stored = (await message_of("so", t))[-1].content
    assert len(stored) <= 4000 and (identity.fflat(W) not in identity.fflat(stored)) is expect_cut
    await withhold(client, (await message_of("sp", p[0]))[0].id)
    seen = {"withhold": "%s:%d" % (await state("so", t), await shown("so", t, W))}
    await run(fx)
    seen["later import"] = "%s:%d" % (await state("so", t), await shown("so", t, W))
    assert all(v.startswith("held") for v in seen.values()), seen


async def test_skr4dc_a_tool_calls_arguments_stored_cut_inside_w_are_held(client, tmp_path):
    fx = bj.mini(tmp_path / "fx")
    db = fx["db"]
    p = conversation(db, "ap", T, [("user", LONG_W), ("assistant", "Noted.")])
    o = conversation(db, "ao", T + DAY, [("user", "Send my note to Anna on Telegram."), ("assistant", "")])
    bj.change(db, "UPDATE messages SET tool_calls = ? WHERE id = ?", json.dumps([{
        "id": "call_send", "type": "function",
        "function": {"name": "send_message", "arguments": json.dumps({"target": "telegram:anna", "message": LONG_W},
                                                                     ensure_ascii=False)}}]), o[1])
    bj.add_row(db, "ao", "tool", json.dumps({"success": True}), T + DAY + 5, tool_call_id="call_send",
               tool_name="send_message")
    await run(fx)
    await withhold(client, (await message_of("ap", p[0]))[0].id)
    seen = {"withhold": "%s:%d" % (await state("ao", o[1]), await shown("ao", o[1], LONG_W, "calls"))}
    await run(fx)
    seen["later import"] = "%s:%d" % (await state("ao", o[1]), await shown("ao", o[1], LONG_W, "calls"))
    assert all(v.startswith("held") for v in seen.values()), seen
