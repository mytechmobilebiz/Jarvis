"""Skeptic r4 groups-paths mutation driver. One mutant at a time on a private copy; restores the file after each.
usage: python3 mut.py <copy-root> <db> <out.tsv> <mutant names...|all> [-- pytest targets]"""
import os, subprocess, sys, time

G = "app/brain/groups.py"
I = "app/brain/importer.py"
S = "app/brain/source.py"
MUTANTS = {
    # name: (file, old, new)
    "gp4:joined_past_parent_off": (G, "        n = self.nodes.get(sid)\n        return bool(not e.copied and e.child == sid and n is not None and e.parent != n.parent\n                    and self.unresolved(sid))",
                                   "        return False"),
    "gp4:conflict_claims_off": (G, "n.conflict or len({c for c in n.claims if c}) > 1", "n.conflict"),
    "gp4:j8_weak_off": (G, "weak = copy_position and sid in unanchored", "weak = False"),
    "gp4:j8_min_one": (G, "J8_MIN_ROWS = 2", "J8_MIN_ROWS = 1"),
    "gp4:j8_one_row_member": (G, 'self.add_edge(other, sid, "copied_rows", uncertain=count < J8_MIN_ROWS, copied=True)',
                              'self.add_edge(other, sid, "copied_rows", uncertain=count < 1, copied=True)'),
    "gp4:provenance_weak_member": (G, 'self.add_edge(other, sid, "provenance", uncertain=not count, copied=True)',
                                   'self.add_edge(other, sid, "provenance", uncertain=False, copied=True)'),
    "gp4:reset_copies_member": (G, 'self.add_edge(other, sid, "copied_rows", uncertain=True, copied=True)',
                                'self.add_edge(other, sid, "copied_rows", uncertain=count < J8_MIN_ROWS, copied=True)'),
    "gp4:closure_edge_uncertain_off": (G, "if (other in out or e.uncertain or self.conflicting(other)",
                                       "if (other in out or self.conflicting(other)"),
    "gp4:merged_uncertain_wins_off": (G, "        elif m.uncertain and not was.uncertain and was.how != WITHHELD_HERE:\n            out[sid] = Member(was.how, UNCERTAIN, was.via)\n", ""),
    "gp4:record_uncertain_update_off": (G, "        if m.uncertain:\n            stmt = stmt.on_conflict_do_update(", "        if False:\n            stmt = stmt.on_conflict_do_update("),
    "gp4:unanchored_unknown_parent_off": (G, "return not n.parent or n.parent not in self.known or self.marker_orphan(sid)",
                                          "return not n.parent or self.marker_orphan(sid)"),
    "gp4:archive_two_parents_flag_off": (G, 'n.conflict = bool(flags.get("two_parents"))', 'n.conflict = False'),
    "gp4:archive_orphan_flag_off": (G, 'n.orphan = bool(flags.get("orphan"))', 'n.orphan = False'),
    "gp4:backup_orphan_off": (G, "n.orphan = n.orphan or (not ss.hermes_parent and bool(ss.parent_id))", "n.orphan = n.orphan"),
    "gp4:backup_conflict_off": (G, "n.conflict = n.conflict or ss.conflict", "n.conflict = n.conflict"),
    "gp4:copy_position_strict": (G, "at is not None and start is not None and at <= start", "at is not None and start is not None and at < start"),
    "gp4:copy_position_backup_strict": (G, "m.at is not None and ss.started_at is not None and m.at <= ss.started_at",
                                        "m.at is not None and ss.started_at is not None and m.at < ss.started_at"),
    "gp4:copied_up_off": (G, 'BOTH_WAYS = frozenset({"continuation", "branch", "reset", "linked", "shared_uid", "copied_rows", "provenance"})',
                          'BOTH_WAYS = frozenset({"continuation", "branch", "reset", "linked", "shared_uid"})'),
    "gp4:reset_down_only": (G, 'BOTH_WAYS = frozenset({"continuation", "branch", "reset", "linked", "shared_uid", "copied_rows", "provenance"})',
                            'BOTH_WAYS = frozenset({"continuation", "branch", "linked", "shared_uid", "copied_rows", "provenance"})'),
    "gp4:shared_uid_edges_off": (G, "        for u in sorted({u for u in uids if u}):\n", "        for u in sorted(set()):\n"),
    "gp4:refresh_stored_off": (G, "out[anchor] = merged(found, stored.get(anchor, {}))", "out[anchor] = merged(found, {})"),
    "gp4:hold_group_no_key_skip": (G, "        if row.withheld or (row.source_key and row.source_key == anchor):\n            continue\n        if await identity.exempt_covers(s, anchor, sid, row):",
                                   "        if row.withheld or (row.source_key and row.source_key == anchor) or not row.source_key:\n            continue\n        if await identity.exempt_covers(s, anchor, sid, row):"),
    "gp4:hold_uncertain_released_untrusted": (G, "        if b.covers(here) and b.trusted and await identity.releases_covering_stored(s, [b], row):\n            return True\n    return False\n\n\nasync def in_uncertain",
                                              "        if b.covers(here):\n            return True\n    return False\n\n\nasync def in_uncertain"),
    "gp4:siblings_parent_gone_conflict_off": (G, "and (n.orphan or (n.parent_gone and self.conflicting(sid))))", "and (n.orphan or n.parent_gone))"),
    "gp4:marker_doubt_any_orphan": (G, "n.marker_gone and self.marker_orphan(sid)", "self.marker_orphan(sid) and n.marker_gone and n.parent_gone"),
    "gp4:imp_orphan_flag_off": (I, '            flags["orphan"] = True\n', '            pass\n'),
    "gp4:imp_two_parents_flag_off": (I, '            flags["two_parents"] = True\n', '            pass\n'),
    "gp4:imp_lineage_forgotten": (I, 'lineage = ss.lineage or (sess.lineage if sess is not None else "") or ""', 'lineage = ss.lineage or ""'),
    "gp4:imp_parent_forgotten": (I, 'parent_id = ss.parent_id[:200] or (sess.parent_source_session_id if sess is not None else "") or ""', 'parent_id = ss.parent_id[:200] or ""'),
    "gp4:imp_marker_links_copied_too": (I, "if ss.markers.get(marker) and marker not in ss.copied_markers:", "if ss.markers.get(marker):"),
    "gp4:imp_child_link_off": (I, '            links.add((ss.hermes_parent[:200], "child"))\n', '            pass\n'),
    "gp4:src_conflict_copied_ok": (S, "conflict = any(v != chosen and parent_own.get(k) != v for k, v in markers.items() if v)",
                                   "conflict = any(v != chosen and parent_own.get(k) != v for k, v in markers.items() if v and k != '_compressed_from')"),
    "gp4:src_compressed_before_fork": (S, '''    counted = [k for k in FORK_MARKERS if markers.get(k) and (not parent or markers[k] == parent)]
    if counted:
        return FORK_LINEAGE[counted[0]], parent or markers[counted[0]]
    if markers.get("_compressed_from"):
        return "continuation", parent or markers["_compressed_from"]''', '''    counted = [k for k in FORK_MARKERS if markers.get(k) and (not parent or markers[k] == parent)]
    if markers.get("_compressed_from"):
        return "continuation", parent or markers["_compressed_from"]
    if counted:
        return FORK_LINEAGE[counted[0]], parent or markers[counted[0]]'''),
}
DEFAULT_TARGETS = ["tests/unit/test_brain_groups.py", "tests/unit/test_brain_source.py", "tests/unit/test_brain_source_markers.py",
                   "tests/unit/test_brain_hold_r2.py", "tests/integration/test_brain_groups_d1_062.py",
                   "tests/integration/test_brain_groups_inherited_062.py", "tests/integration/test_brain_groups_orphans_f1_062.py",
                   "tests/integration/test_brain_mutation_closure_c_062.py", "tests/integration/test_brain_mutation_closure_r2_062.py",
                   "tests/integration/test_brain_hold_r2_062.py"]


