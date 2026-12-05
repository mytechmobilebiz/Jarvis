"""The scenario's review of what the next import listed (fix round 4, step F4, D-63; round-4 arm, 13481 / 13487): an
admin's keep makes a carrier's conversation a group conversation, the documented next import then holds an orphaned
conversation whose inherited fork marker names it (an uncertain link, O-D1), and the export waits for those rows. The
admin reviews every hold the next import listed; A3 checks its evidence first. Self-tests on crafted states (no
database): listed holds are reviewed (released only when the ground truth calls them independent), also a row held
again for the same group or for another one (13514, 13049), a hold whose evidence is wrong is still reported (A3),
and the rounds are bounded (what is still listed stays for A5). Each guard has a mutant in
docs/rebuild-062/progress/F4-mutation/f4mut.py that these tests kill. Synthetic text only."""

from __future__ import annotations

from typing import Any

import pytest

from . import scenario
from . import selftest_kit as k

W = "Please ring Zebulon about the orchard lease renewal before Thursday."


class _Resp:
    status_code = 200
    text = ""


class _Api:
    """Held for review as the Command Center lists it, call after call (the last list repeats); keep and release
    recorded."""

    def __init__(self, lists: list[list[dict[str, Any]]]) -> None:
        self.lists = lists
        self.calls: list[tuple[str, Any]] = []
        self.untyped = None

    async def holds(self) -> list[dict[str, Any]]:
        return self.lists.pop(0) if len(self.lists) > 1 else self.lists[0]

    async def release(self, rid: Any) -> _Resp:
        self.calls.append(("release", rid))
        return _Resp()

    async def keep(self, rid: Any) -> _Resp:
        self.calls.append(("keep", rid))
        return _Resp()


def _world(tmp, monkeypatch):
    """W in A. B: an orphaned conversation an uncertain link holds: an independent row and a row quoting W."""
    w = k.world(tmp)
    a = w.session()
    r1, lm = w.row(a, "user", W)
    w.row(a, "assistant", "Noted, I will remind you.")
    b = w.session()
    ind, _ = w.row(b, "user", "What is the weather like in the harbour this afternoon?")
    der, _ = w.row(b, "assistant", "Earlier you said: " + W, carries={lm})
    snap = w.sim.backup("d")
    rows = k.cc_rows(snap, withheld={(a, r1), (b, ind), (b, der)})
    run = k.run_of(w, snap)
    w1 = k.withhold(run, rows, a, r1)
    by = {int(r["source_message_id"]): r for r in rows}
    stones = [k.stone(by[r1], review="withheld")] + [
        k.stone(by[x], via="held with its conversation: an uncertain link to a withheld conversation", anchor=w1.key,
                relations=["uncertain"], decided_on=snap.sha256) for x in (ind, der)]
    st = k.state(rows, stones)

    async def _state() -> dict[str, Any]:
        return st

    imports: list[Any] = []

    async def _import(snap_: Any, **kw: Any) -> dict[str, Any]:
        imports.append(snap_)
        return {}

    monkeypatch.setattr(scenario, "state", _state)
    run.import_ = _import  # type: ignore[method-assign]
    return run, snap, by[ind], by[der], imports


async def test_f4_d63_what_the_next_import_listed_is_reviewed(tmp_path, monkeypatch):
    """F4:scenario_next_review_off: the uncertain holds the next import listed are kept or released as the ground
    truth says, then the next import again."""
    run, snap, ind, der, imports = _world(tmp_path, monkeypatch)
    api = _Api([[k.hold(ind, ["uncertain"], uncertain=True), k.hold(der, ["uncertain"], uncertain=True)], []])
    run.api = api  # type: ignore[assignment]
    left = await scenario.review_next_listed(run, set(), snap, [], "self-test")
    assert left == 0
    assert sorted(api.calls) == [("keep", der["id"]), ("release", ind["id"])], api.calls
    assert imports == [snap]


