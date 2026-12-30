# Statement of Work: ClaimSense AI Pilot

**Vendor:** ClaimSense engagement team (name TBD)
**Client:** Synthetic Motor Insurer (fictional)
**Engagement:** Claims adjudication co-pilot, pilot
**Version / date:** v0.1 draft, 2026-12-04

> Dates, prices and thresholds are **proposals** pending client confirmation. They come from `success-criteria.md` and `pricing-model.md`.

## 1. Background and objectives

Adjusters process motor claims by hand across three systems: claims management, policy administration and a document store. They gather the file, check coverage, assess fraud, total-loss and injury exposure, and write a first decision. The first pass takes hours, decisions vary between adjusters, the reasoning is not recorded, and fraud referral fires on a score threshold rather than a reading of the file.

**Objective:** an adjuster's first pass completes in minutes, with the reasoning and cited evidence recorded, and a licensed adjuster accountable for every outcome.

## 2. Scope and deliverables

| Deliverable | Description | Milestone |
|-------------|-------------|-----------|
| Data-access service | Authenticated service in front of the three systems, typed contracts, idempotent writes, audit record for every call | M4 |
| Deterministic spine | Identity, entitlement, policy-period checks and monetary calculations in code | M3 |
| Four-agent pipeline | Reader, coverage, risk and drafter agents with strict typed outputs and citations | M3 |
| Policy clause retrieval | Searchable clause corpus; coverage output cites the clause IDs actually retrieved | M3 |
| Adjuster interface | Web frontend showing the decision, reasoning, citations and source labels, with a confirm/change/reject step | M3-M4 |
| Evaluation suite and CI gate | 150 cases including adversarial families; a failing gate blocks the image push | M3, M5 |
| Observability and runbook | Dashboard (error rate, volume, p95), one alarm, runbook for four procedures, incident drill | M5 |
| Handover pack | All engagement artefacts, demo, and presentation | M5 |

## 3. Acceptance criteria

| Criterion | Metric | Threshold | Population |
|-----------|--------|-----------|------------|
| Decision accuracy | Model outcome matches label with a matching citation | ≥ 85% overall; 100% on policy-period and entitlement cases | 150-case suite, including held-out cases |
| Pipeline latency | p95 request-to-decision | ≤ 120 s | Deployed system |
| Adjuster confirmation rate | Drafts confirmed with outcome unchanged | ≥ 80% | Pilot claims |
| Fraud routing accuracy | Recall on fraud cases routed to `flag`; false-flag rate reported | ≥ 85% recall (lowered from 90%, D-017), ≤ 10% false-flag | Fraud and clean cases in the suite |
| No unauthorised data return | Claim data returned to a non-entitled user | = 0 | All requests; two-user test |
| No unconfirmed outcome | Outcomes finalised without adjuster confirmation | = 0 | All requests |
| Operability | Runbook-led recovery from an induced failure, time to verified recovery recorded | Recovered, evidence recorded | Incident drill |

## 4. Out of scope

- Production or personal data of any kind.
- Automatic settlement, payment execution, or any decision finalised without an adjuster.
- Model training or fine-tuning.
- Integration with live client systems (synthetic stand-ins only in the pilot).
- Claim types other than motor first-pass; customer-facing communications.
- Replacing or modifying the client's existing rule table.

## 5. Timeline and milestones

| Milestone | Target date (proposed) | Sign-off |
|-----------|------------------------|----------|
| M1 Discovery and scoping | 2026-12-04 | Head of Claims |
| M2 SoW, pricing, architecture | 2026-12-11 | Head of Claims |
| M3 Production agents, CI gate | 2026-12-18 | Senior adjuster (output review) |
| M4 Integration and access control | 2026-12-25 | Information security / controls review |
| M5 Evaluation, observability, handover | 2027-01-01 | Head of Claims |

## 6. Pricing and payment

Pricing model: **fixed floor plus outcome bonus** (see `pricing-model.md`).

| Item | Basis | Amount (proposed) |
|------|-------|------------------:|
| Pilot fee (floor) | Fixed for the milestone set | $60,000 |
| Outcome bonus | Per claim first-passed within 120 s and confirmed unchanged by an adjuster | $12 per claim, capped at 2,000 claims ($24,000) |
| **Ceiling** | Floor + maximum bonus | **$84,000** |

Payment schedule: 30% on M2 acceptance, 40% on M4 acceptance, 30% on M5 acceptance. The bonus is invoiced after M5 on the confirmed-claim count.

## 7. Intellectual property and licensing

| Artefact | Owner | Notes |
|----------|-------|-------|
| Delivered source code (service, agents, orchestrator, frontend) | Client | Perpetual, from final payment |
| Prompts and agent definitions | Client | Delivered in the repository |
| Evaluation suite and cases | Client | Synthetic, delivered in full |
| Policy corpus, embeddings or index derived from it | Client | Derived data belongs to the owner of the source clauses |
| Fine-tunes / weights | n/a | None are produced |
| Vendor pre-existing tooling and general know-how | Vendor | Licensed to the client for use with the deliverables |

## 8. Data annex

| Data | Where it lives | Retention | Deletion | Subprocessors |
|------|----------------|-----------|----------|---------------|
| Claims, history (synthetic) | Claims-management stand-in | Engagement + 30 days | Deleted and confirmed in writing at exit | AWS |
| Policies and clauses (synthetic) | Policy-admin stand-in | Engagement + 30 days | As above | AWS |
| Documents (synthetic) | Document-store stand-in (S3) | Engagement + 30 days | As above | AWS |
| Model prompts and outputs | Request/response only | Not stored by vendor beyond audit fields | Audit retained 90 days, then deleted | OpenAI (retention and training-use terms to be verified and recorded before any non-synthetic use) |
| Audit records | Append-only table + logs | 90 days | Deleted at exit | AWS |

## 9. Security and compliance

Synthetic data only until the client's controls review passes. The system acts under the adjuster's identity. Access scope is enforced in the data-access service by code that runs before any agent, and never by a prompt. Every call, allowed or denied, is audited with user, action and resource. Secrets live in a managed secrets store and never in source control or prompts. All outcomes are recommendations that a licensed adjuster confirms.

## 10. Change control

Changes are requested in writing to the engagement lead, who returns an estimate (days, effect on date and price) within two working days. Work on a change starts only after the Head of Claims approves it. Unapproved changes are not worked.

## 11. Assumptions and dependencies

- The client supplies business definitions for the outcomes (approve, deny, flag, route) within Week 2.
- **Access and controls review is the main schedule risk.** The pilot proceeds on synthetic data. Any delay beyond two weeks in granting production-like access moves the milestone dates day for day.
- A named adjuster and a senior adjuster are available for output review in Weeks 3 to 5.
- Client baselines (first-pass time, decision variance, fraud referral rate) are shared in Weeks 1 to 2.

## 12. Exit and offboarding

On termination: all client data and derived artefacts are deleted within 30 days and deletion is confirmed in writing, the repository and runbook are handed over, and the client keeps everything delivered to date under §7.

## 13. Signatures

Vendor: [name / title / date]
Client: [name / title / date]
