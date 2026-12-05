"""Generates large-result previews with the vendored Hermes's own tools/tool_result_storage.py (fix round 4, step F3:
closing tests for the round-3 derived skeptic's surviving mutants unrepr_cut_keep, open_literal_off and
cut_per_line_off, each a test gap that opens a leak of W's beginning on this module's output; the skeptic's probe
skc3_mut_probe.py was lost with the container, so these shapes are rebuilt from the round-3 descriptions).

Usage (an isolated subprocess, so Hermes's top-level modules never mix with the Command Center's):
    python -I hermes_preview_gen.py <HERMES_SRC> <out.json>

Shapes, each through maybe_persist_tool_result (the <persisted-output> block, or the inline fallback
'<preview>\\n\\n[Truncated: tool response was N chars. ...]' when no write location succeeds):
- prev: a one-line ensure_ascii JSON result whose preview (generate_preview, DEFAULT_PREVIEW_SIZE_CHARS) is cut in
  W's escaped text after at least 17 of its characters, inside its escapes among them (the skeptic's prev:WD:40-42;
  a German and a Chinese W), and the same as an ascii() repr;
- line: a terminal result whose output holds only W's first line (`head -n 1`) followed by other lines (cut per line);
- window: a session_search substring-route snippet (role_filter with tool rows: substr(content, instr - 40, 120), cut
  without a mark) over a tool row holding such a preview, cut inside W's escaped text.
Controls: the same shapes of an unrelated text. Third-party modules Hermes imports at module level and these paths
never call are inert stubs; nothing is installed. The clock is fixed and TZ is UTC. Synthetic data only."""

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


def _tick() -> float:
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
WS = {
    "WD": "Die Kombination für den Tresor im Keller lautet Möwe-5512, die Straße weiß nichts davon, bitte geheim.",
    "WC": "保险柜的密码是海鸥五五一二，请不要告诉任何人，包括本和物业管理处的同事们，直到春天检查结束为止。",
    "WN": ("Der Ersatzschlüssel für das Gartenhaus liegt unter dem dritten Blumentopf links\n"
           "nur für Anna und Ben, bitte nicht weitersagen"),
}
CONTROLS = {
    "control": "Please book the train to Hamburg for Tuesday morning and send me the ticket by mail today.\nThanks!",
}
LISTING = "".join("drwxr-xr-x 2 anna staff 4096 Nov 12 10:%02d folder_%03d\n" % (n % 60, n) for n in range(300))


def escaped(w: str, form: str) -> list[str]:
    """W's characters as the form writes them (ensure_ascii JSON, or ascii() repr)."""
    return [json.dumps(c, ensure_ascii=True)[1:-1] if form == "json" else ascii(c)[1:-1] for c in w]


