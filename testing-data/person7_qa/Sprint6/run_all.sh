#!/usr/bin/env bash
# Run from any directory; no live SMS. Existing project dependencies required.
set -u
D=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$D/../../.." && pwd)
cd "$ROOT" || exit 2
mkdir -p "$D/evidence"
failed=0
run() { local log=$1; shift; "$@" > "$D/evidence/$log.txt" 2>&1; local rc=$?; printf '%s: exit %s\n' "$log" "$rc"; if [ "$rc" -ne 0 ]; then failed=1; fi; }
export PYTHONPATH="$ROOT/backend${PYTHONPATH:+:$PYTHONPATH}"
run backend python3 -m pytest backend/tests -q -p no:cacheprovider --junitxml="$D/evidence/backend.xml"
run mock python3 "$D/test_e2e.py"
run reference python3 "$D/test_reference.py"
if [ -f "$D/execution_results.csv" ]; then mv "$D/execution_results.csv" "$D/evidence/reference_cases.csv"; fi
run replay python3 "$D/test_final_regression.py"
for f in testing-data/statistics/annex-e-experiment/src/*.py; do run "$(basename "$f" .py)" python3 "$f"; done
exit "$failed"
