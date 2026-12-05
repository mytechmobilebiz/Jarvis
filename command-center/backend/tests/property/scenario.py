"""One seed of the oracle harness: Oracle A on the test copy and live, then Oracle B on live (plan 5.1)."""

from __future__ import annotations

import os
import random
import re
from typing import Any

from . import cc_adapter as cc
from . import hermes_r4
from . import hermes_sim as hs
from . import oracle as o
from .oracle import Run, Withhold, norm, state, versions_for

RESTORE_EVERY = int(os.environ.get("ORACLE_RESTORE_EVERY", "25"))  # a docker restore round trip every N seeds


def arm(name: str, rng: random.Random, p: float) -> bool:
    """An arm of the harness (rebuild R5): forced by its environment variable ('0' or '1'), else drawn per seed."""
    v = os.environ.get(name, "")
    drawn = rng.random() < p  # always drawn, so a forced arm leaves the seed's other draws unchanged
    return drawn if v not in ("0", "1") else v == "1"


async def check_c(run: Run, where: str, snap: hs.Snapshot, *, holds: list | None = None) -> set[str]:
    """Option C's checks O1-O3 (O2 also on the rollback copies at rest), O6, O8, O9, O11 on the current state
    (oracle.check_c). Returns the ground-truth group."""
    st = await state()
    st["copies"] = await cc.rollback_copies()  # O2 at rest (rebuild S5)
    gs = await o.groups_state()
    return o.check_c(run, where, st, gs, snap, holds if holds is not None else await run.api.holds())


async def carrier_only(run: Run, snap: hs.Snapshot, st: dict[str, Any], fam: set[str], grp: set[str]) -> set[str]:
    """Rebuild S3 (D-45): the family's conversations only option C's pending per-row carrier holds bind (no group
    conversation, the ground truth's or recorded by the Command Center). B1 and B5 do not demand i22's family promise
    of their readable rows; B2 and every other check keep the whole family. Noted per run, never silent."""
    gs = await o.groups_state()
    out = o.carrier_only_sids(run, snap, st["rows"], st["stones"], fam, set(grp) | gs["members"])
    if out:
        run.notes.append("D-45: %d family conversation(s) bound only by per-row carrier holds: %s" % (
            len(out), " ".join(sorted(out))))
    return out


async def _step(run: Run, label: str, coro: Any) -> Any:
    """A Command Center entry point; a missing one fails the seed (BINDING), or is noted under ORACLE_LENIENT=1."""
    try:
        return await coro
    except cc.Binding as exc:
        if cc.LENIENT:
            run.notes.append("BINDING (lenient, skipped): %s: %s" % (label, exc))
            return None
        raise


def _sync_step(run: Run, label: str, fn: Any, *args: Any) -> Any:
    try:
        return fn(*args)
    except cc.Binding as exc:
        if cc.LENIENT:
            run.notes.append("BINDING (lenient, skipped): %s: %s" % (label, exc))
            return None
        raise


WAITING = re.compile(r"no decision waits on this JARVIS backup; \d+ decision\(s\) wait on another one \(([^)]*)\)")
WAITING_LINE = re.compile(r"^decisions waiting on another JARVIS backup \((.*)\): \d+$", re.M)


def waiting_backups(run: Run, answer: str, tried: hs.Snapshot) -> list[hs.Snapshot]:
    """The backups Settle's answer names (stabilisation S2, RECON-56): a refusal 'no decision waits on this JARVIS
    backup; N decision(s) wait on another one (<label or SHA-256 prefix>: N, ...)', or a finished run's lines
    'decisions waiting on another JARVIS backup (<label>): N'. Each name resolved to a backup this test copy imported
    (newest first), never the one just settled; [] when the answer names none or a name does not resolve (a refusal
    then fails the scenario as before: BINDING)."""
    found = WAITING.search(answer or "")
    names = [p.rsplit(":", 1)[0].strip() for p in found.group(1).split(", ")] if found else \
        WAITING_LINE.findall(answer or "")
    out: list[hs.Snapshot] = []
    for name in names:
        snap = next((x for x in reversed(run.imported) if x is not tried and name and (
            x.sha256.startswith(name) or os.path.basename(x.path) == name)), None)
        if snap is None:
            return []
        if snap not in out:
            out.append(snap)
    return out


