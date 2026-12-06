"""C1: triage of every failing fresh seed run on F-R3 (both arms that C1 ran with fresh seeds 13000-13899).

  triage_c1.py sw <F-R3 jsonl...>   second-withhold arm vs F-R2 (S9-seeds/results/s9f*), with S9's verdict per seed
  triage_c1.py r4 <F-R3 jsonl...>   round-4 arm (ORACLE_ROUND4=1) vs the last F4 run of each seed (lane runs 3, 4, 6, 7:
                                     F4-seeds/results/r4-f4{t,u,v,w}*); F-R2 had no round-4 arm. Classes are F4's
                                     (triage_r4.py's classifier, unchanged); 'NEW:' is anything else.

Each failing run gets: status (new: passed before / fixed: failed before, passes now / unchanged: same classes, with
'same text' or 'other text' / changed: other classes), a verdict (PRODUCT as documented, ORACLE, PENDING OWNER, or
INVESTIGATE for anything not in a known class) and its privacy relevance. Arm h1 is a label ending in 1a/1b."""
import collections, glob, gzip, json, os, re, sys

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _classifier():
    src = open(os.path.join(P, "C1-seeds", "triage_r4.py")).read()
    ns = {}
    exec(src[:src.index("tot = 0")], ns)
    return ns["classify"]


def _sig():
    src = open(os.path.join(P, "C1-seeds", "compare.py")).read()
    ns = {"__file__": os.path.join(P, "C1-seeds", "compare.py")}
    exec(src[:src.index("def load(")], ns)
    return ns["sig"]


def arm_of(f):
    return "h1" if re.search(r"[a-z]1[ab](-problems)?\.jsonl(\.gz)?$", f) else "h0"


def load(files, tag=None):
    out = {}
    for f in files:
        lab = tag(f) if tag else os.path.basename(f).split(".")[0]
        for l in (gzip.open(f, "rt") if f.endswith(".gz") else open(f)):
            if l.strip():
                d = json.loads(l)
                out[(d["seed"], arm_of(f))] = (d["problems"], lab)
    return out


# Round-4 arm: verdict and privacy relevance per F4 class (F4.md, deviations.md RECON-79..91).
R4V = [
    ("A3-not_in_backup-next-import", "PRODUCT as documented, fail-closed label (RECON-82, open)", "no (held, never one click)"),
    ("A3-not_in_backup+uncertain", "PRODUCT as documented, fail-closed label (RECON-82/85g)", "no (held)"),
    ("A3-not_in_backup (RECON-80", "PRODUCT as documented, fail-closed label (RECON-80/82)", "no (held)"),
    ("C3-not_in_backup", "PRODUCT as documented, fail-closed label (RECON-80/85f)", "no (held, confirmation required)"),
    ("C3-cut-unverified", "PRODUCT as documented, fail-closed label (RECON-81)", "no (held)"),
    ("A3/C3-label-on-held", "PRODUCT as documented, label stronger than the oracle's (RECON-81/85d)", "no (held)"),
    ("B7-restore", "PENDING OWNER (RECON-79 with RECON-70: restore order)", "no (O2 quiet: what is shown is what an admin released)"),
    ("B7-reimport", "PENDING OWNER (RECON-89 with RECON-70)", "no (more held)"),
    ("A5-live-holds-more", "PRODUCT, fail-closed over-hold (RECON-85e)", "no (live holds more)"),
    ("A5-uid-key", "PRODUCT, open (RECON-85i)", "no (the summary carries no withheld words)"),
    ("B4-live-holds-more", "PRODUCT, fail-closed over-hold (RECON-85c)", "no (over-hold)"),
    ("A4-released-rows-wait", "PRODUCT, fail-closed over-hold (RECON-85h)", "no (over-hold)"),
    ("B2-stored-cut", "PENDING OWNER point (RECON-87, strict xfail)", "YES (withheld words past the stored cut readable)"),
    ("B5-stored-cut", "PENDING OWNER point (RECON-87, strict xfail)", "YES (withheld words past the stored cut readable)"),
    ("B2-quote-original", "PENDING OWNER point (RECON-86, strict xfail; plan 4.3's documented outcome)", "YES (the quoted original's words readable, as documented)"),
    ("same-uid-twin", "PENDING OWNER (same-uid twins)", "no (fail-closed direction)"),
    ("A3-no-evidence on a repair", "PRODUCT, fail-closed, open (RECON-91)", "no (held, typed word required)"),
    ("RECON-90, fixed", "INVESTIGATE (RECON-90 is fixed on this product)", "?"),
]


