"""Faithfulness of the simulator's round-4 arm (fix round 4, step F4) to the pinned Hermes.

The round-4 operations either run the vendored Hermes's own function on the simulator's rows (hermes_r4_server.py:
session_search's discovery mode, tool_result_storage.maybe_persist_tool_result, context_compressor's lean-mode
summary, the schema data migrations) or mirror one (delete_session's delegate cascade, delete_moved_session's detach,
worker_publish's fork-marker carry); these tests compare the mirrors with the real functions and pin the shapes the
round-3 skeptics built (an orphaned rotation with an inherited marker, v16's '__orphaned__' tag, W past character
4,000 of a summary with the FTS5 snippet as the only copy, a persisted preview cut inside W). The arm off leaves the
simulator as it was. HERMES_SRC names the vendored Hermes; REQUIRE_HERMES_SRC=1 makes its absence a failure.
Synthetic data only."""

from __future__ import annotations

import json
import random
import sqlite3

import pytest

from . import hermes_r4
from . import hermes_sim as hs

W = "Please ring Zebulon about the orchard lease renewal before Thursday."  # words the simulator never draws


@pytest.fixture(scope="module")
def r4():
    c = hermes_r4.client()
    if c is None:
        pytest.skip("HERMES_SRC not set: the round-4 conformance tests need the vendored Hermes source")
    return c


def sim_r4(tmp_path, r4, *, carry: bool = True, v16: bool = False, seed: int = 1) -> hs.Sim:
    sim = hs.Sim(str(tmp_path / ("sim%d" % seed)), seed, uids="modern")
    sim.enable_round4(r4, random.Random(seed))
    sim.marker_carry, sim.v16_pending = carry, v16
    return sim


def sessions(sim: hs.Sim) -> list[list]:
    c = sim.con()
    try:
        return [[r["id"], r["parent_session_id"], r["model_config"]] for r in
                c.execute("SELECT id, parent_session_id, model_config FROM sessions ORDER BY id")]
    finally:
        c.close()


def norm_cfg(rows: list[list]) -> list[tuple]:
    return [(i, p, json.dumps(json.loads(m or "{}") or {}, sort_keys=True)) for i, p, m in rows]


def lineage(tmp_path, r4) -> tuple[hs.Sim, dict[str, str]]:
    """P with a sub-agent D (rotated into D2, which carries D's _delegate_from naming P), a branch B (rotated into B2
    carrying _branched_from P) and a reset child R."""
    sim = sim_r4(tmp_path, r4)
    p = sim.new_session(source="cli")
    sim.append(p)
    sim.append(p)
    d = sim.delegate(p)
    sim.subagent_tool(d)
    d2 = sim.rotate(d, 1, 1)
    b = sim.cli_branch(p)
    b2 = sim.rotate(b, 1, 1)
    r = sim.reset(p)
    sim.append(r)
    return sim, {"p": p, "d": d, "d2": d2, "b": b, "b2": b2, "r": r}


@pytest.mark.parametrize("victim,how", [("d", "delete"), ("p", "delete"), ("b", "delete"), ("d", "moved"),
                                        ("p", "moved"), ("b", "moved")])
def test_f4_delete_and_move_like_hermes(tmp_path, r4, victim, how):
    """delete_session cascades delegate children (also a rotation carrying _delegate_from) and orphans the rest;
    delete_moved_session detaches every child."""
    sim, ids = lineage(tmp_path, r4)
    c = sim.con()
    try:
        before = sim._dump(c)
    finally:
        c.close()
    real = r4.call("delete", sessions=before[0], rows=before[1], sid=ids[victim], how=how)
    (sim.delete_session if how == "delete" else sim.move_session)(ids[victim])
    assert norm_cfg(sessions(sim)) == norm_cfg(real)