async def test_f4_d63_a_hold_listed_again_for_the_same_group_is_reviewed_again(tmp_path, monkeypatch):
    """F4:scenario_next_review_skip_seen (13514, RECON-83): a row whose hold the admin reviewed for this group is held
    for it again (another group's hold of the row was released in between): Held for review lists it, the export
    waits on it, the admin reviews it again."""
    run, snap, ind, der, imports = _world(tmp_path, monkeypatch)
    again = k.hold(der, ["uncertain"], uncertain=True, withheld_message={"id": 1})
    api = _Api([[again], []])
    run.api = api  # type: ignore[assignment]
    left = await scenario.review_next_listed(run, {scenario.seen_key(again)}, snap, [], "self-test")
    assert left == 0 and api.calls == [("keep", der["id"])] and imports == [snap], api.calls
    assert any("1 of them reviewed before" in n for n in run.notes), run.notes


async def test_f4_d63_a_row_held_again_for_another_group_is_reviewed(tmp_path, monkeypatch):
    """(13049) an uncertain conversation in two groups; the admin released a row for one group, the next import holds
    it for the other (RECON-60's S3): a new hold, reviewed (the export waits on it)."""
    run, snap, ind, der, imports = _world(tmp_path, monkeypatch)
    api = _Api([[k.hold(ind, ["uncertain"], uncertain=True, withheld_message={"id": 2})], []])
    run.api = api  # type: ignore[assignment]
    seen = {scenario.seen_key(k.hold(ind, ["uncertain"], uncertain=True, withheld_message={"id": 1}))}
    left = await scenario.review_next_listed(run, seen, snap, [], "self-test")
    assert left == 0 and api.calls == [("release", ind["id"])] and imports == [snap], api.calls


async def test_f4_d63_wrong_evidence_on_a_listed_hold_is_reported(tmp_path, monkeypatch):
    """F4:scenario_next_review_no_a3: 'none' on a row quoting W, listed by the next import, is an A3 problem."""
    run, snap, ind, der, imports = _world(tmp_path, monkeypatch)
    api = _Api([[k.hold(der, ["none"])], []])
    run.api = api  # type: ignore[assignment]
    await scenario.review_next_listed(run, set(), snap, [], "self-test")
    assert any(p.startswith("A3 ") for p in run.problems), run.problems


@pytest.mark.parametrize("rounds", [scenario.NEXT_REVIEW_ROUNDS])
async def test_f4_d63_rounds_are_bounded_and_what_stays_is_left_for_a5(tmp_path, monkeypatch, rounds):
    """F4:scenario_next_review_unbounded: a Command Center that lists a new hold at every import is not reviewed
    forever: after the rounds, what is still listed is counted and noted (the export's refusal is then A5's)."""
    run, snap, ind, der, imports = _world(tmp_path, monkeypatch)
    lists = [[k.hold(ind, ["uncertain"], uncertain=True)], [k.hold(der, ["uncertain"], uncertain=True)],
             [dict(k.hold(ind, ["uncertain"], uncertain=True), message=999)]]
    api = _Api(lists)
    run.api = api  # type: ignore[assignment]
    left = await scenario.review_next_listed(run, set(), snap, [], "self-test")
    assert left == 1 and len(imports) == rounds
    assert any("still listed after 2 review rounds" in n for n in run.notes), run.notes


async def test_f4_d63_start_up_sweep_label_with_w_in_the_backup_is_reported(tmp_path, monkeypatch):
    """RECON-82's shape: a group hold the next import's start-up sweep listed 'not in this backup' while the backup it
    is decided on holds W: A3 reports it (the label claims W was not there to compare)."""
    run, snap, ind, der, imports = _world(tmp_path, monkeypatch)
    api = _Api([[k.hold(ind, ["not_in_backup"])], []])
    run.api = api  # type: ignore[assignment]
    await scenario.review_next_listed(run, set(), snap, [], "self-test")
    assert any(p.startswith("A3 ") and "not_in_backup" in p for p in run.problems), run.problems