# Seeds F4 triaged by hand after its lane run 3 (F4.md 'Re-runs on ccd6a28'; RECON-83, RECON-85) whose problems
# triage_r4.py's classifier leaves as 'NEW:': (seed, problem prefix) -> class.
SEED_CLS = {
    (13510, "A2 "): "A2-over-withhold rule 7 'the original JARVIS copied' (RECON-85b)",
    (13514, "A5 "): "A5-second-export-refused (RECON-83)",
    (13514, "O8 "): "O8/B2-W2-not-on-live-after-refused-export (RECON-83)",
    (13514, "B2 "): "O8/B2-W2-not-on-live-after-refused-export (RECON-83)",
    (13522, "A5 "): "A5-released-group-rows-shown-on-live (RECON-85a)",
    (13126, "B2 "): "B2-quote-original (RECON-86)",
    (13636, "A5 seed 13636: test copy vs live"): "A5-mixed: released uncertain rows shown on live (RECON-85a) + carriers held on live only (RECON-85e)",
}


def r4_class(classify, seed, p):
    c = classify(p)
    if c.startswith("NEW:"):
        for (s, pre), k in SEED_CLS.items():
            if s == seed and p.startswith(pre):
                return k
    return c


R4V += [
    ("RECON-85b", "PRODUCT, over-withhold (RECON-85b, open)", "no (a row withheld for good without review; over-withholding)"),
    ("A5-second-export-refused", "PENDING OWNER point (RECON-83, fail-closed liveness)", "no by itself (nothing readable; the export waits)"),
    ("W2-not-on-live", "PENDING OWNER point (RECON-83: follows from the refused export)",
     "YES-liveness (W2's words stay readable on live as the first file left them until the admin keeps the rows; the export refuses and says so)"),
    ("A5-mixed", "PRODUCT, fail-closed (RECON-85a, RECON-85e)",
     "no (live's check_c quiet: O2 released_ok on the uncertain conversation's readable rows, O8/B2; live holds the carriers)"),
    ("RECON-85a", "PRODUCT, fail-closed (RECON-85a)", "no (live shows what the admin released; the test copy holds more)"),
]


def r4_verdict(c):
    if c.startswith("NEW:"):
        return "INVESTIGATE", "?"
    for k, v, pr in R4V:
        if k in c:
            return v, pr
    return "INVESTIGATE", "?"


# Second-withhold arm: S9's verdict per F-R2 failing seed (S9.md, 'Triage of the 32 failing fresh seeds').
SWV = {}
for s in (13207,):
    SWV[s] = ("PENDING OWNER (N3 / R5b)", "YES (a piece of W2 readable)")
for s in (13300, 13556):
    SWV[s] = ("PENDING OWNER (same-uid twins)", "no (held 'not in this backup')")
for s in (13517, 13658):
    SWV[s] = ("PENDING OWNER (groups-paths B, D)", "no (over-hold)")
for s in (13000, 13325, 13775, 13825, 13550):
    SWV[s] = ("PRODUCT, fail-closed (RECON-70, owner point)" + ("; also PENDING OWNER same-uid prune twin" if s == 13000 else ""),
              "no (no withheld word readable; B2 silent)")
for s in (13010, 13024, 13078, 13091, 13098, 13201, 13219, 13233, 13235, 13256, 13450, 13466, 13468, 13530, 13659,
          13689, 13706, 13859, 13626, 13687, 13773):
    SWV[s] = ("PRODUCT, fail-closed over-hold (S8, A5)", "no (live holds more)")
SWV[13580] = ("PRODUCT as documented (RECON-68), fail-closed; PENDING OWNER 13580", "no (held, never one click)")


# New or changed second-withhold runs on F-R3, traced in C1 (C1.md 'Triage'): (seed, arm) -> (verdict, privacy).
SW_TRACED = {}
SW84 = {13175: "h0, h1", 13250: "h0, h1"}  # new B7 runs whose run on F-R3 with RECON-84's line reverted passes (arms run)
SW_TRACED[(13175, "h0")] = ("PENDING OWNER (RECON-79 shape (b) with RECON-70: restore order); new since RECON-84 (ccd6a28, bisected: "
                    "F-R3 tests with app/ of fee26b4 pass, of ccd6a28 fail; F-R3 with RECON-84's one line reverted passes)",
                    "no ('live at the end' check_c on the restored state, O2 released_ok and O8/B2, quiet: the rows shown "
                    "are what an admin released)")