def test_f4_rotation_carries_fork_markers_as_worker_publish_does(tmp_path, r4):
    src = r4.call("source", module="hermes_state_worker_compression", name="worker_publish")
    assert "for key in ('_branched_from', '_delegate_from', '_reset_from'):" in src
    assert "cfg[key] = prior[key]" in src
    sim, ids = lineage(tmp_path, r4)
    cfg = dict((i, json.loads(m or "{}")) for i, _, m in sessions(sim))
    assert cfg[ids["d2"]]["_delegate_from"] == ids["p"] and cfg[ids["b2"]]["_branched_from"] == ids["p"]
    assert sim.links[ids["d2"]] == (ids["d"], "continuation")
    plain = sim_r4(tmp_path, r4, carry=False, seed=2)
    p = plain.new_session(source="cli")
    plain.append(p)
    d = plain.delegate(p)
    d2 = plain.rotate(d, 1, 1)
    assert "_delegate_from" not in json.loads(dict((i, m) for i, _, m in sessions(plain))[d2] or "{}")


def test_f4_orphaned_rotation_keeps_the_inherited_marker(tmp_path, r4):
    """groups-paths N1: D leaves this state.db (a profile move); D2 stays with parent NULL and _delegate_from P."""
    sim, ids = lineage(tmp_path, r4)
    sim.move_session(ids["d"])
    row = {i: (p, json.loads(m or "{}")) for i, p, m in sessions(sim)}[ids["d2"]]
    assert row == (None, {"_compressed_from": ids["d"], "_delegate_from": ids["p"]})
    snap = sim.backup("b")
    c = sqlite3.connect(snap.path)
    try:  # the backup shows no link (parent NULL); only the marker names the gone parent's parent
        assert c.execute("SELECT parent_session_id FROM sessions WHERE id = ?", (ids["d2"],)).fetchone() == (None,)
        assert c.execute("SELECT COUNT(*) FROM sessions WHERE id = ?", (ids["d"],)).fetchone() == (0,)
    finally:
        c.close()
    assert snap.links[ids["d2"]] == (ids["d"], "continuation")  # the ground truth keeps the link


def test_f4_v16_tags_an_orphaned_older_sub_agent(tmp_path, r4):
    """groups-paths N2: an older Hermes's sub-agent (no _delegate_from) whose parent left is tagged '__orphaned__' by
    the pinned Hermes's data migrations; a parented one is tagged with its parent (v16's first statement)."""
    sim = sim_r4(tmp_path, r4, v16=True)
    p = sim.new_session(source="cli")
    sim.append(p)
    d = sim.delegate(p)
    sim.subagent_tool(d)
    q = sim.new_session(source="cli")
    sim.append(q)
    e = sim.delegate(q)
    assert json.loads(dict((i, m) for i, _, m in sessions(sim))[d] or "{}") == {}
    sim.move_session(p)
    changed = sim.upgrade_v16()
    assert json.loads(changed[d]) == {"_delegate_from": "__orphaned__"}
    assert json.loads(changed[e]) == {"_delegate_from": q}
    assert not sim.v16_pending


def _lean_worlds(tmp_path, r4):
    for seed in range(1, 80):
        sim = sim_r4(tmp_path, r4, seed=seed)
        p = sim.new_session(source="cli")
        sim.append(p, text=W, tool=False)
        for _ in range(3):
            sim.append(p, tool=False)
        new = sim.compact(p, 0, 1, lean=True)
        c = sim.con()
        try:
            summ = [r for r in sim.active(c, p) if r["content"].startswith("[CONTEXT COMPACTION")][0]
        finally:
            c.close()
        if summ["content"].find(W) > 4000:
            yield sim, p, summ, new


def _lean_world(tmp_path, r4):
    for world in _lean_worlds(tmp_path, r4):
        return world
    raise AssertionError("no lean summary quoting W past character 4,000 in 79 worlds")


def test_f4_lean_summary_quotes_user_words_verbatim(tmp_path, r4):
    sim, p, summ, _ = _lean_world(tmp_path, r4)
    text = summ["content"]
    assert "## User Messages (verbatim, newest first)" in text and "> " + W in text
    w_lm = next(i for i, m in sim.lms.items() if m.text == W)
    assert w_lm in sim.tags[(p, summ["id"])].carries


