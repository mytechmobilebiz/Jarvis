"""The round-4 simulator's ground truth for a message Hermes shows cut in a session_search result (fix round 4, step
F4, D-64; fresh seed 13544): Hermes's _shape_message keeps a message's first characters and '…'. A logical message the
row holds as written is carried where it sits (16 of its characters in the part shown); a summary row is carried as a
piece whose parents are what the part shown holds, plus every parent it does not hold as written (fail-closed). Self-
tests on crafted logical messages (no Hermes, no database): the 13544 shape is no carrier of W; a quote of W in the part
shown, one crossing the cut with 16 characters shown, a parent transformed in the summary, a message the row does not
hold as written but shows 16 characters of, and a part shown that is not a beginning stay carriers. Each guard has a
mutant in docs/rebuild-062/progress/F4-mutation/f4mut.py that these tests kill. Synthetic text only."""

from __future__ import annotations

from . import hermes_sim as hs

W = "Please ring Zebulon about the orchard lease renewal when you have a moment."
FILLER = "Keep the backup schedule as it is for now and revisit it when you have a moment. " * 3
CUT = 400


def _summary(tmp_path, *, quote_at: int | None, transformed: bool = False):
    """W (a user message); S, a summary row quoting W verbatim at character quote_at (None: S paraphrases W, its
    words not written), with an early sentence sharing 24 characters with W (' when you have a moment.')."""
    sim = hs.Sim(str(tmp_path / "sim"), 1, uids="modern")
    w = sim.lm("user", W)
    head = "[CONTEXT COMPACTION] Earlier turns were compacted. " + FILLER
    if transformed:
        text = head + "The user asked about a lease (paraphrased). " + "x" * 900
    else:
        pad = "y" * max(0, quote_at - len(head) - 2)
        text = head + pad + "> " + W + "\n" + "z" * 300
    s = sim.lm("assistant", text, parents=[w], kind="summary")
    return sim, w, s, text, hs.Tag(s, frozenset({s, w}))


def _shown(text: str, cut: int = CUT) -> str:
    return text[:cut] + "…"


def _carries_w(sim: hs.Sim, out: set[int], w: int) -> bool:
    return sim.leaks(hs.Tag(0, frozenset(out)), {w})


def test_f4_d64_a_quote_hermes_cut_away_is_no_carrier(tmp_path):
    """13544: W quoted after Hermes's cut; the part shown repeats 24 characters of W in another sentence."""
    sim, w, s, text, tag = _summary(tmp_path, quote_at=CUT + 200)
    assert hs.carried_piece(W, _shown(text)) and text.find(W) > CUT
    out = sim._cut_carries(tag, text, _shown(text))
    assert out and not _carries_w(sim, out, w), out


def test_f4_d64_a_quote_in_the_part_shown_is_carried(tmp_path):
    """F4:sim_cut_placed_never: W quoted wholly before the cut: the result carries W."""
    sim, w, s, text, tag = _summary(tmp_path, quote_at=CUT - 150)
    assert _carries_w(sim, sim._cut_carries(tag, text, _shown(text)), w)


def test_f4_d64_a_quote_crossing_the_cut_with_16_characters_shown_is_carried(tmp_path):
    """F4:sim_cut_window: an occurrence with exactly 16 characters in the part shown is carried; 15 is not."""
    sim, w, s, text, tag = _summary(tmp_path, quote_at=CUT - 100)
    at = text.find(W)
    assert _carries_w(sim, sim._cut_carries(tag, text, _shown(text, at + 16)), w)
    sim2, w2, s2, text2, tag2 = _summary(tmp_path / "b", quote_at=CUT - 100)
    at2 = text2.find(W)
    assert not _carries_w(sim2, sim2._cut_carries(tag2, text2, _shown(text2, at2 + 15)), w2)


def test_f4_d64_a_parent_the_summary_does_not_hold_as_written_stays_carried(tmp_path):
    """F4:sim_cut_unplaced_dropped: S paraphrases W (W's words not written in S): nothing says where W sits, so the
    piece keeps W as a parent (fail-closed)."""
    sim, w, s, text, tag = _summary(tmp_path, quote_at=None, transformed=True)
    tag = hs.Tag(s, frozenset({s}))
    assert _carries_w(sim, sim._cut_carries(tag, text, _shown(text)), w)


def test_f4_d64_a_message_not_written_in_the_row_keeps_the_16_character_rule(tmp_path):
    """F4:sim_cut_fallback_off: a message the row carries but does not hold as written (a transformed copy) is carried
    when 16 of its characters are in the part shown."""
    sim = hs.Sim(str(tmp_path / "sim"), 1, uids="modern")
    w = sim.lm("user", W)
    text = "Notes: ring Zebulon about the orchard lease, said the user. " + "q" * 600
    r = sim.lm("assistant", text, kind="answer")
    out = sim._cut_carries(hs.Tag(r, frozenset({r, w})), text, _shown(text))
    assert w in out


