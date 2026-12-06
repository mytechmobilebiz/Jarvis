"""D-62 (fix round 4, round-4 arm; consolidation C1): live is judged against the withholds it knows. Until the second
decisions file reaches live, live knows the first file's withholds only; from the import that brings the second file
on, W2's words are W2's to hold, and every check after it judges every withhold. These self-tests pin both halves:
the narrowing is lifted (close() puts every withhold back, the same list), it keeps the first file's withholds (never
judges nothing), it is a no-op without two files, and the live loop scopes only the plain imports before the second
file (the import with the second file and every later check judge W2 too). Each guard has a mutant in
docs/rebuild-062/progress/C1-mutation/c1rows.py (C1:d62_*) that these tests kill. No database, synthetic objects."""

from __future__ import annotations

import ast
import inspect
from types import SimpleNamespace

from . import scenario


def _run(n: int) -> SimpleNamespace:
    return SimpleNamespace(withholds=[SimpleNamespace(key="w%d" % i) for i in range(n)])


def test_d62_live_is_judged_against_the_first_files_withholds_until_the_second_file():
    run = _run(3)
    full = run.withholds
    scope = scenario.first_file_withholds(run, {"n_w1": 1})
    assert [w.key for w in run.withholds] == ["w0"]  # the first file's withholds, never none
    scope.close()
    assert run.withholds is full and [w.key for w in run.withholds] == ["w0", "w1", "w2"]
    scope.close()  # idempotent
    assert run.withholds is full


def test_d62_the_narrowing_is_lifted_for_every_check_after_it():
    run = _run(2)
    full = run.withholds
    for _ in range(3):  # the scenario scopes several checks in turn: each one ends with every withhold back
        s = scenario.first_file_withholds(run, {"n_w1": 1})
        assert len(run.withholds) == 1
        s.close()
        assert run.withholds is full and len(run.withholds) == 2


def test_d62_no_two_files_or_no_second_withhold_changes_nothing():
    for two in (None, {"n_w1": None}, {"n_w1": 2}, {"n_w1": 5}):
        run = _run(2)
        full = run.withholds
        s = scenario.first_file_withholds(run, two)
        assert run.withholds is full and len(run.withholds) == 2
        s.close()
        assert run.withholds is full


def _live_loop_scopes() -> list[ast.Call]:
    """The first_file_withholds calls inside the scenario's live loop over two['live'] (file by file)."""
    tree = ast.parse(inspect.getsource(scenario))
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.For, ast.AsyncFor)) and isinstance(node.iter, ast.Subscript) and \
                ast.unparse(node.iter) == "two['live']":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and ast.unparse(sub.func) == "first_file_withholds":
                    calls.append(sub)
    return calls


def test_d62_the_import_with_the_second_file_judges_w2_too():
    calls = _live_loop_scopes()
    assert calls, "the live loop over the second file's imports scopes its checks"
    for c in calls:
        arg = c.args[1]
        # only a plain import before the second file is scoped: with the file (dec) the scope is None (no-op)
        assert isinstance(arg, ast.IfExp) and ast.unparse(arg) == "two if not dec else None", ast.unparse(arg)
