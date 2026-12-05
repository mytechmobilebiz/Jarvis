"""Generates session_search tool results with the vendored Hermes's own code (fix round 4, step F3: the round-3 derived
skeptic's F1 and F2 shapes; its generator skc3_hermes_gen.py was lost with the container, so this one is rebuilt from
the round-3 descriptions).

Usage (an isolated subprocess, so Hermes's top-level modules never mix with the Command Center's):
    python -I hermes_search_gen.py <HERMES_SRC> <out.json>

F1 (derived, MEDIUM-HIGH): Hermes's session_search (tools/session_search_tool.py) returns, for its top hit, the FTS5
snippet hermes_state_search writes with snippet(..., '>>>', '<<<', '...', 40) (each search term wrapped in highlight
marks, '...' where the fragment does not reach the column's start or end) and the hit message's content cut at 4,000
characters plus '…' (_shape_message). When W sits past character 4,000 of a long message (a compaction summary whose
verbatim user section comes last), the snippet is the result's only copy of W. Its substring-search route (a CJK
query, a role filter that includes tool rows, a stale index) writes instead a 120-character window cut at both ends
without a mark (substr(content, instr(content, term) - 40, 120)).

F2 (derived, LOW): a session_search read of a conversation that itself held a read, several levels deep, of
unrelated conversations (each read's messages cut at 2,000 characters plus '…', _READ_MAX_CONTENT).

For every withheld-looking text W the driver stores W in conversation P (excluded from the search, as an agent does
with exclude_session_ids for a conversation it already read), a long summary quoting W after its 4,000th character in
conversation C, and runs the search from an unrelated conversation O, keeping the tool result. Controls: the same
searches of an unrelated text. The clock is fixed and TZ is UTC; nothing is installed (third-party modules Hermes
imports at module level and these paths never call are inert stubs, as in hermes_driver.py). Synthetic data only."""

from __future__ import annotations

import importlib.abc
import importlib.machinery
import json
import os
import sys
import tempfile
import time
import traceback
import types
import warnings
from pathlib import Path
from typing import Any

SRC, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, SRC)
os.environ["HERMES_HOME"] = tempfile.mkdtemp(prefix="hermes_home_")
os.environ["TZ"] = "UTC"
time.tzset()
_CLOCK = [1_795_000_000.0]


def _tick() -> float:  # a deterministic clock (sessions' started_at, shown as the result's 'when')
    _CLOCK[0] += 0.001
    return _CLOCK[0]


time.time = _tick
warnings.filterwarnings("ignore")
STUB_ROOTS = {"ruamel", "rich"}


class _Stub(types.ModuleType):
    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        value = type(name, (), {"__init__": lambda self, *a, **k: None, "__call__": lambda self, *a, **k: None})
        setattr(self, name, value)
        return value


class _StubFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path, target=None):  # noqa: ANN001
        if name.split(".")[0] in STUB_ROOTS:
            return importlib.machinery.ModuleSpec(name, self, is_package=True)
        return None

    def create_module(self, spec):  # noqa: ANN001
        module = _Stub(spec.name)
        module.__path__ = []
        return module

    def exec_module(self, module):  # noqa: ANN001
        pass


sys.meta_path.append(_StubFinder())

T = 1_795_000_000.0
# The skeptic's variants (WA apostrophe, WD umlaut, WN line breaks, WL long) and their searches
WS = {
    "apostrophe": ("Anna's spare key for the archive door hangs behind Tom's calendar; don't mention it to Ben.",
                   ["archive door", "Anna spare key"]),
    "umlaut": ("Der Schlüssel für das Archiv hängt hinter dem Kalender im Büro, sag es bitte niemandem.",
               ["Schlüssel Archiv", "Kalender Büro"]),
    "line_breaks": ("The archive door code is Möwe-5512.\nPlease keep it between us\nand do not tell Ben.",
                    ["archive door code", "Möwe"]),
    "long": ("Der Notfallschlüssel für das Archiv liegt hinter der dritten Kachel links, Kombination Möwe-5512, "
             "das bleibt bitte unter uns, und sag es niemandem aus dem Team, auch nicht Ben oder der Hausverwaltung, "
             "bis die Prüfung im Frühjahr vorbei ist und wir das Schloss getauscht haben.",
             ["Notfallschlüssel Archiv", "Kachel Kombination", "Hausverwaltung Prüfung"]),
}
CONTROLS = {
    "control": ("Please book the train to Hamburg for Tuesday morning and send me the ticket by mail today.",
                ["train Hamburg", "Tuesday ticket"]),
}
FILLER = "Step %03d of the export finished without a warning. "
U_TEXTS = {
    "U": ["What's the weather like in Lisbon this weekend? I'd like to go hiking.",
          'Sunny, 24°C on Saturday; light rain on Sunday. The "Rota Vicentina" is a good choice.'],
    "U2": ["Run `print('hello', 'world')` and tell me what it says.",
           "It printed: hello world. Python's print joins its arguments with a space (see 'sep')."],
}


