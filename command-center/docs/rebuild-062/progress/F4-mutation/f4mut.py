"""F4 mutation check: each F4 guard (the oracle's O5 'none needs the withheld row', D-61, and the round-4 simulator's
mirrors of the pinned Hermes) switched off on its own copy of the worktree's backend; its killing tests run without
-x (every failing test is recorded). Usage: f4mut.py [mutant ...]. No database is needed (self-tests on crafted
states, and the simulator's conformance tests against the vendored Hermes), except for the product guard's mutants
(F4:release_later_*: TEST_DATABASE_URL / TEST_CREDIT_REPAIR_DATABASE_URL of an own database)."""
import os, shutil, subprocess, sys
WT = os.environ.get("F4_SRCROOT", "/home/user/Jarvis/.worktrees/brain-062C/command-center")
S = os.path.dirname(os.path.abspath(__file__))
PY = "/home/user/rebuild/venv/bin/python"
HERMES = "/home/user/rebuild/hermes-src/h-b1a6350602383fdbed9b0bd0eb15d86eaa335da8"
OR = "tests/property/oracle.py"
SIM = "tests/property/hermes_sim.py"
SELF = "tests/property/test_oracle_none_needs_row_f4.py"
CONF = "tests/property/test_hermes_round4_f4.py"
SCEN = "tests/property/scenario.py"
NEXT = "tests/property/test_scenario_next_review_f4.py"
REV = "app/brain/review.py"
CUTT = "tests/property/test_sim_cut_carries_f4.py"
REL = "tests/integration/test_brain_later_release_f4_062.py"  # needs TEST_DATABASE_URL (own database)
CAR = "tests/integration/test_brain_carrier_commit_f4_062.py"  # needs TEST_DATABASE_URL (own database)
IMP = "app/brain/importer.py"
MRW = "tests/integration/test_brain_member_rewrite_f4_062.py"  # needs TEST_DATABASE_URL (own database)

