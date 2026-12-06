# skeptic r4 derived-copies: running report (UNREVIEWED, NOT A RELEASE, NO-GO)

Frozen code: F-R3 a88ade7 (manifest verified: sha256sum -c --quiet rc 0 on the copy /home/user/rebuild/skr4-derived-copies).
Own databases: skr4dc, skr4dc_cr, skr4dc2, skr4dc2_cr (dropped at the end).

## Log
- Generator skr4dc_gen.py (real Hermes at HERMES_SRC b1a63506): Hermes's own cuts (context_compressor summaries at
  40/50/57/60/77, session_search read 2,000 + '…', tool_result_storage preview, list_recent_user_messages 77 + '...')
  of W texts in decomposed form (NFD German, Vietnamese with combining tone marks, Korean conjoining jamo, halfwidth
  katakana with separate voicing marks) and NFC controls. Fixture: skr4dc_split_texts.json.
- Probe: every cut that ends between a base character and its combining mark / jamo / voicing mark: product
  carrier_relations, family_relations AND oracle relations_c all empty (31 of 31 split cuts on natural W); every plain
  cut control relates ('cut').

## F-A (HIGH, new): a Hermes cut inside a combining sequence of W hides W's beginning (product and oracle)
- Shape: Hermes cuts by code point (session_search read 2,000 + '…', tool_result_storage preview, vision_analyze
  [:50], execute_code [:60], terminal [:77], delegate_task [:57], the generic prune [:40], /undo previews [:77]).
  When the cut ends between a base character and its combining mark (W in decomposed form: macOS text, Vietnamese tone
  marks), between conjoining Hangul jamo, or before a halfwidth voicing mark, fold()'s NFKC composes differently in
  the cut text than in W: the cut's last folded character is not W's, so identity._suffix_prefix (and the oracle's)
  finds no beginning of W and the whole-reading prefix test fails too. Nothing relates: carrier_relations = {},
  group_relations = ('none',) (one-click evidence in a group), oracle relations_c = {} (seeds cannot see it).
- Unit: test_skr4dc_split_cut_unit.py: a88ade7 "90 failed, 66 passed in 0.71s" (out-unit-a88ade7.txt): every one of
  30 split cuts with >= 24 folded characters of W visible fails all three (product carrier, product group 'none',
  oracle); 65 plain-cut controls pass. 9077229 (F-R2): the same 90 failures plus 7 oracle-only vision50 controls
  (D-59, fixed in F3): "97 failed, 59 passed in 0.92s" (out-unit-9077229.txt).
- Flows: test_skr4dc_split_cut_flows.py: a88ade7 "6 failed, 3 passed in 16.56s" (out-flows-a88ade7.txt). O's tool row
  stays readable with W's first 177 (de_nfd2, W 185 folded chars), 152 (vi), 107 (ko), 151 (multi-line NFD), 75 (ja),
  36 (vision50 vi) folded characters at the withhold, after Settle, after a later import and on live. Controls (a cut
  between two characters; NFC W) are held as carriers with 'cut'. F-R2: identical (out-flows-9077229.txt,
  "6 failed, 3 passed in 15.79s", same readable counts).
