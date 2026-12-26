#!/usr/bin/env bash
# Requires a clean cloned repository and existing Python/Node/Java dependencies.
# Usage: bash testing-data/person7_qa/Sprint7/scripts/run_regression.sh /absolute/new/evidence-dir
# Uses detached temporary worktree; original Sprint1–6 outputs are not overwritten.
set -u
ROOT=$(git rev-parse --show-toplevel) || exit 2
OUT=${1:?Provide a new evidence directory}
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
if [ -e "$OUT/exit_codes.csv" ]; then echo 'Use a new evidence directory' >&2; exit 2; fi
TMP=$(mktemp -d)
git -C "$ROOT" worktree add --detach "$TMP/repo" HEAD || exit 2
trap 'git -C "$ROOT" worktree remove --force "$TMP/repo"; rmdir "$TMP" 2>/dev/null || true' EXIT
cd "$TMP/repo" || exit 2
git rev-parse HEAD > "$OUT/commit.txt"
export PYTHONPATH="$PWD/backend"
export BANK_WEBHOOK_SECRET=test-bank-webhook-secret-at-least-32-bytes
export CAMUNDA_WORKER_INTERNAL_URL=http://127.0.0.1:1
D=testing-data/person7_qa
printf 'Suite,Exit_code\n' > "$OUT/exit_codes.csv"
failed=0
run(){ local name=$1; shift; printf '%s\n' "$*" > "$OUT/$name.log"; "$@" >> "$OUT/$name.log" 2>&1; local rc=$?; printf '\nEXIT_CODE=%s\n' "$rc" >> "$OUT/$name.log"; printf '%s,%s\n' "$name" "$rc" >> "$OUT/exit_codes.csv"; [ "$rc" -eq 0 ] || failed=1; }
run backend python3 -m pytest backend/tests -q -p no:cacheprovider --junitxml="$OUT/backend.xml"
run sprint1_30 python3 -m pytest "$D/Sprint1/30_scenarios/test_30_scenarios.py" -q --junitxml="$OUT/sprint1_30.xml"
run sprint1_master python3 -m pytest "$D/Sprint1/master_test_plan/03_test_unit_qa.py" -q --junitxml="$OUT/sprint1_master.xml"
run sprint3 python3 -m pytest "$D/Sprint3/test_sprint3_regression.py" -q --junitxml="$OUT/sprint3.xml"
run sprint4 python3 "$D/Sprint4/test_final_regression.py"
run sprint5 python3 "$D/Sprint5/test_sprint5.py"
run sprint6_reference python3 "$D/Sprint6/test_reference.py"
run sprint6_fixture python3 "$D/Sprint6/test_final_regression.py"
run sprint6_mock python3 -m pytest "$D/Sprint6/test_e2e.py" -q --junitxml="$OUT/sprint6_mock.xml"
export QA_REPO_ROOT="$PWD"
run safety_retest python3 "$ROOT/$D/Sprint7/scripts/test_safety_retest.py"
# Run retest against same detached source (not current working tree).
for f in testing-data/statistics/annex-e-experiment/src/*.py; do run "$(basename "$f" .py)" python3 "$f"; done
run frontend bash -c 'cd frontend && npm ci --ignore-scripts --no-audit --no-fund && npm run build'
run worker_gradle bash -c 'cd camunda-workflow/camunda-recovery-worker/camunda-recovery-worker && bash gradlew test --no-daemon --console=plain'
# Newman separately: start isolated local mock on available port; never point at live endpoints.
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
PORT=$port node mock-gateway/server.js > "$OUT/mock_server.log" 2>&1 & mp=$!
for _ in $(seq 1 60); do curl -fsS "http://127.0.0.1:$port/api/v1/safety/status" >/dev/null 2>&1 && break; sleep .2; done
run newman npx --yes newman run "$D/Sprint2/shared_gateway_evidence/postman_collection.json" --env-var "baseUrl=http://127.0.0.1:$port" --reporters cli,junit --reporter-junit-export "$OUT/newman.xml" --color off
kill "$mp" 2>/dev/null || true
exit "$failed"