async def settle_decisions(run: Run, decision: hs.Snapshot) -> hs.Snapshot:
    """Settle (plan 4.1) as the admin runs it: on the decision backup; when the Command Center answers that the
    decision waits on another backup (RECON-12: a decision is taken on the newest backup that wrote its group's
    conversations; a withheld row the decision backup no longer holds, 13165), on the backup it names, as its
    answer says. Returns the backup Settle finished the decisions on (the checks that follow read that one)."""
    try:
        answer = await _async(cc.settle, decision.path, run.profile, run.content)
    except cc.Binding as exc:
        others = waiting_backups(run, str(exc), decision)
        if not others:
            if cc.LENIENT:
                run.notes.append("BINDING (lenient, skipped): settle: %s" % exc)
                return decision
            raise
    else:
        # finished here; a decision of the same run may still wait on another backup (a later withhold reopened an
        # earlier decision taken on an older backup: N-A)
        for snap in waiting_backups(run, answer or "", decision):
            run.notes.append("settle: a decision waits on backup %s (%s), settled there too (RECON-56)" % (
                snap.n, snap.sha256[:12]))
            await _step(run, "settle", _async(cc.settle, snap.path, run.profile, run.content))
        return decision
    for snap in others:
        run.notes.append("settle: the decisions wait on backup %s (%s), settled there (RECON-56)" % (snap.n,
                                                                                                snap.sha256[:12]))
        await _step(run, "settle", _async(cc.settle, snap.path, run.profile, run.content))
    return others[0]


async def withhold_some(run: Run, snap: hs.Snapshot, *, short_ok: bool = False, once: bool = False,
                        prefer: set[str] | None = None) -> int:
    """Withhold one or two readable rows the ground truth gives a single version. short_ok: a text of fewer than 16
    characters may be chosen too (13546's shape; the second-withhold arm). once: exactly one. prefer (the round-4
    arm): the conversations to choose from most of the time, when one of them has a candidate. Returns how many."""
    st = await state()
    cands = []
    n_before = len(run.withholds)
    for r in st["rows"]:
        text = r.get("content") or ""
        if r.get("withheld") or (len(norm(text)) < 16 and not short_ok) or not norm(text) \
                or text.startswith("[CONTEXT") or text == hs.STUB:
            continue
        vs = versions_for(run.sim, r)
        if len(vs) != 1 or not vs[0].tag.carries:
            continue
        in_d = snap.rows.get((r["sid"], int(r["source_message_id"]))) is not None
        cands.append((r, vs[0], in_d))
    if not cands:
        run.notes.append("no row to withhold")
        return 0
    in_backup = [c for c in cands if c[2]]
    pool = in_backup if (in_backup and run.rng.random() < 0.9) else cands
    # pressure: most of the time withhold a message that already has copies (another row of the same logical
    # message, or a row carrying its words) in the decision backup
    copied = [c for c in pool if sum(1 for v in snap.rows.values() if c[1].tag.origin == v.tag.origin
                                     or c[1].tag.origin in v.tag.carries) > 1]
    if copied and run.rng.random() < 0.7:
        pool = copied
    if prefer is not None:
        mine = [c for c in cands if c[0]["sid"] in prefer]
        if mine and run.rng.random() < 0.85:
            pool = mine
    for _ in range(1 if (once or run.rng.random() < 0.75) else 2):
        r, v, _ = run.rng.choice(pool)
        if any(w.cc_id == r["id"] for w in run.withholds):
            continue
        stored = {x["source_key"] for x in (await state())["rows"]}
        resp = await run.api.withhold(r["id"], **o.hide_title_choice(run, r, snap, set(v.tag.carries)))
        if resp.status_code != 200:
            run.notes.append("withhold of %s refused: %s %s" % (r["id"], resp.status_code, resp.text[:160]))
            continue
        run.withholds.append(Withhold(r["id"], r["source_key"], r["sid"], int(r["source_message_id"]),
                                      r.get("content") or "", o.message_lms(run.sim, v.tag), v.tag.origin,
                                      r.get("role") or "", o.epoch(r.get("at")), r.get("source_uid") or "",
                                      tuple(v.absorbed)))
        run.at_withhold[r["source_key"]] = stored  # the full scan compared every stored row with this text
        run.sim.log.append("WITHHOLD cc %s = %s:%s %r" % (r["id"], r["sid"], r["source_message_id"],
                                                          (r.get("content") or "")[:50]))
        run.sim.hot |= set(v.tag.carries)
    return len(run.withholds) - n_before


