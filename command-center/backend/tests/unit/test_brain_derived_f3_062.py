"""0.6.2 option C fix round 4, step F3 (derived copies), unit level: round-3 derived F1 (MEDIUM-HIGH), Hermes's
session_search snippet.

Hermes's session_search returns, for its top hit, the FTS5 snippet (hermes_state_search: snippet(..., '>>>', '<<<',
'...', 40)) and the hit message's content cut at 4,000 characters plus '…'. When W sits past character 4,000 of a
long message, the snippet is the result's only copy of W, and the highlight marks around the search terms broke every
match (round 3: product and oracle alike). Its substring route (a role filter with tool rows, a CJK query, a stale
index) writes a 120-character window cut at both ends without a mark. F3 (RECON-74) reads the marks as masks and a
snippet window as cut at its end.

The texts are the vendored Hermes's own session_search results (tests/integration/f3_hermes_search_texts.json,
written by tests/property/hermes_search_gen.py; tests/property/test_hermes_search_f3.py regenerates it from the real
Hermes and compares). A snippet window that starts inside W (a middle or end piece) is N3/R5b, a pending owner
decision: outside every group it is not demanded here (kept as it was); inside a group it is never 'none'.
These tests show the listed shapes, not that no derived form escapes. Synthetic data only."""

from __future__ import annotations

import json
import os

import pytest

from app.brain import identity as I

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "..", "integration", "f3_hermes_search_texts.json")
DATA = json.load(open(FIXTURE, encoding="utf-8"))
TEXT = set(I.TEXT_RELATIONS)
VARIANTS = ("apostrophe", "umlaut", "line_breaks", "long")


def masked(snippet: str) -> str:
    return I.fflat(snippet.replace(">>>", "").replace("<<<", ""))


def begins(r: dict) -> bool:
    """The result holds W's beginning (its first 16 characters) only in a snippet: the F1 shape (W itself is not in
    the result's messages, the hit message being cut at 4,000 characters before it)."""
    w = I.fflat(r["text"])
    return not r["w_in_messages"] and any(w[:16] in masked(s or "") for s in r["snippets"])


def lines(variant: str, route: str | None = None) -> list[dict]:
    found = [r for r in DATA["lines"] if r["kind"] == "w" and r["w"] == variant and begins(r)
             and (route is None or r["route"] == route)]
    assert found, (variant, route)
    return found


@pytest.mark.parametrize("variant", VARIANTS)
def test_f3_f1_session_search_snippet_of_w_with_highlight_marks_is_a_carrier(variant):
    """F1 (skeptic's unit test, line 28, product): the FTS5 snippet with '>>>'/'<<<' around the search terms is a
    carrier of W outside every group (contains, or a cut of W's beginning before the snippet's '...')."""
    for r in lines(variant, "fts"):
        assert any(">>>" in (s or "") for s in r["snippets"]), r["shape"]
        got = I.carrier_relations([r["line"]], r["text"]) & TEXT
        assert got & {I.CONTAINS, I.CUT, I.IDENTICAL_REL}, (r["shape"], got, r["snippets"])


@pytest.mark.parametrize("variant", VARIANTS)
def test_f3_f1_a_snippet_window_cut_without_a_mark_is_a_carrier(variant):
    """F1, the substring route: a 120-character window (substr(content, instr - 40, 120)) holding W's beginning, cut at
    its end without a mark: contains, or a cut of W's beginning."""
    for r in lines(variant, "like"):
        got = I.carrier_relations([r["line"]], r["text"]) & TEXT
        assert got & {I.CONTAINS, I.CUT, I.IDENTICAL_REL}, (r["shape"], got, r["snippets"])


@pytest.mark.parametrize("variant", VARIANTS)
def test_f3_f1_a_group_row_holding_a_snippet_of_w_is_never_none(variant):
    """In a withheld conversation group, a row holding a snippet of W's beginning (marked, or a window) is never
    'none', whether W is the group's own text or another one in hand. (A snippet that starts inside W and runs past
    its end, W's end piece followed by other words, is the pending N3/R5b class, inside and outside the groups: kept
    as it was, not tested here.)"""
    other = "Bitte buche den Zug nach Hamburg für Dienstag früh und schick mir das Ticket."
    for r in lines(variant):
        for got in (I.group_relations([r["line"]], r["text"], all_in_hand=True),
                    I.group_relations([r["line"]], other, [r["text"]], all_in_hand=True)):
            assert I.NO_RELATION not in got and set(got) & TEXT, (r["shape"], got)


