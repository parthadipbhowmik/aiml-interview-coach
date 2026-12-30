# CloudWatch dashboard graphs

Exported from the `ClaimSense` dashboard with `aws cloudwatch get-metric-widget-image` on 2026-12-29 (times in the graphs are UTC). These are the widget images, not console screenshots. The data is light: it comes from a few checks made just after deployment.

## Call volume
Requests other than health checks, per 5 minutes.
![Call volume](cloudwatch-widget-1.png)

## Errors and fallbacks
Server errors, and decisions that fell back to a person.
![Errors and fallbacks](cloudwatch-widget-2.png)

## p95 decision latency
The alarm threshold is 120,000 ms.
![p95 latency](cloudwatch-widget-3.png)

## Refused calls
Calls refused by the entitlement gate, taken from the audit lines.
![Refused calls](cloudwatch-widget-4.png)
