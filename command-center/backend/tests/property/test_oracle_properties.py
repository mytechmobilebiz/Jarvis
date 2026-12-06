"""The 0.6.2 oracle harness (plan 5.1): Oracle A (A1-A5) and Oracle B (B1-B7) over seeded Hermes histories.

Seeds are fixed and recorded: ORACLE_SEED_BASE (default 6200) .. + ORACLE_SEEDS (default 200; the release gate runs
at least 2000), plus every seed that found a bug in review round 3, replayed exactly (RV3_BUG_SEEDS,
rv3_replays.json; ORACLE_RV3_SEEDS=0 leaves them out). Each seed draws its own Hermes generation (uids or not, donor
timestamps or not, the _compressed_from marker or not, the uid insert trigger or not), then 16-40 operations split
between the test copy's history and later backups on live.

ORACLE_OUT=<file> appends one JSON line per seed (problems, notes, the Hermes log). ORACLE_LENIENT=1 notes a missing
Command Center entry point instead of failing on it. A docker restore round trip (pg_dump / pg_restore in cc-test-pg)
runs every ORACLE_RESTORE_EVERY-th seed (default 25) when docker is reachable; REQUIRE_DOCKER_TESTS=1 makes a missing
docker a failure. Synthetic data only.

Option C (rebuild R5): the oracle checks O1-O11 too (oracle.py), in two arms: ORACLE_LIVE_HISTORY=0/1 (live imported the
test copy's earlier backups before the decisions file, or not) and ORACLE_SECOND_WITHHOLD=0/1 (a second withhold on the
test copy after its review); unset, each arm is drawn per seed. RECORDED_SEEDS (ORACLE_RECORDED=0 leaves them out) are
the seeds of the fresh R5 runs (13000-13899, second-withhold arm, both live-history arms) recorded as regressions and as
coverage of option C's shapes; each runs in the second-withhold arm and in the live-history arm the environment names
(the release gate runs both). Old seed numbers do not reproduce old scenarios (the simulator gained operations)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

from app.security import CSRF_HEADER, CSRF_VALUE

from . import scenario

pytestmark = pytest.mark.usefixtures("clean_db")

SEED_BASE = int(os.environ.get("ORACLE_SEED_BASE", "6200"))
N_SEEDS = int(os.environ.get("ORACLE_SEEDS", "200"))
# Every seed that found a bug in review round 3 (rv3/resurrection fuzz1/2/3.txt, fuzzp1/2.txt), replayed exactly:
# rv3_replay.py ports that driver's Hermes operations and rv3_replays.json holds what its admin choices consumed.
RV3_BUG_SEEDS = (1, 9, 16, 18, 22, 28, 33, 44, 45, 47, 49, 51, 56, 59, 66, 73, 84, 86, 94, 95, 107, 119, 121, 124, 125,
                 143, 152, 164, 167, 176, 218, 232, 247, 248, 252, 253, 261, 271, 272, 279, 298, 309, 321, 322, 333,
                 342, 344, 349)
SEEDS = list(range(SEED_BASE, SEED_BASE + N_SEEDS))
# rebuild R5: the recorded seeds (progress/R5.md says what each one covers or found)
# (each passed in both live-history arms of the fresh runs; what it covers: progress/R5.md)
RECORDED_SEEDS: tuple[int, ...] = (13001, 13003, 13004, 13005, 13006, 13007, 13015, 13025, 13050, 13051, 13088, 13110,
                                   13125, 13140, 13158, 13176, 13370)
# fix round 4, step F4: recorded seeds of the round-4 arm (ORACLE_ROUND4=1; progress/F4.md says which shape each one
# exercises); each runs in the second-withhold arm and in the live-history arm the environment names
# 13451: Hermes v16 tags an orphaned sub-agent rotation '__orphaned__' (its parent moved to another profile), lean
#   summaries, session_search snippets showing W1, a persisted large result, W2's conversation deleted before the
#   second file, X repeating W2's words, the restore with the removals-only file;
# 13086: an inherited fork marker on a rotation (_reset_from carried onto it) whose parent then moved to another
#   profile (an orphaned rotation), v16's '__orphaned__' tag ({"_delegate_from":"__orphaned__"}), lean summaries,
#   snippets, a persisted result, W2 deleted between the files, X, and the restore whose removals-only file names W2
#   while the restored database never stored W2's row (S2). (13480, recorded first, ends with RECON-79's B7 on the
#   final simulator (D-64/D-65 changed its run): replaced, not weakened.)
# 13781: a 'same tool call' member (a continuation's copy of a persisted tool result, no uid) that JARVIS summarised
#   in place while W2's own row is in no imported backup: the product took the prune line as W2's text and said
#   'none' for a row repeating W2's words (RECON-90, fixed); passes in both live-history arms on the fixed code.
RECORDED_ROUND4_SEEDS: tuple[int, ...] = (13086, 13451, 13781)
if os.environ.get("ORACLE_RECORDED", "1") != "1":
    RECORDED_SEEDS = ()
    RECORDED_ROUND4_SEEDS = ()
if os.environ.get("ORACLE_RV3_SEEDS", "1") != "1":
    RV3_BUG_SEEDS = ()
OWN_DB = os.environ["TEST_DATABASE_URL"].rsplit("/", 1)[1]


@pytest.fixture
async def client(app_client):
    app_client.headers[CSRF_HEADER] = CSRF_VALUE
    return app_client


class _Restore:
    """restore.ps1's database half: pg_dump now, pg_restore later with its flags (connections closed around it)."""

    def __init__(self, engine, container: str) -> None:
        self.engine, self.container = engine, container

    def _pg(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["docker", "exec", self.container, *args], capture_output=True, text=True)

    def take(self, name: str) -> str:
        path = "/tmp/%s_oracle_%s.dump" % (OWN_DB, name)
        done = self._pg("pg_dump", "-U", "cc", "-Fc", "-f", path, OWN_DB)
        assert done.returncode == 0, done.stderr
        return path

    async def restore(self, path: str) -> None:
        from app import db

        await self.engine.dispose()
        done = self._pg("pg_restore", "-U", "cc", "-d", OWN_DB, "--clean", "--if-exists", "--single-transaction",
                        "--exit-on-error", path)
        await self.engine.dispose()
        self._pg("rm", "-f", path)
        assert done.returncode == 0, done.stderr
        await db.run_migrations()  # the next start


