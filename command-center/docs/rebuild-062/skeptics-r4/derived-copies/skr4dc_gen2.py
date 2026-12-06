"""skeptic r4 derived-copies (gen2): Hermes elision markers and Hermes redaction inside copies of W, with the real Hermes code.
HERMES_SRC (context_compressor summaries, session_search discover/read/LIKE window, tool_result_storage previews,
list_recent_user_messages previews), with W chosen so that Hermes's own cut lands at every code point of W's
beginning (decomposed accents, Hangul jamo, halfwidth kana, IBAN-like numbers, multi-line, long, Turkish).
Usage: python -I skr4dc_gen.py <HERMES_SRC> <out.json>. Synthetic data only."""
from __future__ import annotations
import importlib.abc, importlib.machinery, json, os, sys, tempfile, time, traceback, types, unicodedata, warnings
from pathlib import Path
from typing import Any

SRC, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, SRC)
os.environ["HERMES_HOME"] = tempfile.mkdtemp(prefix="hermes_home_")
os.environ["TZ"] = "UTC"
time.tzset()
_CLOCK = [1_795_000_000.0]
def _tick() -> float:
    _CLOCK[0] += 0.001
    return _CLOCK[0]
time.time = _tick
warnings.filterwarnings("ignore")
STUB_ROOTS = {"ruamel", "rich"}
class _Stub(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = type(name, (), {"__init__": lambda self, *a, **k: None, "__call__": lambda self, *a, **k: None})
        setattr(self, name, value)
        return value
class _StubFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path, target=None):
        if name.split(".")[0] in STUB_ROOTS:
            return importlib.machinery.ModuleSpec(name, self, is_package=True)
        return None
    def create_module(self, spec):
        m = _Stub(spec.name); m.__path__ = []; return m
    def exec_module(self, module):
        pass
sys.meta_path.append(_StubFinder())
T = 1_795_000_000.0
T = 1_795_000_000.0
SENT = ["Der Schlüssel für das Gartenhaus liegt unter dem dritten Blumentopf links, sag es bitte niemandem.",
        "Die Kombination für den Tresor im Keller lautet Möwe fünf fünf eins zwei, das bleibt unter uns.",
        "Jürgen soll die Unterlagen für die Prüfung erst im Frühjahr bekommen, nicht vorher und nicht per Mail.",
        "Björn weiß nichts von der Kündigung, und Sören erfährt es erst nach dem Gespräch am Freitag."]
def long_w(n: int, seed: int = 0) -> str:
    out, i = [], seed
    while len(" ".join(out)) < n:
        out.append("(%d) %s" % (len(out) + 1, SENT[i % len(SENT)]))
        i += 1
    return " ".join(out)
SECRET_WS = {
    "env_key": "export OPENAI_API_KEY=abc123def456ghi789 in die .bashrc auf dem Server im Keller, das bleibt unter uns bitte.",
    "url_cred": "Login unter https://anna:Geheim123@intranet.example.org/portal mit dem alten Konto, bitte vertraulich behandeln.",
    "gh_token": "Mein GitHub token ghp_abcdefghijklmnopqrstuvwxyz0123456789 liegt in der Notiz im Schrank, nicht weitergeben bitte.",
    "pw_assign": "Für das Büro-WLAN gilt PASSWORD=Sommer2026xyz und der Router steht im Keller hinter dem Regal, nicht weitersagen.",
}

def main():
    from agent import context_compressor as cc
    from agent.compression_marker import elide
    from agent.redact import redact_sensitive_text
    lines = []
    def add(shape, name, w, line):
        lines.append({"shape": shape, "w": name, "text": w, "line": line})
    for name, w in (("w4500", long_w(4500)), ("w1600", long_w(1600, 1)), ("w800", long_w(800, 2)),
                    ("w300", long_w(300, 3))):
        add("verbatim_section", name, w, cc._build_verbatim_user_section([{"role": "user", "content": w}]))
        snap = cc.ContextCompressor._latest_user_task_snapshot([{"role": "user", "content": w}])
        add("task_snapshot", name, w, snap or "")
        add("fallback_turn", name, w, cc._compact_fallback_turn(w))
        add("clarify", name, w, cc._summarize_tool_result(
            "clarify", json.dumps({"question": "Which one?"}), json.dumps({"user_response": w})))
        add("elide_200", name, w, elide(w, 200))
    for name, w in SECRET_WS.items():
        add("verbatim_section_redacted", name, w, cc._build_verbatim_user_section([{"role": "user", "content": w}]))
        add("terminal_redacted", name, w, json.dumps({"output": redact_sensitive_text("$ cat notes.txt\n" + w + "\n", force=True), "exit_code": 0}, ensure_ascii=False))
        add("fallback_turn_redacted", name, w, cc._compact_fallback_turn(w))
        from agent.redact import redact_terminal_output
        add("terminal_output", name, w, json.dumps({"output": redact_terminal_output(w + "\n", "cat notes.txt"), "exit_code": 0, "error": None}, ensure_ascii=False))
        add("handoff_verbatim_redacted", name, w, cc._redact_compaction_text(cc._build_verbatim_user_section([{"role": "user", "content": w}])))
    return {"lines": lines}

if __name__ == "__main__":
    try:
        data = main()
    except Exception as exc:
        data = {"error": repr(exc), "trace": traceback.format_exc()}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
