"""Dashboard numbers from the structured logs: call volume, error rate, p95
latency, fallback rate, confirmation rate. Reads log lines on stdin.

    docker compose logs api --no-log-prefix | python scripts/ops_report.py

Exit code 1 if an alarm condition is met (same thresholds as infra/cloudwatch.py).
"""

import json
import math
import sys

ERROR_RATE_MAX, P95_MAX_MS, FALLBACK_MAX = 0.05, 120_000, 0.20

requests, confirmations = [], []
for line in sys.stdin:
    try:
        e = json.loads(line[line.index("{"):])
    except ValueError:
        continue
    if e.get("type") == "request" and e.get("route") != "/health":
        requests.append(e)
    elif e.get("type") == "confirmation":
        confirmations.append(e)

decisions = [r for r in requests if r.get("decision_source")]
lat = sorted(r["latency_ms"] for r in decisions)
p95 = lat[math.ceil(0.95 * len(lat)) - 1] if lat else 0
error_rate = sum(r["error"] for r in requests) / len(requests) if requests else 0
fallback = sum(r["fallback"] for r in decisions) / len(decisions) if decisions else 0
print(f"calls {len(requests)}  decisions {len(decisions)}  error rate {error_rate:.0%}  "
      f"p95 decision latency {p95 / 1000:.1f}s  fallback rate {fallback:.0%}")
if confirmations:
    print(f"confirmation rate {sum(c['unchanged'] for c in confirmations) / len(confirmations):.0%}")
alarms = [name for name, bad in (("error-rate", error_rate > ERROR_RATE_MAX),
                                 ("p95-latency", p95 > P95_MAX_MS),
                                 ("fallback-rate", fallback > FALLBACK_MAX)) if bad]
print("ALARM: " + ", ".join(alarms) if alarms else "OK")
sys.exit(1 if alarms else 0)
