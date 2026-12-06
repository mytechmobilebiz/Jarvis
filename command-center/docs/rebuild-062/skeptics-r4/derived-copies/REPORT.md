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

## F-B (HIGH outside groups; MEDIUM in a group; new): Hermes's elision marker hides W's head
- Hermes cuts every model-visible text through agent/compression_marker.elide(): head +
  '⟪HERMES-CONTEXT-COMPRESSION: N of M chars omitted here by Hermes's context compressor.⟫'. Not a cut mark for the
  product (identity._CUT_MARK) nor the oracle (oracle._CUT_MARK); no handling of '⟪' anywhere in app/brain or
  tests/property. Callers: the compaction handoff's verbatim user section (4,000 per message), the historical task
  snapshot (repr elided at 1,400), the static fallback turns (700), the clarify summary (199).
- Unit: test_skr4dc_elide_unit.py: a88ade7 "57 failed, 2 passed in 0.68s" (19 elided copies showing 72 to 3,912
  folded characters of W: product carrier {}, product group ('none',), oracle {}); F-R2 identical (57 failed).
- Flows: test_skr4dc_elide_flows.py: a88ade7 "3 failed in 6.84s":
  (1) group: P2's handoff (3,912 characters of W) held with evidence ['none'] (summary form: typed word needed);
  (2) outside: the same note pasted into O (held, identical) and O compacted: O2's handoff READABLE with 3,912
  characters of W at the withhold and after Settle; held after the next import once Settle kept O's carrier;
  (3) without Settle's keep: readable at the withhold and after two later imports.
  F-R2 identical ("3 failed in 6.32s", same dicts).

## F-C (HIGH outside groups; MEDIUM in a group; new): Hermes's own redaction inside a copy of W
- The Command Center compares cleaned texts ('[REDACTED:<kind>]'); Hermes masks credential spans its own way before
  it writes a copy ('ghp_ab...6789' in terminal output, 'OPENAI_API_KEY=***' / 'PASSWORD=***' in the compaction
  handoff). The copy differs from cleaned W in that span: nothing relates; every other word of W is readable.
- Flows: test_skr4dc_redact_flows.py: a88ade7 "4 failed in 5.59s": an unrelated conversation's `cat notes.txt`
  terminal row (Hermes's redact_terminal_output of W) READABLE at the withhold and after a later import, showing
  every word of W but the token; the group handoff of W (env_key, pw_assign, gh_token) held with evidence ['none'].
  F-R2 identical ("4 failed in 5.96s").

## F-D (MEDIUM, RECON-22 not fail-closed): any bare URL is 'generic'
- identity._GENERIC_URL matches scheme + ANY host (+ '/', a search/index/wiki path), though RECON-22 says 'a bare
  common URL'. A withheld message that is a bare link to a private or sensitive site is generic: carrier_relations
  drops identical/contains, so every copy outside its group stays readable.
- test_skr4dc_generic_url_flows.py: a88ade7 "2 failed, 1 passed in 4.68s" ({'withhold': 'readable', 'later import':
  'readable'} for https://www.kinderwunschzentrum-muenchen.de/ and https://anna-mueller-therapie.example.org/; the
  control with a path is held). F-R2 identical ("2 failed, 1 passed in 4.58s").

## F-E (HIGH, new; differs from RECON-87): the Command Center's own stored cut, landing inside W
- mapping.cut appends '\n[… cut: the full text is in the JARVIS backup]'. The '[' before the '…' cut mark ends the
  text in front of the mark, so no beginning of W is found (product and oracle). RECON-87 records W wholly past the
  cut (nothing of W stored); here W's beginning IS stored and readable.
- test_skr4dc_stored_cut_flows.py: a88ade7 "2 failed, 1 passed in 6.24s": an unrelated terminal result (W from
  character 3,800) readable with W's first 151 folded characters at the withhold and after a later import; an
  unrelated tool call whose arguments hold a long W (stored cut at 500) readable with 411 characters. Control (W
  before the cut) held. F-R2 identical ("2 failed, 1 passed in 5.43s").

## F-F (HIGH outside groups / MEDIUM in a group, new): an FTS5 snippet of a W that has its own '>>> ... <<<'
- RECON-74 reads highlight marks as masks: every mark removed, or each '>>>(.*?)<<<' pair unwrapped, "(a '>>>' or
  '<<<' of W's own kept)". When W itself has a '>>>' before a '<<<' (a Python REPL prompt '>>> unlock(vault=7) <<<', a
  bash here-string), the non-greedy pair regex unwraps W's OWN pair first and the all-marks variant drops W's own marks
  too: no variant equals W's text with only Hermes's marks removed. A session_search hit (real Hermes b1a63506,
  skr4dc_gen4.py, fixture skr4dc_marks_texts.json: W after character 4,000 of a summary, so the snippet is the only
  copy) shows W whole (129 folded characters) and relates to nothing: carrier {} / group ('none',) / oracle {}.
  Control (the same W without its own marks): 'contains'.
- test_skr4dc_fts_marks_unit.py: a88ade7 "6 failed, 7 passed in 0.36s" (the repl rows; controls pass);
  F-R2 9077229 "12 failed, 1 passed in 0.35s" (the controls fail too there: the round-3 F1 shape, open on F-R2).
- test_skr4dc_fts_marks_flows.py: a88ade7 "2 failed, 1 passed in 5.22s":
  outside every group, the search result in unrelated conversation O: {'withhold': 'readable', 'later import':
  'readable'} (control held); in W's own conversation: ('held with its conversation: a withheld conversation group',
  ['none'], 'summary') - wrong evidence. F-R2 "3 failed in 5.02s" (control readable too): NOT identical; F-R2 is a
  superset (the shape is the part of round-3 F1 that the F3 fix left open).
- Not re-reported: the snippet that starts inside W (an end piece; RECON-74 'kept as it was, pending N3/R5b') and the
  LIKE route's 120-character middle windows (none for W and control alike).
