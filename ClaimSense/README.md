# ClaimSense AI

Claims adjudication co-pilot for a motor insurer: first decision, reasoning and citations, confirmed by a licensed adjuster. Synthetic data only.

See [requirement.md](requirement.md) for the brief, [DECISIONS.md](DECISIONS.md) for design decisions.

## Layout
- `docs/discovery`, `docs/design`, `docs/runbook`: milestone documents
- `evals/cases`: evaluation cases (20 in week 1, 150 by week 5)
- `src`: application code (deterministic spine, agents, data-access service)
- `tests`: unit and integration tests
- `infra`: AWS and container definitions
- `data/synthetic`: synthetic claims, policies, documents, policy clauses
