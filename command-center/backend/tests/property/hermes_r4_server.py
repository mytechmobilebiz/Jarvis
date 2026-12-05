"""The vendored Hermes's own functions, served to the simulator's round-4 arm (fix round 4, step F4).

Usage (an isolated subprocess, so Hermes's top-level modules never mix with the Command Center's):
    python -I hermes_r4_server.py <HERMES_SRC>

One JSON request per line on stdin, one JSON answer per line on stdout ({"ok": ...} or {"error": ...}). Each request
builds a fresh scratch SessionDB (Hermes's own schema, FTS triggers and all) from the rows the simulator sends, with
the simulator's own session ids, message ids, times, contents and model_config, and runs the real function on it:

- "search": tools/session_search_tool.session_search(query=..., ...) in discovery mode: the FTS5 snippet with '>>>' /
  '<<<' highlight marks (hermes_state_search: snippet(..., '>>>', '<<<', '...', 40)), the top hit's message cut at
  4,000 characters plus '…' (_shape_message) and the rest of Hermes's discovery JSON (the round-3 derived skeptic's F1
  shape);
- "persist": tools/tool_result_storage.maybe_persist_tool_result(content, tool_name, tool_use_id): the
  <persisted-output> block with its preview (generate_preview: the last newline within 1,500 characters, else a cut
  at 1,500) or the inline fallback. The spill file lives under this process's scratch HERMES_HOME; its path in the
  block is written with the HERMES_HOME prefix as '/home/jarvis/.hermes' so the text does not depend on the scratch
  directory (the only change to Hermes's output, and only to that prefix);
- "lean_summary": agent/context_compressor's lean-mode summary around a summariser body the simulator supplies
  (SUMMARY_PREFIX, the identifier index, '## User Messages (verbatim, newest first)' quoting every real user message of
  the compacted region, the recovery footer): W's words past character 4,000 when the body is long enough;
- "upgrade": SessionDB._run_data_migrations(cursor, 15, fts5) on the sessions sent (parent, model_config, title,
  source, end_reason, times; each session's messages as roles only): the model_config every session has after a
  Hermes older than schema v16 opens the pinned Hermes (v16's two statements, the second one the '__orphaned__' tag;
  v33's sub-agent re-tag). Only model_config is read back.

The clock is fixed (time.time advances 1 ms per call) and TZ is UTC; third-party modules Hermes imports at module
level and these paths never call are inert stubs, as in hermes_driver.py. Nothing is installed. Synthetic data only.
"""

from __future__ import annotations

import importlib.abc
import importlib.machinery
import io
import json
import logging
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import traceback
import types
import warnings
from pathlib import Path
from typing import Any

SRC = sys.argv[1]
sys.path.insert(0, SRC)
HOME = tempfile.mkdtemp(prefix="hermes_r4_home_")
os.environ["HERMES_HOME"] = HOME
os.environ["TZ"] = "UTC"
time.tzset()
SHOWN_HOME = "/home/jarvis/.hermes"
_CLOCK = [1_795_000_000.0]


def _tick() -> float:
    _CLOCK[0] += 0.001
    return _CLOCK[0]


time.time = _tick
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)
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
_REAL_STDOUT = sys.stdout
sys.stdout = io.StringIO()  # Hermes's import-time chatter never reaches the protocol stream
sys.stderr = io.StringIO()
import hermes_state  # noqa: E402
from tools import session_search_tool as sst  # noqa: E402
from tools import tool_result_storage as trs  # noqa: E402
from agent import context_compressor as ccmp  # noqa: E402

sys.stdout = io.StringIO()


def _fresh() -> tuple[Any, str, str]:
    d = tempfile.mkdtemp(prefix="hermes_r4_db_")
    path = os.path.join(d, "state.db")
    return hermes_state.SessionDB(Path(path)), path, d