for _s in SW84:
    for _a in ("h0", "h1"):
        SW_TRACED[(_s, _a)] = SW_TRACED[(13175, "h0")]


def main():
    mode, files = sys.argv[1], sys.argv[2:]
    after = load(files)
    if mode == "sw":
        sig = _sig()
        before = load(sorted(glob.glob(os.path.join(P, "S9-seeds/results/s9f*-problems.jsonl"))))
        bname = "F-R2 (S9)"
        cls = lambda seed, ps: sorted({sig(p) for p in ps})
    else:
        classify = _classifier()
        fs = []
        for letter in "tuvw":  # oldest first: the last F4 run of a seed wins
            fs += sorted(glob.glob(os.path.join(P, "F4-seeds/results/r4-f4%s*-problems.jsonl.gz" % letter)))
        before = load(fs, tag=lambda f: {"t": "F4 run 3 (pre D-63/64/65, RECON-84)", "u": "F4 run 4 (pre RECON-88)",
                                         "v": "F4 run 6 (916d1eb, pre RECON-90)", "w": "F4 run 7 (fa7932a = F-R3 product)"}[
            re.search(r"r4-f4([tuvw])", f).group(1)])
        bname = "F4"
        cls = lambda seed, ps: sorted({r4_class(classify, seed, p) for p in ps})
    runs = len(after)
    failing = sorted(k for k, (ps, _) in after.items() if ps)
    print("%s arm on F-R3: seed runs %d, seeds %d, failing runs %d, failing seeds %d" % (
        mode, runs, len({k[0] for k in after}), len(failing), len({k[0] for k in failing})))
    status = collections.Counter()
    verd = collections.Counter()
    rows = []
    for k in sorted(set(after)):
        ps, _ = after[k]
        b = before.get(k)
        bps = b[0] if b else None
        if not ps and not bps:
            continue
        if not ps:
            st = "fixed"
        elif bps is None:
            st = "no earlier run"
        elif not bps:
            st = "new"
        elif cls(k[0], ps) == cls(k[0], bps):
            st = "unchanged, same text" if ps == bps else "unchanged, other text"
        else:
            st = "changed"
        status[st] += 1
        if not ps:
            rows.append((k, st, [], cls(k[0], bps), b[1] if b else "", "", ""))
            continue
        cs = cls(k[0], ps)
        if mode == "sw":
            v, pr = SWV.get(k[0], ("INVESTIGATE", "?"))
            if k in SW_TRACED:
                v, pr = SW_TRACED[k]
            elif st not in ("unchanged, same text", "unchanged, other text"):
                v, pr = "INVESTIGATE (" + st + "; F-R2: " + v + ")", pr
        else:
            vs = [r4_verdict(c) for c in cs]
            v = "; ".join(sorted({x[0] for x in vs}))
            pr = "; ".join(sorted({x[1] for x in vs}))
        verd[v] += 1
        rows.append((k, st, cs, cls(k[0], bps) if bps else [], b[1] if b else "-", v, pr))
    print("vs %s, runs by status: %s" % (bname, ", ".join("%s %d" % x for x in sorted(status.items()))))
    if mode == "r4":
        per = collections.defaultdict(collections.Counter)
        for k, st, cs, bcs, bl, v, pr in rows:
            per[bl or "-"][st] += 1
        for bl, c in sorted(per.items()):
            print("  before = %s: %s" % (bl, ", ".join("%s %d" % x for x in sorted(c.items()))))
    print("failing runs by verdict:")
    for v, n in sorted(verd.items(), key=lambda x: -x[1]):
        print("  %4d  %s" % (n, v))
    byc = collections.defaultdict(list)
    for k, st, cs, bcs, bl, v, pr in rows:
        for c in cs:
            byc[c].append("%d%s" % k)
    print("failing runs by class:")
    for c, xs in sorted(byc.items(), key=lambda x: -len(x[1])):
        v, pr = r4_verdict(c) if mode == "r4" else ("", "")
        print("  %4d  %s%s" % (len(xs), c, "  [%s | privacy: %s]" % (v, pr) if mode == "r4" else ""))
    print("runs (seed arm | status | classes now | classes before | before run | verdict | privacy):")
    for k, st, cs, bcs, bl, v, pr in rows:
        print("%d %s | %s | %s | %s | %s | %s | %s" % (k[0], k[1], st, ",".join(cs) or "-", ",".join(bcs) or "-", bl, v or "-", pr or "-"))


if __name__ == "__main__":
    main()
