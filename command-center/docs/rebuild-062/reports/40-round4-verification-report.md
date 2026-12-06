# 0.6.2 Option C (rebuilt), fix round 4: verification report

**Date:** 2026-12-06.

**Verdict: NOT PASS. 0.6.2 stays NO-GO.**

The owner's PASS rule needs all three conditions:

| Condition | Result |
|---|---|
| 1. Every privacy-critical mutation is CAUGHT or COMPENSATED, with reproducible evidence | **Does not hold.** The consolidation matrix has 333 rows. Of the privacy-critical rows, 207 are CAUGHT, 16 COMPENSATED and 2 SURVIVED (one of the two is equivalent). Outside the matrix, the reviewers found **6 privacy-relevant mutants in `identity.py`** that survive the suite; each comes with an example text that it lets through (section 1). |
| 2. No critical privacy failure remains | **Does not hold.** The reviewers found **6 HIGH leaks** (RO-1, F-A, F-B, F-C, F-E and F-F) and **2 MEDIUM** (GP-1 and F-D). They also found a blind spot in the test checker (the oracle) that hides RO-1 from every seed run (RO-1b). The four privacy-relevant owner points from earlier rounds are still open (section 7). |
| 3. The regression after the fixes passes | **Does not hold.** In the second-withhold arm, 42 of 1,800 runs fail, the same count as F-R2. In the new round-4 arm, 1,328 of 1,800 runs fail. Every failure falls in a recorded class, and most classes wait on an owner decision (section 5). |

**What the round achieved:**
- All four round-3 leaks are closed in the shapes the round-3 reviewers described, and in the nearby shapes this round found.
- Three new leaks were found and fixed this round: RECON-90, RECON-88, and three orphan shapes under RECON-71.
- Every round-3 test gap is closed.
- The simulator now generates the round-3 blind spots.

**Where the new leaks came from:** round 4 introduced none of them. Every new leak fails the same way on the pre-round-4 freeze F-R2, except F-F: F-R2 fails a wider version of that case. The reviewers built them from the pinned Hermes source, using shapes the simulator still does not generate:
- Hermes's own cut markers and redaction masks;
- cuts that land inside a combined character;
- the Command Center's own storage cut;
- a withheld message that is gone from a later backup while a copy of it is not.

**Frozen candidate:** F-R3 is commit `a88ade7`. The manifest `freeze-FR3-MANIFEST.sha256` covers 794 files and has SHA-256 `2fb28e0257d3324c8ad8a44f35852153c86e097e5547c8b5ab4aa795c60eb576`. Each reviewer checked its copy against the manifest, with `sha256sum -c` returning 0, before and after its runs.

**Step reports:** `progress/F1.md`–`F4.md` and `progress/C1.md`, and the reviewers' `skeptics-r4/<name>/REPORT.md`. Order:
1. F1 groups;
2. F2 releases;
3. F3 derived copies;
4. F4 simulator;
5. C1 consolidation (freeze F-R3);
6. three independent reviewers on F-R3.

## 1. Mutation testing
**Consolidation matrix:** `progress/C1-mutation/MATRIX.md`. The driver is `driver.py`, and its dry run applied every mutant: "333 rows, 0 problems". Each mutant ran on its own copy with its own databases.

| Class | Privacy-critical | Other |
|---|---|---|
| CAUGHT | 207 | 107 |
| COMPENSATED (each with a failing double mutant) | 16 | – |
| SURVIVED | 2 | 1 |

- The three survivors:
  - `f3_quick_marks_off` is equivalent (RECON-74).
  - `F4:sim_cut_fallback_off` is equivalent, because the simulator never generates the text that would make it differ. The releases reviewer agrees.
  - `C1:recon64_piece_in_hand` survived (RECON-92). The releases reviewer has since built a reachable case (`skeptics-r4/releases-oracle/test_skr4_ro_piece.py`):
    - F-R3 with the guard on: "3 passed".
    - With the mutant: "3 failed". The row comes out 'none', and the one-click release frees it.

    So the guard works at F-R3, but the suite has no test for it until that file is brought in.
- All 75 recovered round-3 matrix rows are mapped. The round-3 survivors `unrepr_cut_keep`, `open_literal_off`, `cut_per_line_off` and `sk3_graph_marker_edges_off` are now CAUGHT.
- The releases reviewer independently re-ran 99 of the oracle, simulator and scenario mutant rows: 98 were caught, and the one survivor is `F4:sim_cut_fallback_off`.

