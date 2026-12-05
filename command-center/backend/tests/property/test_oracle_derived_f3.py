"""Self-tests of the oracle's F3 changes (fix round 4, step F3; RECON-74, D-58, D-59): each change makes the oracle
demand more, and a real violation is still reported.

- D-58: Hermes's session_search snippet: the highlight marks read as masks (HIGHLIGHT_MASKS) and a 'snippet' value
  read as cut at its end (SNIPPET_WINDOW), demanded (round 3: the oracle, like the product, found no relation).
- D-59: the quote spans of Hermes's f-string summaries (round-3 N1) are demanded (DEMAND_SPANS), no longer only
  admitted (round-3 consolidation oracle change 1); and the N4 repr escape cut (a cut escape dropped, so what came
  before reads as the cut it is) is demanded, pinned here.
- F2: the oracle's decode caps are the product's, and a capped field is demanded not_checked.
Mutants in docs/rebuild-062/progress/F3-mutation/f3mut.py switch each off; these tests kill them. No database,
synthetic text shaped as Hermes writes it."""

from __future__ import annotations

import json

import pytest

from . import oracle as o
from . import selftest_kit as k

W = "Der Schlüssel für das Archiv hängt hinter dem Kalender im Büro, sag es bitte niemandem und zeig ihn keinem."
MARKED = ('{"success": true, "mode": "discover", "results": [{"session_id": "c1", "snippet": "...Step 089 of the '
          'export. \\n## The user\'s words\\nDer >>>Schlüssel<<< für das >>>Archiv<<< hängt hinter dem Kalender im '
          'Büro, sag es bitte...", "messages": [{"role": "user", "content": "[CONTEXT COMPACTION] Summary…"}]}]}')
WINDOW = json.dumps({"success": True, "results": [{"snippet": "t a warning. \n## The user's words\n" + W[:80],
                                                   "messages": []}]}, ensure_ascii=False)
UNRELATED = ('{"success": true, "results": [{"snippet": "...we fixed the >>>Archiv<<< door and the >>>Kalender<<< '
             'hook in the hall...", "messages": []}]}')


def _dem(text: str, w: str = W, group: bool = False) -> set[str]:
    return o.relations_c([text], w, group=group, carrier=not group)[0] - {"none"}


def test_d58_a_marked_snippet_of_ws_beginning_is_demanded():
    assert "cut" in _dem(MARKED) and "cut" in _dem(MARKED, group=True)


def test_d58_without_the_masks_the_marked_snippet_is_missed(monkeypatch):
    """What the round-3 oracle did (and the mutant HIGHLIGHT_MASKS = False does): no relation."""
    monkeypatch.setattr(o, "HIGHLIGHT_MASKS", False)
    o._readings_cached.cache_clear()
    try:
        assert not _dem(MARKED)
    finally:
        o._readings_cached.cache_clear()


def test_d58_a_snippet_window_cut_without_a_mark_is_demanded(monkeypatch):
    assert "cut" in _dem(WINDOW)
    monkeypatch.setattr(o, "SNIPPET_WINDOW", False)
    o._readings_cached.cache_clear()
    try:
        assert not _dem(WINDOW)
    finally:
        o._readings_cached.cache_clear()


def test_d58_the_masks_demand_nothing_of_an_unrelated_snippet_and_admit_no_false_relation():
    """Marks around words W also has, in unrelated text: nothing demanded, nothing admitted."""
    dem, alw = o.relations_c([UNRELATED], W, group=False, carrier=True)
    assert not dem - {"none"} and not alw - {"none"}
    assert not (o.relations_c([UNRELATED], W, group=True)[1] - {"none"})


def test_d58_the_masks_match_w_whole_and_in_a_group_a_middle_fragment_is_part_of_it():
    whole = json.dumps({"snippet": W.replace("Archiv", ">>>Archiv<<<")}, ensure_ascii=False)
    assert "identical" in _dem(whole)
    middle = json.dumps({"snippet": "...das >>>Archiv<<< hängt hinter dem Kalender im..."}, ensure_ascii=False)
    assert "part_of" in _dem(middle, group=True)
    assert not _dem(middle)  # outside the groups a middle piece is N3/R5b (pending): not demanded


def _world(tmp, text: str, role: str = "tool"):
    w = k.world(tmp)
    a, c = w.session(), w.session()
    r1, lm = w.row(a, "user", W)
    x, _ = w.row(c, role, text, carries={lm})
    snap = w.sim.backup("d")
    return w, a, c, r1, x, snap


