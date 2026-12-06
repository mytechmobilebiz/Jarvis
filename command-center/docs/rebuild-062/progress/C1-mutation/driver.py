"""C1 mutation closure driver (rebuild consolidation of round 4).

Loads every mutant of the earlier rebuild drivers (progress/R1..R5-mutation, S5-mutation, S8-mutation,
F1..F4-mutation) by reading their definitions without running their loops, plus C1's own rows (c1rows.py: the
round-3 matrix rows the earlier drivers named differently or never switched off, the four round-3 survivors, closing
tests added in C1). Each row: name, edits [(backend-relative file, old, new)], killing tests.

Usage:
  driver.py list                      every row (step, name, files, tests)
  driver.py dry                       apply every row's edits to the current worktree text (in memory): each old
                                      string must occur exactly once and the edit must change the file
  driver.py run [--workers N] [--only name,...] [--steps S,...] [--out file]
                                      each row on a scratch copy of the worktree's backend (one copy per worker,
                                      edits written, tests run with JUnit XML, files restored), own databases
                                      c1m<worker> (+ _cr); one JSON line per row in --out (default results.jsonl)
  driver.py baseline [--workers N]    the union of every row's tests on unmutated copies (failures recorded)
The verdict (CAUGHT / SURVIVED / ERROR) is computed by matrix.py against the baseline: a row is CAUGHT when at least
one of its named tests FAILS (assertion failure) on the mutant and passes on the baseline.
"""
import ast, hashlib, json, os, re, shutil, subprocess, sys, threading, time, queue
import xml.etree.ElementTree as ET

WT = os.environ.get("C1_SRCROOT", "/home/user/Jarvis/.worktrees/brain-062C/command-center")
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # progress/
S = os.path.dirname(os.path.abspath(__file__))
PY = "/home/user/rebuild/venv/bin/python"
HERMES = "/home/user/rebuild/hermes-src/h-b1a6350602383fdbed9b0bd0eb15d86eaa335da8"
SCRATCH = os.environ.get("C1_SCRATCH", "/tmp/claude-0/-home-user-Jarvis/1ab9c1cb-df4c-59f4-ae56-b5ac930a43fd/scratchpad/c1")
CUT = re.compile(r"^(only|which|py) = sys\.argv", re.M)

SOURCES = [  # (step, driver script relative to progress/)
    ("R1", "R1-mutation/r1mut.py"),
    ("R2", "R2-mutation/r2mut.py"),
    ("R2r", "R2-mutation/r1mut_recheck.py"),
    ("R3", "R3-mutation/r3mut.py"),
    ("R4", "R4-mutation/r4mut.py"),
    ("R5", "R5-mutation/r5mut.py"),
    ("S5", "S5-mutation/s5mut.py"),
    ("S8a", "S8-mutation/d54mut.py"),
    ("S8b", "S8-mutation/d55mut.py"),
    ("F1", "F1-mutation/f1mut.py"),
    ("F2", "F2-mutation/f2mut.py"),
    ("F3", "F3-mutation/f3mut.py"),
    ("F4", "F4-mutation/f4mut.py"),
]
S8_TESTS = {"S8a": ["tests/property/test_oracle_stored_cut_leak_s8.py"],
            "S8b": ["tests/property/test_oracle_c1_waiting_s8.py"]}


def _defs(path):
    src = open(path).read()
    m = CUT.search(src)
    head = src[:m.start()] if m else src
    os.environ.setdefault("F3_SRCROOT", WT)
    os.environ.setdefault("F4_SRCROOT", WT)
    ns = {"__file__": path, "__name__": "c1load"}
    cwd = os.getcwd()
    sys.path.insert(0, os.path.dirname(path))
    try:
        exec(compile(head, path, "exec"), ns)
    finally:
        sys.path.pop(0)
        os.chdir(cwd)
    return ns


def _rel(f):
    b = os.path.join(WT, "backend") + "/"
    return f[len(b):] if f.startswith(b) else f


def _f3_tests():
    """F3's killing tests: the new failures each mutant gave in F3's final suite run (results-suite-final.tsv)."""
    out = {}
    for line in open(os.path.join(P, "F3-mutation", "results-suite-final.tsv")):
        parts = line.rstrip("\n").split("\t")
        if len(parts) >= 5 and parts[2] == "CAUGHT":
            out[parts[0]] = [t for t in parts[4].split() if t != "-"]
    return out