**Survivors outside the matrix (derived-copies reviewer, `identity.py`).** Each passed the 13 derived-copy test files and the wide set ("936 passed"). Each lets an example text through that the product catches:

| Mutant | Example text | Product | Mutant |
|---|---|---|---|
| `fold_i_dot_above_off` | Turkish copy made by `str.lower()` | contains | none |
| `fold_first_translate_off` | soft hyphen inside a decomposed (NFD) text | contains | none |
| `unescape_surrogate_pair_off` | emoji preview escaped as ASCII-only JSON (two-part escape), cut | cut | none |
| `masked_unwrap_off` | snippet of a W that has its own lone `<<<` | cut | none |
| `reply_quote_reading_off` | JSON copy of a reply quoting W[:60], in a group | part_of | none |
| `span_cut_width_off` | vision question (wrapper plus W) cut at 50 | cut | none |

Also from the derived-copies reviewer:
- `fold_tail_translate_off` is equivalent.
- `parse_fail_rest_off` and `lead_prefix_off` survived, but no text was found that they let through.

**Groups-paths reviewer:**
- `gp4:hold_uncertain_released_untrusted` survived the full suite. The reviewer could not make it leak and rated it a LOW test gap.
- Six more mutants survived; the reviewer judged them redundant or near-equivalent.

## 2. Round-3 problems: status
| Round-3 item | Status at F-R3 |
|---|---|
| groups-paths **N1, HIGH** (orphaned rotation with an inherited `_delegate_from`) | **Fixed.** The exact shape was already held after the rebuild (RECON-5). Three nearby shapes did leak, and RECON-71 fixes them: a rotation that copied no rows, a dangling parent, and a marker naming a conversation Hermes no longer holds. 26 integration and 4 unit tests, all failing on 519e63f first. The groups reviewer confirmed the fix on new data, but found GP-1 for data stored before F1 (section 6). |
| groups-paths **N2, MEDIUM** (v16 `__orphaned__`) | **Fixed** for every orphan with a marker. RECON-71 residual, an owner point: a v16-tagged orphan with no other marker and no matching copied history stays outside every group. Its carriers of W are still held. |
| releases **N1, HIGH** (stale "none" after a decisions-file or restore withhold; S1, S2, S3) | **Fixed.** S1 and S2 were already held after the rebuild (RECON-31). The audit of every path found three more ways a stale "none" could be shown; none of them freed a row. RECON-72 closes all three with one central hook, `identity.put_stone`. The releases reviewer found nothing against it. |
| derived **F1, MEDIUM-HIGH** (the `session_search` `>>>`/`<<<` snippet) | **Fixed** for the reported shape (RECON-74, D-58): reproduced first, then fixed in the product and the oracle. The derived reviewer's **F-F** is the remaining part: a W that carries its own `>>>`/`<<<`. |
| derived **F2, LOW** (over-hold at the decode cap) | The oracle now applies the same caps as the product (pinned by a test). 2 of 800 deep reads still hit the cap and are held, which is the safe side. The deepest read that still decodes uses all 64 of the 64 allowed steps; that thin margin is an owner point (RECON-75). |
| 3 surviving derived mutants and 1 groups mutant | **Closed.** CAUGHT by tests on real `tool_result_storage.py` output (RECON-76) and by the new sk3 test. |
| Simulator blind spots | **Closed,** behind the new arm `ORACLE_ROUND4=1`. One gap is left (LOW): Hermes deleting a whole lineage is never generated. |
| Oracle did not demand N1 spans or the N4 escape cut | **Closed** (D-59, `DEMAND_SPANS = True`; N4 self-tests). |
| Entry 446 (release without trust) | RECON-73: `archive._withheld_keys` and `later.load_family_readable` are fixed. `importer._readable_uids` had no effect in the probe and the preview lists were already correct, so both are unchanged. |
| 13825 (restore durability) | Fixed by RECON-84. |
| 13639 (W not in hand after its conversation is deleted) | Still a pending owner decision. **RO-1 shows a wider case with a higher impact** (section 6). |
| 13426, 13532, 13754, 13621; groups B, D and N3; N3/R5b; releases N2 | Still pending owner decisions. Unchanged and not counted as new. |

