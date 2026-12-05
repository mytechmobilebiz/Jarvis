"""The round-3 derived skeptic's surviving mutants, closed on the previews the vendored Hermes itself writes (fix round
4, step F3, task 3): tools/tool_result_storage.py's maybe_persist_tool_result (the <persisted-output> block, and the
inline fallback when no write location succeeds), and a session_search substring window over such a preview.

- unrepr_cut_keep (identity._unescape: an escape cut at the end of a text dropped, never kept): a one-line ensure_ascii
  JSON (and an ascii() repr) result whose preview generate_preview cuts inside an escape of W after at least 17 of its
  characters (the skeptic's prev:WD:40-42 shape, rebuilt): W's beginning is a cut, demanded by the oracle.
- cut_per_line_off (identity._cut_points: in a truncated text every line end is a cut point): a terminal result holding
  only W's first line (`head -n 1`) and then other lines: W's first line is a cut of W (the oracle admits it,
  CUT_PER_LINE; outside every group it is held, in a group it is never 'none').
- open_literal_off (the open literal left at a cut text's end read as cut): on these previews the whole-text unescape
  reads the same characters (RECON-76: compensated here; the mutant is killed on Hermes's context_compressor N4
  summaries, tests/property/test_hermes_derived3_lines.py). The product shows every relation the oracle demands.
Mutants in docs/rebuild-062/progress/F3-mutation/f3mut.py; these tests kill unrepr_cut_keep and cut_per_line_off.

HERMES_SRC names the vendored Hermes checkout; without it the tests are skipped, and REQUIRE_HERMES_SRC=1 makes that a
failure. These checks show the listed shapes, not that no derived form escapes. Synthetic data only."""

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
FIXTURE = os.path.join(HERE, "..", "integration", "f3_hermes_preview_texts.json")
TEXT = set(I.TEXT_RELATIONS)


@pytest.fixture(scope="module")
def gen(tmp_path_factory) -> dict[str, Any]:
    if not SRC or not os.path.isdir(SRC):
        if os.environ.get("REQUIRE_HERMES_SRC") == "1":
            pytest.fail("HERMES_SRC is not set to the vendored Hermes source (REQUIRE_HERMES_SRC=1)")
        pytest.skip("HERMES_SRC not set: these tests need the vendored Hermes source")
    out = tmp_path_factory.mktemp("hermes_preview") / "preview.json"
    done = subprocess.run([sys.executable, "-I", os.path.join(HERE, "hermes_preview_gen.py"), SRC, str(out)],
                          capture_output=True, text=True, timeout=900, cwd=str(out.parent))
    assert done.returncode == 0, done.stderr[-4000:]
    data = json.loads(out.read_text())
    assert "error" not in data, "the real Hermes function failed: %s\n%s" % (data["error"], data.get("trace", ""))
    return data


def ws(gen: dict[str, Any], shape: str) -> list[dict[str, Any]]:
    found = [r for r in gen["lines"] if r["kind"] == "w" and r["shape"].startswith(shape)]
    assert found, shape
    return found


def test_f3_the_preview_fixture_is_what_hermes_writes(gen):
    assert json.load(open(FIXTURE, encoding="utf-8")) == gen["fixture"]


def test_f3_m1_unrepr_cut_keep_a_preview_cut_inside_ws_escape_is_a_cut(gen):
    """unrepr_cut_keep: every preview cut inside one of W's escapes (JSON \\uXXXX, repr \\xXX and \\uXXXX), after at
    least 17 of W's characters, is a cut of W in the product (outside every group; in a group never 'none'), and the
    oracle demands it."""
    cuts = [r for r in ws(gen, "prev:") if r["inside_escape"]]
    assert len(cuts) >= 60 and {r["shape"].split(":")[1] for r in cuts} == {"json", "repr"}
    for r in cuts:
        got = I.carrier_relations([r["line"]], r["text"]) & TEXT
        dem = o.relations_c([r["line"]], r["text"], group=False, carrier=True)[0] - {"none"}
        assert I.CUT in got and "cut" in dem and dem <= got, (r["shape"], got, dem)
        assert I.NO_RELATION not in I.group_relations([r["line"]], r["text"], all_in_hand=True), r["shape"]


def test_f3_m1_open_literal_every_preview_of_w_shows_what_the_oracle_demands(gen):
    """open_literal_off: every preview shape of W (cut between or inside characters, persisted or inline, a window)
    relates to W in the product, which shows every relation the oracle demands, outside and inside a group."""
    for r in ws(gen, ""):
        got = I.carrier_relations([r["line"]], r["text"]) & TEXT
        dem = o.relations_c([r["line"]], r["text"], group=False, carrier=True)[0] - {"none"}
        assert got and dem <= got, (r["shape"], got, dem)
        got_g = set(I.group_relations([r["line"]], r["text"], all_in_hand=True))
        dem_g = o.relations_c([r["line"]], r["text"], group=True)[0] - {"none"}
        assert I.NO_RELATION not in got_g and dem_g <= got_g, (r["shape"], got_g, dem_g)


def test_f3_m1_cut_per_line_a_preview_holding_ws_first_line_then_other_lines_is_a_cut(gen):
    """cut_per_line_off: the persisted preview and the inline fallback of a terminal result holding only W's first line
    and then a directory listing: a cut of W (held outside every group, never 'none' in a group); the oracle admits
    it (CUT_PER_LINE)."""
    found = ws(gen, "line:")
    multi = [r for r in found if "\n" in r["text"]]
    assert {r["shape"].split(":")[1] for r in multi} == {"persisted", "inline"}
    for r in multi:
        first = r["text"].split("\n", 1)[0]
        assert first in r["line"] and r["text"] not in r["line"]
        assert I.CUT in I.carrier_relations([r["line"]], r["text"]), r["shape"]
        assert "cut" in o.relations_c([r["line"]], r["text"], group=False, carrier=True)[1], r["shape"]
        assert I.NO_RELATION not in I.group_relations([r["line"]], r["text"], all_in_hand=True), r["shape"]


def test_f3_m1_window_a_substring_window_over_a_preview_cut_inside_w_is_a_cut(gen):
    for r in ws(gen, "window:"):
        assert I.CUT in I.carrier_relations([r["line"]], r["text"]), r["shape"]


def test_f3_m1_controls_previews_of_unrelated_text_relate_to_no_w(gen):
    controls = [r for r in gen["lines"] if r["kind"] == "control"]
    assert controls
    for r in controls:
        for w in gen["ws"].values():
            assert not I.carrier_relations([r["line"]], w), (r["shape"], w[:12])
            assert I.group_relations([r["line"]], w, all_in_hand=True) == (I.NO_RELATION,), (r["shape"], w[:12])
            assert not (o.relations_c([r["line"]], w, group=False, carrier=True)[0] - {"none"}), (r["shape"], w[:12])