M = {
 "baseline": ([], [SELF, CONF, NEXT, CUTT]),
 # O5 (N-A) 'none' needs the withheld row (D-61)
 "F4:oracle_none_needs_row_off": ([(OR, "NONE_NEEDS_ROW = True", "NONE_NEEDS_ROW = False")], [SELF]),
 "F4:oracle_none_needs_row_unwired": ([(OR, "        check_none_needs_row(run, where, holds, st, snap)\n", "")],
                                      [SELF]),
 "F4:oracle_none_needs_row_any_install": ([(OR, "if any(not w_row_absent(w, x) for x in run.scope + [snap]):",
                                            "if any(not w_row_absent(w, x) for x in run.imported + [snap]):")], [SELF]),
 "F4:oracle_none_needs_row_decided_only": ([(OR, "if any(not w_row_absent(w, x) for x in run.scope + [snap]):",
                                             "if False:")], [SELF]),
 "F4:oracle_none_needs_row_known_any": ([(OR, "    return [w for w in run.withholds if w.key in keys]",
                                          "    return list(run.withholds)")], [SELF]),
 # the round-4 simulator's mirrors of the pinned Hermes
 "F4:sim_delete_cascade_off": ([(SIM, "                cascade.extend(self._delegate_children(c, [sid]))\n",
                                 "                pass\n")], [CONF]),
 "F4:sim_marker_carry_off": ([(SIM, "        if self.round4 and carry:", "        if False:")], [CONF]),
 "F4:sim_move_cascades": ([(SIM, '            c.execute("UPDATE sessions SET parent_session_id = NULL WHERE parent_session_id = ?", (sid,))',
                            '            c.execute("DELETE FROM sessions WHERE parent_session_id = ?", (sid,))')], [CONF]),
 "F4:sim_result_is_copy": ([(SIM, '            tl = self.lm("tool", result, kind="tool")',
                              '            tl = self.lm("tool", result, parents=carries, kind="tool")')], [CONF]),
 # D-63: the scenario reviews what the next import listed and the review had not seen (round-4 arm)
 "F4:scenario_next_review_off": ([(SCEN, '        new = await run.api.holds()\n', '        new = []\n')], [NEXT]),
 "F4:scenario_next_review_skip_seen": ([(SCEN, '        new = await run.api.holds()\n',
                                         '        new = [h for h in await run.api.holds() if seen_key(h) not in reviewed]\n')],
                                       [NEXT]),
 "F4:scenario_next_review_no_a3": ([(SCEN, '        o.check_evidence(run, "A3", new, st, snap, "%s, listed by the next import" % where)\n',
                                     '')], [NEXT]),
 "F4:scenario_next_review_unbounded": ([(SCEN, "        if not new or n == NEXT_REVIEW_ROUNDS:",
                                         "        if not new:")], [NEXT]),
 # D-64 (13544): what a message Hermes shows cut carries (the simulator's ground truth)
 "F4:sim_cut_placed_never": ([(SIM, "            return any(min(i + len(t), b) - max(i, a) >= min(PIECE, len(t)) for i in starts)",
                               "            return False")], [CUTT]),
 "F4:sim_cut_window": ([(SIM, "            return any(min(i + len(t), b) - max(i, a) >= min(PIECE, len(t)) for i in starts)",
                         "            return any(min(i + len(t), b) - max(i, a) > min(PIECE, len(t)) for i in starts)")], [CUTT]),
 "F4:sim_cut_unplaced_dropped": ([(SIM, "                keep = {p for p in x.parents if placed(self.lms[p].text) is not False}",
                                   "                keep = {p for p in x.parents if placed(self.lms[p].text)}")], [CUTT]),
 "F4:sim_cut_fallback_off": ([(SIM, "            if at or (at is None and carried_piece(x.text, shown)):",
                               "            if at:")], [CUTT]),
 "F4:sim_cut_prefix_any": ([(SIM, "            a = 0 if full and part and full.startswith(part) else -1",
                             "            a = 0 if full and part else -1")], [CUTT]),
 "F4:sim_cut_piece_no_parents": ([(SIM, "                out.add(self.lm(x.role, part, parents=keep, kind=\"cut\"))",
                                   "                out.add(self.lm(x.role, part, kind=\"cut\"))")], [CUTT]),
 "F4:sim_cut_snippet_unwired": ([(SIM, """                out |= self._cut_carries(self.tags[(r["session_id"], r["id"])], r["content"] or "", snippet,
                                         snippet=True)""", """                out |= {lm for lm in self.tags[(r["session_id"], r["id"])].carries
                        if carried_piece(self.lms[lm].text, snippet)}""")], [CUTT]),
 "F4:sim_cut_window_inside": ([(SIM, "            return any(min(i + len(t), b) - max(i, a) >= min(PIECE, len(t)) for i in starts)",
                                "            return any(i >= a and min(i + len(t), b) - i >= min(PIECE, len(t)) for i in starts)")],
                              [CUTT]),
 "F4:sim_cut_snippet_ambiguous": ([(SIM, "            if a < 0 or full.find(part, a + 1) >= 0:", "            if a < 0:")], [CUTT]),
 # D-65 (13123): a round-4 read result is no copy of what it shows
 "F4:sim_read_is_copy": ([(SIM, "            tl = self.lm(\"tool\", content, parents=() if self.round4 else carries, kind=\"tool\")",
                           "            tl = self.lm(\"tool\", content, parents=carries, kind=\"tool\")")], [CONF]),
 "F4:sim_read_never_copy": ([(SIM, "            tl = self.lm(\"tool\", content, parents=() if self.round4 else carries, kind=\"tool\")",
                              "            tl = self.lm(\"tool\", content, parents=(), kind=\"tool\")")], [CONF]),
 "F4:sim_read_cut_off": ([(SIM, '            if self.round4 and (part or "") != (r["content"] or ""):',
                           "            if False:")], [CONF]),
 "F4:sim_cut_runs_never": ([(SIM, "            return any(a <= j and j + PIECE <= b for j in runs)", "            return False")],
                            [CUTT]),
 "F4:sim_cut_runs_unplaced": ([(SIM, "            runs = [j for i in range(len(t) - PIECE + 1) for j in grams.get(t[i:i + PIECE], ())]",
                                "            runs = []")], [CUTT]),
 "F4:sim_cut_runs_none_dropped": ([(SIM, "            if not runs:\n                return None", "            if not runs:\n                return False")],
                                  [CUTT]),
 # RECON-84 (13503): a release of a hold 'new in a later backup' covers the content it was compared on (product)
 "F4:release_later_on_evidence_off": ([(REV, "RELEASE_ON_EVIDENCE = brain_groups.RELEASE_ON_EVIDENCE | {identity.LATER_HOLD}",
                                        "RELEASE_ON_EVIDENCE = brain_groups.RELEASE_ON_EVIDENCE")], [REL]),
 "F4:release_later_on_evidence_unwired": ([(REV, "    if decided_by is None and stone.via in RELEASE_ON_EVIDENCE and stone.decided_on:",
                                            "    if decided_by is None and stone.via in brain_groups.RELEASE_ON_EVIDENCE and stone.decided_on:")],
                                          [REL]),
 # RECON-88 (13636): a carrier outside every family is held as its conversation is written, before any commit
 "F4:carrier_at_write_off": ([(IMP, "CARRIERS_AT_WRITE = True", "CARRIERS_AT_WRITE = False")], [CAR]),
 "F4:carrier_at_write_noscan": ([(REV, "            scan = scan.where(ArchiveMessage.session_id.in_(only))",
                                  "            scan = scan.where(ArchiveMessage.session_id.in_([]))")], [CAR]),
 "F4:carrier_at_write_records": ([(IMP, "            await self.flush()  # this session's import records: the content a release covers (RECON-51) is known\n", "")],
                                 [CAR]),
 "F4:carrier_at_write_other_session": ([(IMP, "candidates={g: list(v) for g, v in self.w_candidates.items()}, session_ids=[sess_id])",
                                         "candidates={g: list(v) for g, v in self.w_candidates.items()}, session_ids=[sess_id - 1])")],
                                       [CAR]),
 # RECON-90 (13781): a certain member's row JARVIS rewrote in place is not the withheld text in hand
 "F4:member_rewrite_off": ([(IMP, "MEMBER_REWRITE_GUARD = True", "MEMBER_REWRITE_GUARD = False")], [MRW]),
 "F4:member_rewrite_unwired": ([(IMP, "            if row is not None and st is not own and MEMBER_REWRITE_GUARD and self._rewritten_in_place(st.session, row):",
                                 "            if False:")], [MRW]),
 "F4:member_rewrite_live_twins": ([(IMP, "                if r.at is not None and not r.active and r.compacted:",
                                    "                if r.at is not None and r.active and r.compacted:")], [MRW]),
}

