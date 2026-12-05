"""C1 (A5) for released rows waiting on the test copy (rebuild S8, fresh seed 13159, F4 of the S6 triage).

- D-55: RECON-57's excuse (a row the admin released waits on the test copy because the decision backup no longer holds
  it; live, which stored it from an earlier backup, shows exactly the released text) read only rows with a text. A
  released assistant tool call has none: live shows it with no text and exactly the tool calls released for that very
  row. A call that differs, a call no release recorded, a released row that had a text, and a row the decision backup
  holds are still reported.
- D-56: the test copy's admin released a row (waiting, no text) before a later withhold made it a carrier; live, which
  imported with that withhold already made, holds it. Both show nothing; the ground truth says the row carries withheld
  words. Still reported: a row that carries none, live showing the row, a test-copy row that is not released.
No database; synthetic text only."""

from __future__ import annotations

import dataclasses
import json

from . import oracle as o
from . import selftest_kit as k

W1 = "Quick summary of the onboarding checklist: on track, no blockers today."
CALLS = json.dumps([{"id": "call_1", "type": "function", "function": {"name": "web_fetch", "arguments": "{}"}}])
OTHER_CALLS = [{"name": "web_fetch", "arguments": "{\"url\": \"https://example.invalid/pricing\"}"}]
RELEASED_AT = {"released_at": "2026-11-19T11:24:17+00:00"}


def _world(tmp, *, carrier_text: str = W1, carries: bool = True):
    w = k.world(tmp)
    a = w.session()
    r1, lm = w.row(a, "assistant", W1)
    b = w.session()
    x, _ = w.row(b, "assistant", "", calls=CALLS)
    y, _ = w.row(b, "tool", carrier_text, carries={lm} if carries else None)
    older = w.sim.backup("tc1")
    decision = dataclasses.replace(older, rows={key: v for key, v in older.rows.items() if key[0] != b},
                                   sha256="d" * 64)
    run = k.run_of(w, decision, older, decision)
    live = k.cc_rows(older, withheld={(a, r1)})
    k.withhold(run, live, a, r1)
    return run, live, decision, (b, x), (b, y)


def _row(rows, key):
    return next(r for r in rows if (r["sid"], int(r["source_message_id"])) == key)


def _waiting(row, released: bool = True):
    return dict(row, content="", withheld=True, tool_calls=None,
                flags={"withheld_by_admin": dict({"via": "held with its conversation: an uncertain link to a withheld "
                                                         "conversation", "review": "pending"},
                                                 **(RELEASED_AT if released else {}))})


def _c1(run, tc_row, live_row, decision, stones=()):
    o.compare_c1(run, "A5", k.state([tc_row], list(stones)), k.state([live_row]), k.state([live_row]),
                 k.state([live_row]), decision)
    return [p for p in run.problems if p.startswith("A5")]


# --- D-55: a released row with no text --------------------------------------------------------------------------------

def _d55(tmp, *, live_calls=None, texts=("",), calls=(CALLS,), in_decision=False, live_text=""):
    run, live, decision, x, _ = _world(tmp)
    if in_decision:
        decision = run.imported[0]
    rx = _row(live, x)
    if live_calls is not None:
        rx = dict(rx, tool_calls=live_calls)
    rx = dict(rx, content=live_text)
    run.released[rx["source_key"]] = list(texts)
    if calls is not None:
        run.released_calls[rx["source_key"]] = [o.calls_key(c) for c in calls]
    return _c1(run, _waiting(rx), rx, decision)


def test_d55_a_released_tool_call_with_no_text_equals_live_showing_exactly_the_released_calls(tmp_path):
    assert _d55(tmp_path) == []
    # the Command Center's stored form of the same calls ({name, arguments})
    assert _d55(tmp_path / "cc", live_calls=[{"name": "web_fetch", "arguments": "{}"}]) == []


def test_d55_other_calls_unrecorded_calls_a_released_text_or_a_row_the_decision_holds_are_still_reported(tmp_path):
    assert _d55(tmp_path / "a", live_calls=OTHER_CALLS)  # live shows calls the release did not cover
    assert _d55(tmp_path / "b", calls=None)  # no release of these calls recorded
    assert _d55(tmp_path / "c", texts=("Fetched the pricing page.",))  # the released row had a text: live shows none
    assert _d55(tmp_path / "d", in_decision=True)  # the test copy's next import must have brought the row back
    assert _d55(tmp_path / "e", live_text="Fetched the pricing page.")  # a text no release covers


