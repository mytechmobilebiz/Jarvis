"""C1: the round-4 arm's failing runs by class (F4's scratch triage.py classifier, unchanged: RECON-79..91 classes,
same-uid twins; 'NEW:' is anything else). Usage: triage_r4.py <problems jsonl[.gz]...>"""
import gzip
import json, re, sys, collections, glob
def classify(p):
    if p.startswith("B7") and "restore" in p:
        items = re.findall(r"(jarvis:message:[^ ]+?): (\([^)]*\)|None) -> (\([^)]*\)|None)", p)
        rev = [k for k, a, b in items if a.startswith("(True") and not b.startswith("(True")]
        return "B7-restore-less-held" if rev else "B7-restore-more-or-other"
    if p.startswith("A3") and "listed by the next import" in p and "evidence ['not_in_backup']" in p and "computed [" in p:
        return "A3-not_in_backup-next-import (RECON-82)"
    if p.startswith("A3") and "listed by the next import" in p and "evidence ['not_in_backup', 'uncertain']" in p and "computed [" in p:
        return "A3-not_in_backup+uncertain-next-import (RECON-82/85g)"
    if p.startswith("A3") and "['not_in_backup']" in p and "computed []" in p:
        return "A3-not_in_backup (RECON-80/82)"
    if p.startswith("C3-evidence") and "evidence ['not_in_backup'" in p and "computed [" in p:
        return "C3-not_in_backup (RECON-80/85)"
    if p.startswith("A5") and "test copy vs live" in p:
        import re as _re
        items = _re.findall(r"(jarvis:message:[^ ]+?): (\([^)]*\)|None) -> (\([^)]*\)|None)", p)
        if items and all(b.startswith("(True") for k, a, b in items):
            return "A5-live-holds-more (RECON-85)"
    if p.startswith("B4") and "vs a plain import" in p:
        import re as _re
        pairs = _re.findall(r"\((True|False), '[0-9a-f]*'\) vs plain \((True|False),", p)
        if pairs and all(a == "True" and b == "False" for a, b in pairs):
            return "B4-live-holds-more (RECON-85c)"
    if p.startswith("C3-evidence") and re.search(r"evidence \[[^\]]*'not_in_backup'", p) and "computed [" in p:
        return "C3-not_in_backup-among-others (RECON-80/85f)"
    if p.startswith("C3-evidence") and "['cut']" in p and "computed []" in p:
        return "C3-cut-unverified-candidate"
    m = re.search(r"seed (\d+)", p)
    known = {"13629": ("B2", "B2-stored-cut (RECON-87)"), "13628": ("B3", "B3-same-uid-twin (pending owner)"),
             "13239": ("B2", "B2-quote-original (RECON-86)"), "13685": ("B2", "B2-quote-original (RECON-86)"),
             "13261": ("A2", "A2-same-uid-twin placeholder (pending owner)")}
    known2 = {("13711", "B2"): "B2-stored-cut (RECON-87)", ("13711", "B5"): "B5-stored-cut (RECON-87)",
              ("13715", "B7"): "B7-reimport-more-held (RECON-89)",
              ("13276", "B3"): "B3-same-uid-twin placeholder (pending owner)",
              ("13342", "B2"): "B2-stored-cut (RECON-87)", ("13342", "B5"): "B5-stored-cut (RECON-87)",
              ("13366", "B2"): "B2-quote-original in a read (RECON-86)", ("13373", "B3"): "B3-same-uid-twin summary line (pending owner)",
              ("13424", "A3"): "A3-no-evidence on a repair 'upgrade: same JARVIS row' duplicate (RECON-91)",
              ("13876", "A4"): "A4-released-rows-wait (RECON-85h)",
              ("13199", "A5"): "A5-uid-key-names-another-copy (RECON-85i)",
              ("13781", "O5"): "O5-member-rewritten (RECON-90, fixed)", ("13781", "B6"): "B6-member-rewritten (RECON-90, fixed)"}
    if m and (m.group(1), p[:2]) in known2:
        return known2[(m.group(1), p[:2])]
    if m and m.group(1) in known and p.startswith(known[m.group(1)][0]):
        return known[m.group(1)][1]
    if (p.startswith("A3 ") or p.startswith("C3-evidence")) and "does not match the recomputation" in p:
        ev = re.search(r"evidence (\[[^\]]*\])", p)
        if ev and "'none'" not in ev.group(1) and ev.group(1) != "[]":
            return "A3/C3-label-on-held-row-not-none (RECON-81/85d family)"
    return "NEW: " + re.sub(r"\d+", "N", p.split(" (")[0])[:110]
tot = 0; seeds_bad = collections.defaultdict(set); cls = collections.defaultdict(set)
for f in sys.argv[1:]:
    lab = f.split("/")[-1].split(".")[0].replace("-problems", "")
    for l in (gzip.open(f, "rt") if f.endswith(".gz") else open(f)):
        d = json.loads(l); tot += 1
        for p in d["problems"]:
            c = classify(p)
            cls[c].add((lab, d["seed"]))
            seeds_bad[(lab, d["seed"])].add(c)
print("seeds run", tot, "failing", len(seeds_bad))
for c, v in sorted(cls.items(), key=lambda x: -len(x[1])):
    print(len(v), c, sorted(v)[:8])