## 3. Test gaps found, and how each ended
- **Closed in consolidation:** three new tests in `test_brain_mutation_closure_c1_062.py` close `rel3:imp_mark_any_backup`, `r4:b6_client_trust` and the Settle triple. Four D-62 self-tests close three simulator mutants.
- **Open, found by the reviewers:**
  - **RO-1b (oracle blind spot):** the oracle's RECON-44 rule turns O3 into a note whenever the current backup lacks W's text, so RO-1's shape can never count as a failure. At F-R3, 10 seed runs carry that note through "live at the end", and 6 of them count as PASSED: 13785 (round-4 arm, both arms), 13459 and 13788 (second-withhold arm, both arms). C1's triage marks 13240 and 13774 "privacy: no" although they carry the note. The same holds on F-R2.
  - **RECON-92:** a reachable case now exists (section 1). The test is not yet in the suite.
  - The reviewers' **6 identity.py survivors** and **`gp4:hold_uncertain_released_untrusted`** (section 1).
  - **Simulator gaps:** Hermes's elision marker, its redaction masks, cuts inside a combined character, the Command Center's own storage cut falling inside W, a W carrying FTS-style marks, and deleting a whole lineage.
- **The reviewers' tests are kept as evidence and not yet in the suite:** `skeptics-r4/groups-paths/`, `skeptics-r4/derived-copies/` and `skeptics-r4/releases-oracle/`.
- The reviewers found no weakened test or oracle property. The oracle diff from F-R2 to F-R3 adds 121 lines and removes 5; each removed line is replaced by a wider condition, the number of note calls is unchanged, and no problem became a note.

## 4. Changes in this round (F-R2 `9077229` → F-R3 `a88ade7`)
**Product** (6 files, +264 / −22):
- `groups.py`: J8 for every orphan whose parent comes only from a marker. A marker naming a conversation that is gone gives 'uncertain', and so does a dangling parent. Orphan siblings are uncertain both ways.
- `importer.py`:
  - the flags `marker_parent_gone` and `hermes_parent_gone`;
  - `MEMBER_REWRITE_GUARD` (RECON-90);
  - `CARRIERS_AT_WRITE` (RECON-88);
  - the release of a later-backup hold covers the content it was compared on (RECON-84).
- `identity.py`:
  - the `put_stone` N-A hook and `stale_none` (RECON-72);
  - highlight masks and snippet windows (RECON-74);
  - decode the masked variant once (RECON-75).
- `review.py`: `keep_hold` N-A, and `hold_carriers(session_ids=)`.
- `archive.py` and `later.py`: trust and coverage checks (RECON-73).

**Oracle and simulator:**
- D-58 to D-65;
- the `ORACLE_ROUND4` arm;
- real-Hermes generators `hermes_search_gen.py` and `hermes_preview_gen.py`;
- new recorded round-4 seeds 13086, 13451 and 13781.

**Tests:** 33 test files changed or added (25 new), +5,595 lines. Two strict expected failures record the owner points RECON-86 and RECON-87.

**Deviation log:** RECON-71 to RECON-92 and D-58 to D-65. No pending owner decision was implemented.

**Dashboard:** unchanged.

## 5. Regression after the fixes (fresh, on F-R3)
| Run | Result |
|---|---|
| Unit | "826 passed, 18 skipped". The 6 tests that need their own environment (test_gate ×4, test_release_version, the test_brain_ops package test) are not counted as passed. |
| Integration, 4 shards | 1,067 passed, 9 skipped, 2 expected failures (RECON-86 and RECON-87), **1 failed**. The failure is `test_0008_waits_for_an_older_importer_that_is_still_running`. It is load-dependent and was already failing at S6, S9, F1 and F4. Cause: the lock check in migration 0008 does not filter by database, so a run on another database trips it. It fails on the safe side and is not counted as passed. |
| Property (ORACLE_SEEDS=0, real Hermes) | "293 passed, 1 skipped" |
| Recorded seeds | Both arms: 17/17. Round-4 recorded seeds, both arms: 3/3. |
| Planted-PIN test, 50 times under load | 50 passed, 0 failed |
| Dashboard | Vitest 264 passed, 1 failed (dashboard-050, which depends on the date). `tsc` is clean. |
| Fresh seeds 13000–13899, second-withhold arm | **42 of 1,800 runs fail, on 32 seeds** (F-R2: the same counts). 4 runs are new: 13175 and 13250, both arms. The bisection points to RECON-84; they are restore differences (RECON-79/70), pending the owner, and expose no withheld words. 4 runs are fixed: 13325 and 13825. The other 34 failing runs are unchanged from F-R2. The only privacy-relevant failure the oracle reports is **13207** (pending N3/R5b); RO-1b shows that the oracle hides others. |
| Fresh seeds 13000–13899, round-4 arm | **1,328 of 1,800 runs fail (666 seeds).** None falls outside a recorded class; the releases reviewer re-derived the classes independently and agrees. The privacy-relevant classes are **RECON-86** (13126, 13239, 13685, 13366), **RECON-87** (13342, 13629, 13711) and **RECON-83** (13514). Most of the rest are RECON-79/80/81/82/85/89/91 and same-uid twins, all pending the owner. |

