"""skeptic r4 derived-copies: mutants of app/brain/identity.py (one at a time) against the derived-copy tests.
Usage: python skr4dc_mut.py <backend dir> <out.tsv> [names...]. Restores the file after each run."""
import subprocess, sys, os, time
B, OUT = sys.argv[1], sys.argv[2]
ONLY = set(sys.argv[3:])
F = os.path.join(B, "app/brain/identity.py")
MUTANTS = {
    "fold_tail_translate_off": ('    return unicodedata.normalize("NFKC", t).translate(_IGNORE_TABLE)',
                                '    return unicodedata.normalize("NFKC", t)'),
    "fold_dotless_i_off": ('.replace("\\u0130", "i").replace("\\u0131", "i")', '.replace("\\u0130", "i")'),
    "fold_i_dot_above_off": ('t = t.casefold().replace("i\\u0307", "i")', 't = t.casefold()'),
    "fold_first_translate_off": ('    t = text.translate(_IGNORE_TABLE)\n', '    t = text\n'),
    "unescape_surrogate_pair_off": ('                if low:\n', '                if False and low:\n'),
    "literal_window_off": ('        window = bool(_WINDOW_KEY.search(text, max(0, found.start() - 12), found.start()))',
                           '        window = False'),
    "json_window_off": ('                if k in WINDOW_KEYS and isinstance(x, str):', '                if False:'),
    "quote_block_off": ('                out.append(Reading("\\n".join(block), unit=True, lead=True))',
                        '                pass'),
    "prune_window_off": ('                out.append(Reading(window, lead=True, cut_end=len(window) >= PRUNE_WIDTH))',
                         '                pass'),
    "parse_fail_rest_off": ('                return [x for fn in rest for x in fn()]', '                return []'),
    "lead_prefix_off": ('    if (r.unit or r.lead) and len(f) < len(wf.w) and wf.w.startswith(f):',
                        '    if r.unit and len(f) < len(wf.w) and wf.w.startswith(f):'),
    "masked_frag_off": ('        if frag and frag != m:\n', '        if False:\n'),
    "masked_unwrap_off": ('    return [m for m in dict.fromkeys((_HIGHLIGHT.sub("", t), _HIGHLIGHT_PAIR.sub(r"\\1", t))) if m and m != t]',
                          '    return [m for m in dict.fromkeys((_HIGHLIGHT.sub("", t),)) if m and m != t]'),
    "quick_snapshot_off": ('_NEEDS_DECODE.search(f) or SNAPSHOT_LEAD.search(f) or', '_NEEDS_DECODE.search(f) or'),
    "quick_quote_shape_off": ('or SNAPSHOT_LEAD.search(f) or _QUOTE_SHAPE.search(f):', 'or SNAPSHOT_LEAD.search(f):'),
    "reply_quote_reading_off": ('    for q in reply_quotes(r.text) if "[Replying to" in r.text else ():', '    for q in ():'),
    "short_w_family_off": ('    if family and wf.short_words and _word_seq(fwords(r.text), wf.words):', '    if False:'),
    "span_cut_width_off": ('                cut = bool(width) and len(span) >= width', '                cut = False'),
    "tail_gram_gate_strict": ('        if len(tail) < MIN_RELATED or tail[-QUICK_Q:] not in wf.grams:',
                              '        if len(tail) < MIN_RELATED or tail[-QUICK_Q:] not in wf.grams or tail[-1:] in " ,.":'),
    "capped_not_checked_off": ('    if c.capped:\n        out.add(NOT_CHECKED)', '    if False:\n        out.add(NOT_CHECKED)'),
}
TESTS = ["tests/unit/test_brain_carriers_r2_062.py", "tests/unit/test_brain_derived3_062.py",
         "tests/unit/test_brain_derived_f3_062.py", "tests/unit/test_brain_mutation_closure_c3_062.py",
         "tests/unit/test_brain_mutation_closure_c_062.py", "tests/unit/test_brain_mutation_closure_s5_062.py",
         "tests/property/test_hermes_derived3_lines.py", "tests/property/test_hermes_preview_f3.py",
         "tests/property/test_hermes_search_f3.py", "tests/property/test_oracle_carriers_r2.py",
         "tests/property/test_oracle_derived_f3.py", "tests/property/test_oracle_derived3.py",
         "tests/property/test_oracle_spans_c3.py"]
EXTRA = os.environ.get("SKR4_EXTRA", "").split()
orig = open(F, encoding="utf-8").read()
with open(OUT, "a") as out:
    for name, (a, b) in MUTANTS.items():
        if ONLY and name not in ONLY:
            continue
        n = orig.count(a)
        if n != 1:
            out.write("%s\tNOT_APPLIED(count=%d)\n" % (name, n)); out.flush(); continue
        open(F, "w", encoding="utf-8").write(orig.replace(a, b))
        try:
            t0 = time.time()
            p = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:randomly", "-q", "-x", *TESTS, *EXTRA],
                               cwd=B, capture_output=True, text=True, timeout=3000)
            last = (p.stdout.strip().splitlines() or ["?"])[-1]
            fails = [l for l in p.stdout.splitlines() if l.startswith("FAILED")][:1]
            out.write("%s\t%s\t%s\t%s\n" % (name, "CAUGHT" if p.returncode else "SURVIVED", last, fails[0] if fails else "-"))
            out.flush()
        finally:
            open(F, "w", encoding="utf-8").write(orig)
