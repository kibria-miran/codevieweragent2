#!/usr/bin/env bash
# Launch Sandglass Prince from any working directory.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 main.py "$@"
