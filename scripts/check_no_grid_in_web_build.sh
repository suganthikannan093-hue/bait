#!/usr/bin/env bash
# Fail if a web build (dist or a deploy folder) contains GRID-derived files or identifiers.
# Usage: scripts/check_no_grid_in_web_build.sh [path-to-dist]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST="${1:-"$ROOT/web/dist"}"
GRID="${STL_DATA_DIR:-"$ROOT/../grid-data"}"
REAL_JSON="$ROOT/web/public/data/real/bait.json"
PY="$ROOT/scripts/check_no_grid_in_web_build.py"

if [[ ! -d "$DIST" ]]; then
  echo "No build at $DIST"; exit 1
fi

if [[ -e "$DIST/data/real" ]]; then
  echo "FAIL: $DIST/data/real exists — GRID-derived JSON must not be shipped."
  find "$DIST/data/real" -type f
  exit 1
fi

while IFS= read -r -d '' f; do
  sz=$(wc -c < "$f")
  if [[ "$sz" -gt 2000000 ]]; then
    echo "FAIL: $f is ${sz} bytes — synthetic bait.json is ~378 KB. Refusing oversized data files."
    exit 1
  fi
done < <(find "$DIST" -type f \( -name '*.json' -o -name '*.jsonl' -o -name '*.parquet' -o -name '*.zst' \) -print0)

if [[ -f "$REAL_JSON" ]]; then
  real_hash=$(sha256sum "$REAL_JSON" | awk '{print $1}')
  while IFS= read -r -d '' f; do
    h=$(sha256sum "$f" | awk '{print $1}')
    if [[ "$h" == "$real_hash" ]]; then
      echo "FAIL: $f is a copy of the local real GRID bait.json"
      exit 1
    fi
  done < <(find "$DIST" -type f -name '*.json' -print0)
fi

exec python3 "$PY" "$DIST" "$GRID" "$REAL_JSON"
