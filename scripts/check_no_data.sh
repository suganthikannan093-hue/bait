#!/usr/bin/env bash
# Fails if any GRID data (raw or extracted) is tracked by git. Run before every push.
set -euo pipefail
bad=$(git ls-files | grep -Ei '\.(zst|jsonl|parquet|feather|sqlite3?|duckdb|db|npz|pkl)$|stl-hackathon-2026-grid-starter|(^|/)(series|games|rosters|players|teams|tournaments|characters)\.csv$|^out/real/|web/public/data/real/' || true)
if [ -n "$bad" ]; then echo "GRID data is tracked by git — remove it (and from history):"; echo "$bad"; exit 1; fi
echo "OK: no GRID data tracked."
