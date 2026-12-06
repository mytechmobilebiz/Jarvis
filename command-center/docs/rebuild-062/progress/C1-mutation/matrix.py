"""C1: build MATRIX.md from driver.py's rows, results.jsonl (+ results-*.jsonl re-runs: the last line per row wins) and
baseline.jsonl. Verdicts:
  CAUGHT       at least one named test FAILS (assertion failure) on the mutant and passes on the baseline
  ERROR        no named test fails, at least one errors (collection / setup) that does not on the baseline
  COMPENSATED  SURVIVED alone, and a double of it with another guard (a row named 'a+b') is CAUGHT
  SURVIVED     every named test passes (or fails / errors on the baseline too)
  INVALID      the mutant does not apply (an old string not found once)
Impact: P = privacy-critical, O = other (the source matrix's own letter where the row is a source row; otherwise P for
a product file, O for the oracle / simulator / scenario, which guard the tests, not the product)."""
import glob, json, os, re, sys
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)
import driver  # noqa: E402

SRC_MATRIX = os.path.join(os.path.dirname(os.path.dirname(S)), "sources", "21-round3-consolidation-part1.md")
EARLIER = ["R1-mutation/results.tsv", "R2-mutation/results.tsv", "R3-mutation/results.tsv", "R4-mutation/results.tsv",
           "R5-mutation/results.tsv", "S5-mutation/results.tsv", "F1-mutation/results.tsv", "F2-mutation/results.tsv",
           "F3-mutation/results-suite-final.tsv", "F4-mutation/results.tsv"]


def src_matrix():
    rows = {}
    lines = open(SRC_MATRIX).read().splitlines()[155:230]
    for l in lines:
        parts = [p.strip() for p in l.split(" | ")]
        if len(parts) >= 7:
            rows[parts[0]] = dict(guard=parts[1], impact=parts[2], test=parts[3], cls=parts[6])
    return rows


def earlier():
    out = {}
    P = os.path.dirname(S)
    for rel in EARLIER:
        p = os.path.join(P, rel)
        if not os.path.exists(p):
            continue
        for l in open(p):
            parts = l.rstrip("\n").split("\t")
            if len(parts) >= 3 and parts[2] in ("CAUGHT", "SURVIVED", "COMPENSATED", "ERROR", "INVALID") or \
                    (len(parts) >= 3 and parts[2].startswith("INVALID")):
                out[parts[0]] = "%s (%s)" % (parts[2], rel.split("/")[0])
    return out


def load_results(pattern):
    out = {}
    for p in sorted(glob.glob(os.path.join(S, pattern)), key=os.path.getmtime):
        for l in open(p):
            l = l.strip()
            if l:
                r = json.loads(l)
                out[r["id"]] = r
    return out


def baseline_cases():
    cases = {}
    for p in sorted(glob.glob(os.path.join(S, "baseline*.jsonl")), key=os.path.getmtime):
        for l in open(p):
            if l.strip():
                cases.update(json.loads(l).get("cases") or {})
    return cases


def verdict(res, base):
    if res is None:
        return "NOT RUN", []
    if res.get("verdict_raw"):
        return res["verdict_raw"], []
    failed = [k for k, v in res.get("cases", {}).items() if v == "failed" and base.get(k) == "passed"]
    errors = [k for k, v in res.get("cases", {}).items() if v == "error" and base.get(k) == "passed"]
    if failed:
        return "CAUGHT", failed
    if errors or (not res.get("cases") and res.get("rc") not in (0, 5)):
        return "ERROR", errors
    return "SURVIVED", []


def line_of(f, old):
    p = os.path.join(driver.WT, "backend", f)
    try:
        t = open(p).read()
    except OSError:
        return "?"
    i = t.find(old)
    return t.count("\n", 0, i) + 1 if i >= 0 else "?"


def impact(r, src):
    base = r["name"].split("#")[0]
    if base in src:
        return src[base]["impact"]
    files = {f for f, _, _ in r["edits"]}
    return "P" if any(f.startswith("app/") for f in files) else "O"


