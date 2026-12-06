"""Fix round 4, step F4 (round-4 arm, fresh seed 13781, h0; RECON-90): the withheld text a decision has in hand
(importer.Processor._w_text) taken from a certain member's row that JARVIS rewrote in place. Hermes's compressor
summarises an old tool result in place (agent/context_compressor.py _prune_old_tool_results ->
_summarize_tool_result, written back like rewrite_pruned_rows: the row keeps its id, role, tool_call_id and time; an
archived twin keeps the original). A 'same tool call' member (a continuation's copy of the withheld tool result) then
holds the prune line '[tool] k=v (N chars result)', not the withheld words; taking it as the withheld text compared
every row of the later backup with the prune line, and a row repeating the withheld words verbatim showed 'none' (the
one-click release). Plan 4.6 / 5.5 / owner Q6: the withheld text is W's own row, or a certain member's row that holds
the very words; else 'the withheld text is not in this backup', never 'none' (O5, D-61). Synthetic data only."""

from __future__ import annotations

import json

import pytest

from ..property import cc_adapter as cc
from .test_brain_contract_062 import client, world  # noqa: F401 - fixtures

pytestmark = pytest.mark.usefixtures("clean_db")

W = ("<persisted-output>\nThis tool result was too large (220,775 characters, 215.6 KB).\nFull output saved to: "
     "/home/jarvis/.hermes/cache/spillover/call_zqmr90.txt\nThe vendor contract zqmr90 with Northwind is worth "
     "forty thousand dollars a year and renews every March unless cancelled in writing.\n</persisted-output>")


def _call_args(w, sid: str, call: str) -> None:
    """The member's call names its arguments (the generic prune line shows them)."""
    def run(c):
        c.execute("UPDATE messages SET tool_calls = ? WHERE session_id = ? AND tool_calls LIKE ?",
                  (json.dumps([{"id": call, "type": "function", "function": {
                      "name": "web_extract", "arguments": json.dumps({"urls": ["https://example.invalid/90"]})}}]),
                   sid, "%" + call + "%"))
    w.sim.write(run)


async def _scenario(w, *, summarize: bool):
    p = w.session("cli")
    w.add(p, "user", "Please pull the vendor contract page.")
    w.add(p, "assistant", "", call="call_zqmr90")
    tool = w.add(p, "tool", W, call="call_zqmr90")
    w.add(p, "assistant", "Fetched; the contract terms are in.")
    w.add(p, "user", "Thanks, that is all.")
    child = w.sim.rotate(p, 4, 1)  # the continuation copies the call and its result ('same tool call')
    _call_args(w, child, "call_zqmr90")
    d = w.snap("d")
    await w.imp(d)
    await w.withhold(p, tool)
    w.settle(d)
    await w.review_all()
    w.sim.delete_session(p)  # W's own row leaves JARVIS: the continuation's copy is the member left
    c = w.sim.con()
    try:
        [copy] = [r["id"] for r in c.execute("SELECT id FROM messages WHERE session_id = ? AND role = 'tool' AND "
                                             "content = ?", (child, W))]
    finally:
        c.close()
    [member] = [s for s in await cc.stones() if s.get("source_session_id") == child
                and str(s.get("source_row_id")) == str(copy)]
    assert member.get("via") == "same tool call" and not member.get("message_uid"), member
    if summarize:
        assert w.sim.summarize(child, copy)
    again = w.add(child, "user", W)  # the withheld words verbatim, in the withheld conversation group
    x = w.snap("x")
    await w.imp(x)
    return child, copy, again


async def test_f4_recon90_a_member_jarvis_summarised_in_place_is_not_the_withheld_text(world):
    """F4:member_rewrite_off. The member now holds the prune line: W is not in hand; the row with W's words is held,
    never 'none'."""
    w = world(uids="legacy", uid_trigger=False)
    child, copy, again = await _scenario(w, summarize=True)
    assert await w.status(child, again) in ("held", "certain")
    if await w.status(child, again) == "held":
        rel = await w.relations(child, again)
        assert "none" not in rel, rel
    assert await w.readable_with("zqmr90 with Northwind") == []


async def test_f4_control_an_untouched_member_is_the_withheld_text(world):
    """Control: the member's copy untouched: it is W's text in hand and the row with W's words says 'identical'."""
    w = world(uids="legacy", uid_trigger=False)
    child, copy, again = await _scenario(w, summarize=False)
    assert await w.status(child, again) == "held"
    rel = await w.relations(child, again)
    assert "identical" in rel, rel
