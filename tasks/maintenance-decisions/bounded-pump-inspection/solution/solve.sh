#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/solve.py" ]]; then
  SOLVE_PY="$SCRIPT_DIR/solve.py"
elif [[ -f "/solution/solve.py" ]]; then
  SOLVE_PY="/solution/solve.py"
elif [[ -f "/oracle/solve.py" ]]; then
  SOLVE_PY="/oracle/solve.py"
else
  echo "ERROR: could not locate solve.py alongside solve.sh, /solution, or /oracle" >&2
  exit 1
fi

mkdir -p /app/output
python3 "$SOLVE_PY" --input /app/inspection.json --output /app/output/decision.json
