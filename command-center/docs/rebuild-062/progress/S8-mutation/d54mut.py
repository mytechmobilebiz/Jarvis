"""D-54 mutants (scratch): each loosens one part of stored_cut_hides; run the S8 self-tests against each."""
import os, re, shutil, subprocess, sys
B = "/home/user/Jarvis/.worktrees/brain-062C/command-center/backend"
ORA = B + "/tests/property/oracle.py"
src = open(ORA).read()
MUTS = {
    "search_from_cut": ("(v.content.find(f) for f in _encodings(t))", "(v.content.find(f, start) for f in _encodings(t))"),
    "no_located_check": ("        if not found or min(found) < start:\n            return False\n", ""),
    "no_fold_check": ("        if any(fold(f) and fold(f) in fhead for f in _encodings(t)):\n            return False\n", ""),
    "no_stored_cut_of": ("    if not stored_cut_of(content, v.content, r.get(\"role\") or v.role):\n        return False\n",
                         "    if not content.endswith(CC_CUT_NOTE):\n        return False\n"),
    "copy_without_parents_ok": ("            if not parents:\n                return False\n", ""),
    "copy_not_recursed": ("            todo.extend(parents)\n            continue\n", "            continue\n"),
    "window_40": ("CUT_WINDOW = 16 ", "CUT_WINDOW = 400 "),
    "b2_too": ("        if leaks_stored(run, r, vs, where) if prop == \"A1\" else run.leaks(vs):\n",
               "        if leaks_stored(run, r, vs, where):\n"),
    "switch_off": ("STORED_CUT_LEAK = True ", "STORED_CUT_LEAK = False "),
}
py = sys.argv[1]
out = {}
try:
    for name, (a, b) in MUTS.items():
        assert src.count(a) == 1, name
        open(ORA, "w").write(src.replace(a, b))
        p = subprocess.run([py, "-m", "pytest", "-p", "no:randomly", "-p", "no:cacheprovider", "-q", "--no-header",
                            "tests/property/test_oracle_stored_cut_leak_s8.py"], cwd=B, capture_output=True, text=True)
        last = p.stdout.strip().splitlines()[-1]
        out[name] = ("CAUGHT" if p.returncode else "SURVIVED") + ": " + last
finally:
    open(ORA, "w").write(src)
for k, v in out.items():
    print(k, v)