only = sys.argv[1:]
env = dict(os.environ, HERMES_SRC=HERMES, REQUIRE_HERMES_SRC="1", ORACLE_SEEDS="0")
out = open(os.path.join(S, "results.tsv"), "a")
BASE = set()
root = "/tmp/claude-0/-home-user-Jarvis/1ab9c1cb-df4c-59f4-ae56-b5ac930a43fd/scratchpad/f4/mutcopy"
for name, (edits, tests) in M.items():
    if only and name not in only and name != "baseline":
        continue
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    shutil.copytree(os.path.join(WT, "backend"), os.path.join(root, "backend"),
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    os.symlink(os.path.join(WT, "migration"), os.path.join(root, "migration"))  # tests/brain_jarvis.py's kit fixture
    bad = ""
    for f, old, new in edits:
        path = os.path.join(root, "backend", f)
        text = open(path).read()
        n = text.count(old)
        if n != 1:
            bad = "INVALID %s (%d matches)" % (f, n)
            break
        open(path, "w").write(text.replace(old, new))
    files = ",".join(sorted({f for f, _, _ in edits})) or "-"
    if bad:
        print(name, bad, flush=True)
        out.write("%s\t%s\t%s\n" % (name, files, bad)); out.flush()
        continue
    r = subprocess.run([PY, "-m", "pytest", "-p", "no:randomly", "-p", "no:cacheprovider", "-q", "-rf", *tests],
                       cwd=os.path.join(root, "backend"), env=env, capture_output=True, text=True, timeout=3600)
    last = [l for l in r.stdout.splitlines() if " passed" in l or " failed" in l or " error" in l][-1:] or [r.stdout[-200:]]
    failed = [l.split(" ")[1] for l in r.stdout.splitlines() if l.startswith("FAILED ")]
    if name == "baseline":
        BASE = set(failed)
    new = sorted(set(failed) - BASE)
    verdict = "BASELINE" if name == "baseline" else ("CAUGHT" if new else "ERROR" if r.returncode != 0 and not failed
                                                      else "SURVIVED")
    print(name, verdict, last[0], flush=True)
    out.write("%s\t%s\t%s\t%s\t%s\n" % (name, files, verdict, last[0], " ".join(new if name != "baseline" else failed) or "-"))
    out.flush()
shutil.rmtree(root, ignore_errors=True)