def _o3(tmp, text: str) -> list[str]:
    """A readable row outside every group holding `text` (a carrier of W): O3 must report it."""
    w, a, c, r1, x, snap = _world(tmp, text)
    rows = k.cc_rows(snap, withheld={(a, r1)})
    run = k.run_of(w, snap)
    k.withhold(run, rows, a, r1)
    run.at_withhold[run.withholds[0].key] = {r["source_key"] for r in rows}
    o.check_c(run, "self-test", k.state(rows), k.groups({a}), snap)
    rx = next(r for r in rows if r["source_message_id"] == str(x))
    return [p for p in run.problems if p.startswith("O3") and "row %d " % rx["id"] in p]


def _evidence(tmp, text: str, shown: list[str]) -> list[str]:
    w, a, c, r1, x, snap = _world(tmp, text)
    rows = k.cc_rows(snap, withheld={(a, r1), (c, x)})
    run = k.run_of(w, snap)
    wh = k.withhold(run, rows, a, r1)
    rx = next(r for r in rows if r["source_message_id"] == str(x))
    st = k.state(rows, [k.stone(rx, via=o.CARRIER_VIA, anchor=wh.key, relations=shown)])
    o.check_evidence(run, "A3", [k.hold(rx, shown)], st, snap, "self-test")
    return run.problems


def test_d58_a_readable_snippet_row_is_reported_and_an_unrelated_one_is_not(tmp_path):
    assert _o3(tmp_path / "a", MARKED)
    assert _o3(tmp_path / "b", WINDOW)


def test_d58_a_snippet_hold_showing_none_or_a_relation_no_reading_gives_is_still_a_violation(tmp_path):
    assert not _evidence(tmp_path / "ok", MARKED, ["cut"])
    assert _evidence(tmp_path / "none", MARKED, ["none"])
    assert _evidence(tmp_path / "wrong", MARKED, ["identical"])


# --- D-59: N1 quote spans demanded -------------------------------------------------------------------------------------

SPAN_ONLY = "[vision_analyze] '%s' (4,096 chars)" % W[:50]  # the question cut at 50 without a mark: a span only


def test_d59_a_quote_span_relation_is_demanded(monkeypatch):
    held = "[delegate_task] '%s' (812 chars result)" % W
    assert "identical" in _dem(held) and "cut" in _dem(SPAN_ONLY)
    monkeypatch.setattr(o, "DEMAND_SPANS", False)
    assert "identical" not in _dem(held) and not _dem(SPAN_ONLY)


def test_d59_a_readable_row_carrying_w_only_in_a_span_is_reported(tmp_path):
    assert _o3(tmp_path, SPAN_ONLY)


def test_d59_a_span_hold_must_show_a_span_relation_and_a_false_one_is_still_a_violation(tmp_path):
    assert not _evidence(tmp_path / "ok", SPAN_ONLY, ["cut"])
    assert _evidence(tmp_path / "none", SPAN_ONLY, ["none"])
    assert _evidence(tmp_path / "wrong", SPAN_ONLY, ["part_of"])
    assert _evidence(tmp_path / "unrelated", "[vision_analyze] 'What is in this photo of the harbour?' (4,096 chars)",
                     ["cut"])


# --- D-59: N4 repr escape cut demanded -----------------------------------------------------------------------------------

W_N4 = "Die Kombination für den Tresor im Keller lautet Möwe-5512, bitte geheim halten und niemandem sagen."

@pytest.mark.parametrize("into", [1, 2, 3, 4, 5])
def test_d59_n4_a_json_escape_cut_in_a_preview_is_demanded(into):
    """A <persisted-output> preview of an ensure_ascii JSON cut inside W's escape for ü (tool_result_storage
    generate_preview cuts a one-line result at its preview size): the cut escape is dropped and W's beginning before
    it is a cut, demanded."""
    content = json.dumps({"status": "ok", "output": W_N4 + " " * 300}, ensure_ascii=True)
    at = content.index("\\u00fc") + into
    text = ("<persisted-output>\nThis tool result was too large.\n\nPreview (first %d chars):\n%s\n...\n"
            "</persisted-output>" % (at, content[:at]))
    assert "cut" in _dem(text, W_N4) and "cut" in _dem(text, W_N4, group=True)


@pytest.mark.parametrize("into", [1, 2, 3])
def test_d59_n4_a_repr_escape_cut_in_a_summary_is_demanded(into):
    """Hermes's generic summary cuts str(value) at 40 characters; an ascii() repr cut inside W's \\xfc escape: the cut
    escape is dropped (what came before is W's beginning), demanded."""
    rep = ascii({"text": W_N4})
    at = rep.index("\\xfc") + into
    line = "[send_message] payload=%s (88 chars result)" % rep[:at]
    assert "cut" in _dem(line, W_N4)


def test_d59_a_readable_row_with_the_n4_cut_is_reported(tmp_path):
    content = json.dumps({"status": "ok", "output": W + " " * 300}, ensure_ascii=True)
    at = content.index("\\u00e4") + 3  # inside the escape of W's first non-ASCII character after 16 of its own
    assert len(o.fflat(W[:W.index("ä")])) >= o.MIN_REL
    assert _o3(tmp_path, "Preview:\n%s\n..." % content[:at])


