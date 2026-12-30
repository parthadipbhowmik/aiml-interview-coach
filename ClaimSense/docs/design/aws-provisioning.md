# AWS Provisioning Plan and Evidence Log

**Status: NOT PROVISIONED.** Milestone 2 item 7 ("cloud account provisioned, with the created resources evidenced") needs your AWS account and cannot be completed by documents alone. This file is the plan and the place to record evidence.

Tooling check on this machine (2026-12-04): Docker present, **AWS CLI missing, Node missing** (the brief requires Node 20+). Install both first.

## 1. Account hygiene (do before creating anything)

- [ ] Use a dedicated AWS account, or a clearly separated one, for this project. Synthetic data only.
- [ ] Root account: MFA on, no access keys.
- [ ] Create an admin IAM Identity Center user or IAM user with MFA. Do not use root day to day.
- [ ] Set an **AWS Budget alert** (for example $50 per month, alert at 50% and 80%).
- [ ] Choose one region (suggest `us-east-1` or the closest) and use it everywhere.
- [ ] Never put the OpenAI key or JWT signing key in git. Store them in Secrets Manager.

## 2. Resources to create (minimal, M2 baseline)

| Resource | Purpose | When |
|----------|---------|------|
| ECR repository `claimsense` | Image registry (push only after the eval gate) | M2 |
| Secrets Manager: `claimsense/openai`, `claimsense/jwt` | Keys | M2 |
| S3 bucket (private, encrypted, versioned) | Synthetic documents | M2 |
| CloudWatch log group `/claimsense/api` | Logs | M2 |
| DynamoDB table `claimsense-audit` | Audit records | M4 |
| ECS cluster + Fargate service + ALB | Running service | M3 |
| CloudWatch dashboard and alarm | Operations | M5 |
| IAM roles: task role (least privilege), CI deploy role (OIDC, no static keys) | Access | M3 |

Prefer infrastructure as code in `infra/` (Terraform or CDK) so the resources are reproducible and evidenced by the repo, not just screenshots.

## 3. Evidence log (Submission 1 needs one screenshot minimum)

Annotate every screenshot so a reader knows what it shows. Store in `docs/evidence/`.

| # | Evidence | Done | File |
|---|----------|:----:|------|
| 1 | AWS account and region, MFA, budget alert | [ ] | |
| 2 | ECR repository created | [ ] | |
| 3 | Secrets Manager entries (names only, never values) | [ ] | |
| 4 | S3 bucket with encryption and public-access-block on | [ ] | |
| 5 | CloudWatch log group | [ ] | |
| 6 | Service running (M3 onward) | [ ] | |

## 4. Cost control

Fargate and an ALB cost money while running. Scale the service to zero or tear it down when not in use, and keep the Terraform/CDK so it rebuilds. Check the budget alert is active before the first deploy.

## Provisioned (2026-12-11)

Account 847844257845, region us-east-1, IAM user `ik_projectup_earaug_26cohort_g20` (course lab account).

| Resource | Name |
|----------|------|
| ECR repository (scan on push) | `claimsense-api` |
| S3 bucket (public access blocked) | `claimsense-docs-847844257845` |
| CloudWatch log group (30-day retention) | `/claimsense/api` |
| Secrets Manager | `claimsense/openai-api-key`, `claimsense/jwt-signing-key` (placeholder values, to be set) |

Denied in this account: ECS and DynamoDB. The audit table and the Fargate service need a different design or a permission request (see risk register).

## Deployed (2026-12-29)

EC2 `t2.micro` `i-0fbd395a51643c2e6`, elastic IP, security group `claimsense-web` (80 and 443), IAM role `claimsense-ec2`, CloudWatch dashboard and alarms. URL: https://100-63-35-235.sslip.io. ECS is still denied, so D-010's Fargate design was replaced by EC2. Remove with `infra/teardown_ec2.sh`.
