#!/bin/bash
# SessionStart hook: install Python deps so tests/linters work in Claude Code on the web.
set -euo pipefail

# Only run in the remote (web) environment.
if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}"

PIP_FLAGS="--quiet --disable-pip-version-check"
# requirements-dev.txt pulls in runtime deps (-r requirements.txt) + pytest tooling.
REQ="requirements-dev.txt"
[ -f "$REQ" ] || REQ="requirements.txt"

# Try a normal install first; fall back to --break-system-packages (PEP 668 / Ubuntu 24.04+).
python3 -m pip install $PIP_FLAGS -r "$REQ" \
  || python3 -m pip install $PIP_FLAGS --break-system-packages -r "$REQ"

# Make local imports (cli, agent, tools) resolve from the repo root.
if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  echo 'export PYTHONPATH="."' >> "$CLAUDE_ENV_FILE"
fi

echo "session-start: dependencies installed from $REQ"
