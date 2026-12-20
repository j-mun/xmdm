#!/usr/bin/env bash
# Build src/xmdm/db/vendor.sqlite from the vendor JSON in src/xmdm/db/_data.
# pip install runs the same step; run this after editing the vendor JSON.
# Options: --check (exit 1 if out of date), --force (rebuild anyway).
set -euo pipefail
cd "$(dirname "$0")"
exec "${PYTHON:-python3}" src/xmdm/db/_store.py "$@"
