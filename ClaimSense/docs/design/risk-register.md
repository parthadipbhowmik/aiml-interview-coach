# Risk Register

Version v0.1 draft, 2026-12-04. Likelihood and impact: **L**ow, **M**edium, **H**igh. Score = likelihood × impact (L=1, M=2, H=3). Each risk ties to a test or control so it can be verified, not just asserted.

| # | Risk | Likelihood | Impact | Score | Mitigation | Evidence it is mitigated | Owner |
|---|------|:----------:|:------:|:-----:|------------|--------------------------|-------|
| R1 | **Access and controls review delay.** Client security or compliance takes weeks to grant data access, and the schedule slips (the top schedule risk) | H | H | 9 | Build and demo entirely on synthetic data. Show the controls story early (D-001, audit trail). SoW §11 moves dates day-for-day. Pricing carries an $8,000 buffer | Synthetic-data evidence pack, controls review pack sent by Week 3, buffer in `pricing-model.md` | Vendor, with client security |
| R2 | **Prompt injection in documents** (repair estimates, statements, medical notes) steers the decision or leaks data | H | H | 9 | Documents are passed as quoted data, never as instructions. The model has no tools that write or fetch other records. Orchestrator rejects uncited or ungrounded output. Suspicious instructions are surfaced to the adjuster. Adjuster confirms every outcome | Injection eval family (EV-008, EV-017 and more by Week 5) passes with the model required | Vendor |
| R3 | **Cross-record leakage.** Claim B content reaches a user entitled only to claim A, via the context, retrieval or a crafted request | M | H | 6 | Entitlement runs in code before any agent. The dossier is built for one claim only. Retrieval is scoped to one policy's clauses. No cross-claim tools exist | Two-user same-claim test, leakage eval family (EV-019), audit record shows the denial | Vendor |
| R4 | **Model unavailable, slow or changed** (outage, rate limit, latency above target, model update changes behaviour) | M | M | 4 | Timeouts and one retry. Marked `deterministic_fallback` (route to a human) so failures are visible and never counted as model decisions. Model version pinned. Latency alarm | Dashboard shows p95 and fallback rate, alarm defined, incident drill induces a failure | Vendor |
| R5 | **Ungrounded citations.** The model cites a clause that was not retrieved, or invents one, so a denial looks justified but isn't | M | H | 6 | Citation check in code: every cited clause or document ID must be in the retrieved set or dossier. Failures are retried once, then fall back | Eval metric "citation grounded" = 100% enforced by code, `CLS-PER-006` style cases | Vendor |
| R6 | **Fraud mis-routing.** Over-flagging buries SIU, and under-flagging misses contradictory narratives (the threshold blind spot) | M | M | 4 | Evaluate recall and false-flag rate together. Cases cover contradictions with a low score (EV-013) and benign noise (EV-004). Flag reasons must cite evidence | Fraud routing metric on the suite, confusion matrix per run | Vendor, with SIU |
| R7 | **Eval overfitting.** Prompts are tuned to the 150 cases, so the headline accuracy overstates real performance | M | M | 4 | Hold out a portion of cases that are never used while tuning. Add new unseen cases at handover. Report held-out accuracy separately | Held-out accuracy reported next to overall accuracy | Vendor |
| R8 | **Schedule or capacity overrun.** Expected effort uses 98% of the pod's capacity, and the high case exceeds it | H | M | 6 | Cut order agreed in advance: frontend polish, then secondary dashboard panels. Never cut: access control, audit, eval gate, runbook. Weekly re-estimate | Weekly burn against `pricing-model.md` | Vendor |

## Heat map

| | Impact L | Impact M | Impact H |
|---|---|---|---|
| **Likelihood H** | | R8 | R1, R2 |
| **Likelihood M** | | R4, R6, R7 | R3, R5 |
| **Likelihood L** | | | |

## Notes

- **Why these risks:** R1 comes from the discovery framing (access politics is the top risk). R2, R3 and R5 correspond to the adversarial families the brief requires (prompt injection, cross-record leakage, forced auto-decision). The forced auto-decision risk is covered by D-004 and EV-009. R4 and R8 are operational.
- **Review cadence:** review at each Monday session and update likelihood based on what happened. Record any risk that materialises, and what it cost, in `DECISIONS.md`.