def main():
    rows = driver.load()
    res = load_results("results*.jsonl")
    base = baseline_cases()
    src = src_matrix()
    old = earlier()
    v = {}
    for r in rows:
        v[r["id"]] = verdict(res.get(r["id"]), base)
    comp, same = {}, {}
    ek = {r["id"]: frozenset(map(tuple, r["edits"])) for r in rows}
    for r in rows:
        if v[r["id"]][0] != "SURVIVED":
            continue
        # the same guard switched off the same way by another row (another step's tests) and caught there
        for d in rows:
            if d["id"] != r["id"] and ek[d["id"]] == ek[r["id"]] and v[d["id"]][0] == "CAUGHT":
                same[r["id"]] = d["id"]
                break
        if r["id"] in same:
            continue
        # a double (or larger) mutant containing this one, caught
        for d in rows:
            if ek[d["id"]] > ek[r["id"]] and v[d["id"]][0] == "CAUGHT":
                # genuine only if the double fails a test that the rest of it alone does not fail
                rest = [o for o in rows if ek[o["id"]] == ek[d["id"]] - ek[r["id"]]]
                if rest and all(set(v[d["id"]][1]) <= set(v[o["id"]][1]) for o in rest):
                    continue
                comp[r["id"]] = d["id"]
                break
    for rid, did in same.items():
        v[rid] = ("CAUGHT by the same mutant in %s" % did, v[did][1])
    out = []
    w = out.append
    counts = {}
    for r in rows:
        k = (v[r["id"]][0] if r["id"] not in comp else "COMPENSATED").split(" by ")[0]
        counts[(impact(r, src), k)] = counts.get((impact(r, src), k), 0) + 1
    w("# C1 mutation closure matrix (rebuild consolidation of round 4)")
    w("")
    w("Status: UNREVIEWED, NOT A RELEASE, NO-GO. Generated by progress/C1-mutation/matrix.py from driver.py's rows, "
      "results*.jsonl and baseline.jsonl. Code: the worktree head named in progress/C1.md. A CAUGHT row shows that the "
      "named test fails with that one guard switched off; it does not show that no leak remains.")
    w("")
    w("Totals (impact, verdict): " + ", ".join("%s %s: %d" % (a, b, n) for (a, b), n in sorted(counts.items())))
    w("")
    w("Columns: row id (step/name) | impact | mutant (file:line of the old text on head; 'anchor moved' = the earlier "
      "driver's text moved and C1 re-anchored the same edit) | verdict | killing tests (new failures; first three) | "
      "summary line | earlier result | also run as")
    w("")
    w("| row | imp | mutant | verdict | killing test | summary | earlier | also |")
    w("|---|---|---|---|---|---|---|---|")
    for r in rows:
        vv, killed = v[r["id"]]
        if r["id"] in comp:
            vv = "COMPENSATED by %s" % comp[r["id"]]
        loc = "; ".join("%s:%s" % (f, line_of(f, o)) for f, o, _ in r["edits"])
        if r.get("anchor_moved"):
            loc += " (anchor moved)"
        rr = res.get(r["id"]) or {}
        kt = " ".join(killed[:3]) + (" (+%d)" % (len(killed) - 3) if len(killed) > 3 else "")
        w("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["id"], impact(r, src), loc, vv, kt.replace("|", "/") or "-",
            (rr.get("summary") or rr.get("problem") or "").replace("|", "/"), old.get(r["name"], "-"),
            ", ".join(r.get("also", [])) or "-"))
    w("")
    w("## Round-3 matrix rows recovered in the sources (sources/21 lines 156-230)")
    w("")
    w("| source row | source impact | source class | rebuild row(s) | verdict now |")
    w("|---|---|---|---|---|")
    for name, s in src.items():
        mine = [r for r in rows if r["name"].split("#")[0] == name or name in r.get("name", "").split("+")
                and r["name"] == name]
        mine = [r for r in rows if r["name"] == name]
        vs = "; ".join("%s: %s" % (r["id"], "COMPENSATED" if r["id"] in comp else v[r["id"]][0]) for r in mine)
        w("| %s | %s | %s | %s | %s |" % (name, s["impact"], s["cls"].split(";")[0].strip(),
                                          ", ".join(r["id"] for r in mine) or "none", vs or NOTE.get(name, "-")))
    open(os.path.join(S, "MATRIX.md"), "w").write("\n".join(out) + "\n")
    w("")
    w("## Open rows (SURVIVED after C1's closing work)")
    w("")
    for rid, text in ANALYSIS.items():
        w("- %s: %s" % (rid, text))
    open(os.path.join(S, "MATRIX.md"), "w").write("\n".join(out) + "\n")
    surv = [(r["id"], impact(r, src)) for r in rows if v[r["id"]][0] in ("SURVIVED", "ERROR", "NOT RUN", "INVALID",
                                                                         "TIMEOUT") and r["id"] not in comp]
    print("totals", counts)
    for s in surv:
        print("OPEN", s[0], s[1], v[s[0]][0])


ANALYSIS = {  # rows left SURVIVED after C1's closing work, with the analysis (MATRIX.md 'Open rows')
    "F3/f3_quick_marks_off": "EQUIVALENT (F3, RECON-74): the quick filter's word skeleton drops the highlight marks, so "
                             "a row with '>>>' is never skipped without the extra trigger; kept as a belt",
    "F4/F4:sim_cut_fallback_off": "EQUIVALENT since D-65 (5db5d3d; simulator, impact O): placed() returns None only when "
                                  "no 16-character run of the message is in the row, and then no 16-character run can "
                                  "be in the part shown (a prefix or a window of the row), so the fallback's "
                                  "carried_piece() is False; F4 caught it on 69a2d14, before the runs rule",
    "C1/C1:recon64_piece_in_hand": "SURVIVED, no closing test (privacy belt): a piece of the withheld fold exists only "
                                   "in a later backup, whose rows go through the later classifier, where "
                                   "later.Decision(piece=True) already gives 'not in this backup' "
                                   "(C1:recon64_decision_piece_off CAUGHT); the importer's all_in_hand sites (D3 "
                                   "settled_relations, the group-hold mark, _group_evidence) are not reached with a "
                                   "piece in any shape found; the double with the Decision rule fails only what the "
                                   "Decision rule alone fails (not COMPENSATED); RECON-92",
}

NOTE = {"m18:dec_nfkc_off": "no separate guard in the rebuild: NFKC is applied by identity.fold to every reading "
                            "(cr2:ci_nfkc_off, CAUGHT); the source had it COMPENSATED by that same double"}

if __name__ == "__main__":
    main()