def test_f4_search_snippet_is_the_only_copy_of_w(tmp_path, r4):
    """derived F1: a lean rotation's summary quotes W past character 4,000 and W's conversation leaves this state.db
    (a profile move); session_search's discovery hit on the summary shows its message cut at 4,000 characters (no W)
    and W's words only in the FTS5 snippet with highlight marks; the tool row carries W."""
    found = 0
    for seed in range(1, 80):
        sim = sim_r4(tmp_path, r4, seed=seed)
        p = sim.new_session(source="cli")
        sim.append(p, text=W, tool=False)
        for _ in range(3):
            sim.append(p, tool=False)
        child = sim.rotate(p, 0, 1, lean=True)
        c = sim.con()
        try:
            summ = [r for r in sim.active(c, child) if r["content"].startswith("[CONTEXT COMPACTION")][0]
        finally:
            c.close()
        if summ["content"].find(W) <= 4000:
            continue
        sim.move_session(p)
        o_sid = sim.new_session(source="cli")
        sim.append(o_sid, tool=False)
        sim.rng.seed(5)
        out = sim.search_snippet(o_sid, (child, summ["id"]), words=3)
        c = sim.con()
        try:
            tool = c.execute("SELECT content FROM messages WHERE id = ?", (out["tool"],)).fetchone()[0]
        finally:
            c.close()
        data = json.loads(tool)
        assert data["mode"] == "discover"
        hits = [h for h in data["results"] if h.get("match_message_id") == summ["id"]]
        if not hits or not hs.carried_piece(W, hits[0]["snippet"].replace(">>>", "").replace("<<<", "")):
            continue
        hit = hits[0]
        assert ">>>" in hit["snippet"] and "<<<" in hit["snippet"]
        assert all(W not in (m.get("content") or "") for m in hit["messages"])
        rest = dict(hit, snippet="")
        if [k for k, v in rest.items() if hs.carried_piece(W, json.dumps(v, ensure_ascii=False))]:
            continue  # the session's title (W's first words) shows W too: not the snippet-only shape
        w_lm = next(i for i, m in sim.lms.items() if m.text == W)
        assert w_lm in sim.tags[(o_sid, out["tool"])].carries
        found += 1
    assert found, "no world where the summary's snippet is the only copy of W"


@pytest.mark.parametrize("shape", ["lines", "json"])
def test_f4_big_tool_is_hermes_persisted_preview(tmp_path, r4, shape):
    """tool_result_storage: the large result becomes the <persisted-output> block; the row carries W exactly when the
    preview shows a run of 16 of its characters."""
    seen = {True: 0, False: 0}
    for seed in range(1, 40):
        sim = sim_r4(tmp_path, r4, seed=seed)
        p = sim.new_session(source="cli")
        out_p = sim.append(p, text=W, tool=False)
        o_sid = sim.new_session(source="cli")
        sim.append(o_sid, tool=False)
        out = sim.big_tool(o_sid, (p, out_p["user"]), shape=shape)
        c = sim.con()
        try:
            tool = c.execute("SELECT content FROM messages WHERE id = ?", (out["tool"],)).fetchone()[0]
        finally:
            c.close()
        assert tool.startswith("<persisted-output>\nThis tool result was too large (")
        preview = tool.split("chars):\n", 1)[1]
        shown = hs.carried_piece(W, preview + "\n" + hs.unescaped(preview))
        w_lm = next(i for i, m in sim.lms.items() if m.text == W)
        assert (w_lm in sim.tags[(o_sid, out["tool"])].carries) == shown
        seen[shown] += 1
    assert seen[True] and seen[False], seen


def test_f4_arm_off_changes_nothing(tmp_path):
    """Without enable_round4: no round-4 operation is drawn, a rotation carries no fork marker, a delete orphans a
    delegate child (the pre-F4 simulator), a sub-agent gets _delegate_from."""
    sim = hs.Sim(str(tmp_path / "off"), 7)
    p = sim.new_session(source="cli")
    sim.append(p)
    d = sim.delegate(p)
    d2 = sim.rotate(d, 1, 1)
    cfg = {i: (par, json.loads(m or "{}")) for i, par, m in sessions(sim)}
    assert cfg[d] == (p, {"_delegate_from": p}) and "_delegate_from" not in cfg[d2][1]
    sim.delete_session(p)
    assert d in {i for i, _, _ in sessions(sim)}
    names = [sim.random_op() for _ in range(200)]
    assert not set(names) & set(hs.ROUND4_WEIGHTS)


