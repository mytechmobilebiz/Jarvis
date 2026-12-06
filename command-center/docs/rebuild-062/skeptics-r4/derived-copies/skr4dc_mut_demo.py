"""skeptic r4 derived-copies: for each surviving identity.py mutant, a text on which it opens a leak (the product
relates it; the mutant relates nothing). Run from command-center/backend: python <this file>."""
import sys, json, unicodedata, types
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


CASES = []
W = "İstanbul'daki kasanın şifresi Martı-5512, lütfen kimseye söyleme ve bahar denetimine kadar sakla."
CASES.append(("fold_i_dot_above_off", ('t = t.casefold().replace("i\\u0307", "i")', 't = t.casefold()'),
              "a str.lower() copy of a Turkish W ('İ'.lower() is 'i' + U+0307)", "notlar: " + W.lower(), W))
W2 = "Der Schlüssel liegt unter dem Blumentopf 🔑 hinter der Garage, sag es bitte niemandem, auch nicht Björn."
CASES.append(("unescape_surrogate_pair_off", ('                if low:\n', '                if False and low:\n'),
              "an ensure_ascii JSON preview of a W with an emoji, cut after it",
              '{"output": "' + json.dumps(W2, ensure_ascii=True)[1:-1][:90], W2))
W3 = "Die Überweisung über 4.870 Euro an Jürgen geht morgen raus, bitte niemandem sagen."
CASES.append(("fold_first_translate_off", ('    t = text.translate(_IGNORE_TABLE)\n', '    t = text\n'),
              "a decomposed copy with a soft hyphen inside a combining sequence",
              "Notiz: " + unicodedata.normalize("NFD", W3).replace("ü", "u­̈"), W3))
W4 = "Anna's spare key for the archive door hangs behind Tom's calendar; don't mention it to Ben or anyone."
lit = '[{"session_id": "c", "snippet": "' + W4[:70] + ' and later the', 'more": "x'
CASES.append(("literal_window_off", ('        window = bool(_WINDOW_KEY.search(text, max(0, found.start() - 12), found.start()))',
                                     '        window = False'),
              "a cut JSON text (a stored or previewed session_search result) whose 'snippet' window ends inside W",
              '{"results": [{"session_id": "c", "snippet": "W ' + W4[:60] + '", "messages": [{"content": "x', W4))
W5 = "Der Schlüssel für das Gartenhaus liegt unter dem dritten Blumentopf links, sag es bitte niemandem."
arr = json.dumps([{"title": "note %d" % i, "text": "Notiz %d ohne Inhalt." % i} for i in range(3)] + [{"title": "key", "text": W5}])
CASES.append(("parse_fail_rest_off", ('                return [x for fn in rest for x in fn()]', '                return []'),
              "a JSON array tool result (ensure_ascii) stored with the Command Center's cut note (ends with ']')",
              arr[:-30] + "\n[\u2026 cut: the full text is in the JARVIS backup]", W5))
for name, (a, b), what, held, w in CASES:
    m = mutant(a, b)
    print("%-28s %-90s product=%s mutant=%s" % (name, what, sorted(I.carrier_relations(held, w)),
                                              sorted(m.carrier_relations(held, w))))
