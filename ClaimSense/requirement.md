# ClaimSense AI — Requirements

Source: *ClaimSense AI capstone – Brief, submissions and grading* (PDF) and *ClaimSense AI Slides* (PDF).
Role: forward deployed engineer on a five-week engagement with a motor insurer.

## 1. Goal

A **claims adjudication co-pilot**. Given a claim, it returns:

1. a **first decision**,
2. the **reasoning**, and
3. the **evidence (citations)** the reasoning rests on.

For a user **not entitled** to the claim, it refuses and returns **no claim data**.
A **licensed adjuster confirms every outcome**. The system recommends and never decides.

Target: first pass in **minutes, not hours**, with reasoning recorded.

## 2. Problem

- The adjuster is the integration layer across three systems: **claims management, policy administration, document store**.
- Decisions vary between adjusters, and the reasoning is not recorded.
- Fraud referral fires on a score threshold, not a reading of the file.
- A rule table is not enough. Coverage depends on clause wording, and fraud depends on narrative consistency across documents.
  - Example: CLM-2024-2822. The status field says Active, but the loss is 3 days after the term ended. The correct outcome is deny, citing the policy-period clause (CLS-PER-006).

## 3. Fixed constraints (not up for design)

| # | Constraint |
|---|-----------|
| 1 | **Deterministic operations in code**: identity, access control, policy dates, monetary calculations. Never delegated to a model. |
| 2 | **Judgment by a model, always cited**: every judgment states the evidence it relied on. |
| 3 | **Synthetic data only**: no production or PII at any stage. |

Two rules for all five weeks:
- A verdict a rule table could have produced does not count as a model decision. Model verdicts must be distinguishable from deterministic fallback output.
- Access control is code that runs **before any agent**, never a prompt.

## 4. Technology standard

| Need | Standard |
|------|----------|
| Typed, verifiable model output | OpenAI Agents SDK (strict typed outputs) |
| Retrieval with attribution | Searchable policy clause corpus |
| Controlled access to client systems | Own service with authentication |
| Portable execution | Containers (Docker) |
| Change control | CI with an evaluation gate |
| Hosting, observability, recovery | AWS |

Runtime is Python 3.12+. The web framework is my choice. Node 20+ is needed (frontend). Prerequisites: AWS account, OpenAI API key, Docker.

## 5. System shape (from slides)

```
Claim (documents, policy, history)
  → Deterministic code (identity, access, dates, money; dossier with figures fixed)
  → Four agents: read the file → check coverage → assess risk → draft decision
  → Verdict + citations
  → Licensed adjuster confirms
```

- **Four decision outcomes**: approve, flag, route, deny (to confirm with the course, see open questions).
- **Risk assessment** covers fraud, total loss and injury exposure.
- Coverage output must **cite clause IDs actually retrieved**.

## 6. Milestones

| Wk | Milestone | Deliverables |
|----|-----------|--------------|
| 1 | Discovery and scoping | Engagement charter (1–2 pp, names the 3 systems and integration points) · stakeholder map + RACI (approver, output reviewer, daily user, rollout blocker) · **4 quantified success criteria** (decision accuracy, pipeline latency, adjuster confirmation rate, fraud routing accuracy) · `DECISIONS.md` with ≥3 dated decisions and reasons · **20 eval cases** across all four outcomes, including adversarial |
| 2 | SoW, pricing, architecture | 2-page SoW (scope, acceptance criteria, IP/data terms, 5-week timeline) · architecture diagram (labelled flows, deterministic/model boundary marked) · pricing model with assumptions · risk register (5 risks: likelihood, impact, mitigation) · typed I/O contracts for the 3 systems with idempotency rules for writes · synthetic data shapes (claims, policies, documents) · AWS account provisioned, resources evidenced |
| 3 | Production agents | Agents on OpenAI Agents SDK with strict typed output · container build, **single-command** local stack · retrieval over the policy corpus, citing retrieved clause IDs · CI where a **failing eval gate blocks image push** · all four outcomes correct, model verdicts distinguishable from deterministic fallback |
| 4 | Integration and access control | Data access boundary deployed and callable · auth on **every route** (no valid token means refused) · access control in code, run before any agent · **two-user access test** on the same claim (both requests and responses recorded) · audit record per call, granted or denied (user, action, resource) |
| 5 | Evaluation, observability, handover | **150-case eval suite** with adversarial families (prompt injection, cross-record leakage, forced auto-decision), gate passes with the model required · dashboard (error rate, call volume, p95 latency) + 1 alarm · incident drill (regression, detection, rollback, one-page report with time to verified recovery) · runbook (add user, roll back deployment, manually escalate flagged claim, update policy corpus) · client presentation with live demo · handover pack |

## 7. Acceptance criteria (final system)

Each must be demonstrable by a first-time user working alone.

1. **Decision on any claim**: decision, reasoning and citations for any claim in the corpus.
2. **Refusal on entitlement**: no claim data returned, and the refusal appears in the audit trail.
3. **Attribution**: model judgment is distinguishable from deterministic computation in every response.
4. **Reproducible evidence**: the eval suite (including cases built to make the system fail) runs on the submitted commit and reports results.
5. **Operability without the author**: runnable from the runbook, observable on the dashboard, recoverable after an induced failure.

## 8. Submissions and grading

- **Submission 1: checkpoint (not graded)**, due end of week 2, before the week 3 class. Repo URL, a declaration of M1/M2 completeness, a screenshot of the stack running under my own account, and a statement of blockers. It is required even if incomplete.
- **Submission 2: final (graded /100)**, due end of week 5. Codebase at the `final` tag, deployed frontend URL (live until grading ends), observation document (deployment, evaluation, observability, platform reliability, handover, observations), demo recording ≤10 min, and CI run on the submitted commit. The slides also ask for **annotated screenshots** of everything stood up (console, CloudWatch dashboards and alarms, container registry, log and audit lines, CI run).

| Area | Weight | "Strong" means |
|------|-------:|----------------|
| A. Framing | 15 | Real throughput bottleneck identified, and success criteria quantified tightly enough to settle a dispute |
| B. Design under constraint | 15 | Code/model boundary explicit and justified, discarded alternatives recorded, risk register anticipates later failures |
| C. Working system | 25 | Runs from a clean checkout end to end, cites retrieved clauses, correct on claims it wasn't tuned on, CI gate blocks a failing build |
| D. Trust boundary | 20 | Authz in code ahead of any agent, on every route, all calls (including refusals) audited with user/action/resource |
| E. Evidence and handover | 25 | Eval suite with adversarial families on the submitted commit, failure detected and recovered in drill, runbook sufficient for a first-time operator |

Strong needs outcomes **demonstrated on verifiable evidence**. Partial means asserted but not demonstrated. Weak means not achieved or contradicted.
Biggest traps: outcomes coming only from the deterministic fallback (Weak in C), access control expressed as a prompt (Weak in D), and a dashboard with no alarm or a runbook missing a procedure (Partial in E).

## 9. Open questions

- Exact meaning of the four outcomes. The slides list "approve, flag, route, deny". Confirm "flag" vs "route" (for example, flag for fraud review vs route to a specialist or injury/total-loss handler).
- Whether the supplied synthetic fixtures ("synthetic fixtures supplied") are provided by the course, and where.
- Frontend scope. The brief requires a deployed frontend and Node 20+, but the design is left open.
