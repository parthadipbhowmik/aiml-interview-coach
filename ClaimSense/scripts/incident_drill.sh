#!/usr/bin/env bash
# Local incident drill: deploy a bad model setting, detect it from the logs, roll
# back, verify. Writes a timed record to docs/evidence/incident-drill.log.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}
LOG=docs/evidence/incident-drill.log
say() { echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }
wait_up() { for _ in $(seq 60); do curl -sf localhost:8000/health >/dev/null && return; sleep 1; done; return 1; }
traffic() {
  local t; t=$($PY scripts/issue_token.py adjuster_a --hours 0.25)
  for _ in 1 2 3; do curl -s -m 180 -o /dev/null -X POST -H "Authorization: Bearer $t" \
    localhost:8000/claims/CLM-2024-2822/recommendation; done
}
check() { docker compose logs api --no-log-prefix | $PY scripts/ops_report.py; }
: > "$LOG"

say "baseline: healthy stack"; docker compose up -d --force-recreate >/dev/null 2>&1; wait_up; traffic
say "baseline report: $(check | tr '\n' ' ')"

start=$(date +%s)
say "REGRESSION deployed: CLAIMSENSE_MODEL=no-such-model"
printf 'services:\n  api:\n    environment:\n      CLAIMSENSE_MODEL: no-such-model\n' > /tmp/claimsense-bad.yml
FILES=(-f docker-compose.yml); [ -f docker-compose.override.yml ] && FILES+=(-f docker-compose.override.yml)
docker compose "${FILES[@]}" -f /tmp/claimsense-bad.yml up -d --force-recreate >/dev/null 2>&1; wait_up; traffic
if report=$(check); then say "NOT DETECTED: $report"; exit 1; fi
say "DETECTED after $(( $(date +%s) - start ))s: $(echo "$report" | tr '\n' ' ')"

say "ROLLBACK: redeploy the previous configuration"
docker compose up -d --force-recreate >/dev/null 2>&1; wait_up; traffic
report=$(check) || { say "STILL FAILING: $report"; exit 1; }
say "RECOVERY VERIFIED after $(( $(date +%s) - start ))s from deploy: $(echo "$report" | tr '\n' ' ')"
rm -f /tmp/claimsense-bad.yml
