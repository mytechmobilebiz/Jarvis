"""F3 mutation check: each F3 guard (and the three round-3 derived survivors unrepr_cut_keep, open_literal_off,
cut_per_line_off, mapped to the rebuilt identity.py) switched off on its own copy of the worktree's backend; its
killing tests run without -x (every failing test is recorded). Usage: f3mut.py <set> [mutant ...]; the set 'suite'
runs the derived suite (tests/unit, the derived property files with HERMES_SRC, the derived integration files),
'kill' runs each mutant's named killing tests."""
import os, shutil, subprocess, sys
WT = os.environ.get("F3_SRCROOT", "/home/user/Jarvis/.worktrees/brain-062C/command-center")
S = os.path.dirname(os.path.abspath(__file__))
PY = "/home/user/rebuild/venv/bin/python"
HERMES = "/home/user/rebuild/hermes-src/h-b1a6350602383fdbed9b0bd0eb15d86eaa335da8"
ID = "app/brain/identity.py"
OR = "tests/property/oracle.py"
P = "tests/property/"
I = "tests/integration/"
U = "tests/unit/"

UNREPR_CUT_KEEP = (ID, """                part = re.match(r"[0-9a-fA-F]*", digits)
                i += 2 + (part.end() if part else 0)
                continue""", """                part = re.match(r"[0-9a-fA-F]*", digits)
                out.append(text[i:i + 2 + (part.end() if part else 0)])
                i += 2 + (part.end() if part else 0)
                continue""")
UNREPR_END_KEEP = (ID, "        if i + 1 >= n:\n            break  # a cut escape at the end",
                   "        if i + 1 >= n:\n            out.append(c)\n            break  # a cut escape at the end")
OPEN_READING_OFF = (ID, """        if j >= n:  # open at the end: a cut literal
            out.append(Reading(_unescape(body), unit=True, lead=True, cut_end=True))
            break""", """        if j >= n:  # open at the end: a cut literal
            break""")
OPEN_DETECT_OFF = (ID, """    if _VALUE_OPEN.search(text) and ("\\\\" in text or _open_literal(text)):
        rest.append(lambda: _literals(text))""", """    if _VALUE_OPEN.search(text) and ("\\\\" in text):
        rest.append(lambda: _literals(text))""")
# the same detection guard on the F3 tree (F3 added the snippet-value trigger to the same line)
OPEN_DETECT_OFF_F3 = (ID, """    if _VALUE_OPEN.search(text) and ("\\\\" in text or _open_literal(text) or _WINDOW_VALUE.search(text)):""",
                      """    if _VALUE_OPEN.search(text) and ("\\\\" in text or _WINDOW_VALUE.search(text)):""")
# F3 guards (RECON-74, D-58, D-59)
MASKS_OFF = (ID, "        queue.extend((x, depth) for x in _masked(r))\n", "")
MASK_FRAGMENT_OFF = (ID, "        if frag and frag != m:\n", "        if False:\n")
WINDOW_JSON_OFF = (ID, "                if k in WINDOW_KEYS and isinstance(x, str):", "                if False:")
WINDOW_LITERAL_OFF = (ID, "        window = bool(_WINDOW_KEY.search(text, max(0, found.start() - 12), found.start()))",
                      "        window = False")
WINDOW_DETECT_OFF = (ID, " or _WINDOW_VALUE.search(text)):", "):")
QUICK_MARKS_OFF = (ID, '|[:\\[{(,=]\\s?[\'"]|>>>""")', '|[:\\[{(,=]\\s?[\'"]""")')
MASKS_OFF_B = (ID, "        masked = _masked(r)\n", "        masked = []\n")
DECODE_ONCE_OFF = (ID, "MASK_DECODE_ONCE = True  # F3", "MASK_DECODE_ONCE = False  # F3")
FTS_SHAPE_LOOSE = (ID, '_FTS_PAIR = re.compile(r"""(?<![\\w"\'\\\\])>>>(?=\\w)[^"\'\\\\<>]*?(?<=\\w)<<<(?!\\w)""")',
                   '_FTS_PAIR = re.compile(r">>>[^<>]*?<<<")')
