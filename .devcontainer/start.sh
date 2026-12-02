#!/usr/bin/env bash
set -eu
if ! curl -fsS http://127.0.0.1:8787/api/health >/dev/null 2>&1; then
  ENABLE_CLI=1 BIND_HOST=0.0.0.0 nohup python app.py >/tmp/signal-desk.log 2>&1 &
fi