def load():
    rows = []
    for step, rel in SOURCES:
        path = os.path.join(P, rel)
        ns = _defs(path)
        if step in S8_TESTS:
            ora = _rel(ns["ORA"])
            for name, (a, b) in ns["MUTS"].items():
                rows.append(dict(step="S8", name="S8:" + name, edits=[(ora, a, b)], tests=list(S8_TESTS[step])))
            continue
        M = ns["M"]
        if step == "F3":
            kill = _f3_tests()
            for name, edits in M.items():
                if name == "baseline":
                    continue
                tests = kill.get(name) or list(ns["SUITE"])
                rows.append(dict(step="F3", name=name, edits=[(_rel(f), o, n) for f, o, n in edits], tests=tests))
            continue
        if isinstance(M, dict):
            items = [(k, v[0], v[1]) for k, v in M.items() if k != "baseline"]
        else:
            items = []
            for t in M:
                if len(t) == 5:
                    items.append((t[0], [(t[1], t[2], t[3])], t[4]))
                else:
                    items.append((t[0], t[1], t[2]))
        for name, edits, tests in items:
            if not edits:
                continue
            rows.append(dict(step=step, name=name, edits=[(_rel(f), o, n) for f, o, n in edits], tests=list(tests)))
    sys.path.insert(0, S)
    try:
        import c1rows
    finally:
        sys.path.pop(0)
    for r in rows:  # an earlier driver's anchor that moved since it ran (the same guard, the same way)
        fix = c1rows.FIXES.get("%s/%s" % ("R1" if r["step"] == "R2r" else r["step"], r["name"]))
        if fix is not None:
            r["orig_edits"], r["edits"], r["anchor_moved"] = r["edits"], fix, True
    rows.extend(c1rows.rows(rows))
    # one row per distinct (edits, tests): an earlier driver's re-run of the same mutant is listed under its first step
    seen, out = {}, []
    for r in rows:
        key = hashlib.sha256(json.dumps([r["edits"], sorted(r["tests"])]).encode()).hexdigest()
        if key in seen:
            seen[key].setdefault("also", []).append("%s/%s" % (r["step"], r["name"]))
            continue
        seen[key] = r
        r["id"] = "%s/%s" % (r["step"], r["name"])
        out.append(r)
    ids = {}
    for r in out:  # disambiguate a name used by two steps with different edits or tests
        n = ids.get(r["id"], 0)
        ids[r["id"]] = n + 1
        if n:
            r["id"] += "#%d" % (n + 1)
    return out


def apply_edits(texts, edits):
    """texts: {file: text}; returns ({file: mutated}, problem or '')."""
    new = dict(texts)
    for f, old, rep in edits:
        t = new[f]
        n = t.count(old)
        if n != 1:
            return None, "%s: %d matches" % (f, n)
        t2 = t.replace(old, rep)
        if t2 == t:
            return None, "%s: no change" % f
        new[f] = t2
    return new, ""


def _texts(root, files):
    out = {}
    for f in files:
        p = os.path.join(root, "backend", f)
        out[f] = open(p).read() if os.path.exists(p) else ""
    return out


def dry(rows):
    bad = 0
    for r in rows:
        files = sorted({f for f, _, _ in r["edits"]})
        _, problem = apply_edits(_texts(WT, files), r["edits"])
        missing = [t for t in r["tests"] if not t.startswith("-") and not os.path.exists(
            os.path.join(WT, "backend", t.split("::")[0]))]
        if problem or missing:
            bad += 1
            print("PROBLEM\t%s\t%s\t%s" % (r["id"], problem, " ".join(missing)))
    print("dry run: %d rows, %d problems" % (len(rows), bad))
    return bad


def _db_env(label):
    for db in (label, label + "_cr"):
        subprocess.run(["docker", "exec", "cc-test-pg", "psql", "-U", "cc", "-d", "cc_test", "-qc",
                        "create database %s" % db], capture_output=True)
    return dict(os.environ, TEST_DATABASE_URL="postgresql+asyncpg://cc:cc@127.0.0.1:55432/%s" % label,
                TEST_CREDIT_REPAIR_DATABASE_URL="postgresql+asyncpg://cc:cc@127.0.0.1:55432/%s_cr" % label,
                HERMES_SRC=HERMES, REQUIRE_HERMES_SRC="1", ORACLE_SEEDS="0", ORACLE_RECORDED="0",
                PYTHONDONTWRITEBYTECODE="1")


