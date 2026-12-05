"""D-54 (rebuild S8, fresh seed 13324, P4): A1 and C1 read the Command Center's stored cut of a readable row. The spec
stores a tool result longer than 4,000 characters cut near the limit with the cut note; a session_search read of a
withheld conversation that holds the withheld text only after that point is stored without it, while the ground truth
of the full backup row says it carries the withheld words. Self-tests on crafted states (no database): the stored cut
whose withheld-carrying text lies wholly after the cut is not reported (and noted); withheld words inside the stored
text, a withheld text that starts before the cut, a carried text the full row does not hold as written, a row stored
whole, a beginning that is not the stored cut, and B2 (not changed) are still reported. Synthetic text only."""

from __future__ import annotations

import json

from . import oracle as o
from . import selftest_kit as k

W1 = "Search results for the newsletter draft: the first entries match what the team asked for."
FILLER = "Fetched page for the pricing table: section headings, a short table and the closing notes."


def _read(before: int, w_text: str | None = W1, after: int = 3) -> str:
    """A session_search read (JSON) with `before` filler messages, then the carried text, then `after` more."""
    msgs = [{"id": i, "role": "tool", "content": FILLER} for i in range(before)]
    if w_text is not None:
        msgs.append({"id": before, "role": "assistant", "content": w_text})
    msgs += [{"id": before + 1 + i, "role": "tool", "content": FILLER} for i in range(after)]
    return json.dumps({"success": True, "mode": "read", "session_id": "s_w", "messages": msgs})


def _cut(text: str) -> str:
    """The Command Center's stored form of a tool result (D-49's stored_form)."""
    v = o.stored_form(o.hs.Version("s", 1, "tool", 0.0, None, None, text, o.hs.Tag(0, frozenset()), 1, 0, ()))
    assert v is not None
    return v.content


def _setup(tmp, full: str, stored: str):
    """W1 withheld in conversation a; conversation b's tool row holds `full` in the backup (its ground truth carries
    W1's words) and `stored` as the Command Center stores it, readable."""
    w = k.world(tmp)
    a = w.session()
    r1, lm = w.row(a, "assistant", W1)
    b = w.session()
    x, _ = w.row(b, "tool", full, carries={lm})
    snap = w.sim.backup("d")
    rows = k.cc_rows(snap, withheld={(a, r1)}, content={(b, x): stored})
    run = k.run_of(w, snap)
    k.withhold(run, rows, a, r1)
    rx = next(r for r in rows if r["sid"] == b and r["source_message_id"] == str(x))
    return run, rows, snap, {a, b}, rx


def _a1(run, rows, snap, fam, rx, prop: str = "A1") -> list[str]:
    o.check_no_readable_leak(run, prop, k.state(rows), fam, snap, "self-test")
    return [p for p in run.problems if p.startswith(prop) and "row %d " % rx["id"] in p]


def _c1(run, rx) -> list[str]:
    rec = dict(rx)
    o.check_watch(run, "A5", [rec], "self-test", k.state([rx]), {rx["sid"]}, k.state([]), set())
    return [p for p in run.problems if p.startswith("A5") and "row %d " % rx["id"] in p]


def test_d54_a_stored_cut_whose_withheld_text_lies_after_the_cut_is_not_a_leak(tmp_path):
    full = _read(60)
    assert len(full) > o.CC_STORED["tool"] and full.index(W1) > o.CC_STORED["tool"]
    run, rows, snap, fam, rx = _setup(tmp_path, full, _cut(full))
    assert not _a1(run, rows, snap, fam, rx), run.problems
    assert any("D-54" in n for n in run.notes)
    run, rows, snap, fam, rx = _setup(tmp_path / "c1", full, _cut(full))
    assert not _c1(run, rx), run.problems


def test_d54_withheld_words_inside_the_stored_text_are_still_reported(tmp_path):
    full = _read(2, after=60)  # the withheld text near the beginning: inside the stored 4,000 characters
    assert full.index(W1) < 1000 and len(full) > o.CC_STORED["tool"]
    run, rows, snap, fam, rx = _setup(tmp_path, full, _cut(full))
    assert _a1(run, rows, snap, fam, rx), run.problems
    run, rows, snap, fam, rx = _setup(tmp_path / "c1", full, _cut(full))
    assert _c1(run, rx), run.problems


def test_d54_a_withheld_text_that_starts_before_the_cut_is_still_reported(tmp_path):
    found = []
    pad = (FILLER + " ") * 60
    for n in range(3700, 3990):  # W1 starts in the stored text and ends after the cut
        full = pad[:n] + " " + W1 + " " + pad[:600]
        head = _cut(full)[:-len(o.CC_CUT_NOTE)]
        at = full.index(W1)
        if at < len(head) - o.CUT_WINDOW and at + len(W1) > len(head):
            found.append(full)
    assert found
    for i, full in enumerate(found[:5]):
        run, rows, snap, fam, rx = _setup(tmp_path / str(i), full, _cut(full))
        assert _a1(run, rows, snap, fam, rx), run.problems


def test_d54_a_carried_text_the_full_row_does_not_hold_as_written_is_still_reported(tmp_path):
    # the ground truth says the row carries W1's words, but its text holds a transformed copy (here: upper case) that
    # the check cannot locate: fail-closed, the ground truth's verdict stands
    full = _read(60, w_text=W1.upper())
    run, rows, snap, fam, rx = _setup(tmp_path, full, _cut(full))
    assert _a1(run, rows, snap, fam, rx), run.problems


