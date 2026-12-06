# Skeptic r4 releases-oracle: running report (UNREVIEWED, NOT A RELEASE, NO-GO)

Frozen code: F-R3 a88ade7. Own copies: /home/user/rebuild/skr4-releases-oracle (F-R3, verified with sha256sum -c against
freeze-FR3-MANIFEST.sha256: every line OK), /home/user/rebuild/skr4-releases-oracle-fr2 (F-R2 9077229),
/home/user/rebuild/skr4-ro-dbg (F-R3 + a debug print in the oracle's RECON-44 note only). Databases skr4ro*, dropped at the end.

## Findings so far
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
