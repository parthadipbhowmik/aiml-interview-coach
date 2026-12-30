"""Create the CloudWatch metric filters, dashboard and alarms from the API's JSON
logs in /claimsense/api. Idempotent. Run with your own AWS credentials:

    pip install boto3 && AWS_PROFILE=<profile> python infra/cloudwatch.py

The logs must be shipped to the log group (the container's awslogs driver).
"""

import json

import boto3

REGION, GROUP, NS = "us-east-1", "/claimsense/api", "ClaimSense"
logs = boto3.client("logs", region_name=REGION)
cw = boto3.client("cloudwatch", region_name=REGION)

REQ = '$.type = "request" && $.route != "/health"'
FILTERS = {
    "Calls": ("{ " + REQ + " }", "1"),
    "Errors": ("{ " + REQ + " && $.error = 1 }", "1"),
    "DecisionLatencyMs": ('{ $.type = "request" && $.decision_source = * }', "$.latency_ms"),
    "Fallbacks": ('{ $.type = "request" && $.fallback = 1 }', "1"),
    "Refusals": ('{ $.type = "audit" && $.decision = "deny" }', "1"),
}
for name, (pattern, value) in FILTERS.items():
    logs.put_metric_filter(logGroupName=GROUP, filterName=f"claimsense-{name}", filterPattern=pattern,
                           metricTransformations=[{"metricName": name, "metricNamespace": NS,
                                                   "metricValue": value}])


def widget(title, x, y, metrics, stat):
    return {"type": "metric", "x": x, "y": y, "width": 12, "height": 6,
            "properties": {"title": title, "region": REGION, "period": 300, "stat": stat,
                           "metrics": [[NS, m] for m in metrics]}}


cw.put_dashboard(DashboardName="ClaimSense", DashboardBody=json.dumps({"widgets": [
    widget("Call volume", 0, 0, ["Calls"], "Sum"),
    widget("Errors and fallbacks", 12, 0, ["Errors", "Fallbacks"], "Sum"),
    widget("p95 decision latency (ms)", 0, 6, ["DecisionLatencyMs"], "p95"),
    widget("Refused calls", 12, 6, ["Refusals"], "Sum"),
]}))

for name, metric, threshold, extra in (
    ("claimsense-errors", "Errors", 1, {"Statistic": "Sum"}),
    ("claimsense-fallbacks", "Fallbacks", 3, {"Statistic": "Sum"}),
    ("claimsense-p95-latency", "DecisionLatencyMs", 120_000, {"ExtendedStatistic": "p95"}),
):
    cw.put_metric_alarm(AlarmName=name, Namespace=NS, MetricName=metric, Threshold=threshold,
                        ComparisonOperator="GreaterThanOrEqualToThreshold", Period=300,
                        EvaluationPeriods=1, TreatMissingData="notBreaching", **extra)
print("metric filters, dashboard and alarms are in place")