async def run_seed(seed: int, tmp: Any, client: Any, restore: Any = None) -> Run:
    sim = hs.new_world(str(tmp / "jarvis"), seed)
    profile, content = str(tmp / "profile"), str(tmp / "content")
    os.makedirs(profile, exist_ok=True)
    os.makedirs(content, exist_ok=True)
    rng = random.Random(seed * 31 + 5)
    run = Run(seed, sim, profile, content, cc.Api(client), rng)
    steps = rng.randint(16, 40)
    a_steps = rng.randint(steps // 3, (2 * steps) // 3)
    # the arms (rebuild R5): live with the test copy's history before the decisions file, and a second withhold on
    # the test copy after its review (one final decisions file carries both)
    arm_rng = random.Random(seed * 131 + 7)
    live_history = arm("ORACLE_LIVE_HISTORY", arm_rng, 0.5)
    second = arm("ORACLE_SECOND_WITHHOLD", arm_rng, 0.5)
    # the round-4 arm (fix round 4, step F4): on only when ORACLE_ROUND4=1 (never drawn), so every other seed's
    # scenario is unchanged: the simulator's round-4 operations, and with a second withhold two decisions files with
    # W2's conversation deleted in between, and a restore with the removals-only file whose W2 row is not stored
    round4 = os.environ.get("ORACLE_ROUND4") == "1"
    if round4:
        sim.enable_round4(hermes_r4.client(), random.Random(seed * 977 + 3))
    run.notes.append("arms: live_history=%d second_withhold=%d round4=%d" % (live_history, second, round4))

    # --- Oracle A: the test copy ----------------------------------------------------------------------------------
    tc_seq: list[hs.Snapshot] = []
    for i in range(a_steps):
        sim.random_op()
        if rng.random() < 0.15:
            snap = sim.backup("tc%d" % i)
            await run.import_(snap)
            tc_seq.append(snap)
    decision = sim.backup("decision")
    await run.import_(decision)
    tc_seq.append(decision)
    await withhold_some(run, decision)
    if not run.withholds:
        return run
    settled = await settle_decisions(run, decision)
    st = await state()
    holds = await run.api.holds()
    listed = {h.get("message") for h in holds}
    fam_a = o.family(run, decision, st["rows"], st["stones"])
    o.check_certain_derive(run, "A2", st, listed, fam_a, "test copy after Settle")
    o.check_evidence(run, "A3", holds, st, settled, "test copy after Settle")
    await check_c(run, "test copy after Settle", settled, holds=holds)
    await o.scripted_review(run, holds, st, "test copy")
    o.check_released_blank(run, "A1", await state(), "test copy after the review")
    # the documented next import (DEPLOY_WINDOWS, RELEASE_NOTES section 4: a released row's text comes back at the
    # next import of a backup holding it; owner Q6): the test copy imports the decision backup again (deviation 240)
    await run.import_(decision)
    tc_seq.append(decision)
    reviewed = {seen_key(h) for h in holds}
    if round4:  # D-63: what the next import listed and the review had not seen
        await review_next_listed(run, reviewed, decision, tc_seq, "test copy")
    tc = await state()
    o.check_no_readable_leak(run, "A1", tc, fam_a, decision, "test copy after the review")
    o.check_certain_derive(run, "A2", tc, {h.get("message") for h in await run.api.holds()}, fam_a,
                           "test copy after the review")
    group_a = await check_c(run, "test copy after the review", decision)
    two = None
    if second and round4:
        two = await two_files(run, tmp, decision, tc_seq, tc, reviewed)
        group_a = two["group_a"] | group_a
        fam_a, tc = two["fam_a"], two["tc"]
    elif second:
        # the second-withhold arm: another message withheld on the test copy after the review (a text of fewer than
        # 16 characters may be chosen), Settle, checks, review and the next import again
        if await withhold_some(run, decision, short_ok=rng.random() < 0.3, once=True):
            settled = await settle_decisions(run, decision)
            st = await state()
            holds = await run.api.holds()
            fam_a = o.family(run, decision, st["rows"], st["stones"])
            o.check_certain_derive(run, "A2", st, {h.get("message") for h in holds}, fam_a,
                                   "test copy after the second withhold")
            o.check_evidence(run, "A3", holds, st, settled, "test copy after the second withhold")
            await check_c(run, "test copy after the second withhold", settled, holds=holds)
            await o.scripted_review(run, holds, st, "test copy, second withhold")
            o.check_released_blank(run, "A1", await state(), "test copy after the second review")
            await run.import_(decision)
            tc_seq.append(decision)
            tc = await state()
            o.check_no_readable_leak(run, "A1", tc, fam_a, decision, "test copy after the second review")
            group_a = await check_c(run, "test copy after the second review", decision)
    out = str(tmp / "decisions.json")
    if two is not None:
        out, exported = two["f1"], two["f1_ok"]
    else:
        try:
            await cc.export_decisions(out)
            exported = True
        except Exception as exc:  # the export refuses while anything is unsettled (4.7): after the review it must not
            run.bad("A5", "decisions export refused after Settle and a complete review: %s" % exc)
            exported = False

    # --- Oracle A: live ---------------------------------------------------------------------------------------------
    live_seq: list[hs.Snapshot] = []
    await cc.wipe()
    run.scope = []
    if live_history:
        # live already imported this JARVIS's earlier backups (plain, before any decision existed)
        early = tc_seq[:tc_seq.index(decision)] if two is not None else [x for x in tc_seq if x is not decision]
        for snap in early:
            await cc.import_backup(snap.path, profile, content)
            live_seq.append(snap)
    live_seq.append(decision)
    first_only = first_file_withholds(run, two)  # before the second file, live knows the first file's withholds only
    if exported:
        await cc.watch_start()
        try:
            await _step(run, "import with decisions", run.import_(decision, decisions=out))
        finally:
            records = await cc.watch_stop()
    else:
        records = None
        await run.import_(decision)
    live = await state()
    tc_c1, fam_c1 = (two["tc1"], two["fam_a1"]) if two is not None else (tc, fam_a)
    if records is not None:
        o.check_watch(run, "A5", records, "live import with the decisions file (C1, any moment)", live,
                      o.family(run, decision, live["rows"], live["stones"]), tc_c1, fam_c1)
    # A5 (C1) is compared at the end, against the same imports with no decision (deviation 250)
    o.check_no_readable_leak(run, "A1", live, o.family(run, decision, live["rows"], live["stones"]), decision,
                             "live after the decisions import")
    await check_c(run, "live after the decisions import", decision)
    first_only.close()

    point, point_scope = None, []
    if two is not None:
        # live, file by file (round-3 releases N1 S1): the second file comes with a later backup that no longer holds
        # W2's conversation; before it, a plain import of a backup with a new row of W1's group repeating W2's words
        if restore is not None:
            point = restore.take("seed%d" % seed)  # S2: restored later, with the removals-only file
            point_scope = list(run.scope)
        for snap, dec in two["live"]:
            scoped = first_file_withholds(run, two if not dec else None)
            await run.import_(snap, **({"decisions": dec} if dec else {}))
            live_seq.append(snap)
            post = await state()
            await check_c(run, "live after %s%s" % (snap.n, " with the second decisions file" if dec else ""), snap)
            o.check_no_readable_leak(run, "A1", post, o.family(run, snap, post["rows"], post["stones"]), snap,
                                     "live after backup %s" % snap.n)
            scoped.close()

    # --- Oracle B: later backups on live -------------------------------------------------------------------------
    sim.focus |= o.family(run, decision, live["rows"], live["stones"])
    if restore is not None and seed % RESTORE_EVERY == 0 and two is None:
        point = restore.take("seed%d" % seed)
        point_scope = list(run.scope)
    for i in range(steps - a_steps):
        sim.random_op()
        if rng.random() < 0.12:
            snap = sim.backup("x%d" % i)
            pre = await state()
            await run.import_(snap)
            live_seq.append(snap)
            post = await state()
            fam = o.family(run, snap, post["rows"], post["stones"])
            grp = await check_c(run, "later backup %s" % snap.n, snap)
            c_only = await carrier_only(run, snap, post, fam, grp)
            o.check_stored_unchanged(run, "B1", pre, post, fam, "later backup %s" % snap.n, snap, grp, c_only)
            o.check_no_readable_leak(run, "B2", post, fam, snap, "later backup %s" % snap.n)
    later = sim.backup("later")
    pre = await state()
    x_run = await run.import_(later)
    live_seq.append(later)
    post = await state()
    holds = await run.api.holds()
    listed = {h.get("message") for h in holds}
    fam = o.family(run, later, post["rows"], post["stones"])
    grp = await check_c(run, "later backup X", later, holds=holds)
    c_only = await carrier_only(run, later, post, fam, grp)
    o.check_stored_unchanged(run, "B1", pre, post, fam, "later backup X", later, grp, c_only)
    o.check_no_readable_leak(run, "B2", post, fam, later, "later backup X")
    o.check_new_certain(run, "B3", pre, post, listed, fam, "later backup X")
    o.check_safe_copies(run, "B5", pre, post, fam, "later backup X", c_only)
    o.check_evidence(run, "C3-evidence", [h for h in holds if h.get("message") in
                                          {r["id"] for r in post["rows"] if r["source_key"] not in o.by_key(pre)}],
                     post, later, "holds of the later backup")
    await b6_release_unrelated(run, post, holds, fam, later)
    st = await state()
    await o.scripted_review(run, await run.api.holds(), st, "later backup")
    o.check_released_blank(run, "B1", await state(), "live after the review of the later backup")
    await run.import_(later)  # the next import brings the released rows' text back (deviation 240)
    live_seq.append(later)
    s2 = await state()
    o.check_no_readable_leak(run, "B2", s2, fam, later, "later backup X after the review and the next import")
    grp = await check_c(run, "later backup X after the review and the next import", later)

    # B7: a rollback with a re-import, a re-import, a restore with a re-import change nothing
    if x_run and x_run.get("run_id"):
        try:
            await cc.rollback(x_run["run_id"])
        except Exception as exc:  # the contract does not promise every rollback; it promises what follows one
            run.notes.append("rollback of the X run refused: %s" % str(exc)[:200])
        else:
            await run.import_(later)
            o.compare_states(run, "B7", "rollback of X, then a re-import", s2, await state())
    await run.import_(later)
    o.compare_states(run, "B7", "re-import of X", s2, await state())
    if point is not None:
        removals = str(tmp / "removals.json")
        await cc.export_decisions(removals, removals_only=True)
        await restore.restore(point)
        run.scope = list(point_scope)  # the restored database is the one as of the point
        await cc.apply_removals_only(removals)
        if two is not None:
            # S2: the removals-only file names W2, whose row the restored database never stored
            await check_c(run, "live after the restore and the removals-only file", decision)
        # re-import every backup this installation imported since the restore point, in order (the point was taken
        # before the intermediate later backups; importing X alone cannot bring back rows only they held; 244)
        since = [snap for i, snap in enumerate(live_seq[live_seq.index(decision) + 1:])]
        dedup = [snap for i, snap in enumerate(since) if i == 0 or snap is not since[i - 1]]
        for snap in dedup:
            await run.import_(snap)
        o.compare_states(run, "B7", "restore of a backup taken before X, removals, re-import", s2, await state())
    await check_c(run, "live at the end", later)

    # --- A4 and B4: the same imports with no decision ------------------------------------------------------------
    await cc.wipe()
    run.scope = []
    for snap in tc_seq:
        await cc.import_backup(snap.path, profile, content)
    plain_tc = await state()
    o.compare_outside(run, "A4", tc, plain_tc, fam_a | group_a, "test copy vs a no-withhold import", tc_seq[-1])
    if two is not None:  # C1 of the first file: the test copy as it exported it, against its own backups then
        await cc.wipe()
        run.scope = []
        for snap in tc_seq[:two["n_tc1"]]:
            await cc.import_backup(snap.path, profile, content)
        plain_tc = await state()
    await cc.wipe()
    run.scope = []
    for snap in live_seq[:live_seq.index(decision) + 1]:
        await cc.import_backup(snap.path, profile, content)
    first_only = first_file_withholds(run, two)
    o.compare_c1(run, "A5", tc_c1, live, plain_tc, await state(), decision)
    first_only.close()
    await cc.wipe()
    run.scope = []
    for snap in live_seq:
        await cc.import_backup(snap.path, profile, content)
    o.compare_outside(run, "B4", s2, await state(), fam | grp, "live vs a plain import of the same backups",
                      live_seq[-1])
    return run


class first_file_withholds:
    """Round-4 arm, two decisions files: until the second file reaches live, live knows the first file's withholds
    only (W2 was withheld on the test copy after the first export), so the checks of live then (and C1 of the first
    file) judge those; W2's words are W2's to hold from the second file on. No-op without two files. close() puts
    every withhold back."""

    def __init__(self, run: Run, two: dict[str, Any] | None) -> None:
        self.run, self.full = run, None
        if two is not None and two.get("n_w1") is not None and two["n_w1"] < len(run.withholds):
            self.full = run.withholds
            run.withholds = run.withholds[:two["n_w1"]]

    def close(self) -> None:
        if self.full is not None:
            self.run.withholds, self.full = self.full, None


NEXT_REVIEW_ROUNDS = 2


def seen_key(h: dict[str, Any]) -> tuple[Any, Any]:
    """A hold as the admin saw it: its row and the withheld message of its group (a row of two groups is listed once
    per group: RECON-60's S3)."""
    return h.get("message"), (h.get("withheld_message") or {}).get("id")


async def review_next_listed(run: Run, reviewed: set[Any], snap: hs.Snapshot, tc_seq: list[hs.Snapshot],
                             where: str) -> int:
    """D-63 (fix round 4, step F4; round-4 arm): the review is complete when Held for review lists nothing waiting.
    An admin's keep can make a hold's conversation a group conversation (withheld_here), and the documented next
    import then holds what links to it, an orphaned conversation whose inherited fork marker names it by an uncertain
    link (O-D1; 13481, 13487): the export waits for those. A row of an uncertain conversation in two groups, released
    for one, is held again for the other (RECON-60's S3; 13049), and a row whose hold the admin reviewed for one group
    can come back pending for it after another group's hold of the same row was released (RECON-83; 13514): Held for
    review lists it again and the export waits. The admin reviews every hold the next import lists (A3 checks its
    evidence first, as after Settle; the same scripted review: released only when the ground truth calls it
    independent), then the next import again; at most NEXT_REVIEW_ROUNDS times. `reviewed` (row, group) is what the
    admin has seen (noted, never skipped). Returns how many holds are still listed (A5 then reports the export's
    refusal as before)."""
    for n in range(NEXT_REVIEW_ROUNDS + 1):
        new = await run.api.holds()
        if not new or n == NEXT_REVIEW_ROUNDS:
            if new:
                run.notes.append("D-63: %s: %d hold(s) still listed after %d review rounds" % (where, len(new), n))
            return len(new)
        st = await state()
        again = sum(1 for h in new if seen_key(h) in reviewed)
        run.notes.append("D-63: %s: the next import listed %d hold(s), %d of them reviewed before (%s); reviewed" % (
            where, len(new), again, ", ".join(sorted({",".join(h.get("relations") or []) for h in new}))))
        o.check_evidence(run, "A3", new, st, snap, "%s, listed by the next import" % where)
        await o.scripted_review(run, new, st, "%s, listed by the next import" % where)
        reviewed |= {seen_key(h) for h in new}
        o.check_released_blank(run, "A1", await state(), "%s, after reviewing what the next import listed" % where)
        await run.import_(snap)
        tc_seq.append(snap)
    return 0


async def two_files(run: Run, tmp: Any, decision: hs.Snapshot, tc_seq: list[hs.Snapshot], tc: dict[str, Any],
                    reviewed: set[Any] | None = None) -> dict[str, Any]:
    """The round-4 arm's second withhold (round-3 releases N1, S1 and S2): the test copy exports the first decisions
    file; JARVIS goes on (a new conversation among the operations), the test copy imports the next backup and
    withholds W2 there (most of the time in a conversation the decision backup did not hold), Settle, review, the next
    import, the second file. Then JARVIS deletes W2's conversation, and most of the time writes a new row in a W1
    group conversation repeating W2's words (X: held on live with W1's group, compared with W1 only, before the second
    file names W2); the backups live imports after the first file: the one with X (plain) and a later one with the
    second file (or the same one). With no second withhold, live gets the first file only."""
    sim = run.sim
    n_tc1 = len(tc_seq)
    f1 = str(tmp / "decisions-1.json")
    tc1 = tc
    fam_a1 = o.family(run, decision, tc["rows"], tc["stones"])
    try:
        await cc.export_decisions(f1)
        f1_ok = True
    except Exception as exc:
        run.bad("A5", "decisions export refused after Settle and a complete review: %s" % exc)
        f1_ok = False
    for _ in range(run.rng.randint(1, 3)):
        sim.random_op()
    fresh = sim.new_session()
    sim.append(fresh)
    for _ in range(run.rng.randint(0, 2)):
        sim.random_op()
    d1b = sim.backup("decision1b")
    await run.import_(d1b)
    tc_seq.append(d1b)
    new_sids = set(d1b.sessions) - set(decision.sessions)
    n_w1 = len(run.withholds)
    if not await withhold_some(run, d1b, short_ok=run.rng.random() < 0.3, once=True, prefer=new_sids):
        run.notes.append("round4: no second withhold; one decisions file")
        return {"f1": f1, "f1_ok": f1_ok, "tc1": tc1, "fam_a1": fam_a1, "fam_a": fam_a1, "tc": await state(),
                "group_a": set(), "live": [], "n_tc1": n_tc1, "n_w1": n_w1}
    w2 = run.withholds[-1]
    if (w2.sid, int(w2.row)) not in decision.rows:
        run.notes.append("round4: W2's row is not in the decision backup (live's restore point never stores it: S2)")
    settled = await settle_decisions(run, d1b)
    st = await state()
    holds = await run.api.holds()
    fam_a = o.family(run, d1b, st["rows"], st["stones"])
    o.check_certain_derive(run, "A2", st, {h.get("message") for h in holds}, fam_a,
                           "test copy after the second withhold")
    o.check_evidence(run, "A3", holds, st, settled, "test copy after the second withhold")
    await check_c(run, "test copy after the second withhold", settled, holds=holds)
    await o.scripted_review(run, holds, st, "test copy, second withhold")
    o.check_released_blank(run, "A1", await state(), "test copy after the second review")
    await run.import_(d1b)
    tc_seq.append(d1b)
    reviewed = set(reviewed or ()) | {seen_key(h) for h in holds}
    await review_next_listed(run, reviewed, d1b, tc_seq,
                             "test copy, second withhold")  # D-63
    tc = await state()
    o.check_no_readable_leak(run, "A1", tc, fam_a, d1b, "test copy after the second review")
    group_a = await check_c(run, "test copy after the second review", d1b)
    f2 = str(tmp / "decisions-2.json")
    try:
        await cc.export_decisions(f2)
    except Exception as exc:
        run.bad("A5", "second decisions export refused after Settle and a complete review: %s" % exc)
        f2 = ""
    w1_sids = {w.sid for w in run.withholds[:n_w1]}
    if w2.sid not in w1_sids:
        sim.delete_session(w2.sid)
        run.notes.append("round4: W2's conversation %s deleted before the second file reaches live" % w2.sid)
    else:
        run.notes.append("round4: W2 shares W1's conversation; not deleted")
    live: list[tuple[hs.Snapshot, str]] = []
    open_w1 = [x for x in sim.open_sessions() if x in o.truth_group(run, d1b, tc) and x != w2.sid]
    if open_w1 and run.rng.random() < 0.8:
        sim.append(run.rng.choice(open_w1), repeat_of=w2.origin)  # X: W2's words, independent of W2 (a repeat)
        run.notes.append("round4: X repeats W2's words in W1's group")
        if run.rng.random() < 0.5:
            dx = sim.backup("x-before-file-2")
            live.append((dx, ""))
            for _ in range(run.rng.randint(0, 2)):
                sim.random_op()
    d2 = sim.backup("decision2")
    live.append((d2, f2))
    return {"f1": f1, "f1_ok": f1_ok, "tc1": tc1, "fam_a1": fam_a1, "fam_a": fam_a, "tc": tc, "group_a": group_a,
            "live": live, "n_tc1": n_tc1, "n_w1": n_w1}


async def b6_release_unrelated(run: Run, post: dict[str, Any], holds: list[dict[str, Any]], fam: set[str],
                               later: hs.Snapshot) -> None:
    rows = {r["id"]: r for r in post["rows"]}
    sessions = {}
    for h in holds:
        r = rows.get(h.get("message"))
        if r is not None and r["sid"] in fam:
            sessions[r["session_id"]] = r["sid"]
    for cc_sid, sid in sorted(sessions.items()):
        before = await state()
        resp = await run.api.release_unrelated(cc_sid)
        if resp is None:
            run.notes.append("B6 not exercised: the API has no 'release rows with no relation' route")
            return
        after = await state()
        b = o.by_key(before)
        # a released row stays withheld with no text until the next import (entry 240): the rows this call released
        # are the ids the route returns, plus any row that became readable at once (deviation 255)
        named = set()
        if resp.status_code < 400:
            try:
                named = {int(x) for x in (resp.json() or {}).get("released") or []}
            except (ValueError, TypeError, AttributeError):
                named = set()
        freed = [r for r in after["rows"] if r["id"] in named or (
            not r.get("withheld") and b.get(r["source_key"], {}).get("withheld"))]
        for r in freed:
            # the content the release covers (C3: only the exact row and its content), i.e. its version in X: it
            # must carry no word of W and, unless it is only Hermes's prune placeholder, not derive from W
            # (integrator, deviation 266)
            xv = o.backup_versions(run, r, later)
            for key in (r["source_key"], "id:%s" % r["id"]):  # O7: the texts this release covers (rebuild R5)
                run.released.setdefault(key, []).extend(v.content for v in xv)
                run.released_calls.setdefault(key, []).extend(o.calls_key(v.calls) for v in xv)  # D-55
            if run.leaks(xv) or any(o.norm(v.content) != o.norm(hs.STUB) and run.derives([v]) for v in xv):
                run.bad("B6", "'release rows with no relation' in %s released row %s (%s:%s) derived from a withheld "
                              "message" % (sid, r["id"], r["sid"], r.get("source_message_id")))
        # plan section 2 correction 4: offered only when the backup that brought the rows holds every withheld text
        # of THAT family (integrator, deviations 254, 262): each released row against its hold's decided_on backup
        # (a hold of an earlier later backup keeps the evidence computed there; JARVIS may since have dropped its
        # conversation, e.g. a state.db restore)
        mine = [w for w in run.withholds if sid in o.decision_family(run, w, later, before)]
        by_sha = {snap.sha256: snap for snap in run.imported}
        lacking: set[str] = set()
        for r in freed:
            stone = before["stone_by_key"].get(r["source_key"]) or {}
            decided = by_sha.get(stone.get("decided_on") or "", later)
            lacking |= {w.key for w in mine if not o.w_text_present(run, w, decided, after)}
        if resp.status_code < 400 and freed and lacking:
            run.bad("B6", "'release rows with no relation' in %s was offered although the backup lacks a withheld "
                          "text of its family (%d of %d)" % (sid, len(lacking), len(mine)))
        run.notes.append("B6 exercised in %s: %s, %d rows released" % (sid, resp.status_code, len(freed)))


async def _async(fn: Any, *args: Any) -> Any:
    import asyncio

    return await asyncio.to_thread(fn, *args)


# --- the round-3 bug-finding seeds, replayed exactly (rv3_replay.py) ------------------------------------------------


async def run_replay(seed: int, tmp: Any, client: Any) -> Run:
    """A round-3 seed's exact Hermes history and admin actions, on one installation: after each withhold the admin
    runs Settle on the newest backup; a 'release' of the round-3 run becomes the scripted review (release exactly the
    holds the ground truth calls independent); every import is checked like a later backup (B1, B2, B3, B5) once a
    decision exists, and every Settle like a decision backup (A2, A3)."""
    from . import rv3_replay as rr

    data = rr.load()[str(seed)]
    events: list[tuple[rr.Event, hs.Snapshot | None]] = []

    def on_event(ev: rr.Event, w: rr.Old) -> None:
        events.append((ev, w.sim.backup("imp") if ev.kind == "import" else None))
    old = rr.generate(seed, str(tmp / "jarvis"), data["words"], data["env"], data["log"], on_event)
    sim = old.sim
    profile, content = str(tmp / "profile"), str(tmp / "content")
    os.makedirs(profile, exist_ok=True)
    os.makedirs(content, exist_ok=True)
    run = Run(seed, sim, profile, content, cc.Api(client), random.Random(seed))
    last: hs.Snapshot | None = None
    done: list[tuple[Any, hs.Snapshot]] = []  # (run id, backup) of every import not rolled back (deviation 242)
    for ev, snap in events:
        if ev.kind == "import":
            pre = await state()
            out = await run.import_(snap)
            done.append(((out or {}).get("run_id"), snap))
            last = snap
            post = await state()
            if run.withholds:
                holds = await run.api.holds()
                listed = {h.get("message") for h in holds}
                fam = o.family(run, snap, post["rows"], post["stones"])
                where = "rv3 replay, after %s" % ev.line
                c_only = await carrier_only(run, snap, post, fam, o.truth_group(run, snap, post))
                o.check_stored_unchanged(run, "RV3-B1", pre, post, fam, where, carrier_only=c_only)
                o.check_no_readable_leak(run, "RV3-B2", post, fam, snap, where)
                o.check_new_certain(run, "RV3-B3", pre, post, listed, fam, where)
                o.check_safe_copies(run, "RV3-B5", pre, post, fam, where, c_only)
        elif ev.kind == "withhold":
            rows = [r for r in (await state())["rows"] if r["sid"] == ev.sid
                    and str(r.get("source_message_id")) == str(ev.row)]
            if not rows or rows[-1].get("withheld"):
                run.notes.append("%s: the row is not stored readable here (%s)" % (ev.line, len(rows)))
                continue
            r = rows[-1]
            vs = versions_for(sim, r)
            choice = o.hide_title_choice(run, r, last, set(vs[-1].tag.carries) if vs else set()) if last else {}
            resp = await run.api.withhold(r["id"], **choice)
            if resp.status_code != 200:
                run.notes.append("%s: refused %s %s" % (ev.line, resp.status_code, resp.text[:120]))
                continue
            run.withholds.append(Withhold(r["id"], r["source_key"], r["sid"], ev.row, r.get("content") or "",
                                          o.message_lms(sim, vs[-1].tag) if vs else set(),
                                          vs[-1].tag.origin if vs else -1,
                                          r.get("role") or "", o.epoch(r.get("at")), r.get("source_uid") or "",
                                          tuple(vs[-1].absorbed) if vs else ()))
            if last is not None:
                await _step(run, "settle", _async(cc.settle, last.path, profile, content))
                st = await state()
                holds = await run.api.holds()
                fam = o.family(run, last, st["rows"], st["stones"])
                o.check_certain_derive(run, "RV3-A2", st, {h.get("message") for h in holds}, fam,
                                       "rv3 replay, Settle after %s" % ev.line)
                o.check_evidence(run, "RV3-A3", holds, st, last, "rv3 replay, Settle after %s" % ev.line)
        elif ev.kind == "release":
            st = await state()
            await o.scripted_review(run, await run.api.holds(), st, "rv3 replay, %s" % ev.line)
            o.check_released_blank(run, "RV3-B1", await state(), "rv3 replay, %s" % ev.line)
        elif ev.kind == "rollback":
            from sqlalchemy import text as sql

            from app.db import session_scope
            async with session_scope() as s:
                run_id = await s.scalar(sql("SELECT id FROM import_runs WHERE status <> 'rolled_back' "
                                            "ORDER BY id DESC LIMIT 1"))
            if run_id is not None:
                try:
                    await cc.rollback(run_id)
                except Exception as exc:
                    run.notes.append("%s: rollback refused: %s" % (ev.line, str(exc)[:120]))
                else:
                    done = [d for d in done if d[0] != run_id]
                    last = done[-1][1] if done else None
    if run.withholds and last is not None:
        st = await state()
        fam = o.family(run, last, st["rows"], st["stones"])
        o.check_no_readable_leak(run, "RV3-B2", st, fam, last, "rv3 replay, end")
        o.check_certain_derive(run, "RV3-A2", st, {h.get("message") for h in await run.api.holds()}, fam,
                               "rv3 replay, end")
    return run