def test_d55_rows_with_a_text_keep_recon_57_s_check(tmp_path):
    run, live, decision, _, y = _world(tmp_path, carries=False, carrier_text="Search results for the pricing table.")
    ry = _row(live, y)
    run.released[ry["source_key"]] = [ry["content"]]
    assert _c1(run, _waiting(ry), ry, decision) == []
    run, live, decision, _, y = _world(tmp_path / "b", carries=False, carrier_text="Search results for the table.")
    ry = _row(live, y)
    run.released[ry["source_key"]] = ["Another text entirely, released for this row."]
    assert _c1(run, _waiting(ry), ry, decision)


# --- D-56: live holds a carrier the test copy released before the later withhold -------------------------------------

def _d56(tmp, *, carries=True, live_shows=False, released=True, live_text=""):
    run, live, decision, _, y = _world(tmp, carries=carries)
    ry = _row(live, y)
    held = dict(ry, content=live_text, withheld=not live_shows,
                flags={} if live_shows else {"withheld_by_admin": {"via": "carries the withheld text",
                                                                   "review": "pending"}})
    if live_shows:
        held["content"] = live_text or ry["content"]
    tc_row = _waiting(ry, released)
    stones = [] if released else [k.stone(tc_row, via="held with its conversation")]
    return _c1(run, tc_row, held, decision, stones)


def test_d56_live_holding_a_carrier_the_test_copy_released_before_the_withhold_is_not_c1_s(tmp_path):
    assert _d56(tmp_path) == []


def test_d56_a_row_carrying_nothing_live_showing_the_row_or_an_unreleased_test_copy_row_is_still_reported(tmp_path):
    assert _d56(tmp_path / "a", carries=False)  # the ground truth: no withheld words, live over-holds
    assert _d56(tmp_path / "b", live_shows=True)  # live shows the row (A1 reports the leak too)
    assert _d56(tmp_path / "c", released=False)  # the test copy's row is still a pending hold
    assert _d56(tmp_path / "d", live_text="Some text live shows although it says withheld.")


# --- D-57: a stale row only live stores, held, carrying withheld words ------------------------------------------------

def _d57(tmp, *, carries=True, live_shows=False, in_decision=False):
    run, live, decision, _, y = _world(tmp, carries=carries)
    if in_decision:
        decision = run.imported[0]
    ry = _row(live, y)
    held = dict(ry, content=ry["content"] if live_shows else "", withheld=not live_shows,
                flags={} if live_shows else {"withheld_by_admin": {"via": "held with its conversation: a withheld "
                                                                          "conversation group", "review": "pending"}})
    o.compare_c1(run, "A5", k.state([]), k.state([held]), k.state([]), k.state([held]), decision)
    return [p for p in run.problems if p.startswith("A5")]


def test_d57_a_stale_row_only_live_stores_held_and_carrying_withheld_words_is_not_c1_s(tmp_path):
    assert _d57(tmp_path) == []


def test_d57_a_stale_row_carrying_nothing_shown_or_held_by_the_decision_backup_is_still_reported(tmp_path):
    assert _d57(tmp_path / "a", carries=False)  # an over-hold of a row that carries no withheld words
    assert _d57(tmp_path / "b", live_shows=True)  # live shows it
    assert _d57(tmp_path / "c", in_decision=True)  # the decision backup holds it: the test copy should store it


def test_d57_a_stale_row_one_of_whose_versions_carries_nothing_is_still_reported(tmp_path):
    # live's history stored the row from a backup the test copy never imported; JARVIS later pruned it in place (the
    # stub carries nothing): the blank held row could be either version, so the difference stays reported
    w = k.world(tmp_path)
    a = w.session()
    r1, lm = w.row(a, "assistant", W1)
    b = w.session()
    y, _ = w.row(b, "tool", W1, carries={lm})
    older = w.sim.backup("live-history")
    assert w.sim.prune(b, y) is not None
    w.sim.backup("pruned")
    decision = dataclasses.replace(older, rows={key: v for key, v in older.rows.items() if key[0] != b},
                                   sha256="d" * 64)
    run = k.run_of(w, decision, decision)  # the test copy imported only the decision backup
    live = k.cc_rows(older, withheld={(a, r1)})
    k.withhold(run, live, a, r1)
    assert len(w.sim.versions_of(b, y)) == 2
    ry = _row(live, (b, y))
    held = dict(ry, content="", withheld=True,
                flags={"withheld_by_admin": {"via": "held with its conversation: a withheld conversation group",
                                             "review": "pending"}})
    o.compare_c1(run, "A5", k.state([]), k.state([held]), k.state([]), k.state([held]), decision)
    assert [p for p in run.problems if p.startswith("A5")]
