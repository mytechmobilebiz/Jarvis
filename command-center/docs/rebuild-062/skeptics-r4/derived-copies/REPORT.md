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

## Mutants of app/brain/identity.py (a88ade7)
Command (from any directory; own databases; the copy verified with sha256sum -c against freeze-FR3-MANIFEST.sha256
before and after, RESTORED_OK):
  eval "$(bash command-center/docs/rebuild-062/env.sh)"; export HERMES_SRC REQUIRE_HERMES_SRC=1
  TEST_DATABASE_URL=postgresql+asyncpg://cc:cc@127.0.0.1:55432/<own db> TEST_CREDIT_REPAIR_DATABASE_URL=...<own db>_cr
  $PY skr4dc_mut.py <a88ade7 copy>/command-center/backend mut-results.tsv [names]          (13 derived-copy files)
  SKR4_EXTRA="tests/unit <9 derived integration files> --deselect <2 packaging tests>" ... mut-results-broad.tsv
Baseline: 13 files "202 passed in 61.12s"; broad set "936 passed, 18 skipped, 2 deselected, 1 xfailed" (unmutated, the
same set without --deselect: "2 failed, 872 passed, 18 skipped, 1 xfailed in 95.39s"; the 2 are packaging tests).

| mutant | 13 files | broad | leak text (skr4dc_mut_demo.py / skr4dc_mut_demo2.py, out-mut-demo*.txt) |
|---|---|---|---|
| fold_tail_translate_off | SURVIVED | - | equivalent (NFKC never yields a default-ignorable that the first pass left) |
| fold_i_dot_above_off | SURVIVED | SURVIVED | str.lower() copy of a Turkish W: product contains, mutant [] |
| fold_first_translate_off | SURVIVED | SURVIVED | soft hyphen inside an NFD sequence: product contains, mutant [] |
| unescape_surrogate_pair_off | SURVIVED | SURVIVED | ensure_ascii preview with an emoji, cut: product cut, mutant [] |
| literal_window_off | SURVIVED | CAUGHT (test_brain_derived_f3_062 integration) | - |
| parse_fail_rest_off | SURVIVED | SURVIVED | no text found where the product relates and the mutant does not (F-E's stored-cut JSON: both []) |
| lead_prefix_off | SURVIVED | SURVIVED | none found; likely equivalent (a lead-only reading is the prune window, which is cut_end at 40: the cut-point route gives the same cut) |
| masked_unwrap_off | SURVIVED | SURVIVED | snippet of a W with its own lone '<<<' (here-string): product cut, mutant [] |
| reply_quote_reading_off | SURVIVED | SURVIVED | JSON copy of a reply quoting W's first 60 chars (group): product part_of, mutant none |
| span_cut_width_off | SURVIVED | SURVIVED | vision_analyze question (wrapper + W) cut at 50: product cut, mutant [] |
| fold_dotless_i_off, json_window_off, quote_block_off, prune_window_off, masked_frag_off, quick_snapshot_off, quick_quote_shape_off, short_w_family_off, tail_gram_gate_strict, capped_not_checked_off | CAUGHT | - | - |

## Checked and held (no leak found in these shapes; not a claim of absence)
- NFC / plain code-point cuts of Hermes's summaries (controls of F-A), Turkish copies (product's fold), multi-line W.
- URL credentials (Hermes '***:***@' and the Command Center's clean give the same text), terminal redaction leaving
  env_key / pw_assign whole.
- session_search reads of compaction summaries (held through the 2,000 '…' cut), titles (derive_title cuts at a word
  boundary; the title path compares raw text), the FTS snippet of a W whose own marks are FTS-shaped ('>>>WICHTIG<<<':
  identical / cut), the LIKE window of W's beginning (cut).
- Stored cut with W wholly before the cut (F-E control); a URL W with a path (F-D control).

## Verdict: REFUTED (HIGH: F-A, F-B outside groups, F-C outside groups, F-E, F-F outside groups; MEDIUM: F-D and the group 'none' evidence of F-B, F-C, F-F). Own databases skr4dc, skr4dc_cr, skr4dc2, skr4dc2_cr dropped.