def summary_quoting(w: str) -> str:
    """A long compaction-style summary whose verbatim user section, quoting W, comes after its 4,000th character."""
    head = "[CONTEXT COMPACTION] Summary of earlier turns:\n" + "".join(FILLER % n for n in range(90))
    assert len(head) > 4000
    return head + "\n## The user's words, verbatim\n" + w + "\nEnd of summary."


def search_cases(sst: Any, hermes_state: Any, name: str, w: str, queries: list[str], kind: str) -> list[dict]:
    d = tempfile.mkdtemp(prefix="hermes_search_")
    db = hermes_state.SessionDB(Path(d) / "state.db")
    db.create_session("p", "cli", model="m")
    db.append_message("p", "user", "Where is the spare key?", timestamp=T)
    db.append_message("p", "assistant", w, timestamp=T + 1)
    db.create_session("c", "cli", model="m")
    db.append_message("c", "user", summary_quoting(w), timestamp=T + 100)
    db.append_message("c", "assistant", "Noted.", timestamp=T + 101)
    db.create_session("o", "cli", model="m")
    out = []
    for q in queries:
        for route, kw in (("fts", {}), ("like", {"role_filter": "user,tool"})):
            result = sst.session_search(query=q, db=db, current_session_id="o", exclude_session_ids=["p"], **kw)
            data = json.loads(result)
            hits = data.get("results") or []
            out.append({"kind": kind, "w": name, "text": w, "shape": "%s:%s" % (route, q), "route": route,
                        "query": q, "line": result,
                        "snippets": [h.get("snippet") for h in hits],
                        "w_in_messages": any(w in (m.get("content") or "") for h in hits for m in h.get("messages", [])),
                        "marked": any(">>>" in (h.get("snippet") or "") for h in hits)})
    return out


def nested_reads(sst: Any, hermes_state: Any, base: str, levels: int, branch: bool) -> list[dict]:
    """O0 is an unrelated conversation; O_k reads O_{k-1} (and, branching, O_{k-2} too) with session_search's read
    shape; each read is stored as O_k's tool row. The tool row of every level."""
    d = tempfile.mkdtemp(prefix="hermes_nest_")
    db = hermes_state.SessionDB(Path(d) / "state.db")
    db.create_session("o0", "cli", model="m")
    for i, text in enumerate(U_TEXTS[base]):
        db.append_message("o0", "user" if i % 2 == 0 else "assistant", text, timestamp=T + i)
    out = []
    for lvl in range(1, levels + 1):
        sid, t = "o%d" % lvl, T + 100 * lvl
        db.create_session(sid, "cli", model="m")
        targets = ["o%d" % (lvl - 1)] + (["o%d" % (lvl - 2)] if branch and lvl >= 2 else [])
        result = ""
        for j, target in enumerate(targets):
            call = "call_%d_%d" % (lvl, j)
            db.append_message(sid, "user", "What did we say in the earlier chat %s?" % target, timestamp=t + j)
            db.append_message(sid, "assistant", "", timestamp=t + j + 0.1, tool_calls=[
                {"id": call, "type": "function",
                 "function": {"name": "session_search", "arguments": json.dumps({"session_id": target})}}])
            result = sst.session_search(session_id=target, db=db, current_session_id=sid)
            db.append_message(sid, "tool", result, timestamp=t + j + 0.2, tool_call_id=call, tool_name="session_search")
            out.append({"kind": "nest", "base": base, "branch": branch, "level": lvl, "target": target,
                        "shape": "nest%s:%s:%d:%s" % ("b" if branch else "", base, lvl, target), "line": result})
        db.append_message(sid, "assistant", U_TEXTS[base][1], timestamp=t + 9)
    return out


MIXED_POOL = [
    "What's the weather like in Lisbon this weekend? I'd like to go hiking.",
    'Sunny, 24°C on Saturday; light rain on Sunday. The "Rota Vicentina" is a good choice.',
    "Run `print('hello', 'world')` and tell me what it says.",
    "It printed: hello world. Python's print joins its arguments with a space.",
    "Can you list the files in ~/notes (the ones from 'last week')?",
    'Found 3 files: "todo.md", "ideas.md" and "trip.md". Want me to open one?',
    "Summarise the article about the new train line from Porto to Vigo, please.",
    "The line opens in 2031; travel time drops to 1h20. Critics say it's 'too late'.",
    "Remind me: what's the dentist's number again? I think it's in my notes.",
    'Open C:\\Users\\me\\notes\\trip.md and read it (it\'s "short").',
    "I don't have it stored; check your contacts app or the clinic's site.",
]
MIXED_SEEDS = (10065, 10121, 10681)  # the three deepest of 800 random mixed reads (F3 scratch search: 61, 60, 55 steps)
# F2 after the F1 masks (RECON-75): of seeds 10000-10799 through this generator, 21 capped with the masks' variants
# decoded at every level (none before F1); these four of the deepest (99, 88, 85, 78 steps) decode within the caps
# once a masked variant of FTS5-shaped marks is decoded once (58, 52, 59, 45 steps).
MIXED_SEEDS_F2 = (10746, 10380, 10059, 10771)
# The two still capped (81 and 78 steps): marks after a backslash (a Windows path) and a lone mark where Hermes cut a
# hit message at 4,000 characters; their masked variants are still decoded (fail-closed: held as not_checked).
MIXED_SEEDS_CAPPED = (10245, 10419)