def test_f4_d64_a_part_shown_that_is_no_beginning_keeps_the_16_character_rule(tmp_path):
    """F4:sim_cut_prefix_any: a part shown that is not the row's first characters (ANSI stripped, another text) is
    judged by the 16-character rule for every message, as before D-64."""
    sim, w, s, text, tag = _summary(tmp_path, quote_at=CUT + 200)
    shown = "\x1b" + _shown(text)[1:]
    assert _carries_w(sim, sim._cut_carries(tag, text, shown), w)


def _snippet(text: str, a: int, b: int) -> str:
    return "..." + text[a:b] + "..."


def test_f4_d64_a_snippet_window_away_from_the_quote_is_no_carrier(tmp_path):
    """13544, F4:sim_cut_snippet_unwired: the FTS5 snippet of the summary shows a window of its text before W's quote
    (the shared 24 characters in it): no carrier of W."""
    sim, w, s, text, tag = _summary(tmp_path, quote_at=CUT + 200)
    snip = _snippet(text, 60, 260)
    assert hs.carried_piece(W, snip)
    out = sim._cut_carries(tag, text, snip, snippet=True)
    assert out and not _carries_w(sim, out, w), out


def test_f4_d64_a_snippet_window_over_the_quote_is_carried(tmp_path):
    """F4:sim_cut_window_inside: a snippet whose window holds 16 characters of W's quote carries W, also when the
    window begins inside the quote."""
    sim, w, s, text, tag = _summary(tmp_path, quote_at=CUT + 200)
    at = text.find(W)
    assert _carries_w(sim, sim._cut_carries(tag, text, _snippet(text, at + 20, at + 36), snippet=True), w)


def test_f4_d64_a_snippet_found_twice_keeps_the_16_character_rule(tmp_path):
    """F4:sim_cut_snippet_ambiguous: a window found more than once in the row's text (nothing says which one Hermes
    showed): the 16-character rule (fail-closed)."""
    sim, w, s, text, tag = _summary(tmp_path, quote_at=CUT + 200)
    snip = "..." + FILLER[:60] + "..."
    assert text.count(FILLER[:60]) > 1
    assert _carries_w(sim, sim._cut_carries(tag, text, snip, snippet=True), w)


def test_f4_d64_a_discovery_result_reads_its_parts_where_they_sit(tmp_path):
    """F4:sim_cut_snippet_unwired: the 13544 shape through _result_carries (a discovery hit on the summary: its
    message cut at CUT characters and a snippet before the quote): the result is no carrier of W; with the quote in
    the message's part shown, it is."""
    import json

    for quote_at, carried in ((CUT + 200, False), (CUT - 150, True)):
        sim, w, s, text, tag = _summary(tmp_path / str(quote_at), quote_at=quote_at)
        sim.tags[("sum", 7)] = tag
        hit = {"session_id": "sum", "match_message_id": 7, "snippet": "..." + text[60:260] + "...",
               "messages": [{"id": 7, "content": _shown(text), "content_truncated": True}]}
        out = sim._result_carries(json.dumps({"results": [hit]}), [{"id": 7, "session_id": "sum", "content": text}])
        assert _carries_w(sim, out, w) is carried, (quote_at, out)


def _partial(tmp_path, *, at: int | None, paraphrase: bool = False):
    """S quotes only W's first 40 characters (then '…') at character `at`, in the row's whole text (13123: a lean
    summary's Progress line)."""
    sim = hs.Sim(str(tmp_path / "sim"), 1, uids="modern")
    w = sim.lm("assistant", W)
    head = "[CONTEXT COMPACTION] Earlier turns were compacted. " + "y" * 200
    if paraphrase:
        text = head + "We talked about the Zebulon lease matter. " + "z" * 700
    else:
        text = head + "y" * max(0, at - len(head)) + "We looked at it; " + W[:40] + "…\n" + "z" * 300
    s = sim.lm("assistant", text, parents=[w], kind="summary")
    return sim, w, text, hs.Tag(s, frozenset({s}))


def test_f4_d65_a_quote_cut_short_after_the_cut_is_no_carrier(tmp_path):
    """13123, F4:sim_cut_runs_unplaced: a part of W the summary quotes lies after the part shown: no carrier."""
    sim, w, text, tag = _partial(tmp_path, at=CUT + 100)
    assert not _carries_w(sim, sim._cut_carries(tag, text, _shown(text)), w)


def test_f4_d65_a_quote_cut_short_in_the_part_shown_is_carried(tmp_path):
    """F4:sim_cut_runs_never: a part of W the summary quotes lies in the part shown: a carrier; a paraphrase (no run
    of 16 characters of W in the row) stays a carrier (fail-closed)."""
    sim, w, text, tag = _partial(tmp_path, at=CUT - 200)
    assert _carries_w(sim, sim._cut_carries(tag, text, _shown(text)), w)
    sim, w, text, tag = _partial(tmp_path / "p", at=None, paraphrase=True)
    assert _carries_w(sim, sim._cut_carries(tag, text, _shown(text)), w)
