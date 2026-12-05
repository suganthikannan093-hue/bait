#!/usr/bin/env bash
# Run PyCharm's code inspections headless with the committed project profile.
# Usage: PYCHARM_HOME=/path/to/pycharm scripts/inspect.sh [out_dir]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/out/inspections}"
: "${PYCHARM_HOME:?set PYCHARM_HOME to your PyCharm install (folder containing bin/inspect.sh)}"
mkdir -p "$OUT"
"$PYCHARM_HOME/bin/inspect.sh" "$ROOT" "$ROOT/.idea/inspectionProfiles/Project_Default.xml" "$OUT" -v1 -format json
echo "Inspection results in $OUT"
