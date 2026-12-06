"""skeptic r4 derived-copies, F-A (unit): a cut Hermes makes between a base character and its combining mark (NFD
accents, Vietnamese tone marks), between conjoining Hangul jamo, or before a halfwidth voicing mark, hides W's
beginning from every relation, in the product AND the oracle.

fold() applies NFKC, which composes across the cut point in W but not in the cut text: the last folded character of
the cut ('u' for 'u' + U+0308, a two-jamo syllable for a three-jamo one, 'カ' for 'ｶ' + 'ﾞ') differs from W's, so no
suffix of the cut text is a prefix of fflat(W) (identity._suffix_prefix, oracle._suffix_prefix) and the whole
cut reading is no prefix of W either. Texts: skr4dc_split_texts.json, written by skr4dc_gen.py with the real Hermes
(b1a63506) code: context_compressor._summarize_tool_result, session_search read (2,000 + '…'), tool_result_storage
maybe_persist_tool_result, SessionDB.list_recent_user_messages. 'visible' is checked here independently: the longest
beginning of fflat(W) found in a decoded string of the line.

Run from command-center/backend: python -m pytest -p no:randomly -q <this file>"""

from __future__ import annotations

import json
import os

import pytest

from app.brain import identity as I
from tests.property import oracle as o

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "skr4dc_split_texts.json"), encoding="utf-8"))
LINES = DATA["lines"]
HOLDING = {I.CUT, I.CONTAINS, I.IDENTICAL_REL, I.NOT_CHECKED}


def _strings(x, out):
    if isinstance(x, str):
        out.append(x)
        try:
            y = json.loads(x)
        except ValueError:
            return out
        if y != x:
            _strings(y, out)
    elif isinstance(x, dict):
        for k, v in x.items():
            _strings(k, out)
            _strings(v, out)
    elif isinstance(x, list):
        for v in x:
            _strings(v, out)
    return out


def visible(line: str, w: str) -> int:
    """The longest beginning of fflat(W) inside a decoded string of the line (independent of the product)."""
    ww = I.fflat(w)
    hay = [I.fflat(s) for s in _strings(line, [])]
    for k in range(len(ww), 0, -1):
        if any(ww[:k] in h for h in hay):
            return k
    return 0


SPLIT = [r for r in LINES if r["split"] and visible(r["line"], r["text"]) >= 24]
PLAIN = [r for r in LINES if not r["split"] and visible(r["line"], r["text"]) >= 24]


def ids(rows):
    return ["%s:%s:%d" % (r["shape"], r["w"], r["c"]) for r in rows]


def test_the_fixture_has_split_and_plain_cuts():
    assert len(SPLIT) >= 20 and len(PLAIN) >= 10, (len(SPLIT), len(PLAIN))


@pytest.mark.parametrize("r", SPLIT, ids=ids(SPLIT))
def test_a_hermes_cut_inside_a_combining_sequence_of_w_is_a_carrier(r):
    """Product, outside every group: a row holding >= 24 folded characters of W's beginning, cut by Hermes, is a
    carrier (cut)."""
    k = visible(r["line"], r["text"])
    got = I.carrier_relations(r["line"], r["text"])
    assert got & HOLDING, "visible=%d %r -> %s" % (k, I.fflat(r["text"])[:k][-20:], sorted(got))


@pytest.mark.parametrize("r", SPLIT, ids=ids(SPLIT))
def test_a_hermes_cut_inside_a_combining_sequence_of_w_is_never_none_in_a_group(r):
    """Product, a row of W's group: never 'none' (one click) while it holds W's beginning."""
    got = I.group_relations(r["line"], r["text"], all_in_hand=True)
    assert got != (I.NO_RELATION,), "visible=%d -> %s" % (visible(r["line"], r["text"]), got)


@pytest.mark.parametrize("r", SPLIT, ids=ids(SPLIT))
def test_the_oracle_demands_a_hermes_cut_inside_a_combining_sequence(r):
    """Oracle: the same cut is demanded (else seeds cannot find this shape)."""
    dem, _ = o.relations_c([r["line"]], r["text"], group=False, carrier=True)
    assert dem & HOLDING, "visible=%d -> %s" % (visible(r["line"], r["text"]), sorted(dem))


@pytest.mark.parametrize("r", PLAIN, ids=ids(PLAIN))
def test_control_a_plain_cut_is_a_carrier(r):
    assert I.carrier_relations(r["line"], r["text"]) & HOLDING
    assert o.relations_c([r["line"]], r["text"], group=False, carrier=True)[0] & HOLDING