def test_f4_a_result_carries_what_it_shows_and_is_no_copy_of_it(tmp_path, r4):
    """RECON-78: a session_search result (and a persisted large result) carries the messages it shows (a row showing
    W is a carrier of W), but is not their copy: withholding the result withholds its own words (plan 4.3, owner Q8
    (a), deviation 249), not every message it shows."""
    for sim, p, summ, _ in _lean_worlds(tmp_path, r4):
        o_sid = sim.new_session(source="cli")
        sim.append(o_sid, tool=False)
        out = sim.search_snippet(o_sid, (p, summ["id"]), words=3)
        tag = sim.tags[(o_sid, out["tool"])]
        shown = set(tag.carries) - {tag.origin}
        if not shown:
            continue
        assert sim.lineage(tag.origin) == {tag.origin}
        assert sim.leaks(tag, shown)  # a carrier of what it shows
        return
    raise AssertionError("no search result showing a message")


def test_f4_d65_a_read_result_carries_what_it_shows_and_is_no_copy_of_it(tmp_path, r4):
    """D-65 (13123), F4:sim_read_is_copy: in the round-4 arm a session_search read of a conversation showing W carries
    W (a carrier: withholding W holds it) but is not W's copy: withholding the read withholds its own words, not the
    messages it shows (RECON-78, plan 4.3, owner Q8 (a)). The arm-off read keeps the pre-F4 convention (parents)."""
    for arm in ("round4", "off"):
        sim = sim_r4(tmp_path / arm, r4) if arm == "round4" else hs.Sim(str(tmp_path / "off"), 1, uids="modern")
        p = sim.new_session(source="cli")
        sim.append(p, text=W, tool=False)
        o_sid = sim.new_session(source="cli")
        sim.append(o_sid, tool=False)
        out = sim.session_search(o_sid, p)
        tag = sim.tags[(o_sid, out["tool"])]
        w_lm = next(i for i, m in sim.lms.items() if m.text == W)
        assert w_lm in tag.carries and sim.leaks(tag, {w_lm})  # a carrier of what it shows
        if arm == "round4":
            assert sim.lineage(tag.origin) == {tag.origin}
        else:
            assert w_lm in sim.lineage(tag.origin)


def _read_of_a_quote(tmp_path, r4, at: int) -> tuple[hs.Sim, hs.Tag, int]:
    """W in conversation Q; conversation P holds one summary row quoting W verbatim at character `at`; another
    conversation reads P (session_search read: each message cut at 2,000 characters)."""
    sim = sim_r4(tmp_path, r4)
    q = sim.new_session(source="cli")
    sim.append(q, text=W, tool=False)
    w_lm = next(i for i, m in sim.lms.items() if m.text == W)
    p = sim.new_session(source="cli")
    text = "[CONTEXT COMPACTION] " + "y" * (at - 23) + "> " + W + "\n" + "z" * 300
    s_lm = sim.lm("assistant", text, parents=[w_lm], kind="summary")
    sim.write(lambda c: sim.insert(c, p, "assistant", text, sim.tick(), sim.new_uid(),
                                   hs.Tag(s_lm, frozenset({s_lm, w_lm}))))
    o_sid = sim.new_session(source="cli")
    sim.append(o_sid, tool=False)
    out = sim.session_search(o_sid, p)
    return sim, sim.tags[(o_sid, out["tool"])], w_lm


def test_f4_d65_a_read_shows_a_quote_cut_away_carries_nothing_of_it(tmp_path, r4):
    """D-65 (13123), F4:sim_read_cut_off: the read shows the summary cut at 2,000 characters, W's quote after the cut:
    no carrier of W. With the quote before the cut, a carrier."""
    sim, tag, w_lm = _read_of_a_quote(tmp_path / "after", r4, 2400)
    assert not sim.leaks(tag, {w_lm}), tag
    sim, tag, w_lm = _read_of_a_quote(tmp_path / "before", r4, 600)
    assert sim.leaks(tag, {w_lm}), tag
