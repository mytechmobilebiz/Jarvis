"""F2 mutation check: each F2 guard switched off on its own copy of the worktree's backend (doubles: several edits on
one copy); its killing tests run without -x (every failing test is recorded). Also the R4 rows whose guards F2's
put_stone hook now backs (rel3:mark_off, rel3:reopen_off, an _apply_removal mark off), single and doubled with the
hook, and the round-3 'f7b state' of releases N1 (every N-A file mark, the compared check and F2's guards off) for the
source-shape tests S1/S2/S3."""
import os, shutil, subprocess, sys
WT = "/home/user/Jarvis/.worktrees/brain-062C/command-center"
S = os.path.dirname(os.path.abspath(__file__))
PY = "/home/user/rebuild/venv/bin/python"
ID = "app/brain/identity.py"
RV = "app/brain/review.py"
IM = "app/brain/importer.py"
AR = "app/brain/archive.py"
LA = "app/brain/later.py"
I = "tests/integration/"
F2 = I + "test_brain_releases_f2_062.py"
TR = I + "test_brain_release_trust_f2_062.py"
IR = I + "test_brain_releases_r2_062.py"
UR = "tests/unit/test_brain_releases_r2_062.py"

HOOK = (ID, "    becomes_root = not binding.anchor and binding.review != PENDING and not await is_admin_withhold(s, binding.key)",
        "    becomes_root = False")
KEEP = (RV, "    if not stone.anchor_key and stone.reason == WITHHELD_BY_ADMIN:\n        # F2 (RECON-72)",
        "    if False:\n        # F2 (RECON-72)")
SHOW = (RV, "        relations = identity.stale_none(hold_relations(stone), stone.compared or [], anchors)",
        "        relations = hold_relations(stone)")
STALE_FN = (ID, "    if NO_RELATION in found and not set(anchors) <= set(compared or ()):",
            "    if False:")
MARK_RV = (RV, "        for sha in await identity.mark_later_withhold(session, root):", "        for sha in []:")
REOPEN_RV = (RV, "        for sha in await identity.mark_later_withhold(session, root):\n            await identity.reopen_decision_backup(session, sha)",
             "        for sha in await identity.mark_later_withhold(session, root):\n            pass")
FILE_MARK = (IM, "                    for sha in await identity.mark_later_withhold(s, st.key):", "                    for sha in []:")
REMOVAL_MARK = (IM, "                    for sha in await identity.mark_later_withhold(s, key):", "                    for sha in []:")
COMPARED = (RV, "    return set(anchors) <= set(compared)\n", "    return True\n")
WK_TRUST = (AR, "        BrainWithholdExemption.trusted.is_(True),\n", "")
FR_TRUST = (LA, "        admin = bool(covering) and any(b.trusted for b in await identity.releases_covering_stored(s, covering, row))",
            "        admin = bool(covering)")
FR_COVER = (LA, "        admin = bool(covering) and any(b.trusted for b in await identity.releases_covering_stored(s, covering, row))",
            "        admin = any(b.trusted for b in covering)")

GAP = [F2 + "::test_f2_s1_a_file_withhold_of_a_key_held_here_for_another_withhold_makes_none_stale",
       F2 + "::test_f2_s2_decisions_apply_of_a_key_held_here_for_another_withhold_makes_none_stale",
       F2 + "::test_f2_s2_restore_removal_of_a_key_held_here_for_another_withhold_makes_none_stale"]
SRC = [F2 + "::test_f2_releases_n1_s1_live_second_file_brings_a_withhold_with_no_row_here_and_a_stale_none_never_stays",
       F2 + "::test_f2_releases_n1_s2_restore_removals_only_brings_a_withhold_with_no_row_here_and_a_stale_none_never_stays",
       F2 + "::test_f2_releases_n1_s3_with_w2_in_hand_the_stale_none_is_never_shown"]
