F2 evidence (fix round 4, releases N1 S1/S2/S3 and entry 446). Paths to the scratch area are shown as <scratch>.

fail-before-88d45a0.txt
  The F2 test files (test_brain_releases_f2_062.py, test_brain_release_trust_f2_062.py, the unit test file with
  test_f2_stale_none_...) run against a git-archive copy of 88d45a0's backend (the product code before F2):
  "8 failed, 35 passed". Failing: the 3 audit shapes (a file's / decisions-apply's / a restore's withhold of a key held
  here for another withhold: X 'none' stays, stored and shown), the kept hold of no group (crafted), the read side
  (crafted direct insert), _withheld_keys with an untrusted release, load_family_readable's trust/coverage, and the
  stale_none unit test (new name). Passing on 88d45a0: the source shapes S1 (x2), S2 (x2), S3 (R4's RECON-31 had built
  the skeptic's probe), the _readable_uids probe, the preview probe and the end-to-end safe-copy probe.

releases-n1-f7b-state-leak.txt
  The source shapes S1/S2 with every N-A path for files off, eligible_now's compared check off and F2's guards off
  (the round-3 'f7b' state, mutant F2:releases_n1_f7b_state), the evidence asserts removed so the freeing is reached:
  "4 failed": `assert not freed` (one click and an untyped per-row release free X).

releases-n1-f7b-state-readable.txt
  The same state, with only the end-state check (X held, W2's mark nowhere) after the next import: "4 passed": in these
  shapes the next import lists X again (the release does not cover that backup's content), so the readable end state
  the skeptic reported was not reproduced here.
