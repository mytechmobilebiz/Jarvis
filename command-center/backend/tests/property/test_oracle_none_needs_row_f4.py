"""The oracle's O5 check 'none needs the withheld row' (fix round 4, step F4, D-61): round-3 releases N1 (S1: live,
file by file; S2: restore with the removals-only file). A hold decided on a backup that holds neither W2's own row nor
a uid copy of it, shown with 'none' while this installation knows W2's withhold, was compared with W2 nowhere.
Self-tests on crafted states (no database): the S1/S2 shape is reported; 'later_withhold', a withhold not known here
and W2 in the decided backup are not; RECON-47's case (W2's row in the backup, changed) is not judged. Each guard has a
mutant in docs/rebuild-062/progress/F4-mutation/f4mut.py that these tests kill. Synthetic text only."""

from __future__ import annotations

from . import oracle as o
from . import selftest_kit as k

W1 = "Please rewrite the landing page copy for the team meeting."
W2 = "Please double check the partner agreement before lunch."


def _s1(tmp, *, w2_in_dx: bool = False):
    """A withholds W1 (decision d). Conversation C (W2) is created later and withheld on the test copy; JARVIS deletes
    C. Live imports dx (C gone, X new in A: W2's words, independent) and the second file names W2."""
    w = k.world(tmp)
    a = w.session()
    r1, _ = w.row(a, "user", W1)
    w.row(a, "assistant", "Done, the landing page copy is ready.")
    d = w.sim.backup("d")
    c = w.session()
    r2, _ = w.row(c, "user", W2)
    d1b = w.sim.backup("d1b")
    if not w2_in_dx:
        w.sim.delete_session(c)
    x, _ = w.row(a, "user", W2)  # a repeat of W2's words, not a copy (ground truth independent)
    dx = w.sim.backup("dx")
    return w, a, c, r1, r2, x, d, d1b, dx


def _state(w, a, c, r1, r2, x, d, d1b, dx, *, known_w2: bool = True, rel=("none",), one_click=True):
    rows = k.cc_rows(dx, withheld={(a, r1), (a, x)})
    run = k.run_of(w, dx, d, dx)
    w1 = k.withhold(run, rows, a, r1)
    rows_b = k.cc_rows(d1b)
    w2 = k.withhold(run, rows_b, c, r2)
    rx = next(r for r in rows if r["source_message_id"] == str(x))
    stones = [k.stone(next(r for r in rows if r["source_message_id"] == str(r1)), review="withheld"),
              k.stone(rx, via=o.GROUP_VIAS_C[0], anchor=w1.key, relations=list(rel), decided_on=dx.sha256)]
    if known_w2:
        stones.append({"source_key": w2.key, "source_session_id": c, "source_row_id": str(r2), "role": "user",
                       "review": "withheld", "via": "", "anchor_key": "", "relations": [], "decided_on": ""})
    st = k.state(rows, stones)
    return run, st, [k.hold(rx, list(rel), one_click=one_click)]


def test_f4_o5_s1_none_while_w2_came_with_the_file_and_no_row_here_is_reported(tmp_path):
    """F4:oracle_none_needs_row_off: the stale 'none' of round-3 releases N1 S1/S2 must be reported."""
    w, a, c, r1, r2, x, d, d1b, dx = _s1(tmp_path)
    run, st, holds = _state(w, a, c, r1, r2, x, d, d1b, dx)
    o.check_none_needs_row(run, "self-test", holds, st, dx)
    assert any("compared nowhere (N-A)" in p for p in run.problems), run.problems


def test_f4_o5_s1_reported_through_check_c(tmp_path):
    """F4:oracle_none_needs_row_unwired: check_c runs the check on the holds it is given."""
    w, a, c, r1, r2, x, d, d1b, dx = _s1(tmp_path)
    run, st, holds = _state(w, a, c, r1, r2, x, d, d1b, dx)
    st["copies"] = []
    o.check_c(run, "self-test", st, k.groups(members={a}), dx, holds)
    assert any("compared nowhere (N-A)" in p for p in run.problems), run.problems


def test_f4_o5_control_later_withhold_is_honest(tmp_path):
    w, a, c, r1, r2, x, d, d1b, dx = _s1(tmp_path)
    run, st, holds = _state(w, a, c, r1, r2, x, d, d1b, dx, rel=("later_withhold",), one_click=False)
    o.check_none_needs_row(run, "self-test", holds, st, dx)
    assert not run.problems, run.problems


def test_f4_o5_control_a_withhold_not_known_here_is_not_judged(tmp_path):
    """Before the second file, live knows W1 only: 'none' against W1 is not judged by this check."""
    w, a, c, r1, r2, x, d, d1b, dx = _s1(tmp_path)
    run, st, holds = _state(w, a, c, r1, r2, x, d, d1b, dx, known_w2=False)
    o.check_none_needs_row(run, "self-test", holds, st, dx)
    assert not run.problems, run.problems


def test_f4_o5_control_w2_row_in_the_decided_backup_is_left_to_the_relation_check(tmp_path):
    """W2's row in the backup the hold was decided on: in hand; check_evidence's O5 judges the relation, not this."""
    w, a, c, r1, r2, x, d, d1b, dx = _s1(tmp_path, w2_in_dx=True)
    run, st, holds = _state(w, a, c, r1, r2, x, d, d1b, dx)
    o.check_none_needs_row(run, "self-test", holds, st, dx)
    assert not run.problems, run.problems


def test_f4_o5_a_backup_another_installation_imported_does_not_count(tmp_path):
    """F4:oracle_none_needs_row_any_install: d1b (W2's row) was imported on the test copy, not on live (run.imported
    holds it, run.scope does not): live's 'none' decided on dx is still reported."""
    w, a, c, r1, r2, x, d, d1b, dx = _s1(tmp_path)
    run, st, holds = _state(w, a, c, r1, r2, x, d, d1b, dx)
    run.imported.insert(0, d1b)
    run.scope = [x for x in run.imported if x is not d1b]
    o.check_none_needs_row(run, "self-test", holds, st, dx)
    assert any("compared nowhere (N-A)" in p for p in run.problems), run.problems


def test_f4_o5_control_w2_came_with_an_import_of_this_installation(tmp_path):
    """F4:oracle_none_needs_row_decided_only: the hold's stone names dx (decided_on can be the backup its row was
    stored from, RECON-20), but this installation imported d1b with W2's row: W2 was in hand, not judged here."""
    w, a, c, r1, r2, x, d, d1b, dx = _s1(tmp_path)
    run, st, holds = _state(w, a, c, r1, r2, x, d, d1b, dx)
    run.imported.insert(0, d1b)
    run.scope = list(run.imported)
    o.check_none_needs_row(run, "self-test", holds, st, dx)
    assert not run.problems, run.problems
