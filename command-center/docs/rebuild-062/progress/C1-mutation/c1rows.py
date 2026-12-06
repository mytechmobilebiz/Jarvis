"""C1's rows for driver.py.

FIXES: rows of earlier drivers whose anchor text moved since they ran (the same guard switched off the same way on the
current code; each change is listed in MATRIX.md, 'anchor moved').
rows(): the round-3 matrix rows the earlier drivers never switched off under their source name, C1's closing rows,
and the D-62 scenario rows (round-4 arm), each with its killing tests."""
ID, RV, GR, IM = "app/brain/identity.py", "app/brain/review.py", "app/brain/groups.py", "app/brain/importer.py"
OR = "tests/property/oracle.py"
SCEN = "tests/property/scenario.py"
I = "tests/integration/"
U = "tests/unit/"
IR = I + "test_brain_releases_r2_062.py"
D1 = I + "test_brain_groups_d1_062.py"

FIXES = {
    "R1/m18:seed_pending_too": [(GR, "        if st.session and st.certain and st.group in ids.by_key and st.via not in GROUP_VIAS:",
                                 "        if st.session and st.group in ids.by_key and st.via not in GROUP_VIAS:")],
    "R1/gd1:uncertain_off": [(GR, "                if (other in out or e.uncertain or self.conflicting(other) or self._joined_past_its_parent(other, e)\n"
                                  "                        or self._marker_doubt(other, e)):",
                              "                if (other in out):")],
    "R1/gd1:confirm_uncertain_off": [(ID, "CONFIRM_RELATIONS = (IDENTICAL_REL, RESTATED_REL, CONTAINS, PART_OF, CUT, NOT_CHECKED, UNCERTAIN_REL)",
                                      "CONFIRM_RELATIONS = (IDENTICAL_REL, RESTATED_REL, CONTAINS, PART_OF, CUT, NOT_CHECKED)")],
    "R1/r1:orphan_delegate_anchors": [(GR, "        return not n.parent or n.parent not in self.known or self.marker_orphan(sid)",
                                       "        return not n.parent or n.parent not in self.known")],
    "R1/r1:legacy_groups_off": [(IM, "        await brain_groups.refresh(s)\n        await review.hold_group_rows(s, actor=actor, cause=\"legacy-reset\")",
                                 "        pass")],
    "R2/r2:release_on_evidence_off": [(RV, "    if decided_by is None and stone.via in RELEASE_ON_EVIDENCE and stone.decided_on:",
                                       "    if False:")],
    "R4/rel3:all_in_hand_true": [(IM, "        self.all_in_hand = all_roots <= set(", "        self.all_in_hand = True or all_roots <= set(")],
    "R4/rel3:all_in_hand_false": [(IM, "        self.all_in_hand = all_roots <= set(", "        self.all_in_hand = False and all_roots <= set(")],
    "R4/r4:f1_covering_any": [(ID, "    return undecided + [b for b in found if b.decided_on and b.decided_on in shas]", "    return found")],
    "R4/rel3:hgr_foreign_off+hc_carriers_off": [
        (GR, "                if rel and not await identity.exempt_covers(s, other, sid, row):", "                if False:"),
        (RV, "            if fields and identity.quick_related(fields, q):", "            if False:")],
    "R5/c3:oracle_spans_admission_off": [(OR, "        if r.span and not (allowed or DEMAND_SPANS):", "        if r.span:")],
}

# the import's carrier pass skips the rows of conversations a group records (S5's GROUP_SKIP, the round-3 shape)
GROUP_SKIP = (RV, "            if row.withheld:\n                continue\n            for anchor, rel in cands[int(row.id)]:",
              "            if row.withheld or await session.scalar(select(BrainWithheldSession.source_session_id).where(\n"
              "                    BrainWithheldSession.source_session_id == sid).limit(1)):\n                continue\n"
              "            for anchor, rel in cands[int(row.id)]:")
MARK_ANY = [(ID, "async def mark_exemptions(s: AsyncSession, group: str, row: Exact, *, decided_on: str, kinds: Iterable[str]) -> int:",
             "async def mark_exemptions(s: AsyncSession, group: str, row: Exact, *, decided_on: str, kinds: Iterable[str], any_backup: bool = False) -> int:"),
            (ID, "            BrainWithholdExemption.decided_on == decided_on[:64],",
             "            BrainWithholdExemption.decided_on == decided_on[:64] if not any_backup else BrainWithholdExemption.decided_on.isnot(None),")]


