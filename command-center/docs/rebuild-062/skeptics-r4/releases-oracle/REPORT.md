# Skeptic r4 releases-oracle: running report (UNREVIEWED, NOT A RELEASE, NO-GO)

Frozen code: F-R3 a88ade7. Own copies: /home/user/rebuild/skr4-releases-oracle (F-R3, verified with sha256sum -c against
freeze-FR3-MANIFEST.sha256: every line OK), /home/user/rebuild/skr4-releases-oracle-fr2 (F-R2 9077229),
/home/user/rebuild/skr4-ro-dbg (F-R3 + a debug print in the oracle's RECON-44 note only). Databases skr4ro* / skr4rom* (and _cr twins), dropped at the end.

VERDICT: REFUTED (RO-1, HIGH). This report never claims the absence of leaks: it lists the shapes tried.

## Findings
### RO-1 (HIGH: withheld words readable, test copy and live; 13639 family, wider shape; hidden from the regression)
- Shape: after the backup the withhold / Settle compared, JARVIS writes a carrier of W (a session_search read or
  discovery snippet showing W whole) in an unrelated conversation, then (a) Hermes delete_session removes W's
  conversation, or (b) a gateway /retry drops W's row only (W's conversation and group stay). The next backup holds the
  carrier and not W: the Command Center has no text of W, the carrier stays readable for good.
- Test: test_skr4_ro_w_gone.py (copy into tests/integration). F-R3: "2 failed, 1 passed" (ro1-fr3.txt:
  `AssertionError: withheld words readable` / `assert [('ro_r', 7)] == []` and `[('ro_r', 8)]`); the control (W still in
  the backup) passes. F-R2: identical "2 failed, 1 passed" (ro1-fr2.txt).
- In the C1 regression on F-R3 (recon44-notes-c1.txt, from scratchpad/c1 full lane jsonl): 10 runs carry the oracle note
  'carries W ... while its text was never in hand here (13639 shape)' through 'live at the end'; 6 of them PASSED
  (13785 r4 h0/h1, 13459 sw h0/h1, 13788 sw h0/h1), 4 failed only on A3/B7 and are triaged 'privacy: no' (13240, 13774).
  RECON-44 makes O3 a note when the current snapshot lacks W, so these never count. 13459 and 13788 give the same
  notes and PASS on F-R2 (fr2-13788h0.jsonl, fr2-13459h0.jsonl).
- Known? 13639 (pending owner) is "W's conversation deleted and only a same-uid copy remains; W's absorbed set read only
  from W's own row". RO-1 needs no same-uid copy and no fold: (a) a plain delete_session, (b) a /retry with W's
  conversation intact (13785). Higher impact than recorded: W shown whole ('identical') in an unrelated conversation,
  and 6 regression runs count it as a pass; C1 says "Leaks reproduced in C1: none".

### RO-1b (MEDIUM, evidence): the regression and its triage count RO-1 as pass / 'privacy: no'
- C1's triage-r4.txt has 13240 and 13774 (round-4 arm) as 'privacy: no' (A3/B7 only); their lane outputs carry the
  RECON-44 note on 'live at the end' (recon44-notes-c1.txt). 13785 r4 h0/h1 PASS with the same note. The oracle's
  RECON-44 turns O3 into a note whenever the current snapshot lacks W's text, which is exactly RO-1's shape, so no
  seed run can ever count it. Identical on F-R2 (13459/13788 pass there with the same notes).

