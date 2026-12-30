# Handover pack

| Item | Where |
|---|---|
| Operate it | [runbook](../runbook/runbook.md) |
| Why it is built this way | [DECISIONS.md](../../DECISIONS.md), [architecture](../design/architecture.md) |
| Observed results and limits | [observations](observations.md) |
| Acceptance criteria | [sow.md](../design/sow.md), [success-criteria.md](../discovery/success-criteria.md) |
| Risks | [risk-register.md](../design/risk-register.md) |
| Evidence | [docs/evidence](../evidence/) |
| Presentation | [presentation.md](presentation.md) |

## What the client owns after handover
Code, prompts, the clause index and the evaluation suite (see the SoW IP terms).

## Secrets
`OPENAI_API_KEY` and `CLAIMSENSE_JWT_SECRET`, held in the environment (AWS: Secrets Manager). Rotate both at handover.

## Known limits
- Fraud recall (86%) barely clears the 85% target, which was lowered from 90% (D-017).
- One container, SQLite state: do not run two copies.
- Tokens are issued by script. There is no single sign-on.
- The three client systems are simulated by files.
- Listed users and assignments are baked into the image.
