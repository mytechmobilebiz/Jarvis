#!/usr/bin/env bash
# usage: run.sh <db> <copy-root> pytest-args...
DB=$1; ROOT=$2; shift 2
eval "$(bash /home/user/Jarvis/.worktrees/brain-062C/command-center/docs/rebuild-062/env.sh)"
export TEST_DATABASE_URL=postgresql+asyncpg://cc:cc@127.0.0.1:55432/$DB TEST_CREDIT_REPAIR_DATABASE_URL=postgresql+asyncpg://cc:cc@127.0.0.1:55432/${DB}_cr REQUIRE_HERMES_SRC=1 HERMES_SRC
cd $ROOT/command-center/backend && $PY -m pytest -p no:randomly -q "$@"