## RECON-92 (C1:recon64_piece_in_hand 'no reachable shape found'): a reachable shape, guard holds at F-R3
- test_skr4_ro_piece.py: W1 a Hermes fold (row 2 absorbed row 3's request), W2 withheld in an unrelated conversation;
  a later backup keeps W1's row with its first request only (a piece) and adds, in W2's conversation (or in a new
  markerless child of it), a row repeating W1's absorbed request. F-R3: "3 passed in 6.79s" (ro92-fr3.txt). With the
  C1 mutant C1:recon64_piece_in_hand applied to my copy: "3 failed in 6.52s" (ro92-mut.txt): the row is 'none' /
  one click, and release-unrelated frees it (`"released":[4,6,7]`). Not a product finding at F-R3; it is a test gap
  (the mutant survives the whole suite) that this file closes. The release-unrelated variant releases the repeat of
  W1's absorbed words; its text comes back at the next import.

## Releases: what was tried and held at F-R3 (not a claim of absence)
- test_skr4_ro_api.py, "23 passed in 29.94s" (api-fr3.txt): holds X ('other_not_compared') and C ('identical');
  16 raw untyped bodies (form, text/plain JSON, JSON string/true/list, nested, int, bool, Cyrillic homoglyph,
  combining accent, NUL, 'Confirm' key, duplicate key with the last empty, over-long, title case, word in a sentence)
  all 400/422 and no exemption row; query-string confirm 400/422; PUT/PATCH/DELETE 404/405; viewer, operator,
  operator+ 401/403/404 even typed, and on release-unrelated; release-unrelated (with extra keys confirm/trusted)
  never frees X or C; the withheld message itself and a kept hold are never released even typed.
- Existing release / trust files on my copy, "60 passed in 99.42s (0:01:39)" (rel-fr3.txt):
  test_brain_later_release_f4_062, test_brain_member_rewrite_f4_062, test_brain_release_trust_f2_062,
  test_brain_release_twin_s4_062, test_brain_releases_f2_062, test_brain_releases_r2_062,
  test_brain_uncertain_release_s3_062.
- Read (no shape built): review.one_click_eligible / eligible_now (admin_anchor_keys subset of stone.compared),
  RELEASE_ON_EVIDENCE (RECON-84) vs newest-backup decisions for the other vias, identity.put_stone's
  later_withhold_arrived hook and stale_none, settled_relations / Processor.all_in_hand (_w_piece, _w_unverified),
  importer._readable_uids and _w_text's RECON-90 guard. The RO-1 shape is where 'none needs every text in hand' has
  nothing to hold on to: W's text is not in any backup the carrier is compared in, and CC keeps no fingerprint.

## Oracle (D-52..D-65)
- oracle.py F-R2 -> F-R3: 121 lines added, 5 removed; every removed line is replaced by a wider condition (snippet
  windows read as cut, DEMAND_SPANS, masked readings, D-61 none-needs-row). No problem was turned into a note between
  F-R2 and F-R3 (RECON-44's note predates F-R2; see RO-1b).
- Oracle / simulator / scenario mutants of C1's matrix (99 rows: R5 37, F4 28, S8 18, F3 7, S5 6, C1 3) re-run with
  C1's driver on my copy (driver-patch.diff: scratch path, and a guard that it never writes outside the scratch copy):
  98 caught, 1 survived (oracle-mutants-fr3.jsonl, oracle-mutant-rows.txt). Baseline of the selected tests:
  "125 passed in 78.83s (0:01:18)" (obase-fr3.txt).
  Command: C1_SRCROOT=/home/user/rebuild/skr4-releases-oracle/command-center $PY driver.py --label skr4rom --only <rows>
- Survivor F4:sim_cut_fallback_off ("12 passed in 0.30s"; C1: EQUIVALENT): agreed for generated texts, with one edge:
  placed() is None only when no 16-character run (or, for a short text, the text) is in the row; the part shown is a
  substring of the row plus a cut marker ('…' or '...'), so carried_piece(x.text, shown) can only differ when the
  message's own text contains the marker at the cut. scenario.py's texts never contain '…' or '...'; simulator-only,
  no product impact. Not privacy-relevant at F-R3.
- Conformance (round-4 arm simulator vs pinned Hermes b1a6350): "81 passed in 90.13s (0:01:30)" (conf-fr3.txt).
  Gap (LOW, coverage): Hermes delete_session deletes owned_lineage_ids (the local reset/compression lineage by
  state_meta policy) plus delegate children; the simulator mirrors only the delegate cascade and never creates a local
  lineage policy, so whole-lineage deletes (another way to remove W's conversation, RO-1a) are never generated.
- Triage re-derivation (triage_check.py, triage_check.out): all 1,328 failing round-4-arm runs classified
  independently from results/r4-c1r*-problems.jsonl.gz; 60-run stratified sample compared with triage-r4.txt; no
  failing run missing from the triage (15 triage rows are 'fixed' runs no longer failing). Privacy lines only in the
  known RECON-83/86/87 seeds (13126, 13239, 13342, 13366, 13514, 13629, 13685, 13711, h0/h1); no product 'none' in
  A3/C3 lines; A5 'live shows more' only 13199 h0, 13522 h0, 13636 h1 (documented RECON-85i/a). The classes I derive
  agree with the triage for the sample, except that the problems files cannot show RO-1 (notes are not problems).

## Run lines (F-R3 copy unless said)
- ro1-fr3: 2 failed, 1 passed in 6.77s | ro1-fr2 (F-R2): 2 failed, 1 passed in 7.51s
- ro92-fr3: 3 passed in 6.79s | ro92-mut (C1:recon64_piece_in_hand): 3 failed in 6.52s
- api-fr3: 23 passed in 29.94s | rel-fr3: 60 passed in 99.42s (0:01:39)
- conf-fr3: 81 passed in 90.13s (0:01:30) | obase-fr3: 125 passed in 78.83s (0:01:18) | mutants: 98 caught / 1 survived
- Copy check: sha256sum -c --quiet freeze-FR3-MANIFEST.sha256 in /home/user/rebuild/skr4-releases-oracle: rc=0 (re-run at the end).
