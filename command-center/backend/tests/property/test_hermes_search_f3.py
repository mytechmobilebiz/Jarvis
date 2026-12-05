"""Round-3 derived F1 and F2 on the session_search results the vendored Hermes itself writes (fix round 4, step F3).

hermes_search_gen.py runs Hermes's tools/session_search_tool.session_search on scratch SessionDBs:
- F1: a long summary quoting W after its 4,000th character, found by a search from an unrelated conversation: the
  result's FTS5 snippet ('>>>'/'<<<' around the search terms, '...' where the fragment is cut) or its substring-route
  window (120 characters cut without a mark) is its only copy of W's beginning. Product and oracle read the marks as
  masks (RECON-74); the oracle demands what the product must show.
- F2: a session_search read of a conversation that itself held a read, up to eight levels deep (and branching, and the
  deepest of 800 random mixed reads), of unrelated conversations: the decode reaches the same verdict in the product
  and the oracle (owner rule: capped means not_checked, the same in the oracle), and ordinary nesting decodes within
  the caps (RECON-75).
It also regenerates tests/integration/f3_hermes_search_texts.json (the F1 texts the unit and integration tests read)
and compares.

HERMES_SRC names the vendored Hermes checkout; without it the tests are skipped, and REQUIRE_HERMES_SRC=1 makes that
a failure. These checks show the listed shapes, not that no derived form escapes. Synthetic data only."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any

import pytest

from app.brain import identity as I

from . import oracle as o

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("HERMES_SRC", "")
FIXTURE = os.path.join(HERE, "..", "integration", "f3_hermes_search_texts.json")
TEXT = set(I.TEXT_RELATIONS)
MIXED_F2 = (10746, 10380, 10059, 10771)  # hermes_search_gen.MIXED_SEEDS_F2


@pytest.fixture(scope="module")
def gen(tmp_path_factory) -> dict[str, Any]:
    if not SRC or not os.path.isdir(SRC):
        if os.environ.get("REQUIRE_HERMES_SRC") == "1":
            pytest.fail("HERMES_SRC is not set to the vendored Hermes source (REQUIRE_HERMES_SRC=1)")
        pytest.skip("HERMES_SRC not set: these tests need the vendored Hermes source")
    out = tmp_path_factory.mktemp("hermes_search") / "search.json"
    done = subprocess.run([sys.executable, "-I", os.path.join(HERE, "hermes_search_gen.py"), SRC, str(out)],
                          capture_output=True, text=True, timeout=900, cwd=str(out.parent))
    assert done.returncode == 0, done.stderr[-4000:]
    data = json.loads(out.read_text())
    assert "error" not in data, "the real Hermes function failed: %s\n%s" % (data["error"], data.get("trace", ""))
    return data


def masked(snippet: str) -> str:
    return I.fflat((snippet or "").replace(">>>", "").replace("<<<", ""))


def begins(r: dict[str, Any]) -> bool:
    w = I.fflat(r["text"])
    return not r["w_in_messages"] and any(w[:16] in masked(s) for s in r["snippets"])


def show(r: dict[str, Any], got: Any) -> str:
    return "%s/%s: %r -> %s" % (r["w"], r["shape"], [(s or "")[-90:] for s in r["snippets"]], got)


def test_f3_the_fixture_is_what_hermes_writes(gen):
    """The committed F1 texts (and the linear nested reads five and six levels deep) equal the real Hermes's output
    (same deterministic clock and data)."""
    fixture = json.load(open(FIXTURE, encoding="utf-8"))
    nests = [r for r in gen["nests"] if r["shape"].split(":")[0] == "nest" and r["level"] in (5, 6)]
    assert fixture == {"lines": gen["lines"], "ws": gen["ws"], "controls": gen["controls"], "nests": nests}


def test_f3_f1_every_shape_is_there(gen):
    """The generator produced the F1 shape for every variant: an FTS5 snippet with highlight marks holding W's
    beginning while the hit message (cut at 4,000 characters) does not hold W; and substring windows too."""
    for variant in gen["ws"]:
        found = [r for r in gen["lines"] if r["kind"] == "w" and r["w"] == variant and begins(r)]
        assert any(r["route"] == "fts" and r["marked"] for r in found), variant
        assert any(r["route"] == "like" for r in found), variant


def test_f3_f1_product_and_oracle_read_every_snippet_of_ws_beginning(gen):
    """F1 (skeptic's unit tests, lines 28 and 34): product and oracle both find W in every snippet holding its
    beginning (product and oracle alike missed it in round 3); the product shows every relation the oracle demands,
    outside every group and in a group."""
    for r in [x for x in gen["lines"] if x["kind"] == "w" and begins(x)]:
        line, w = r["line"], r["text"]
        got = I.carrier_relations([line], w) & TEXT
        dem = o.relations_c([line], w, group=False, carrier=True)[0] - {"none"}
        assert got & {I.CONTAINS, I.CUT, I.IDENTICAL_REL}, show(r, got)
        assert dem & {"contains", "cut", "identical"}, show(r, dem)
        assert dem <= got, show(r, (sorted(dem), sorted(got)))
        dem_g = o.relations_c([line], w, group=True)[0] - {"none"}
        got_g = set(I.group_relations([line], w, all_in_hand=True))
        assert dem_g <= got_g and I.NO_RELATION not in got_g, show(r, (sorted(dem_g), sorted(got_g)))


def test_f3_f1_controls_relate_to_no_w_in_product_or_oracle(gen):
    controls = [r for r in gen["lines"] if r["kind"] == "control"]
    assert any(r["marked"] for r in controls)
    for r in controls:
        for w in gen["ws"].values():
            assert not I.carrier_relations([r["line"]], w), show(r, w[:20])
            assert not (o.relations_c([r["line"]], w, group=False, carrier=True)[0] - {"none"}), show(r, w[:20])
            assert not (o.relations_c([r["line"]], w, group=True)[0] - {"none"}), show(r, w[:20])


def test_f3_f2_a_nested_read_is_capped_the_same_in_product_and_oracle(gen):
    """F2 (skeptic's unit test, line 47): on every nested read (linear 1-8 levels of two unrelated conversations, the
    skeptic's nest:U:5 and nest:U2:5 among them; branching 1-7; the deepest random mixed reads) the product's
    canon_capped equals the oracle's capped verdict, and a capped row is not_checked on both sides."""
    assert gen["nests"]
    for r in gen["nests"]:
        line = r["line"]
        capped = I.canon_capped(line)
        assert capped == o.readings(line)[1], r["shape"]
        for w in gen["ws"].values():
            assert (I.NOT_CHECKED in I.carrier_relations([line], w)) is capped, r["shape"]
            assert ("not_checked" in o.relations_c([line], w, group=False, carrier=True)[0]) is capped, r["shape"]


def test_f3_f2_an_unrelated_nested_session_search_read_stays_readable(gen):
    """F2 (skeptic's unit test, line 53, and integration test nest:U:5 / nest:U2:5): an ordinary nested read of
    unrelated conversations decodes within the caps (64 steps, depth 32, the size budget: unchanged) and relates to no
    W, in the product and the oracle; with the F1 masks, the deepest mixed reads too (a masked variant of FTS5-shaped
    marks decoded once: RECON-75). The two residual seeds still capped (mixedcap) are compared by the test above."""
    assert any(r["shape"].startswith("mixed:%d:" % MIXED_F2[0]) for r in gen["nests"])
    for r in [x for x in gen["nests"] if not x["shape"].startswith("mixedcap:")]:
        line = r["line"]
        assert not I.canon_capped(line), r["shape"]
        for w in gen["ws"].values():
            assert I.carrier_relations([line], w) == set(), r["shape"]
            assert not (o.relations_c([line], w, group=False, carrier=True)[0] - {"none"}), r["shape"]
    linear = {(r["base"], r["level"]) for r in gen["nests"] if r["shape"].startswith("nest:")}
    assert {("U", 5), ("U2", 5), ("U", 6), ("U2", 6), ("U", 8)} <= linear