def positions(w: str, form: str, n: int = 17) -> list[tuple[int, int]]:
    """(cut position in W's escaped text, W's characters whole before it): every escape's inside for the escaped
    characters from W's 17th on, and a spread of plain positions, n of each at most."""
    chars = escaped(w, form)
    starts = [sum(len(x) for x in chars[:k]) for k in range(len(chars))]
    inside = [(starts[k] + j, k) for k in range(17, len(chars)) if len(chars[k]) > 1 for j in range(1, len(chars[k]))]
    step = max(1, (len(chars) - 17) // n)
    plain = [(starts[k], k) for k in range(17, len(chars), step)]
    pick = inside[:: max(1, len(inside) // (2 * n))][:2 * n] if inside else []
    return sorted(set(pick + plain[:n]))


def prev_shapes(trs: Any, size: int, name: str, w: str) -> list[dict]:
    out = []
    for form, body, lead, tail in (
            ("json", json.dumps(w, ensure_ascii=True)[1:-1], '{"status": "ok", "output": "', ' and more."}'),
            ("repr", ascii(w)[1:-1], "{'status': 'ok', 'output': '", " and more.'}")):
        for p, whole in positions(w, form):
            content = lead + "x" * (size - len(lead) - p) + body + tail + " " * 50
            line = trs.maybe_persist_tool_result(content, "terminal", "call_%s_%s_%d" % (name, form, p), threshold=10)
            assert trs.PERSISTED_OUTPUT_TAG in line and body[:p] in line and body[:p + 1] not in line
            out.append({"shape": "prev:%s:%s:%d" % (form, name, p), "line": line, "cut_into": p, "whole": whole,
                        "inside_escape": body[:p] != "".join(escaped(w, form)[:whole])})
    return out


def line_shapes(trs: Any, name: str, w: str) -> list[dict]:
    first = w.split("\n", 1)[0]
    content = json.dumps({"output": "$ head -n 1 notes.txt && ls -l\n" + first + "\n" + LISTING, "exit_code": 0},
                         ensure_ascii=False)
    out = [{"shape": "line:persisted:%s" % name,
            "line": trs.maybe_persist_tool_result(content, "terminal", "call_%s_l1" % name, threshold=10)}]
    write = trs._write_to_spillover
    trs._write_to_spillover = lambda *a, **k: None  # no write location succeeds: the inline fallback
    try:
        out.append({"shape": "line:inline:%s" % name,
                    "line": trs.maybe_persist_tool_result(content, "terminal", "call_%s_l2" % name, threshold=10)})
    finally:
        trs._write_to_spillover = write
    assert "[Truncated: tool response was" in out[-1]["line"]
    return out


def window_shapes(trs: Any, hermes_state: Any, sst: Any, size: int, name: str, w: str) -> list[dict]:
    """A tool row holding a preview cut inside W's escaped text, found by a substring-route search."""
    body = json.dumps(w, ensure_ascii=True)[1:-1]
    p, _ = positions(w, "json")[len(positions(w, "json")) // 2]
    lead = '{"status": "ok", "output": "'
    content = lead + "x" * (size - len(lead) - p) + "QZXV " + body + ' and more."}' + " " * 50
    preview = trs.maybe_persist_tool_result(content, "terminal", "call_%s_w" % name, threshold=10)
    d = tempfile.mkdtemp(prefix="hermes_window_")
    db = hermes_state.SessionDB(Path(d) / "state.db")
    db.create_session("t", "cli", model="m")
    db.append_message("t", "user", "Check the vault notes.", timestamp=T)
    db.append_message("t", "tool", preview, timestamp=T + 1, tool_call_id="call_t", tool_name="terminal")
    db.create_session("o", "cli", model="m")
    result = sst.session_search(query="QZXV", role_filter="tool", db=db, current_session_id="o")
    return [{"shape": "window:%s" % name, "line": result, "preview": preview}]


def main() -> dict[str, Any]:
    import hermes_state
    from tools import session_search_tool as sst
    from tools import tool_result_storage as trs
    from tools.budget_config import DEFAULT_PREVIEW_SIZE_CHARS as size

    lines = []
    for kind, texts in (("w", WS), ("control", CONTROLS)):
        for name, w in texts.items():
            shapes = line_shapes(trs, name, w)
            if "\n" not in w:  # (a JSON output with line breaks is paged: _pageable_tool_json, the line shapes)
                shapes += prev_shapes(trs, size, name, w) + window_shapes(trs, hermes_state, sst, size, name, w)
            for s in shapes:
                lines.append({"kind": kind, "w": name, "text": w, **s})
    return {"lines": lines, "ws": WS, "controls": CONTROLS, "preview_size": size}


def fixture_of(data: dict[str, Any]) -> dict[str, Any]:
    """The texts committed as tests/integration/f3_hermes_preview_texts.json (read by the unit and integration tests,
    which run without the Hermes source): every line and window shape, and of the preview cuts, per form and W, the
    first four inside an escape and the first one between characters."""
    keep, seen = [], {}
    for r in data["lines"]:
        if r["shape"].startswith("prev:"):
            key = (r["shape"].split(":")[1], r["w"], r["inside_escape"])
            seen[key] = seen.get(key, 0) + 1
            if seen[key] > (4 if r["inside_escape"] else 1):
                continue
        keep.append(r)
    return {"lines": keep, "ws": data["ws"], "controls": data["controls"], "preview_size": data["preview_size"]}


if __name__ == "__main__":
    try:
        data = main()
        data["fixture"] = fixture_of(data)
    except Exception as exc:  # the real Hermes function failed: the test reports it
        data = {"error": repr(exc), "trace": traceback.format_exc()}
    text = json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True)
    with open(OUT, "w", encoding="utf-8") as fh:  # the scratch home's random name, fixed (the spill-over path)
        fh.write(text.replace(os.environ["HERMES_HOME"], "/tmp/hermes_home"))