def _copy(root):
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    shutil.copytree(os.path.join(WT, "backend"), os.path.join(root, "backend"),
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    os.symlink(os.path.join(WT, "migration"), os.path.join(root, "migration"))


def _junit(path):
    res = {}
    try:
        tree = ET.parse(path)
    except Exception:
        return res
    for tc in tree.iter("testcase"):
        cls, name = tc.get("classname", ""), tc.get("name", "")
        f = cls.replace(".", "/") + ".py"
        nid = "%s::%s" % (f, name)
        st = "passed"
        for ch in tc:
            if ch.tag in ("failure",):
                st = "failed"
            elif ch.tag == "error":
                st = "error"
            elif ch.tag == "skipped":
                st = "xfailed" if "xfail" in (ch.get("type") or "") + (ch.get("message") or "") else "skipped"
        res[nid] = st
    return res


def run_one(r, root, env, timeout=5400):
    files = sorted({f for f, _, _ in r["edits"]})
    orig = _texts(root, files)
    new, problem = apply_edits(orig, r["edits"])
    if problem:
        return dict(id=r["id"], verdict_raw="INVALID", problem=problem)
    try:
        for f, t in new.items():
            open(os.path.join(root, "backend", f), "w").write(t)
        xml = os.path.join(root, "junit.xml")
        if os.path.exists(xml):
            os.remove(xml)
        t0 = time.time()
        p = subprocess.run([PY, "-m", "pytest", "-p", "no:randomly", "-p", "no:cacheprovider", "-q", "-rfE",
                            "--junitxml=" + xml, *r["tests"]], cwd=os.path.join(root, "backend"), env=env,
                           capture_output=True, text=True, timeout=timeout)
        last = [l for l in p.stdout.splitlines() if re.search(r"\d+ (passed|failed|error|skipped|deselected)", l)]
        return dict(id=r["id"], rc=p.returncode, summary=(last[-1] if last else p.stdout[-300:]).strip("= "),
                    cases=_junit(xml), secs=round(time.time() - t0, 1),
                    tail=p.stdout[-1500:] if p.returncode not in (0, 1) else "")
    except subprocess.TimeoutExpired:
        return dict(id=r["id"], verdict_raw="TIMEOUT")
    finally:
        for f, t in orig.items():
            open(os.path.join(root, "backend", f), "w").write(t)


def run(rows, workers, out_path, label="c1m"):
    q = queue.Queue()
    for r in rows:
        q.put(r)
    lock = threading.Lock()
    out = open(out_path, "a")

    def worker(i):
        root = os.path.join(SCRATCH, "mut-%s%d" % (label, i))
        _copy(root)
        env = _db_env("%s%d" % (label, i))
        while True:
            try:
                r = q.get_nowait()
            except queue.Empty:
                break
            res = run_one(r, root, env)
            res["step"], res["name"], res["tests"] = r["step"], r["name"], r["tests"]
            res["edits_files"] = sorted({f for f, _, _ in r["edits"]})
            with lock:
                out.write(json.dumps(res) + "\n")
                out.flush()
                print(time.strftime("%H:%M:%S"), r["id"], res.get("summary") or res.get("verdict_raw"), flush=True)
        shutil.rmtree(root, ignore_errors=True)

    ts = [threading.Thread(target=worker, args=(i,)) for i in range(workers)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else "list"

    def opt(k, d=None):
        return a[a.index(k) + 1] if k in a else d
    rows = load()
    only = opt("--only")
    if only:
        names = set(only.split(","))
        rows = [r for r in rows if r["id"] in names or r["name"] in names]
    steps = opt("--steps")
    if steps:
        rows = [r for r in rows if r["step"] in steps.split(",")]
    if cmd == "list":
        for r in rows:
            print("%s\t%s\t%s\t%s" % (r["id"], ",".join(sorted({f for f, _, _ in r["edits"]})), " ".join(r["tests"]),
                                      " ".join(r.get("also", []))))
        print(len(rows), "rows")
    elif cmd == "dry":
        sys.exit(1 if dry(rows) else 0)
    elif cmd == "run":
        run(rows, int(opt("--workers", "3")), opt("--out", os.path.join(S, "results.jsonl")), opt("--label", "c1m"))
    elif cmd == "baseline":
        tests = sorted({t for r in rows for t in r["tests"] if not t.startswith("-")})
        # one pseudo-row per test file, no edits
        byfile = {}
        for t in tests:
            byfile.setdefault(t.split("::")[0], []).append(t)
        brs = [dict(step="BASE", name=f, id="BASE/" + f, edits=[], tests=sorted(set(
            [f] if any(x == f for x in v) else v))) for f, v in sorted(byfile.items())
            if not f.startswith("-") and not f.endswith("/")]
        lists = {tuple(r["tests"]) for r in rows if any(t.startswith("-") or t.endswith("/") for t in r["tests"])}
        brs += [dict(step="BASE", name="list%d" % i, id="BASE/list%d" % i, edits=[], tests=list(t))
                for i, t in enumerate(sorted(lists))]
        run(brs, int(opt("--workers", "3")), opt("--out", os.path.join(S, "baseline.jsonl")), opt("--label", "c1b"))


if __name__ == "__main__":
    main()
