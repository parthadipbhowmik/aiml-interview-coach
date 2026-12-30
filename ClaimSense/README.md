# ClaimSense AI

Claims adjudication co-pilot for a motor insurer: first decision, reasoning and citations, confirmed by a licensed adjuster. Synthetic data only.

See [requirement.md](requirement.md) for the brief, [DECISIONS.md](DECISIONS.md) for design decisions.

## Run
```bash
cp .env.example .env   # OPENAI_API_KEY, CLAIMSENSE_JWT_SECRET (32+ characters)
docker compose up --build
```
Then follow the [runbook](docs/runbook/runbook.md) to sign in. Tests: `pytest -q`. Gate: `python scripts/run_evals.py`.

## Layout
- `docs/discovery`, `docs/design`, `docs/runbook`: milestone documents
- `evals/cases`: evaluation cases (150, with a holdout split)
- `src`: application code (deterministic spine, agents, data-access service)
- `tests`: unit and integration tests
- `infra`: CloudWatch dashboard and alarms, EC2 deploy and teardown scripts
- `web`: React frontend
- `data/synthetic`: synthetic claims, policies, documents, policy clauses
