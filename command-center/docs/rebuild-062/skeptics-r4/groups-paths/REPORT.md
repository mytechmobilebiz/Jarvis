# Skeptic r4 groups-paths: running report (UNREVIEWED, NOT A RELEASE, NO-GO)

Frozen code: F-R3 a88ade7 (manifest freeze-FR3-MANIFEST.sha256, rc 0 on my copy /home/user/rebuild/skr4-groups-paths).
F-R2 9077229 copy at /home/user/rebuild/skr4-groups-paths-fr2 (manifest rc 0).
Own databases: skr4gp(+_cr), skr4gp2(+_cr) in cc-test-pg. Runner: run.sh <db> <copy-root> <pytest args>.

## Status
- [x] read REBUILD.md, groups.py, source.py markers, importer flags, F1.md, RECON-1..5/12/13/71, sources/23
- [x] probes batch 1 (test_skr4_gp_probes.py)
- [ ] mutation audit groups.py / source.py / importer flags
- [ ] more shapes

## Probe batch 1 results (a88ade7): "4 failed, 5 passed in 13.03s"; F-R2: "9 failed in 12.32s"
- gp1 [copied_rows, no_rows_copied]: FAIL. Pre-F1 data (no hermes_parent_gone): W in dangling rotation D2, D's rows
  (the sub-agent's private answer) readable right after the withhold, until the next import.
- gp1b: FAIL. Pre-F1 data (no marker_parent_gone): orphan O (marker names gone P) is a 'member' of P's group, and
  release-unrelated (one click) releases its rows.
- gp1c: FAIL. ... and after the next import (backup in hand: O 'uncertain') the one-click-released rows are readable.
- gp2 (live with extra history, dangling form), gp3/3b/3c (second orphaned rotation chains): pass on F-R3, fail on F-R2.

## Status update (resume pointers)
- [x] mutation audit: mut.py, all-mutants.tsv (33 mutants; survivors listed in the hand-back), broad-targets.txt
- [x] closers for gp4:hold_uncertain_released_untrusted: test_skr4_gp_mutant_closers.py (pass on F-R3 AND on the mutant: compensated)
- [x] probes batch 2: gp4 restore (pass), gp6 partial copies (pass)
- [ ] full remaining brain integration + property on gp4:hold_uncertain_released_untrusted (mutfull-*.txt)
- Final runs: final-fr3.txt "4 failed, 13 passed in 25.39s"; final-fr2.txt "11 failed, 6 passed in 23.98s"
- Finding GP-1 (MEDIUM): data stored before F1 (no hermes_parent_gone / marker_parent_gone): gp1, gp1b, gp1c fail on
  F-R3 and F-R2 (probes-fr3-gp1-full.txt).
- [x] full run of gp4:hold_uncertain_released_untrusted: survivor-full-run.txt (SURVIVED unit + all 57 brain integration files + property ORACLE_SEEDS=0)
- [x] gp7 rollback/re-create probe (pass on F-R3; fails on F-R2 for w_in_sub_agent)
- Final: final-fr3.txt "4 failed, 15 passed in 41.49s"; final-fr2.txt "12 failed, 7 passed in 38.61s". Done.