PARSE_FAILED_IGNORED = (ID, """                and not any(getattr(fn, "failed", False) for fn in decodes)):""", """                ):""")
O_DECODE_ONCE_OFF = (OR, "MASK_DECODE_ONCE = True\n", "MASK_DECODE_ONCE = False\n")
O_FTS_SHAPE_LOOSE = (OR, '_FTS_MARK_PAIR = re.compile(r"""(?<![\\w"\'\\\\])>>>(?=\\w)[^"\'\\\\<>]*?(?<=\\w)<<<(?!\\w)""")',
                     '_FTS_MARK_PAIR = re.compile(r">>>[^<>]*?<<<")')
O_PARSE_FAILED_IGNORED = (OR, """                and not any(getattr(fn, "failed", False) for fn in steps_here)):""", """                ):""")
O_MASKS_OFF = (OR, "HIGHLIGHT_MASKS = True", "HIGHLIGHT_MASKS = False")
O_WINDOW_OFF = (OR, "SNIPPET_WINDOW = True", "SNIPPET_WINDOW = False")
O_SPANS_OFF = (OR, "DEMAND_SPANS = True", "DEMAND_SPANS = False")
O_N4_KEEP = (OR, """            part = re.match(r"[0-9a-fA-F]*", digits)
            i += 2 + (part.end() if part else 0)
            continue""", """            part = re.match(r"[0-9a-fA-F]*", digits)
            out.append(text[i:i + 2 + (part.end() if part else 0)])
            i += 2 + (part.end() if part else 0)
            continue""")
CUT_PER_LINE_OFF = (ID, """    if _TRUNCATED.search(text):
        points += [m.start() for m in re.finditer(r"\\n", text)]""", """    if False:
        points += [m.start() for m in re.finditer(r"\\n", text)]""")

SUITE = ["--ignore=tests/unit/test_gate.py", U, P + "test_hermes_derived3_lines.py", P + "test_oracle_carriers_r2.py", P + "test_oracle_spans_c3.py",
         P + "test_oracle_derived3.py", I + "test_brain_derived3_062.py", I + "test_brain_carriers_r2_062.py"]
SUITE += [f for f in (P + "test_hermes_search_f3.py", P + "test_hermes_preview_f3.py", P + "test_oracle_derived_f3.py",
                      I + "test_brain_derived_f3_062.py") if os.path.exists(os.path.join(WT, "backend", f))]  # the F3 tree
M = {
 "baseline": [],
 "unrepr_cut_keep": [UNREPR_CUT_KEEP, UNREPR_END_KEEP],
 "unrepr_cut_keep:digits": [UNREPR_CUT_KEEP],
 "open_literal_off": [OPEN_READING_OFF, OPEN_DETECT_OFF],
 "open_literal_off:reading": [OPEN_READING_OFF],
 "open_literal_off:detect": [OPEN_DETECT_OFF],
 "cut_per_line_off": [CUT_PER_LINE_OFF],
}
if "_WINDOW_VALUE" in open(os.path.join(WT, "backend", ID)).read():  # the F3 tree
    M.update({
     "open_literal_off": [OPEN_READING_OFF, OPEN_DETECT_OFF_F3],
     "open_literal_off:detect": [OPEN_DETECT_OFF_F3],
     "f3_masks_off": [MASKS_OFF],
     "f3_mask_fragment_off": [MASK_FRAGMENT_OFF],
     "f3_window_off": [WINDOW_JSON_OFF, WINDOW_LITERAL_OFF, WINDOW_DETECT_OFF],
     "f3_window_json_off": [WINDOW_JSON_OFF],
     "f3_window_literal_off": [WINDOW_LITERAL_OFF, WINDOW_DETECT_OFF],
     "f3_quick_marks_off": [QUICK_MARKS_OFF],
     "oracle_masks_off": [O_MASKS_OFF],
     "oracle_window_off": [O_WINDOW_OFF],
     "oracle_spans_off": [O_SPANS_OFF],
     "oracle_n4_keep": [O_N4_KEEP],
    })
