# AWS deployment evidence

Captured 2026-12-30T04:28:56Z from the AWS CLI. URL: https://100-63-35-235.sslip.io

```
$ aws ec2 describe-instances
-----------------------------------------------------------------
|                       DescribeInstances                       |
+----------------------+-----------+----------+-----------------+
|  i-0fbd395a51643c2e6 |  t2.micro |  running |  100.63.35.235  |
+----------------------+-----------+----------+-----------------+
```
```
$ aws ecr describe-images
-----------------------------------------------------------------
|                        DescribeImages                         |
+--------------------------+------------------------------------+
|  manual-ungated-20261229 |  2026-12-29T20:12:31.297000-08:00  |
+--------------------------+------------------------------------+
```
```
$ aws secretsmanager list-secrets
--------------------------------
|          ListSecrets         |
+------------------------------+
|  claimsense/openai-api-key   |
|  claimsense/jwt-signing-key  |
+------------------------------+
```
```
$ aws cloudwatch list-dashboards
----------------
|ListDashboards|
+--------------+
|  ClaimSense  |
+--------------+
```
```
$ aws cloudwatch describe-alarms
-------------------------------------------------------------------
|                         DescribeAlarms                          |
+-------------------------+---------------------+-----------+-----+
|  claimsense-errors      |  Errors             |  1.0      |  OK |
|  claimsense-fallbacks   |  Fallbacks          |  3.0      |  OK |
|  claimsense-p95-latency |  DecisionLatencyMs  |  120000.0 |  OK |
+-------------------------+---------------------+-----------+-----+
```
```
$ aws logs describe-metric-filters
----------------------------------
|      DescribeMetricFilters     |
+--------------------------------+
|  claimsense-Calls              |
|  claimsense-DecisionLatencyMs  |
|  claimsense-Errors             |
|  claimsense-Fallbacks          |
|  claimsense-Refusals           |
+--------------------------------+
```
```
$ cloudwatch: calls and refusals, last 30 minutes
Calls 20.0
Refusals 1.0
```