**Regression result: FAIL.**

## 6. The three independent reviews (on F-R3)
**Groups and lineage reviewer: REFUTED (1 MEDIUM).**
- **GP-1, MEDIUM.** F1's two flags are never set for data stored before F1. A withhold reads only the stored archive, so on such data:
  - (a) a dangling rotation's group rows, including a sub-agent's private answer, are readable;
  - (b) an orphan whose marker names a deleted conversation is a full member, so one click frees its rows;
  - (c) those freed rows stay readable after the next import.

  It needs data stored by a build before F1, such as a development database or a restored F-R2 dump, so it is rated MEDIUM. (a) and (b) fail the same way on F-R2.

  Safe fixes, not applied: treat unstamped marker-only lineages as uncertain until an import has read them, or refuse one-click release while the flags are unknown.
- **Held:**
  - live with extra history;
  - chains of orphaned rotations;
  - restore with the removals-only file;
  - partial copies (J8);
  - rollback;
  - Hermes migrations v16 and v33, the reset freeze when a conversation is reopened, and worker rotation markers. v33 and the reopen freeze produce the pending B/D/N3 shape, so they are not new.

**Derived copies reviewer: REFUTED (5 HIGH, 1 MEDIUM).** All examples were made with the real pinned Hermes code.
- **F-A, HIGH.** Hermes cuts text at a fixed number of code points: in summaries, session reads, previews and recent-message lists. The cut can fall inside a combined character. After `fold`, the cut text is no longer a prefix of W, so neither the product nor the oracle reads it as a cut.
  - Unit test: 90 of 156 cases fail.
  - Flows: unrelated rows stay readable showing 36 to 177 characters of W, at the withhold, after Settle, after a later import and on live.
  - Same on F-R2.
- **F-B, HIGH outside groups.** Hermes's elision marker `⟪HERMES-CONTEXT-COMPRESSION: N of M chars omitted…⟫` is not read as a cut mark. It shows up to 3,912 characters of W, readable at the withhold and after Settle. Inside a group the evidence wrongly says 'none'. Same on F-R2.
- **F-C, HIGH outside groups.** Hermes's redaction masks (`ghp_ab...6789`, `KEY=***`) differ from the Command Center's `[REDACTED:<kind>]`. A terminal row is readable with every word of W except the token. Same on F-R2.
- **F-D, MEDIUM.** RECON-22's "bare common URL" is implemented as "any bare URL". A W that is a bare private link counts as generic, so its copies stay readable. Same on F-R2.
- **F-E, HIGH (new, differs from RECON-87).** When the Command Center's own storage cut falls inside W, its cut note starts with "[", which defeats the prefix check, so W's beginning is stored and readable: 151 characters in a terminal row, and 411 in tool-call arguments cut at 500. Same on F-R2.
- **F-F, HIGH outside groups.** A W that has its own `>>> … <<<` (for example a Python prompt) loses its own marks when the highlight marks are removed. A snippet then shows W whole and stays readable. F-R2 fails a wider version of the same case.
- **Held:**
  - plain cuts with no decomposed characters;
  - Turkish copies;
  - multi-line W;
  - URL credentials;
  - terminal redaction that leaves keys whole;
  - session reads of summaries;
  - titles;
  - snippets of W with FTS-style marks;
  - the LIKE window of W's beginning.

**Releases and oracle reviewer: REFUTED (1 HIGH, 1 MEDIUM).**
- **RO-1, HIGH.** W is withheld and Settle is done. JARVIS then writes a carrier of W in an unrelated conversation, for example a session read showing W whole. Then either:
  - (a) Hermes deletes W's conversation, or
  - (b) a gateway `/retry` drops only W's row.

  The next backup has the carrier but not W. The Command Center keeps no fingerprint of W, so the carrier is imported readable and stays readable, on the test copy and on live.

  This is the 13639 family, but it needs less (no same-uid copy) and shows more (W whole). Same on F-R2.
