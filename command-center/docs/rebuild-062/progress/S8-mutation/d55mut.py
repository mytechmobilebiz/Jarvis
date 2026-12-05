"""D-55 / D-56 / D-57 mutants (scratch): each loosens one part of the C1 excuses; run the S8 self-tests against each."""
import subprocess, sys
B = "/home/user/Jarvis/.worktrees/brain-062C/command-center/backend"
ORA = B + "/tests/property/oracle.py"
src = open(ORA).read()
LEAK = "return bool(vs) and all(run.sim.leaks(v.tag, run.wlms) for v in vs)"
MUTS = {
    "d55_no_calls_check": ("return any(not norm(t) for t in texts) and calls_key(rb.get(\"tool_calls\")) in calls",
                           "return any(not norm(t) for t in texts)"),
    "d55_no_empty_text_check": ("return any(not norm(t) for t in texts) and calls_key",
                                "return bool(texts) and calls_key"),
    "d55_decision_ignored": ("if not rid.isdigit() or (ra[\"sid\"], int(rid)) in decision.rows or rb.get(\"sid\")",
                             "if not rid.isdigit() or rb.get(\"sid\")"),
    "d55_calls_key_names_only": ("out.append([f.get(\"name\"), f.get(\"arguments\")] if isinstance(f, dict)",
                                 "out.append([f.get(\"name\")] if isinstance(f, dict)"),
    "d56_57_no_leak_check": (LEAK, "return bool(vs)"),
    "d56_57_any_version": (LEAK, LEAK.replace("all(", "any(")),
    "d56_57_live_shows_ok": ("if rb is None or not rb.get(\"withheld\") or norm(rb.get(\"content\")):\n",
                             "if rb is None:\n"),
    "d56_unreleased_ok": ("    elif released_pending(ra, tc):\n", "    elif ra.get(\"withheld\"):\n"),
    "d57_in_decision_ok": ("if not rid.isdigit() or (rb[\"sid\"], int(rid)) in decision.rows:\n",
                           "if not rid.isdigit():\n"),
}
py = sys.argv[1]
out = {}
try:
    for name, (a, b) in MUTS.items():
        assert src.count(a) == 1, name
        open(ORA, "w").write(src.replace(a, b))
        p = subprocess.run([py, "-m", "pytest", "-p", "no:randomly", "-p", "no:cacheprovider", "-q", "--no-header",
                            "tests/property/test_oracle_c1_waiting_s8.py"], cwd=B, capture_output=True, text=True)
        last = p.stdout.strip().splitlines()[-1]
        out[name] = ("CAUGHT" if p.returncode else "SURVIVED") + ": " + last
finally:
    open(ORA, "w").write(src)
for k, v in out.items():
    print(k, v)