@pytest.fixture
def restore(migrated):
    required = os.environ.get("REQUIRE_DOCKER_TESTS") == "1"
    ok = shutil.which("docker") and subprocess.run(["docker", "exec", "cc-test-pg", "true"],
                                                   capture_output=True).returncode == 0
    if not ok:
        if required:
            pytest.fail("docker and the cc-test-pg container are needed for the restore round trips")
        return None
    return _Restore(migrated, "cc-test-pg")


def _record(seed, run) -> None:
    out = os.environ.get("ORACLE_OUT")
    if out:
        with open(out, "a") as f:
            f.write(json.dumps({"seed": seed, "problems": run.problems, "notes": run.notes,
                                "withholds": [(w.sid, w.row, w.text[:60]) for w in run.withholds],
                                "log": run.sim.log}) + "\n")


@pytest.mark.parametrize("seed", SEEDS)
async def test_oracle(seed, tmp_path, client, restore):
    run = await scenario.run_seed(seed, tmp_path, client, restore)
    _record(seed, run)
    assert not run.problems, "\n".join(run.problems + ["--- notes"] + run.notes + ["--- Hermes log"] + run.sim.log)


@pytest.mark.parametrize("seed", RV3_BUG_SEEDS)
async def test_rv3_bug_seed_replayed_exactly(seed, tmp_path, client):
    """Every seed that found a bug in round 3, its exact Hermes history and admin actions (rv3_replays.json)."""
    run = await scenario.run_replay(seed, tmp_path, client)
    _record(seed, run)
    assert not run.problems, "\n".join(run.problems + ["--- notes"] + run.notes + ["--- Hermes log"] + run.sim.log)


@pytest.mark.parametrize("seed", RECORDED_SEEDS)
async def test_oracle_recorded(seed, tmp_path, client, restore, monkeypatch):
    """A recorded seed of the R5 runs, in the second-withhold arm (the live-history arm from the environment)."""
    if os.environ.get("ORACLE_SECOND_WITHHOLD") not in ("0", "1"):
        monkeypatch.setenv("ORACLE_SECOND_WITHHOLD", "1")
    run = await scenario.run_seed(seed, tmp_path, client, restore)
    _record(seed, run)
    assert not run.problems, "\n".join(run.problems + ["--- notes"] + run.notes + ["--- Hermes log"] + run.sim.log)


@pytest.mark.parametrize("seed", RECORDED_ROUND4_SEEDS)
async def test_oracle_round4_recorded(seed, tmp_path, client, restore, monkeypatch):
    """A recorded seed of the round-4 arm (fix round 4, step F4): the simulator's round-4 shapes (inherited and
    orphaned fork markers, Hermes v16's tags, lean summaries, session_search discovery snippets, persisted large
    results) and two decisions files with W2's conversation deleted between them, the restore with the removals-only
    file; second-withhold arm, the live-history arm from the environment."""
    monkeypatch.setenv("ORACLE_ROUND4", "1")
    if os.environ.get("ORACLE_SECOND_WITHHOLD") not in ("0", "1"):
        monkeypatch.setenv("ORACLE_SECOND_WITHHOLD", "1")
    run = await scenario.run_seed(seed, tmp_path, client, restore)
    _record(seed, run)
    assert not run.problems, "\n".join(run.problems + ["--- notes"] + run.notes + ["--- Hermes log"] + run.sim.log)