- **RO-1b, MEDIUM.** The oracle's RECON-44 note hides RO-1 from every seed run (section 3).
- **RECON-92:** reachable case built; the guard holds at F-R3 (section 1).
- **Held:**
  - every untyped release body returns 400 or 422 and writes nothing: 16 body shapes, the query string, the other HTTP methods, and the other roles, even when they type the word;
  - the 60 existing release and trust tests;
  - simulator conformance: 81 passed;
  - every one of the 1,328 round-4-arm failures was re-classified, and none falls outside the triage.

## 7. Unresolved privacy, security and data-isolation failures
**Confirmed leaks at F-R3** (none was introduced by round 4):
1. **RO-1, HIGH:** a carrier of W is imported readable once W itself is gone from the backup, whether its conversation was deleted or a `/retry` dropped the row. The fix needs a fingerprint of W kept at withhold time. That is the same design change as the pending decision 13639, so it needs the owner's decision.
2. **F-E, HIGH:** the Command Center's own storage cut inside W.
3. **F-A, HIGH:** a cut at a code point inside a combined character.
4. **F-B, HIGH:** Hermes's elision marker.
5. **F-C, HIGH:** Hermes's redaction masks.
6. **F-F, HIGH:** a W with its own `>>>`/`<<<`.
7. **GP-1, MEDIUM:** F1's flags are missing on data stored before F1.
8. **F-D, MEDIUM:** any bare URL counts as generic.

**Oracle and test gaps:**
- RO-1b, the RECON-44 note;
- the 6 identity.py survivors and `gp4:hold_uncertain_released_untrusted`;
- RECON-92's test is not yet in the suite;
- the simulator does not generate the reviewers' shapes.

**Privacy-relevant owner points** (unchanged; listed again because they block PASS):
- **13207** (N3/R5b): a middle piece of W is readable.
- **RECON-86:** an original user message stays readable while the reply quoting it is withheld (Q8 (a)).
- **RECON-87:** W's words lie only past the 4,000-character storage cut. They are not stored in the Command Center, but they are in the JARVIS backup.
- **RECON-83:** a released uncertain row whose text no backup will hold again keeps the export waiting, so a later withhold never reaches live.

**Other owner decisions waiting:**
- groups B, D and N3;
- same-uid twins (13426, 13532, 13754, 13300, 13556, 13261, 13276, 13373, 13628);
- releases N2;
- 13639;
- 13621;
- a reopened parent held both ways;
- costs;
- RECON-70 and RECON-79 (a restore may hold more than the original history; now also reached through RECON-84);
- 13580;
- RECON-71's v16 residual;
- RECON-72 (re-settled backup);
- RECON-75's margin of 64 of 64 steps;
- RECON-80, 81, 82, 85 (a)–(i), 89, 91 and 92;
- the RECON owner points from the rebuild (for example RECON-53, 58, 59 and 60).

**Remaining release blockers:**
- everything above;
- the 6 tests that need their own environment;
- run 12 (2,000 scenarios);
- Linux packaging for the NAS;
- shell versions of the restore and import scripts;
- upgrade tests from the version installed on the NAS;
- a QNAP/Linux simulation;
- brain-check.

The backup-import fallback stays unapplied (owner decision).

## 8. Commits, pushes, releases, installs, deployments
- **Commits:** WIP commits only, all on `wip/brain-062-optionC`, in the format `WIP 0.6.2 option C rebuild: … - UNREVIEWED, NOT A RELEASE, NO-GO`. The head after the reviews is `456f43f`, and local and `origin` match. No force-push, no other branch, no PR.
- **Main checkout:** at `7e985d7`, unchanged. Its only untracked entry is `.worktrees/`.
- **Releases, installs, deployments:** none. Nothing was installed, deployed or published. The owner's running Command Center on the NAS was not touched; it is not reachable from this cloud session. No real JARVIS data or backup was imported. No external research was run.
- **Test databases:** every round-4 database was dropped.
- **Disk:** about 20 GB free.
- **Cleanup candidates, not deleted:**
  - the reviewers' scratch copies under `/home/user/rebuild/skr4-*` (12 directories, about 0.6 GB);
  - the leftover test databases `r1g`, `r1g2`, `r1m` and `r1p`, each with its `_cr` twin, in `cc-test-pg`.

These runs show the listed properties on the scenarios tested; they do not prove that no leak remains.
