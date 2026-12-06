"""skeptic r4 derived-copies (gen3): Hermes elision markers (agent/compression_marker.elide) in copies of W, with the real Hermes code.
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
T = 1_795_000_000.0
LLM_BODY = ("## Historical Task Snapshot\nThe user shared a long note.\n\n## Goal\nKeep the user's notes organised.\n\n"
            "## Completed Actions\n1. Acknowledged the note.\n\n## Active State\nWaiting for the next request.")


def summary_of(cc, turns):
    """The handoff Hermes stores after an LLM summary in lean mode: prefix, the summarizer's body with the historical
    task snapshot grounded on the real user turn (repr, elided at 1,400), the anchor index, the verbatim user
    messages (each elided at 4,000) and the recovery footer. The LLM body is a fixed paraphrase without W."""
    import types as _t
    C = cc.ContextCompressor
    s = C._with_summary_prefix(cc._redact_compaction_text(LLM_BODY))
    s = C._ground_historical_task_snapshot(s, turns)
    return C._augment_summary_lean(_t.SimpleNamespace(tail_mode="lean", _session_id="p"), s, turns)


def main():
    import hermes_state
    from agent import context_compressor as cc
    from tools import session_search_tool as sst
    lines = []
    for name, n, seed in (("w1600", 1600, 1), ("w4500", 4500, 0), ("w2500", 2500, 2), ("w1000", 1000, 3)):
        w = long_w(n, seed)
        turns = [{"role": "user", "content": w}, {"role": "assistant", "content": "Noted."}]
        summ = summary_of(cc, turns)
        d = tempfile.mkdtemp(prefix="hermes_e_")
        db = hermes_state.SessionDB(Path(d) / "state.db")
        db.create_session("p2", "cli", model="m")
        db.append_message("p2", "user", summ, timestamp=T + 10)
        db.append_message("p2", "assistant", "Continuing from the summary.", timestamp=T + 11)
        db.create_session("o", "cli", model="m")
        read = sst.session_search(session_id="p2", db=db, current_session_id="o")
        disc = sst.session_search(query="Gartenhaus", db=db, current_session_id="o")
        clar = cc._summarize_tool_result("clarify", json.dumps({"question": "Which note?"}), json.dumps({"user_response": w}))
        for shape, line in (("summary", summ), ("read_summary", read), ("discover_summary", disc), ("clarify", clar)):
            lines.append({"shape": shape, "w": name, "text": w, "line": line})
    return {"lines": lines}


if __name__ == "__main__":
    try:
        data = main()
    except Exception as exc:
        data = {"error": repr(exc), "trace": traceback.format_exc()}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