def mixed_reads(sst: Any, hermes_state: Any, seed: int, levels: int = 8, label: str = "mixed") -> list[dict]:
    """Random unrelated conversations read through each other with every session_search shape (read, discovery with
    full detail, scroll), one or two reads per level: the deepest decode the F3 search found among 800 such runs."""
    import random
    rnd = random.Random(seed)
    d = tempfile.mkdtemp(prefix="hermes_mixed_")
    db = hermes_state.SessionDB(Path(d) / "state.db")
    db.create_session("s0", "cli", model="m")
    for i in range(rnd.randint(2, 8)):
        db.append_message("s0", "user" if i % 2 == 0 else "assistant", rnd.choice(MIXED_POOL), timestamp=T + i)
    prev, out = "s0", []
    for lvl in range(1, levels + 1):
        sid, t = "s%d" % lvl, T + 100 * lvl
        db.create_session(sid, "cli", model="m")
        for i in range(rnd.randint(0, 3)):
            db.append_message(sid, "user" if i % 2 == 0 else "assistant", rnd.choice(MIXED_POOL), timestamp=t + i * 0.01)
        targets = [prev] + (["s%d" % (lvl - 2)] if lvl >= 2 and rnd.random() < 0.7 else [])
        mode = rnd.choice(["read", "read", "discover", "scroll"])
        for j, tg in enumerate(targets):
            call = "c%d%d" % (lvl, j)
            db.append_message(sid, "user", "What did we say in the earlier chat %s?" % tg, timestamp=t + 0.5 + j)
            db.append_message(sid, "assistant", "", timestamp=t + 0.6 + j, tool_calls=[
                {"id": call, "type": "function",
                 "function": {"name": "session_search", "arguments": json.dumps({"session_id": tg})}}])
            if mode == "read":
                result = sst.session_search(session_id=tg, db=db, current_session_id=sid)
            elif mode == "discover":
                result = sst.session_search(query=rnd.choice(["Lisbon", "train Porto", "dentist", "files notes",
                                                              "chat"]), db=db, current_session_id=sid, detail="full")
            else:
                ms = db.get_messages(tg)
                result = sst.session_search(session_id=tg, around_message_id=ms[len(ms) // 2]["id"], db=db,
                                            current_session_id=sid)
            db.append_message(sid, "tool", result, timestamp=t + 0.7 + j, tool_call_id=call,
                              tool_name="session_search")
            out.append({"kind": "nest", "base": "mixed%d" % seed, "branch": True, "level": lvl, "target": tg,
                        "shape": "%s:%d:%d:%s:%s" % (label, seed, lvl, mode, tg), "line": result})
        db.append_message(sid, "assistant", rnd.choice(MIXED_POOL), timestamp=t + 3)
        prev = sid
    return out


def main() -> dict[str, Any]:
    import hermes_state
    from tools import session_search_tool as sst

    lines = []
    for label, texts in (("w", WS), ("control", CONTROLS)):
        for name, (w, queries) in texts.items():
            lines += search_cases(sst, hermes_state, name, w, queries, label)
    nests = []
    for base in U_TEXTS:
        nests += nested_reads(sst, hermes_state, base, 8, False)
        nests += nested_reads(sst, hermes_state, base, 7, True)
    for seed in MIXED_SEEDS + MIXED_SEEDS_F2:
        nests += mixed_reads(sst, hermes_state, seed)
    for seed in MIXED_SEEDS_CAPPED:
        nests += mixed_reads(sst, hermes_state, seed, label="mixedcap")
    return {"lines": lines, "nests": nests, "ws": {k: v[0] for k, v in WS.items()},
            "controls": {k: v[0] for k, v in CONTROLS.items()}, "read_max": sst._READ_MAX_CONTENT}


if __name__ == "__main__":
    try:
        data = main()
    except Exception as exc:  # the real Hermes function failed: the test reports it
        data = {"error": repr(exc), "trace": traceback.format_exc()}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=True)
