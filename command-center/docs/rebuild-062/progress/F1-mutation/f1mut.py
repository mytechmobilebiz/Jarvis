"""F1 mutation check: each F1 guard (and sk3_graph_marker_edges_off) switched off on its own copy of the worktree's
backend; its killing tests run without -x (every failing test is recorded)."""
import os, shutil, subprocess, sys
WT = "/home/user/Jarvis/.worktrees/brain-062C/command-center"
S = os.path.dirname(os.path.abspath(__file__))
PY = "/home/user/rebuild/venv/bin/python"
G = "app/brain/groups.py"
IMP = "app/brain/importer.py"
I = "tests/integration/"
F1 = I + "test_brain_groups_orphans_f1_062.py"
INH = I + "test_brain_groups_inherited_062.py"
D1 = I + "test_brain_groups_d1_062.py"
UG = "tests/unit/test_brain_groups.py"
M = [
 ("F1:fork_orphan_j8_delegate_only", G, "n.parent not in self.known or self.marker_orphan(sid)",
  'n.parent not in self.known or (n.orphan and n.lineage == "delegated")',
  [UG + "::test_f1_an_orphan_read_from_any_fork_marker_has_its_copied_history_read"]),
 ("F1:orphan_marker_j8_off", G, "n.parent not in self.known or self.marker_orphan(sid)", "n.parent not in self.known",
  [INH + "::test_skc3_n1_an_orphaned_rotation_with_an_inherited_delegate_marker_is_one_conversation_with_its_parent",
   INH + "::test_skc3_n2_hermes_v16_orphan_tag_never_switches_copied_history_off",
   F1 + "::test_f1_n2_hermes_v16_orphan_tag_rows_held", F1 + "::test_f1_n2_v16_tag_withhold_before_the_tagging_backup",
   UG + "::test_an_orphan_read_as_a_delegate_still_has_its_copied_history_read"]),
 ("F1:marker_doubt_off", G, "        return bool(not e.copied and e.child == sid and n is not None and n.marker_gone and self.marker_orphan(sid))",
  "        return False",
  [UG + "::test_f1_a_marker_naming_no_conversation_hermes_holds_is_an_uncertain_link",
   F1 + "::test_f1_an_orphan_whose_fork_marker_names_no_conversation_hermes_holds_is_uncertain_under_it"]),
 ("F1:importer_marker_gone_flag_off", IMP, "            if brain_groups.marker_parent_gone(ss, self._held_ids):", "            if False:",
  [F1 + "::test_f1_an_orphan_whose_fork_marker_names_no_conversation_hermes_holds_is_uncertain_under_it"]),
 ("F1:graph_backup_marker_gone_off", G, "            n.marker_gone = n.marker_gone or marker_parent_gone(ss, held)",
  "            n.marker_gone = n.marker_gone",
  [F1 + "::test_f1_an_orphan_whose_fork_marker_names_no_conversation_hermes_holds_is_uncertain_under_it"]),
 ("F1:graph_archive_marker_gone_off", G, '        n.marker_gone = bool(flags.get("marker_parent_gone"))',
  "        n.marker_gone = False",
  [F1 + "::test_f1_an_orphan_whose_fork_marker_names_no_conversation_hermes_holds_is_uncertain_under_it"]),
 ("F1:siblings_off", G, "            for other, how in self._siblings(g):", "            for other, how in ():",
  [F1 + "::test_f1_n1_an_orphaned_rotation_that_copied_no_rows_is_held_uncertain",
   UG + "::test_f1_an_undecided_marker_orphan_and_its_marker_parents_other_children_are_uncertain_both_ways"]),
 ("F1:siblings_v16_guard_off", G, "        for x in sorted(parents - {V16_ORPHAN_TAG}):", "        for x in sorted(parents):",
  [UG + "::test_f1_a_decided_marker_orphan_and_unrelated_v16_orphans_are_never_held_as_siblings"]),
 ("F1:siblings_decided_guard_off", G, """        return self.marker_orphan(sid) and not any(
            e.copied and not e.uncertain for e in self.adj.get(sid, ()))""", "        return self.marker_orphan(sid)",
  [UG + "::test_f1_a_decided_marker_orphan_and_unrelated_v16_orphans_are_never_held_as_siblings"]),
 ("F1:siblings_both_ways_off", G, "(self.undecided(g) or self.undecided(c))", "self.undecided(c)",
  [F1 + "::test_f1_n1_an_orphaned_rotation_that_copied_no_rows_is_held_uncertain",
   UG + "::test_f1_an_undecided_marker_orphan_and_its_marker_parents_other_children_are_uncertain_both_ways"]),
 ("F1:dangling_parent_off", G, "and (n.orphan or (n.parent_gone and self.conflicting(sid))))", "and n.orphan)",
  [F1 + "::test_f1_n1_a_dangling_parent_rotation_with_an_inherited_delegate_marker_is_held_with_its_parent"]),
 ("F1:importer_parent_gone_flag_off", IMP, "            if brain_groups.hermes_parent_gone(ss, self._held_ids):", "            if False:",
  [F1 + "::test_f1_n1_a_dangling_parent_rotation_with_an_inherited_delegate_marker_is_held_with_its_parent"]),
 ("F1:graph_backup_parent_gone_off", G, "            n.parent_gone = n.parent_gone or hermes_parent_gone(ss, held)",
  "            n.parent_gone = n.parent_gone",
  [F1 + "::test_f1_n1_a_dangling_parent_rotation_with_an_inherited_delegate_marker_is_held_with_its_parent",
   F1 + "::test_f1_data_stored_before_f1_the_backup_in_hand_supplies_the_dangling_parent"]),
 ("sk3_graph_marker_edges_off", G, "                if value and value[:200] != n.parent:\n                    g.add_edge(value, n.sid, MARKER_HOW[marker])",
  "                if False:\n                    g.add_edge(value, n.sid, MARKER_HOW[marker])",
  [D1 + "::test_a_marker_naming_a_withheld_conversation_joins_in_the_import_that_first_sees_it",
   F1 + "::test_f1_sk3_a_v16_tagged_rotation_with_compressed_from_is_linked_by_its_marker_edge"]),
]
only = sys.argv[1:]
db = "f1m"
env = dict(os.environ, TEST_DATABASE_URL="postgresql+asyncpg://cc:cc@127.0.0.1:55432/%s" % db,
           TEST_CREDIT_REPAIR_DATABASE_URL="postgresql+asyncpg://cc:cc@127.0.0.1:55432/%s_cr" % db,
           HERMES_SRC="", REQUIRE_HERMES_SRC="")
out = open(os.path.join(S, "results.tsv"), "a")
for name, f, old, new, tests in M:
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
    path = os.path.join(root, "backend", f)
    text = open(path).read()
    n = text.count(old)
    if n != 1:
        print(name, "INVALID (%d matches)" % n, flush=True)
        out.write("%s\t%s\tINVALID %d\n" % (name, f, n)); out.flush()
        continue
    open(path, "w").write(text.replace(old, new))
    r = subprocess.run([PY, "-m", "pytest", "-p", "no:randomly", "-q", "-rf", *tests], cwd=os.path.join(root, "backend"),
                       env=env, capture_output=True, text=True, timeout=3600)
    last = [l for l in r.stdout.splitlines() if " passed" in l or " failed" in l or " error" in l][-1:] or [r.stdout[-200:]]
    failed = [l.split(" ")[1] for l in r.stdout.splitlines() if l.startswith("FAILED ")]
    verdict = "CAUGHT" if r.returncode != 0 else "SURVIVED"
    print(name, verdict, last[0], flush=True)
    out.write("%s\t%s\t%s\t%s\t%s\n" % (name, f, verdict, last[0], " ".join(failed) or "-")); out.flush()
shutil.rmtree(os.path.join(S, "copy"), ignore_errors=True)
