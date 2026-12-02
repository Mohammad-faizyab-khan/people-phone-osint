#!/usr/bin/env bash
set -eu
PYTHON=.venv/bin/python
if [ ! -x "$PYTHON" ]; then
  echo "Run bash .devcontainer/bootstrap.sh to install the private workspace first." >&2
  exit 1
fi
if ! curl -fsS http://127.0.0.1:8787/api/health >/dev/null 2>&1; then
  FREE_ONLY=1 ENABLE_CLI=1 BIND_HOST=0.0.0.0 nohup "$PYTHON" app.py >/tmp/signal-desk.log 2>&1 &
fi