if "MASK_DECODE_ONCE" in open(os.path.join(WT, "backend", ID)).read():  # the F3 tree with the F2 decode-once rule
    M.update({
     "f3_masks_off": [MASKS_OFF_B],
     "f3_decode_once_off": [DECODE_ONCE_OFF],
     "f3_fts_shape_loose": [FTS_SHAPE_LOOSE],
     "f3_parse_failed_ignored": [PARSE_FAILED_IGNORED],
     "oracle_decode_once_off": [O_DECODE_ONCE_OFF],
     "oracle_fts_shape_loose": [O_FTS_SHAPE_LOOSE],
     "oracle_parse_failed_ignored": [O_PARSE_FAILED_IGNORED],
    })
KILL = {}  # filled below once the closing tests exist
try:
    from f3kill import KILL, EXTRA  # noqa: F401
    M.update(EXTRA)
except ImportError:
    pass

which = sys.argv[1]
only = sys.argv[2:]
db = os.environ.get("F3_DB", "f3m")
env = dict(os.environ, TEST_DATABASE_URL="postgresql+asyncpg://cc:cc@127.0.0.1:55432/%s" % db,
           TEST_CREDIT_REPAIR_DATABASE_URL="postgresql+asyncpg://cc:cc@127.0.0.1:55432/%s_cr" % db,
           HERMES_SRC=HERMES, REQUIRE_HERMES_SRC="1", ORACLE_SEEDS="0")
out = open(os.path.join(S, "results-%s.tsv" % (os.environ.get("F3_LABEL") or which)), "a")
BASE: set = set()
if os.path.exists(os.environ.get("F3_BASE", "")):  # a baseline failure set recorded by another lane (the same tree)
    BASE = set(open(os.environ["F3_BASE"]).read().split())
for name, edits in M.items():
    if only and name not in only:
        continue
    tests = SUITE if which == "suite" else KILL.get(name, [])
    if not tests:
        continue
    root = "/tmp/claude-0/-home-user-Jarvis/1ab9c1cb-df4c-59f4-ae56-b5ac930a43fd/scratchpad/f3/mutcopy-" + db
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    shutil.copytree(os.path.join(WT, "backend"), os.path.join(root, "backend"),
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    if os.path.isdir(os.path.join(WT, "migration")):
        shutil.copytree(os.path.join(WT, "migration"), os.path.join(root, "migration"),
                        ignore=shutil.ignore_patterns("__pycache__"))
    bad = ""
    for f, old, new in edits:
        path = os.path.join(root, "backend", f)
        text = open(path).read()
        n = text.count(old)
        if n != 1:
            bad = "INVALID %s (%d matches)" % (f, n)
            break
        open(path, "w").write(text.replace(old, new))
    files = ",".join(sorted({f for f, _, _ in edits}))
    if bad:
        print(name, bad, flush=True)
        out.write("%s\t%s\t%s\n" % (name, files, bad)); out.flush()
        continue
    r = subprocess.run([PY, "-m", "pytest", "-p", "no:randomly", "-q", "-rf", *tests], cwd=os.path.join(root, "backend"),
                       env=env, capture_output=True, text=True, timeout=7200)
    last = [l for l in r.stdout.splitlines() if " passed" in l or " failed" in l or " error" in l][-1:] or [r.stdout[-200:]]
    failed = [l.split(" ")[1] for l in r.stdout.splitlines() if l.startswith("FAILED ")]
    if name == "baseline":
        BASE = set(failed)
        if os.environ.get("F3_BASE"):
            open(os.environ["F3_BASE"], "w").write("\n".join(sorted(BASE)))
    new = sorted(set(failed) - BASE)
    verdict = "BASELINE" if name == "baseline" else ("CAUGHT" if new or (r.returncode != 0 and not failed) else "SURVIVED")
    failed = new if name != "baseline" else failed
    print(name, verdict, last[0], flush=True)
    if " error" in last[0]:
        print(r.stdout[-3000:], flush=True)
    out.write("%s\t%s\t%s\t%s\t%s\n" % (name, files, verdict, last[0], " ".join(failed) or "-")); out.flush()
shutil.rmtree("/tmp/claude-0/-home-user-Jarvis/1ab9c1cb-df4c-59f4-ae56-b5ac930a43fd/scratchpad/f3/mutcopy-" + db,
              ignore_errors=True)