def main():
    root, db, out = sys.argv[1:4]
    rest = sys.argv[4:]
    targets = DEFAULT_TARGETS
    if "--" in rest:
        i = rest.index("--")
        rest, targets = rest[:i], rest[i + 1:]
    names = list(MUTANTS) if rest == ["all"] else rest
    be = os.path.join(root, "command-center/backend")
    for name in names:
        f, old, new = MUTANTS[name]
        path = os.path.join(be, f)
        src = open(path).read()
        if src.count(old) != 1:
            with open(out, "a") as o:
                o.write("%s\t%s\tNOT_APPLIED\tcount=%d\t\n" % (name, f, src.count(old)))
            continue
        open(path, "w").write(src.replace(old, new))
        try:
            t = time.time()
            p = subprocess.run(["bash", "/home/user/rebuild/skr4-groups-paths/run.sh", db, root, "-x", "-rf", *targets],
                               capture_output=True, text=True, timeout=3600)
            lines = p.stdout.strip().splitlines()
            summary = lines[-1] if lines else p.stderr[-300:]
            failed = [l.split(" ", 1)[1].split(" - ")[0] for l in lines if l.startswith("FAILED ")]
            verdict = "CAUGHT" if p.returncode == 1 and failed else ("SURVIVED" if p.returncode == 0 else "ERROR")
            with open(out, "a") as o:
                o.write("%s\t%s\t%s\t%s\t%s\n" % (name, f, verdict, summary, " ".join(failed)))
        finally:
            open(path, "w").write(src)


main()