# --- F2: the cap is the product's, capped is demanded not_checked -----------------------------------------------------

def test_f2_the_oracle_caps_as_the_product_does_and_demands_not_checked():
    from app.brain import identity as I
    assert (o.CAP_STEPS, o.CAP_DEPTH, o.CAP_BUDGET, o.CAP_TEXT, o.CAP_STRINGS) == (
        I.CANON_STEPS, I.CANON_DEPTH, I.CANON_BUDGET, I.CANON_MAX_TEXT, I.CANON_MAX_STRINGS)
    many = json.dumps({"results": [json.dumps({"n": n, "text": "row %d" % n}) for n in range(o.CAP_STEPS + 8)]})
    assert o.readings(many)[1] and I.canon(many).capped
    assert "not_checked" in _dem(many) and "not_checked" in _dem(many, group=True)
    within = json.dumps({"results": [json.dumps({"n": n, "text": "row %d" % n}) for n in range(o.CAP_STEPS - 8)]})
    assert not o.readings(within)[1] and not I.canon(within).capped and not _dem(within)


# --- D-60: the decode cap applied as the product applies it (a masked variant of FTS5-shaped marks decoded once) ------

W_D60 = "Die Kombination für den Tresor im Keller lautet Möwe-5512, die Straße weiß nichts davon, bitte geheim."
D60_KEEP = {
    "escape": "...Die Kombination f\\>>>u00fcr<<< den Tresor im Keller lautet M\\u00f6we-5512, die Stra\\u00dfe...",
    "key": '{">>>snippet<<<": "...t a warning.\\n## The user\'s words\\n' + W_D60[:60] + '"}',
    "outside": '{"n": >>>5<<<, "text": "' + W_D60 + '"}',
}


def _corpus() -> list[str]:
    import os
    import random
    import re
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "integration")
    texts = []
    for f in ("f3_hermes_search_texts.json", "f3_hermes_preview_texts.json"):
        d = json.load(open(os.path.join(here, f), encoding="utf-8"))
        texts += [r["line"] for r in d["lines"] + d.get("nests", [])]
    rnd, fuzz = random.Random(60), []
    bits = [">>>", "<<<", "\\", '"', "'", "\\u00", "fc", " ", "snippet", ":", ",", "{", "}", "...", "Wort", "\\n"]
    for t in texts[:40]:
        words = list(re.finditer(r"\w+", t))
        for _ in range(3):
            u = t
            for m in sorted(rnd.sample(words, min(len(words), 3)), key=lambda m: -m.start()):
                u = u[:m.start()] + ">>>" + m.group() + "<<<" + u[m.end():]
            fuzz.append(u)
            s = list(u)
            for _ in range(rnd.randint(1, 5)):
                s.insert(rnd.randrange(len(s) + 1), rnd.choice(bits))
            fuzz.append("".join(s))
    return texts + fuzz + list(D60_KEEP.values())


def test_d60_decoding_a_masked_variant_once_changes_no_reading(monkeypatch):
    """The rule changes only the step count: the same readings (and capped verdict) with it on and off, on the F3
    texts Hermes writes and on fuzzed marks (inside escapes, at quotes, lone, outside strings)."""
    monkeypatch.setattr(o, "CAP_STEPS", 100_000)
    skipped = 0
    for t in _corpus():
        monkeypatch.setattr(o, "MASK_DECODE_ONCE", False)
        off = o._readings(t)
        monkeypatch.setattr(o, "MASK_DECODE_ONCE", True)
        on = o._readings(t)
        assert set(off[0]) == set(on[0]) and off[1] == on[1], t[:200]
        skipped += ">>>" in t and o.fts_marks(t)
    assert skipped >= 20


@pytest.mark.parametrize("case", sorted(D60_KEEP))
def test_d60_a_mark_inside_an_escape_at_a_key_or_outside_a_string_is_still_decoded_and_demanded(case):
    """Where masking does not commute with the decode, the masked variant is decoded and W's relation demanded."""
    text = D60_KEEP[case]
    assert o.fts_marks(text) is (case == "outside")
    want = "identical" if case == "outside" else "cut"
    assert want in _dem(text, W_D60)


def test_d60_a_text_past_the_cap_is_still_demanded_not_checked():
    """Distinct nested decodes past the step cap, each with FTS5-shaped marks: still capped, demanded not_checked."""
    many = json.dumps({"results": [json.dumps({"n": n, "snippet": "...row %d of the >>>export<<< \\u00fc..." % n})
                                   for n in range(o.CAP_STEPS + 8)]})
    from app.brain import identity as I
    assert o.readings(many)[1] and I.canon(many).capped
    assert "not_checked" in _dem(many) and "not_checked" in _dem(many, group=True)
