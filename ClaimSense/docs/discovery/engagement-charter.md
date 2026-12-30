# Engagement Charter: ClaimSense AI

**Version:** v0.1 draft, 2026-12-04
**Client:** a motor insurer (name TBD, fictional)
**Vendor:** forward deployed engineer (me)
**Data:** synthetic only, at every stage

> Items marked **[ASSUMPTION]** are my working numbers. They are not client-confirmed and must be validated in discovery before the SoW is signed.

## 1. Problem

A motor-claims adjuster does the first pass on each claim by hand. They open three systems, gather the file, check coverage against the policy wording, assess fraud, total-loss and injury exposure, and write a first decision. Three things go wrong:

- **Throughput.** The adjuster is the integration layer, so the queue waits on one pair of hands per claim. First-pass time is measured in hours.
- **Consistency.** Two adjusters reach different decisions on the same file.
- **Auditability.** The reasoning lives in an inbox, not in a record anyone can audit.

Fraud referral currently fires on a score threshold. It does not read the file, so a contradictory narrative looks like any other claim. Equally, a stale status field can approve a claim the policy wording excludes. Example: loss three days after the term ended, status still "Active", and a status rule would approve it.

**Bottleneck we are attacking:** the time an adjuster spends *gathering and reading* the file across systems before any judgment is made. This governs throughput, because every claim waits on it. Judgment quality is the second problem, and it is addressed by recording and citing it.

## 2. Objective

A co-pilot that, for a claim an adjuster is entitled to see, returns in minutes a **first decision, the reasoning, and the cited evidence**. A licensed adjuster confirms every outcome. The system recommends and never decides.

## 3. Client systems and integration points

| # | System | What it holds | Integration (read/write) | Owner (client) |
|---|--------|---------------|--------------------------|----------------|
| 1 | **Claims management** | Claim record, notice of loss, narrative, status, claim history | Read claim and history. **Write:** store the draft decision and the adjuster's confirmation (idempotent on claim ID + request ID) | Claims operations |
| 2 | **Policy administration** | Policy record, term dates, coverage, policy wording and clauses | Read policy, term and clauses. Read-only | Underwriting / policy admin |
| 3 | **Document store** | Photos, repair estimates, medical notes, police reports | Read document index and content. Read-only | Claims operations / IT |

All three are reached **only through one participant-owned data-access service** that authenticates the caller, applies entitlement checks, and writes an audit record. Agents never hold credentials to the systems and never call them directly.

## 4. Scope

**In scope**
- Read-through of the three systems for one claim at a time.
- Four-agent pipeline: read the file, check coverage (retrieval over policy clauses, cited), assess risk (fraud, total loss, injury), draft the decision.
- Four decision outcomes: approve, flag, route, deny (definitions to be agreed with the client, see §8).
- Deterministic spine: identity, access control, policy-date logic and monetary calculations in code.
- Authentication on every route, entitlement check before any agent runs, audit record for every call (granted and denied).
- Adjuster confirmation step, recorded.
- Evaluation suite (150 cases including adversarial), CI gate, dashboard with alarm, runbook, handover.

**Out of scope**
- Any production or personally identifiable data.
- Final or automatic claim settlement, and any payment execution.
- Training or fine-tuning a model.
- Replacing the client's rule table, or integrating with real client systems (synthetic stand-ins only).
- Claim types other than motor first-pass.
- Customer-facing communication.

## 5. Fixed constraints

1. Identity, access control, policy dates and money are computed in code, never by a model.
2. Every model judgment states the evidence it relied on.
3. Synthetic data only.
4. A licensed adjuster is accountable for every outcome.

## 6. Success criteria (proposed, quantified)

Measured on the evaluation suite and in the deployed system. Each is chosen so that a later dispute about "did the engagement work" can be settled by a number.

| # | Criterion | Metric | Target **[ASSUMPTION]** | Population |
|---|-----------|--------|-------------------------|------------|
| 1 | Decision accuracy | Model decisions matching the labelled outcome, with at least one correct clause or evidence citation | ≥ 85% overall, 100% on policy-period and entitlement cases | 150-case suite, including claims held out from tuning |
| 2 | Pipeline latency | p95 time from request to first decision | ≤ 120 s (vs hours manually) | Deployed system, all requests |
| 3 | Adjuster confirmation rate | Share of drafts the adjuster confirms without changing the outcome | ≥ 80% | Pilot claims (the baseline is unknown until adjusters are observed) |
| 4 | Fraud routing accuracy | Share of fraud-labelled cases routed correctly, with false-refer rate reported alongside | ≥ 85% recall (lowered from 90%, D-017), ≤ 10% false-refer | Fraud cases in the suite |

Zero tolerance, outside the table: no claim data returned to an unentitled user, and no outcome finalised without adjuster confirmation. Either one fails the engagement.

## 7. Stakeholders

Summary only. The full map and RACI are a separate Week 1 deliverable (`stakeholder-map.md`).

| Role | Held by (to confirm) |
|------|----------------------|
| Approver / sponsor | Head of Claims |
| Reviewer of co-pilot output | Senior (licensed) adjuster |
| Daily user | First-pass claims adjusters |
| Can block rollout | Information security / controls review, and compliance |

## 8. Risks and open questions

- **Access delay.** Access to data and controls review is the most likely schedule risk. Mitigated by building entirely on synthetic data first.
- **Definitions of "flag" vs "route"** need confirming with the client. This affects labelling every eval case.
- **Baselines unknown:** current first-pass time, current decision variance and current fraud referral accuracy. Targets above are estimated without them.
- **Model dependence.** If the model is unavailable, a fallback may flag claims for human review. It never counts as a model decision.

## 9. Timeline

| Week | Milestone |
|------|-----------|
| 1 | Discovery and scoping (this charter, RACI, success criteria, decisions, 20 eval cases) |
| 2 | SoW, pricing, architecture, risk register, contracts, synthetic data shapes, AWS account |
| 3 | Production agents, containers, retrieval, CI gate |
| 4 | Integration and access control, audit trail |
| 5 | Evaluation suite, observability, incident drill, runbook, handover |

Submission 1 (checkpoint, ungraded) is due before the Week 3 session. Submission 2 (final) is due at the end of Week 5.
