"""The simulator's link to the vendored Hermes for the round-4 arm (fix round 4, step F4): one hermes_r4_server.py
subprocess per test process, started on first use, answering one JSON request at a time.

HERMES_SRC names the vendored Hermes checkout. Without it the round-4 operations that need Hermes's own text are
skipped (and noted in the Hermes log); REQUIRE_HERMES_SRC=1 makes a missing or failing server a failure. Synthetic
data only."""

from __future__ import annotations

import atexit
import json
import os
import subprocess
import sys
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))


class Unavailable(Exception):
    pass


class Client:
    def __init__(self, src: str) -> None:
        self.src = src
        self.proc: subprocess.Popen | None = None

    def _start(self) -> subprocess.Popen:
        if self.proc is None or self.proc.poll() is not None:
            self.proc = subprocess.Popen([sys.executable, "-I", os.path.join(HERE, "hermes_r4_server.py"), self.src],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         text=True, encoding="utf-8", cwd=HERE)
        return self.proc

    def call(self, op: str, **req: Any) -> Any:
        proc = self._start()
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(json.dumps(dict(req, op=op), ensure_ascii=False) + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        if not line:
            raise Unavailable("the Hermes server stopped (%s)" % proc.poll())
        out = json.loads(line)
        if "error" in out:
            raise Unavailable("the real Hermes function failed: %s\n%s" % (out["error"], out.get("trace", "")))
        return out["ok"]

    def close(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()


_CLIENT: Client | None = None


def client() -> Client | None:
    """The process's server client, or None when HERMES_SRC is not set (a failure under REQUIRE_HERMES_SRC=1)."""
    global _CLIENT
    src = os.environ.get("HERMES_SRC", "")
    if not src or not os.path.isdir(src):
        if os.environ.get("REQUIRE_HERMES_SRC") == "1":
            raise Unavailable("HERMES_SRC is not set to the vendored Hermes source (REQUIRE_HERMES_SRC=1)")
        return None
    if _CLIENT is None:
        _CLIENT = Client(src)
        atexit.register(_CLIENT.close)
    return _CLIENT