def rows(existing):
    out = [
        # round-3 matrix rows the earlier drivers never switched off under their own name (reconstruction-check.md)
        dict(step="C1", name="gd1:eligible_now_uncertain_off",
             edits=[(RV, "    if not one_click_eligible(relations, role=role, form=form, uncertain=uncertain):",
                     "    if not one_click_eligible(relations, role=role, form=form, uncertain=False):")],
             tests=[U + "test_brain_releases_r2_062.py::test_uncertain_is_never_one_click_eligible_and_never_eligible_now",
                    D1 + "::test_uncertain_a_parent_that_does_not_resolve_is_held_never_one_click_and_the_export_waits"]),
        dict(step="C1", name="rel3:hc_group_skip", edits=[GROUP_SKIP],
             tests=[IR + "::test_skC_a_row_released_for_w1_that_carries_w2_is_held_when_w2_is_withheld",
                    I + "test_brain_mutation_closure_s5_062.py::test_s5_a_typed_release_of_an_uncertain_row_after_a_later_withhold_is_held_again_by_the_next_import"]),
        dict(step="C1", name="rel3:imp_mark_any_backup",
             edits=MARK_ANY + [(IM, "                await identity.mark_exemptions(self.s, anchor, here, decided_on=self.backup_sha, kinds=kinds)",
                                "                await identity.mark_exemptions(self.s, anchor, here, decided_on=self.backup_sha, kinds=kinds, any_backup=True)")],
             tests=[IR + "::test_rel3_6725_a_check_of_one_backups_content_marks_only_that_backups_release",
                    IR + "::test_rel3_6725_a_typed_release_never_makes_another_backups_release_trusted"]),
        dict(step="C1", name="rel3:hgr_mark_any_backup",
             edits=MARK_ANY + [(GR, "                                              kinds={b.kind for b in unchecked}):",
                                "                                              kinds={b.kind for b in unchecked}, any_backup=True):")],
             tests=[IR + "::test_rel3_6725_a_check_of_one_backups_content_marks_only_that_backups_release",
                    IR + "::test_rel3_6725_a_typed_release_never_makes_another_backups_release_trusted"]),
    ]
    out += D62_ROWS
    by = {"%s/%s" % (r["step"], r["name"]): r for r in existing}

    def ed(*ids):
        e = []
        for i in ids:
            e += [x for x in by[i]["edits"] if x not in e]
        return e
    C1T = I + "test_brain_mutation_closure_c1_062.py::"
    out[2]["tests"].insert(0, C1T + "test_c1_rel3_imp_mark_an_imports_check_marks_only_the_release_of_the_backup_it_checked")
    settle = C1T + "test_c1_settle_reads_a_group_member_whose_rows_no_hold_binds"
    out += [
        dict(step="C1", name="r1:settle_groups_off+hgr:sweep_off", edits=ed("R2/r1:settle_groups_off+hgr:sweep_off"),
             tests=[settle]),
        dict(step="C1", name="r1:settle_groups_off+hgr:sweep_off+r2:r10_off",
             edits=ed("R2/r1:settle_groups_off+hgr:sweep_off", "R2/r2:r10_off"), tests=[settle]),
        dict(step="C1", name="hgr:sweep_off+r2:r10_off", edits=ed("R2/hgr:sweep_off", "R2/r2:r10_off"), tests=[settle]),
        dict(step="C1", name="r1:settle_groups_off", edits=ed("R1/r1:settle_groups_off"), tests=[settle]),
        dict(step="C1", name="hgr:sweep_off", edits=ed("R2/hgr:sweep_off"), tests=[settle]),
        dict(step="C1", name="r4:b6_client_trust", edits=ed("R4/r4:b6_client_trust"),
             tests=[C1T + "test_c1_b6_a_confirmed_release_neither_typed_nor_checked_is_never_trusted"]),
        dict(step="C1", name="gd1:confirm_uncertain_off+gd1:eligible_now_uncertain_off",
             edits=ed("R1/gd1:confirm_uncertain_off") + out[0]["edits"],
             tests=[D1 + "::test_uncertain_a_parent_that_does_not_resolve_is_held_never_one_click_and_the_export_waits"]),
    ]
    S4 = [I + "test_brain_release_twin_s4_062.py", U + "test_brain_later_piece_s4.py"]
    S7 = [I + "test_brain_w_candidates_s7_062.py", U + "test_brain_later_stand_in_s7.py"]
    out.append(dict(step="C1", name="rel3:hgr_foreign_off(R7 test)", edits=ed("R4/rel3:hgr_foreign_off"),
                    tests=[IR + "::test_rel3_hold_group_rows_compares_a_released_row_with_other_withheld_texts"]))
    out += [  # stabilisation guards (S4 RECON-62/64, S7 RECON-68; privacy) no earlier driver switched off
        dict(step="C1", name="C1:recon62_of_w_off", edits=[(IM, "        cands = _of_w(own, cands)\n", "")], tests=S4),
        dict(step="C1", name="C1:recon62_of_w_off(seeds test)", edits=[(IM, "        cands = _of_w(own, cands)\n", "")],
             tests=[IR + "::test_seeds_r3_a_same_message_id_member_is_never_taken_as_the_withheld_text"]),
        dict(step="C1", name="C1:recon62_of_w_off+r4:w_text_same_uid",
             edits=[(IM, "        cands = _of_w(own, cands)\n", "")] + ed("R4/r4:w_text_same_uid"),
             tests=[IR + "::test_seeds_r3_a_same_message_id_member_is_never_taken_as_the_withheld_text"]),
        dict(step="C1", name="C1:recon64_piece_off",
             edits=[(IM, "        return bool(set(self._w_absorbed.get(group, set())) - set(row.absorbed))", "        return False")],
             tests=S4 + S7),
        dict(step="C1", name="C1:recon64_piece_in_hand",
             edits=[(IM, "            k for k, v in self.w_texts.items() if v is not None) and not self._w_piece \\\n",
                     "            k for k, v in self.w_texts.items() if v is not None) and True \\\n"),
                    (IM, "                                        all_in_hand=roots <= set(texts) and not (roots & self._w_piece)\n",
                     "                                        all_in_hand=roots <= set(texts) and True\n")], tests=S4 + S7),
        dict(step="C1", name="C1:recon68_unverified_in_hand",
             edits=[(IM, "            and not self._w_unverified  # RECON-64, RECON-68", "            and True  # RECON-64, RECON-68"),
                    (IM, "                                        and not (roots & self._w_unverified),",
                     "                                        and True,")], tests=S7 + S4),
    ]
    LP = ("app/brain/later.py", "piece=piece and w_text is not None,", "piece=False,")
    LU = ("app/brain/later.py", "                    unverified=unverified and w_text is not None)", "                    unverified=False)")
    out += [
        dict(step="C1", name="C1:recon64_decision_piece_off", edits=[LP], tests=S4 + S7),
        dict(step="C1", name="C1:recon64_piece_in_hand+C1:recon64_decision_piece_off",
             edits=[r for r in out if r["name"] == "C1:recon64_piece_in_hand"][0]["edits"] + [LP], tests=S4 + S7),
        dict(step="C1", name="C1:recon68_decision_unverified_off", edits=[LU], tests=S7 + S4),
        dict(step="C1", name="C1:recon68_unverified_in_hand+C1:recon68_decision_unverified_off",
             edits=[r for r in out if r["name"] == "C1:recon68_unverified_in_hand"][0]["edits"] + [LU], tests=S7 + S4),
    ]
    return out


# D-62 (round-4 arm): live is judged against the withholds it knows; from the second file on, W2's words are W2's
D62T = ["tests/property/test_scenario_first_file_c1.py"]
D62_ROWS = [
    dict(step="C1", name="C1:d62_never_lifted",
         edits=[(SCEN, "        if self.full is not None:\n            self.run.withholds, self.full = self.full, None",
                 "        if False:\n            self.run.withholds, self.full = self.full, None")], tests=D62T),
    dict(step="C1", name="C1:d62_second_file_scoped",
         edits=[(SCEN, "            scoped = first_file_withholds(run, two if not dec else None)",
                 "            scoped = first_file_withholds(run, two)")], tests=D62T),
    dict(step="C1", name="C1:d62_drops_first_file",
         edits=[(SCEN, "            run.withholds = run.withholds[:two[\"n_w1\"]]", "            run.withholds = []")], tests=D62T),
]
