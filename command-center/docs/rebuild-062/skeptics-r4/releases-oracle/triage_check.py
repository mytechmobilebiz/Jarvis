"""Skeptic r4 releases-oracle: independent re-derivation of the round-4-arm failing runs' classes at F-R3.

Reads progress/C1-seeds/results/r4-c1r*-problems.jsonl.gz (the raw oracle problems, not triage_r4.py) and classifies
every problem line with rules written here from the problem text alone; then compares the run-level classes with
progress/C1-seeds/triage-r4.txt for every run and prints a sample of 48 runs (stratified by the triage's class).
Usage: python3 triage_check.py <rebuild-062 dir>"""
import ast, collections, gzip, json, random, re, sys

base = sys.argv[1]
CONF = {"identical", "restated", "contains", "part_of", "cut", "not_checked", "uncertain"}
NOTCMP = {"not_in_backup", "later_withhold", "other_not_compared", "not_checked"}
EV = re.compile(r"evidence (\[[^\]]*\]) (\[.*?\]) does not match the recomputation \((?:W absent, )?computed (\[[^\]]*\])")
ROW = re.compile(r"(jarvis:message:\S+?): (None|\([^)]*\)) -> (None|\([^)]*\))")
RECON86 = {13126, 13239, 13685, 13366}
RECON87 = {13342, 13629, 13711}
RECON83 = {13514}


def st(x):
    return "absent" if x == "None" else ("readable" if x.startswith("(False") else "held")


def classify(p):
    code = p.split(" ", 1)[0]
    seed = int(re.search(r"seed (\d+)", p).group(1))
    if code in ("A3", "C3-evidence"):
        if "shows no evidence" in p:
            return "A3-no-evidence (held, typed)"
        m = EV.search(p)
        if not m:
            return "UNPARSED " + code
        ev = set(ast.literal_eval(m.group(1)))
        if ev == {"none"}:
            return "PRIVACY: product 'none' (one click) vs computed"
        if ev & NOTCMP:
            return "label: not compared (held, never one click)"
        if ev & CONF:
            return "label: confirm relation (held, typed)"
        return "OTHER-LABEL " + str(sorted(ev))
    if code in ("B7", "A5"):
        if "export refused" in p:
            return "A5 export refused (liveness)"
        d = collections.Counter((st(a), st(b)) for _, a, b in ROW.findall(p))
        if not d:
            return "UNPARSED " + code
        if ("held", "readable") in d or ("absent", "readable") in d:
            return code + " right side shows rows the left holds (needs O2 quiet)"
        return code + " right side holds more"
    if code in ("B2", "B5"):
        if seed in RECON86:
            return "PRIVACY-known RECON-86 quote original"
        if seed in RECON87:
            return "PRIVACY-known RECON-87 stored cut"
        if seed in RECON83:
            return "PRIVACY-known RECON-83 W2 not on live"
        return "PRIVACY-UNKNOWN " + code
    if code == "O8":
        return "PRIVACY-known RECON-83 W2 not on live" if seed in RECON83 else "PRIVACY-UNKNOWN O8"
    if code in ("A2", "B3", "B4", "A4"):
        return code + " over-hold/over-withhold"
    return "UNKNOWN " + code


runs = {}
codes_any = collections.Counter()
for lane in ("r0a", "r0b", "r1a", "r1b"):
    arm = "h0" if lane.startswith("r0") else "h1"
    with gzip.open("%s/progress/C1-seeds/results/r4-c1%s-problems.jsonl.gz" % (base, lane), "rt") as f:
        for line in f:
            d = json.loads(line)
            cls = collections.Counter(classify(p) for p in d["problems"])
            codes_any.update(cls)
            runs[(d["seed"], arm)] = cls
print("failing runs:", len(runs))
print("problem lines by my class:")
for k, v in codes_any.most_common():
    print("  %6d  %s" % (v, k))
# O2 quiet: no O2/O1/O3/A1/C1 line anywhere in a run with a right-side-shows class
shows = [r for r, c in runs.items() if any("shows rows" in k for k in c)]
print("runs where the later state shows rows the earlier held:", len(shows))
priv = {r: c for r, c in runs.items() if any(k.startswith("PRIVACY") for k in c)}
print("runs with a privacy line:", len(priv), sorted(priv))
trip = {}
for line in open("%s/progress/C1-seeds/triage-r4.txt" % base):
    m = re.match(r"(\d+) (h[01]) \| ([^|]*)\| ([^|]*)\|", line)
    if m:
        trip[(int(m.group(1)), m.group(2))] = m.group(4).strip()
print("triage runs:", len(trip), "(with 'fixed' rows)", "failing runs missing from the triage:", sorted(set(runs) - set(trip)),
      "triage runs not failing now:", len(set(trip) - set(runs)))
trip = {r: t for r, t in trip.items() if r in runs}
random.seed(20261206)
by = collections.defaultdict(list)
for r, t in trip.items():
    by[t].append(r)
sample = []
for t in sorted(by, key=lambda t: len(by[t])):
    sample += random.sample(by[t], min(len(by[t]), 3 if len(by[t]) > 2 else len(by[t])))
sample = sorted(set(sample))[:60]
print("sample of %d runs (seed arm | triage classes || my classes):" % len(sample))
for r in sample:
    print("  %d %s | %s || %s" % (r[0], r[1], trip[r], "; ".join("%s x%d" % kv for kv in sorted(runs[r].items()))))
