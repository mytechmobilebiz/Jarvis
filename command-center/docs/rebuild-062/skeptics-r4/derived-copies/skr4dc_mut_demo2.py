"""skeptic r4 derived-copies: leak texts for the surviving identity.py mutants found in the second batch (the
product relates the text; the mutant relates nothing). Run from command-center/backend: python <this file>."""
import sys, json, types
sys.path.insert(0, '.')
from app.brain import identity as I
SRC = open('app/brain/identity.py', encoding='utf-8').read()


def mutant(a, b):
    assert SRC.count(a) == 1, a
    m = types.ModuleType("app.brain._idm")
    m.__package__ = "app.brain"
    sys.modules["app.brain._idm"] = m
    exec(compile(SRC.replace(a, b), "identity_mut.py", "exec"), m.__dict__)
    return m


MUT = {
    "span_cut_width_off": ('                cut = bool(width) and len(span) >= width', '                cut = False'),
    "masked_unwrap_off": ('    return [m for m in dict.fromkeys((_HIGHLIGHT.sub("", t), _HIGHLIGHT_PAIR.sub(r"\\1", t))) if m and m != t]',
                          '    return [m for m in dict.fromkeys((_HIGHLIGHT.sub("", t),)) if m and m != t]'),
    "reply_quote_reading_off": ('    for q in reply_quotes(r.text) if "[Replying to" in r.text else ():', '    for q in ():'),
    "lead_prefix_off": ('    if (r.unit or r.lead) and len(f) < len(wf.w) and wf.w.startswith(f):',
                        '    if r.unit and len(f) < len(wf.w) and wf.w.startswith(f):'),
}
CASES = []
W = "the spare key for the archive is taped under the third drawer of Tom's desk, tell nobody please"
q = "Look at the photo: " + W
CASES.append(("span_cut_width_off", "carrier", "a vision_analyze summary whose question (a wrapper + W) is cut at 50 without a mark",
              "[vision_analyze] '%s' (1,234 chars)" % q[:50], W))
W2 = "Für das Backup: tr a-z A-Z <<< $PIN, die PIN des Archivs ist Möwe-5512 und der Ersatzschlüssel hängt hinter Toms Kalender."
snip = W2[:80].replace("Archivs", ">>>Archivs<<<") + "..."
CASES.append(("masked_unwrap_off", "carrier", "an FTS5 snippet ('>>>term<<<', cut: '...') of a W that has its own lone '<<<' (a here-string)",
              json.dumps({"session_id": "s", "snippet": snip}), W2))
W3 = "Meine Therapeutin heißt Dr. Anna Weber, Termin jeden Dienstag um acht in der Praxis am Markt, bitte vertraulich."
reply = '[Replying to: "%s"]\n\nOk, notiert.' % W3[:60]
CASES.append(("reply_quote_reading_off", "group", "a JSON copy (a session_search read) of a reply that quotes W's first 60 characters",
              json.dumps({"messages": [{"role": "user", "content": reply}]}), W3))
W4 = "the spare key for the archive is taped under the third drawer of Tom's desk, tell nobody please"
CASES.append(("lead_prefix_off", "carrier", "a generic prune line (window reading: lead, not unit) whose value is W cut at 40",
              "[note_tool] text=%s (512 chars result)" % W4[:40], W4))
for name, kind, what, held, w in CASES:
    m = mutant(*MUT[name])
    if kind == "carrier":
        p, mm = sorted(I.carrier_relations(held, w)), sorted(m.carrier_relations(held, w))
    else:
        p, mm = I.group_relations(held, w, all_in_hand=True), m.group_relations(held, w, all_in_hand=True)
    print("%-24s %-8s %-100s product=%s mutant=%s" % (name, kind, what, p, mm))