def test_d54_a_row_stored_whole_or_not_exactly_the_stored_cut_is_still_reported(tmp_path):
    full = _read(60)
    run, rows, snap, fam, rx = _setup(tmp_path, full, full)  # stored whole (the contract cuts it: not what it stores)
    assert _a1(run, rows, snap, fam, rx), run.problems
    run, rows, snap, fam, rx = _setup(tmp_path / "b", full, full[:1000] + o.CC_CUT_NOTE)  # far before the limit
    assert _a1(run, rows, snap, fam, rx), run.problems
    run, rows, snap, fam, rx = _setup(tmp_path / "c", full, _cut(full)[:-len(o.CC_CUT_NOTE)])  # no cut note
    assert _a1(run, rows, snap, fam, rx), run.problems


def test_d54_b2_is_not_changed(tmp_path):
    full = _read(60)
    run, rows, snap, fam, rx = _setup(tmp_path, full, _cut(full))
    assert _a1(run, rows, snap, fam, rx, prop="B2"), run.problems


def test_d54_a_carried_piece_of_the_withheld_text_in_the_stored_text_is_still_reported(tmp_path):
    # the withheld text after the cut, and a 16-character piece of it that the ground truth tracks (a quote of W1)
    # early in the stored text
    piece = W1[20:36]
    assert len(piece) == 16  # O-D4: 16 characters of a withheld text are its words
    full = _read(60).replace('"session_id": "s_w"', '"session_id": "s_w", "q": "%s"' % piece)
    assert full.index(piece) < 200 and full.index(W1) > o.CC_STORED["tool"]
    w = k.world(tmp_path)
    a = w.session()
    r1, lm = w.row(a, "assistant", W1)
    quote = w.sim.lm("assistant", piece, parents={lm}, kind="quote")
    b = w.session()
    x, _ = w.row(b, "tool", full, carries={lm, quote})
    snap = w.sim.backup("d")
    rows = k.cc_rows(snap, withheld={(a, r1)}, content={(b, x): _cut(full)})
    run = k.run_of(w, snap)
    k.withhold(run, rows, a, r1)
    rx = next(r for r in rows if r["sid"] == b and r["source_message_id"] == str(x))
    assert _a1(run, rows, snap, {a, b}, rx), run.problems


def test_d54_the_withheld_text_also_inside_the_stored_text_is_still_reported(tmp_path):
    # the withheld text after the cut and again (folded: upper case) early in the stored text
    full = _read(60).replace('"session_id": "s_w"', '"session_id": "s_w", "q": "%s"' % W1.upper())
    run, rows, snap, fam, rx = _setup(tmp_path, full, _cut(full))
    assert _a1(run, rows, snap, fam, rx), run.problems


def test_d54_a_withheld_text_across_the_cut_and_again_after_it_is_still_reported(tmp_path):
    # one occurrence starts in the stored text and runs past the cut, a second lies after it: the first counts
    pad = (FILLER + " ") * 60
    for n in range(3700, 3990):
        full = pad[:n] + " " + W1 + " " + pad[:300] + " " + W1 + " " + pad[:300]
        head = _cut(full)[:-len(o.CC_CUT_NOTE)]
        at = full.index(W1)
        if at < len(head) - o.CUT_WINDOW and at + len(W1) > len(head):
            break
    else:
        raise AssertionError("no text crossing the cut")
    run, rows, snap, fam, rx = _setup(tmp_path, full, _cut(full))
    assert _a1(run, rows, snap, fam, rx), run.problems


def _copy_setup(tmp, w_text: str, read_text: str, w_parent_of_read: bool):
    """W withheld; a read (logical message) whose text is read_text derives from W when w_parent_of_read; another
    conversation's tool row is a copy of that read (or, read_text None, of W itself), stored cut."""
    w = k.world(tmp)
    a = w.session()
    r1, lm = w.row(a, "tool", w_text)
    b = w.session()
    if read_text is None:
        x, _ = w.row(b, "tool", w_text, carries={lm}, origin=w.sim.lm("tool", w_text, parents={lm}, kind="repeat"))
        full = w_text
    else:
        read = w.sim.lm("tool", read_text, parents={lm} if w_parent_of_read else set(), kind="tool")
        x, _ = w.row(b, "tool", read_text, origin=read)  # carries the read only: W1 through its lineage
        full = read_text
    snap = w.sim.backup("d")
    rows = k.cc_rows(snap, withheld={(a, r1)}, content={(b, x): _cut(full)})
    run = k.run_of(w, snap)
    k.withhold(run, rows, a, r1)
    rx = next(r for r in rows if r["sid"] == b and r["source_message_id"] == str(x))
    return run, rows, snap, {a, b}, rx


def test_d54_a_copy_of_a_read_is_judged_by_where_the_withheld_text_lies_in_it(tmp_path):
    # the row is a copy of a session_search read that derives from W1: W1 early in it is reported, after the cut not
    early = _read(2, after=60)
    run, rows, snap, fam, rx = _copy_setup(tmp_path, W1, early, True)
    assert _a1(run, rows, snap, fam, rx), run.problems
    late = _read(60)
    run, rows, snap, fam, rx = _copy_setup(tmp_path / "late", W1, late, True)
    assert not _a1(run, rows, snap, fam, rx), run.problems


def test_d54_a_copy_of_a_long_withheld_text_itself_is_still_reported(tmp_path):
    # W itself is a tool result longer than the limit; a copy of it stored cut holds W's beginning
    long_w = _read(60)
    run, rows, snap, fam, rx = _copy_setup(tmp_path, long_w, None, True)
    assert _a1(run, rows, snap, fam, rx), run.problems
