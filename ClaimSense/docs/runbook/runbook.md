# ClaimSense runbook

For an operator who has never seen the system. Run every command from `ClaimSense/`.

## 0. First-time setup
You need Docker, Python 3.12+ and an OpenAI API key.

```bash
cp .env.example .env        # set OPENAI_API_KEY and CLAIMSENSE_JWT_SECRET
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # a JWT secret
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
docker compose up --build -d
curl localhost:8000/health  # {"status":"ok"}
```
Open http://localhost:8000 and sign in with a token:
`.venv/bin/python scripts/issue_token.py adjuster_a`

**If the build fails with `CERTIFICATE_VERIFY_FAILED`** your network re-signs TLS. Put its root
certificates (PEM) in `.local-ca.pem` and create `docker-compose.override.yml`:
```yaml
services:
  api:
    build: {secrets: [ca]}
    environment: {SSL_CERT_FILE: /etc/ssl/local-ca.pem}
    volumes: ["./.local-ca.pem:/etc/ssl/local-ca.pem:ro"]
secrets:
  ca: {file: ./.local-ca.pem}
```
Never turn certificate checking off.

## 1. Daily check
```bash
docker compose ps
docker compose logs api --no-log-prefix | .venv/bin/python scripts/ops_report.py
```
`OK` means healthy. `ALARM:` names the problem:

| Alarm | Meaning | Do |
|---|---|---|
| `fallback-rate` (>20%) | The model is failing or its answers fail verification | Check `OPENAI_API_KEY`, `CLAIMSENSE_MODEL`, OpenAI status; if it began with a deploy, roll back (§3) |
| `error-rate` (>5%) | The service is returning 5xx | Find `"type": "error"` lines in the logs; roll back if it began with a deploy |
| `p95-latency` (>120 s) | Decisions are too slow | Check OpenAI status; lower `CLAIMSENSE_MODEL_TIMEOUT_S` |

A fallback is safe: it only ever routes the claim to a person.

## 2. Add, remove or assign a user
```bash
.venv/bin/python scripts/manage_users.py add adjuster_d
.venv/bin/python scripts/manage_users.py assign adjuster_d CLM-2024-2822
docker compose up --build -d                  # the image carries the user files
.venv/bin/python scripts/issue_token.py adjuster_d
```
Send the token over a private channel. To remove access: `manage_users.py disable adjuster_d`,
then rebuild. To cut **all** existing tokens at once, change `CLAIMSENSE_JWT_SECRET` in `.env`
and run `docker compose up -d --force-recreate`.

Check: a request by the new user for an unassigned claim returns 403.

## 3. Roll back a deployment
Tag each release when you build it:
```bash
CLAIMSENSE_TAG=$(git rev-parse --short HEAD) docker compose up --build -d
```
Roll back to an earlier tag (no rebuild):
```bash
docker images claimsense                      # list tags
CLAIMSENSE_TAG=<previous> docker compose up -d --no-build --force-recreate
```
If only configuration changed, restore `.env` and run `docker compose up -d --force-recreate`.
Verify with `curl localhost:8000/health`, make one recommendation, then run §1.
Drafts, confirmations and the audit file are in the `state` volume and survive a rollback.
`scripts/incident_drill.sh` rehearses detection and recovery.

## 4. Manually escalate a flagged claim
1. Sign in as the assigned adjuster, open the claim, get the recommendation.
2. Read each citation against the document it names. Do not rely on the reasoning text alone.
3. To send it to special investigations, record **Confirm** (if the draft says `flag`) or
   **Change** to `flag` with a reason. This also works for a claim the system did not flag.
4. Send the claim ID and request ID (never document contents) to the investigations queue.
5. The record is in the logs: `docker compose logs api | grep '"confirmation"'`.

ClaimSense does not notify investigations itself. Step 4 is manual.

## 5. Update the policy clause corpus
1. Edit `data/synthetic/clauses.json`. IDs look like `CLS-ABC-001` and are unique. Never reuse
   an ID for different wording; add a new one.
2. `.venv/bin/python -m pytest -q`
3. `.venv/bin/python scripts/run_evals.py` (real model, costs money). Compare with the last
   report in `evals/reports/`. A lower period or entitlement score blocks the release.
4. `CLAIMSENSE_TAG=<new> docker compose up --build -d`

## 6. Audit
Every call, allowed or refused, is a `"type": "audit"` line and a row in
`/app/state/audit.jsonl`:
```bash
docker compose exec api tail -20 state/audit.jsonl
```
If the audit file cannot be written the service refuses the request (503). Fix the disk first.

## 7. The hosted copy (AWS)
URL: https://100-63-35-235.sslip.io. Run with `AWS_PROFILE` set, from `ClaimSense/`.

- **Sign-in token** (`--hours` sets how long it lasts):
  ```bash
  CLAIMSENSE_JWT_SECRET=$(aws secretsmanager get-secret-value --region us-east-1 --secret-id claimsense/jwt-signing-key --query SecretString --output text) .venv/bin/python scripts/issue_token.py adjuster_a --hours 8
  ```
- **Health:** the `ClaimSense` CloudWatch dashboard and alarms; logs in `/claimsense/api`.
- **Deploy or roll back:** `TAG=<image tag in ECR> infra/deploy_ec2.sh`. To roll back, use the previous tag.
- **Stop all hosting charges:** `infra/teardown_ec2.sh`. Drafts and confirmations on the instance are lost.