NA = [IR + "::test_rel3_a_later_withhold_makes_none_stale_at_once_and_the_export_waits"]
M = [
 ("F2:put_stone_root_mark_off", [HOOK], GAP),
 ("F2:keep_root_mark_off", [KEEP], [F2 + "::test_f2_a_kept_hold_of_no_group_becomes_a_withhold_and_makes_none_stale"]),
 ("F2:holds_list_stale_none_off", [SHOW], [F2 + "::test_f2_a_withhold_written_by_no_known_path_never_leaves_none_shown"]),
 ("F2:stale_none_fn_off", [STALE_FN], [UR + "::test_f2_stale_none_never_reads_none_when_a_withhold_was_not_compared",
                                       F2 + "::test_f2_a_withhold_written_by_no_known_path_never_leaves_none_shown"]),
 ("F2:withheld_keys_trust_off", [WK_TRUST], [TR + "::test_f2_446_withheld_keys_an_untrusted_release_never_keeps_w_text_in_a_rollback_copy"]),
 ("F2:family_readable_trust_off", [FR_TRUST], [TR + "::test_f2_446_load_family_readable_counts_only_a_trusted_release_covering_the_stored_content"]),
 ("F2:family_readable_covering_off", [FR_COVER], [TR + "::test_f2_446_load_family_readable_counts_only_a_trusted_release_covering_the_stored_content"]),
 # R4 guards F2's hook now backs: single (expected to survive: COMPENSATED) and with the hook off (expected CAUGHT)
 ("rel3:mark_off", [MARK_RV], NA),
 ("rel3:mark_off+F2:put_stone_root_mark_off", [MARK_RV, HOOK], NA),
 ("rel3:reopen_off", [REOPEN_RV], NA),
 ("rel3:reopen_off+F2:put_stone_root_mark_off", [REOPEN_RV, HOOK], NA),
 ("r4:file_mark_off", [FILE_MARK], [IR + "::test_rel3_a_decisions_file_bringing_a_withhold_this_database_lacks_makes_none_stale"] + SRC),
 ("F2:apply_removal_mark_off", [REMOVAL_MARK], [SRC[1]]),
 ("F2:apply_removal_mark_off+F2:put_stone_root_mark_off", [REMOVAL_MARK, HOOK], [SRC[1]]),
 # the round-3 releases N1 state (f7b): no N-A outside withhold_message, no compared check, no F2 guard
 ("F2:releases_n1_f7b_state", [FILE_MARK, REMOVAL_MARK, COMPARED, HOOK, SHOW], SRC),
]
only = sys.argv[1:]
db = "f2m"
env = dict(os.environ, TEST_DATABASE_URL="postgresql+asyncpg://cc:cc@127.0.0.1:55432/%s" % db,
           TEST_CREDIT_REPAIR_DATABASE_URL="postgresql+asyncpg://cc:cc@127.0.0.1:55432/%s_cr" % db,
           HERMES_SRC="", REQUIRE_HERMES_SRC="")
out = open(os.path.join(S, "results.tsv"), "a")
for name, edits, tests in M:
    if only and name not in only:
        continue
    root = os.path.join(S, "copy")
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    shutil.copytree(os.path.join(WT, "backend"), os.path.join(root, "backend"),
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if os.path.isdir(os.path.join(WT, "migration")):
        shutil.copytree(os.path.join(WT, "migration"), os.path.join(root, "migration"),
                        ignore=shutil.ignore_patterns("__pycache__"))
    bad = ""
    for f, old, new in edits:
        path = os.path.join(root, "backend", f)
        text = open(path).read()
        n = text.count(old)
        if n != 1:
            bad = "INVALID %s (%d matches)" % (f, n)
            break
        open(path, "w").write(text.replace(old, new))
    files = ",".join(sorted({f for f, _, _ in edits}))
    if bad:
        print(name, bad, flush=True)
        out.write("%s\t%s\t%s\n" % (name, files, bad)); out.flush()
        continue
    r = subprocess.run([PY, "-m", "pytest", "-p", "no:randomly", "-q", "-rf", *tests], cwd=os.path.join(root, "backend"),
                       env=env, capture_output=True, text=True, timeout=3600)
    last = [l for l in r.stdout.splitlines() if " passed" in l or " failed" in l or " error" in l][-1:] or [r.stdout[-200:]]
    failed = [l.split(" ")[1] for l in r.stdout.splitlines() if l.startswith("FAILED ")]
    verdict = "CAUGHT" if r.returncode != 0 else "SURVIVED"
    print(name, verdict, last[0], flush=True)
    out.write("%s\t%s\t%s\t%s\t%s\n" % (name, files, verdict, last[0], " ".join(failed) or "-")); out.flush()
shutil.rmtree(os.path.join(S, "copy"), ignore_errors=True)
