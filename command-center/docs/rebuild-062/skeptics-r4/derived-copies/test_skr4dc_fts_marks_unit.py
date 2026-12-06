"""skeptic r4 derived-copies, F-F (unit): an FTS5 snippet of a W that carries its own '>>>' ... '<<<' (a Python REPL
prompt, a bash here-string) relates to nothing, in the product AND the oracle.

Hermes's session_search (b1a63506, real code via skr4dc_gen4.py, fixture skr4dc_marks_texts.json) returns the FTS5
snippet of the hit message, snippet(..., '>>>', '<<<', '...', 40). identity._mask_variants removes every mark (W's own
too) or unwraps every '>>>(.*?)<<<' pair, the first of which is W's own '>>> unlock(vault=7) <<<' (non-greedy, from
W's own '>>>' to its own '<<<'): neither variant keeps W's own marks while removing Hermes's, so the snippet, which
shows W whole (129 folded characters), is no 'contains'. Control: the same W without its own marks: 'contains'.
Run from command-center/backend: python -m pytest -p no:randomly -q <this file>"""

from __future__ import annotations

import json
import os
import re

import pytest

from app.brain import identity as I
from app.brain import mapping
from tests.property import oracle as o

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "skr4dc_marks_texts.json"), encoding="utf-8"))
FTS = [r for r in DATA["lines"] if r["route"] == "fts" and r["w"] in ("repl", "control_repl")]
HOLDING = {I.CUT, I.CONTAINS, I.IDENTICAL_REL, I.NOT_CHECKED, I.PART_OF}


def shows_w_whole(r) -> bool:
    """Independent of the product: the snippet with Hermes's own term marks ('>>>' + one term + '<<<') unwrapped."""
    s = re.sub(r">>>(\w+)<<<", r"\1", r["snippets"][0])
    return I.fflat(r["text"]) in I.fflat(s)


def ids(rows):
    return ["%s:%s" % (r["w"], r["shape"]) for r in rows]


def test_the_fixture_shows_w_whole_in_each_snippet():
    assert FTS and all(shows_w_whole(r) for r in FTS), [r["shape"] for r in FTS if not shows_w_whole(r)]


@pytest.mark.parametrize("r", FTS, ids=ids(FTS))
def test_a_session_search_snippet_showing_w_whole_is_a_carrier(r):
    line, w = mapping.clean(r["line"], "tool").text, mapping.clean(r["text"], "chat").text
    assert I.carrier_relations(line, w) & HOLDING, (r["snippets"][0][-160:], sorted(I.carrier_relations(line, w)))


@pytest.mark.parametrize("r", FTS, ids=ids(FTS))
def test_a_session_search_snippet_showing_w_whole_is_never_none_in_a_group(r):
    line, w = mapping.clean(r["line"], "tool").text, mapping.clean(r["text"], "chat").text
    assert I.group_relations(line, w, all_in_hand=True) != (I.NO_RELATION,)


@pytest.mark.parametrize("r", FTS, ids=ids(FTS))
def test_the_oracle_demands_a_session_search_snippet_showing_w_whole(r):
    line, w = mapping.clean(r["line"], "tool").text, mapping.clean(r["text"], "chat").text
    dem, _ = o.relations_c([line], w, group=False, carrier=True)
    assert dem & HOLDING, sorted(dem)