def _load(db: Any, path: str, sessions: list[dict[str, Any]], rows: list[dict[str, Any]]) -> None:
    """The simulator's sessions and rows, as they are (ids, times, contents, uids, flags, model_config)."""
    for s in sessions:
        db.create_session(s["id"], s.get("source") or "cli", model=s.get("model") or "m")
    con = sqlite3.connect(path)
    try:
        for s in sessions:
            con.execute("UPDATE sessions SET parent_session_id = ?, model_config = ?, started_at = ?, "
                        "ended_at = ?, end_reason = ? WHERE id = ?",
                        (s.get("parent_session_id"), s.get("model_config"), s.get("started_at"),
                         s.get("ended_at"), s.get("end_reason"), s["id"]))
            try:  # Hermes keeps titles unique; a second session with a title the simulator repeats stays untitled
                con.execute("UPDATE sessions SET title = ? WHERE id = ?", (s.get("title"), s["id"]))
            except sqlite3.IntegrityError:
                pass
        for r in rows:
            con.execute("INSERT INTO messages (id, session_id, role, content, tool_call_id, tool_calls, tool_name, "
                        "timestamp, active, compacted, message_uid) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (r["id"], r["session_id"], r["role"], r.get("content"), r.get("tool_call_id"),
                         r.get("tool_calls"), r.get("tool_name"), r["timestamp"], r.get("active", 1),
                         r.get("compacted", 0), r.get("message_uid")))
        con.execute("UPDATE sessions SET message_count = (SELECT COUNT(*) FROM messages m "
                    "WHERE m.session_id = sessions.id)")
        con.commit()
    finally:
        con.close()


def search(req: dict[str, Any]) -> str:
    db, path, d = _fresh()
    try:
        _load(db, path, req["sessions"], req["rows"])
        kw: dict[str, Any] = {}
        if req.get("exclude"):
            kw["exclude_session_ids"] = list(req["exclude"])
        if req.get("role_filter"):
            kw["role_filter"] = req["role_filter"]
        return sst.session_search(query=req["query"], db=db, current_session_id=req.get("current"), **kw)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def persist(req: dict[str, Any]) -> str:
    out = trs.maybe_persist_tool_result(req["content"], req["tool_name"], req["tool_use_id"])
    return out.replace(HOME, SHOWN_HOME)


def upgrade(req: dict[str, Any]) -> dict[str, Any]:
    db, path, d = _fresh()
    try:
        _load(db, path, req["sessions"], req["rows"])
        con = sqlite3.connect(path)
        try:
            db._run_data_migrations(con.cursor(), 15, True)
            con.commit()
            return {r[0]: r[1] for r in con.execute("SELECT id, model_config FROM sessions")}
        finally:
            con.close()
    finally:
        shutil.rmtree(d, ignore_errors=True)


def lean_summary(req: dict[str, Any]) -> str:
    """A compaction summary as context_compressor writes it in lean tail mode, around a summariser body (the LLM's
    words, which the simulator supplies): _with_summary_prefix(_redact_compaction_text(body)) and
    _augment_summary_lean's sections (the identifier index, every real user message of the compacted region quoted
    verbatim, newest first, and the recovery footer naming the session)."""
    from types import SimpleNamespace
    cls = ccmp.ContextCompressor
    summary = cls._with_summary_prefix(ccmp._redact_compaction_text(req["body"].strip()))
    return cls._augment_summary_lean(SimpleNamespace(tail_mode="lean", _session_id=req["session_id"]), summary,
                                     req["turns"])


def delete(req: dict[str, Any]) -> list[list[Any]]:
    """SessionDB.delete_session (how 'delete') or delete_moved_session (how 'moved') on the sessions sent: what is left
    (id, parent_session_id, model_config), for the conformance tests."""
    db, path, d = _fresh()
    try:
        _load(db, path, req["sessions"], req["rows"])
        (db.delete_session if req["how"] == "delete" else db.delete_moved_session)(req["sid"])
        con = sqlite3.connect(path)
        try:
            return [list(r) for r in con.execute("SELECT id, parent_session_id, model_config FROM sessions ORDER BY id")]
        finally:
            con.close()
    finally:
        shutil.rmtree(d, ignore_errors=True)


def source(req: dict[str, Any]) -> str:
    """The source text of a Hermes function (module, name), for the conformance tests."""
    import importlib
    import inspect
    return inspect.getsource(getattr(importlib.import_module(req["module"]), req["name"]))


OPS = {"search": search, "persist": persist, "upgrade": upgrade, "lean_summary": lean_summary, "delete": delete,
       "source": source}


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            out = {"ok": OPS[req["op"]](req)}
        except Exception as exc:  # the real Hermes function failed: the caller reports it
            out = {"error": "%s: %s" % (type(exc).__name__, exc), "trace": traceback.format_exc()[-3000:]}
        sys.stdout = io.StringIO()
        _REAL_STDOUT.write(json.dumps(out, ensure_ascii=False) + "\n")
        _REAL_STDOUT.flush()


if __name__ == "__main__":
    main()