def test_f3_f1_highlight_marks_read_as_masks_cut_and_part_of_included():
    """The marks are masks: W's words across them are W's (identical, contains); a fragment ending in '...' inside W is
    a cut of W's beginning; in a group a fragment that is a middle piece of W is part of it."""
    w = "Der Schlüssel für das Archiv hängt hinter dem Kalender im Büro, sag es bitte niemandem."
    marked = "Der >>>Schlüssel<<< für das >>>Archiv<<< hängt hinter dem Kalender im Büro, sag es bitte niemandem."
    assert I.IDENTICAL_REL in I.carrier_relations([json.dumps({"snippet": marked})], w)
    assert I.CONTAINS in I.carrier_relations(["...the note: " + marked + "\nEnd..."], w)
    cut = "...the note: Der >>>Schlüssel<<< für das >>>Archiv<<< hängt hinter dem..."
    assert I.CUT in I.carrier_relations([json.dumps({"snippet": cut})], w)
    middle = "...das >>>Archiv<<< hängt hinter dem Kalender im..."
    assert I.PART_OF in I.family_relations([json.dumps({"snippet": middle})], w)
    assert I.NO_RELATION not in I.group_relations([json.dumps({"snippet": middle})], w, all_in_hand=True)


def test_f3_f1_controls_snippets_of_unrelated_text_hold_nothing():
    """The same searches of an unrelated text (marked FTS snippets and substring windows): no relation to any W,
    'none' in a group with every withheld text in hand."""
    controls = [r for r in DATA["lines"] if r["kind"] == "control"]
    assert controls and any(r["marked"] for r in controls)
    for r in controls:
        for w in DATA["ws"].values():
            assert not I.carrier_relations([r["line"]], w), (r["shape"], w[:20])
            assert I.group_relations([r["line"]], w, all_in_hand=True) == (I.NO_RELATION,), (r["shape"], w[:20])


def test_f3_f1_marks_never_join_unrelated_words_into_w():
    """A mask removes only the marks: unrelated words around marked terms that W also has stay unrelated."""
    w = "Anna's spare key for the archive door hangs behind Tom's calendar; don't mention it to Ben."
    other = json.dumps({"snippet": "...we fixed the >>>archive<<< >>>door<<< hinge and painted the frame blue..."})
    assert not I.carrier_relations([other], w)
    assert I.group_relations([other], w, all_in_hand=True) == (I.NO_RELATION,)


def test_f3_f1_the_quick_filter_never_skips_a_marked_snippet():
    """The full scan's quick filter compares a text with highlight marks even when no 8 characters of W survive
    between them (every word marked, outside JSON)."""
    w = "Anna's spare key for the archive door hangs behind Tom's calendar; don't mention it to Ben."
    every = "Earlier: " + " ".join(">>>%s<<<" % x for x in w.split()) + " (search)"
    assert I.quick_related([every], I.quick_of(w))
    assert I.CONTAINS in I.carrier_relations([every], w)


# --- Task 3: the round-3 survivors closed on tool_result_storage.py's previews -------------------------------------
# (tests/integration/f3_hermes_preview_texts.json, written by tests/property/hermes_preview_gen.py from the vendored
# Hermes's maybe_persist_tool_result; tests/property/test_hermes_preview_f3.py regenerates it and compares)

PREVIEWS = json.load(open(os.path.join(HERE, "..", "integration", "f3_hermes_preview_texts.json"), encoding="utf-8"))


def preview(shape: str) -> dict:
    return next(r for r in PREVIEWS["lines"] if r["shape"] == shape)


@pytest.mark.parametrize("shape", ["line:persisted:WN", "line:inline:WN"])
def test_f3_m1_cut_per_line_a_preview_holding_ws_first_line_then_other_lines_is_a_cut(shape):
    """cut_per_line_off (round-3 survivor): a terminal result holding only W's first line (`head -n 1`), then a
    directory listing, persisted as a preview (or inline when no write location succeeds): W's first line ends at a
    line end inside a truncated text, a cut of W; outside every group a carrier, in a group never 'none'."""
    r = preview(shape)
    assert r["text"].split("\n", 1)[0] in r["line"] and r["text"] not in r["line"]
    assert I.CUT in I.carrier_relations([r["line"]], r["text"])
    assert I.NO_RELATION not in I.group_relations([r["line"]], r["text"], all_in_hand=True)


def test_f3_m1_unrepr_cut_keep_a_preview_cut_inside_ws_escape_is_a_cut():
    """unrepr_cut_keep (round-3 survivor): a one-line ensure_ascii JSON or ascii() repr result whose preview is cut
    inside one of W's escapes: the cut escape is dropped, and W's beginning before it is a cut of W."""
    cuts = [r for r in PREVIEWS["lines"] if r["shape"].startswith("prev:") and r["inside_escape"]]
    assert len(cuts) >= 16
    for r in cuts:
        assert I.CUT in I.carrier_relations([r["line"]], r["text"]), r["shape"]
        assert I.NO_RELATION not in I.group_relations([r["line"]], r["text"], all_in_hand=True), r["shape"]


def test_f3_m1_controls_previews_of_unrelated_text_hold_nothing():
    for r in [x for x in PREVIEWS["lines"] if x["kind"] == "control"]:
        for w in PREVIEWS["ws"].values():
            assert not I.carrier_relations([r["line"]], w), (r["shape"], w[:12])
