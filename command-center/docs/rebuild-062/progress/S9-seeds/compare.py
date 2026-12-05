"""S9 fresh seeds (F-R2) vs S6 (F-R1): signatures per seed and arm (signatures from S6-seeds/compare.py).
Usage: compare.py --before <s6 jsonl...> --after <s9 jsonl...> [--problems]
A file's arm is h1 when its name ends in f1a/f1b.jsonl (or -problems.jsonl), else h0."""
import collections, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'S6-seeds'))
SIGS = [
    ("A3-nib-second", r"^A3 .*second withhold.*evidence \['not_in_backup'\]"),
    ("A3-nib", r"^(A3|C3-evidence) .*evidence \['not_in_backup'\]"),
    ("A3-none", r"^(A3|C3-evidence) .*'none' "), ("A3-other", r"^(A3|C3-evidence) "),
    ("B7-restore", r"^B7 .*restore of a backup"), ("B7-rollback", r"^B7 .*rollback of X"), ("B7-reimport", r"^B7 .*re-import of X"),
    ("B1-changed", r"^B1 .*changed its text"), ("B1-disappeared", r"^B1 .*disappeared"), ("B1-readable", r"^B1 .*became readable"),
    ("O2-group-readable", r"^O2 .*never released"), ("O2-carrier", r"^O2 .*carries the withheld"),
    ("O2-copy", r"^O2 .*rollback copy"),
]
def sig(p):
    for n, rx in SIGS:
        if re.search(rx, p): return n
    return p.split(" ")[0]
def load(files):
    sigs = collections.defaultdict(dict); probs = collections.defaultdict(dict)
    for f in files:
        arm = 'h1' if re.search(r'f1[ab](-problems)?\.jsonl$', f) else 'h0'
        for l in open(f):
            d = json.loads(l)
            sigs[d['seed']][arm] = sorted({sig(p) for p in d['problems']}); probs[d['seed']][arm] = d['problems']
    return sigs, probs
a = sys.argv[1:]
bf = a[a.index('--before') + 1:a.index('--after')]
af = [x for x in a[a.index('--after') + 1:] if not x.startswith('--')]
before, bprobs = load(bf); after, probs = load(af)
runs = sum(len(v) for v in after.values()); fail_runs = sum(1 for v in after.values() for s in v.values() if s)
bad = sorted(s for s, v in after.items() if any(v.values()))
bbad = sorted(s for s, v in before.items() if any(v.values()))
print('F-R2: seed runs %d, seeds %d, failing seeds %d, failing runs %d' % (runs, len(after), len(bad), fail_runs))
print('F-R1: seed runs %d, failing seeds %d, failing runs %d' % (sum(len(v) for v in before.values()), len(bbad),
      sum(1 for v in before.values() for s in v.values() if s)))
cnt = collections.defaultdict(set)
for s, v in after.items():
    for arm, ss in v.items():
        for x in ss: cnt[x].add((s, arm))
for k, xs in sorted(cnt.items(), key=lambda x: -len(x[1])):
    print('%-20s %4d runs %3d seeds  e.g. %s' % (k, len(xs), len({x[0] for x in xs}), ' '.join('%d%s' % x for x in sorted(xs)[:10])))
kinds = collections.defaultdict(list)
for s in sorted(set(before) | set(after)):
    for arm in ('h0', 'h1'):
        b = before.get(s, {}).get(arm); n = after.get(s, {}).get(arm)
        if b is None or n is None:
            if b or n: kinds['missing-arm'].append('%d%s' % (s, arm))
            continue
        if not b and not n: continue
        k = 'new' if not b else 'fixed' if not n else 'unchanged' if b == n else 'changed'
        kinds[k].append('%d%s' % (s, arm))
same_text = [r for r in kinds['unchanged'] if probs[int(r[:-2])][r[-2:]] == bprobs[int(r[:-2])][r[-2:]]]
kinds['unchanged, other text'] = [r for r in kinds['unchanged'] if r not in same_text]
for k in ('new', 'fixed', 'unchanged', 'unchanged, other text', 'changed', 'missing-arm'):
    print('runs %-22s %3d: %s' % (k, len(kinds[k]), ' '.join(kinds[k])))
print('seeds failing now that passed in both arms at F-R1:', [s for s in bad if not any(before.get(s, {}).values())])
print('seeds failing at F-R1 now passing in both arms:', [s for s in bbad if len(after.get(s, {})) == 2 and not any(after[s].values())])
for s in bad:
    print(s, dict(after[s]), '| F-R1:', dict(before.get(s, {})))
if '--problems' in sys.argv:
    for s in bad:
        for arm, ps in sorted(probs[s].items()):
            for p in ps: print('%d %s %s' % (s, arm, p[:400]))
