"""skeptic r4 derived-copies, F-B (unit): Hermes's elision marker hides W's beginning from every relation, in the
product AND the oracle.

Hermes cuts every model-visible text through agent/compression_marker.elide(text, limit) (#121548): head +
'⟪HERMES-CONTEXT-COMPRESSION: N of M chars omitted here by Hermes's context compressor.⟫'. The marker is not one of
the product's cut marks (identity._CUT_MARK: '…', '...', '[truncated', ...) nor the oracle's, so the head of W in
front of it is no 'cut'; it is no whole value, so no 'identical'; W is not whole, so no 'contains'. Callers (real
Hermes b1a63506 code, skr4dc_gen2.py / skr4dc_gen3.py): the compaction handoff's verbatim user section (each
user message elided at 4,000), the historical task snapshot (repr elided at 1,400), the static fallback's turns
(700), the clarify summary line (199), and elide() itself. Fixtures: skr4dc_elide_redact_texts.json (gen2) and
skr4dc_elide_texts.json (gen3).

Run from command-center/backend: python -m pytest -p no:randomly -q <this file>"""

from __future__ import annotations

import json
import os

import pytest

from app.brain import identity as I
from app.brain import mapping
from tests.property import oracle as o

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = "⟪HERMES-CONTEXT-COMPRESSION:"
ROWS = [r for f in ("skr4dc_elide_redact_texts.json", "skr4dc_elide_texts.json")
        for r in json.load(open(os.path.join(HERE, f), encoding="utf-8"))["lines"]]
HOLDING = {I.CUT, I.CONTAINS, I.IDENTICAL_REL, I.NOT_CHECKED, I.PART_OF}


def head_shown(line: str, w: str) -> int:
    """Folded characters of W's beginning in the line (independent of the product)."""
    ww, hay = I.fflat(w), I.fflat(line.replace("\\n", "\n"))
    return max((k for k in range(16, len(ww) + 1, 8) if ww[:k] in hay), default=0)


ELIDED = [r for r in ROWS if MARK in r["line"] and I.fflat(r["text"]) not in I.fflat(r["line"])
          and head_shown(r["line"], r["text"]) >= 64 and r["shape"] in (
              "summary", "clarify", "elide_200", "fallback_turn", "task_snapshot", "verbatim_section")]


def ids(rows):
    return ["%s:%s" % (r["shape"], r["w"]) for r in rows]


def clean(t: str) -> str:
    return mapping.clean(t, "chat").text  # the Command Center compares its own cleaned texts


def test_the_fixture_has_elided_copies():
    assert len(ELIDED) >= 10, len(ELIDED)


@pytest.mark.parametrize("r", ELIDED, ids=ids(ELIDED))
def test_a_hermes_elision_of_w_is_a_carrier(r):
    got = I.carrier_relations(clean(r["line"]), clean(r["text"]))
    assert got & HOLDING, "head shown=%d -> %s" % (head_shown(r["line"], r["text"]), sorted(got))


@pytest.mark.parametrize("r", ELIDED, ids=ids(ELIDED))
def test_a_hermes_elision_of_w_is_never_none_in_a_group(r):
    got = I.group_relations(clean(r["line"]), clean(r["text"]), all_in_hand=True)
    assert got != (I.NO_RELATION,), "head shown=%d -> %s" % (head_shown(r["line"], r["text"]), got)


@pytest.mark.parametrize("r", ELIDED, ids=ids(ELIDED))
def test_the_oracle_demands_a_hermes_elision_of_w(r):
    dem, _ = o.relations_c([clean(r["line"])], clean(r["text"]), group=False, carrier=True)
    assert dem & HOLDING, "head shown=%d -> %s" % (head_shown(r["line"], r["text"]), sorted(dem))


def test_control_the_same_head_before_a_cut_mark_is_a_cut():
    r = ELIDED[0]
    head = r["line"].split(MARK, 1)[0]
    assert I.carrier_relations(head + "…", r["text"]) & {I.CUT}
