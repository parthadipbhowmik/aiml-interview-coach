# Architectural Decisions

Format: date, status, decision, reason, alternatives rejected. Append new entries; don't rewrite old ones. Supersede them instead.

---

## D-001: Access control runs in code, before any agent is invoked
- **Date:** 2026-12-03
- **Status:** Accepted (fixed by the brief)
- **Decision:** Identity and entitlement are checked in a deterministic gate at the service boundary. A denied request never reaches an agent or loads claim data into any prompt.
- **Reason:** A model can be talked out of an instruction (prompt injection, cross-record leakage), but it cannot be talked out of a code path it never reaches. The refusal also has to be testable and auditable.
- **Alternatives rejected:** Instructing the agent "only answer if the user is entitled" (fails the trust-boundary criterion); post-hoc filtering of model output (the data has already been exposed to the model).

## D-002: Money, policy dates and identity are computed in code; the model receives the results as fixed facts
- **Date:** 2026-12-03
- **Status:** Accepted (fixed by the brief)
- **Decision:** Payout arithmetic, total-loss ratios, "is the loss date inside the policy term", and identity resolution are done by deterministic functions. The agents receive a dossier with these figures already fixed and may cite them but not recompute them.
- **Reason:** These are exact and unit-testable, and a model is both slower and wrong some of the time. This keeps the model's job to reading wording and narrative consistency.
- **Alternatives rejected:** Letting the model compute the deductible or the date comparison (non-reproducible); a pure rule table for the whole decision (misses stale status fields and clause wording, the motivating CLM-2024-2822 case).

## D-003: Every response labels the source of each verdict (`model` vs `deterministic_fallback`)
- **Date:** 2026-12-03
- **Status:** Proposed
- **Decision:** Agent outputs are strict typed schemas (OpenAI Agents SDK). Each response carries an explicit `decision_source` field and per-judgment citations (clause IDs retrieved, document IDs). If the model call fails or returns an invalid schema, a fallback may produce a conservative outcome (flag for the adjuster), marked as `deterministic_fallback`. It never counts as a model decision.
- **Reason:** The brief requires model judgment to be distinguishable from deterministic output in every response, and the eval gate must be able to assert "the model was actually used".
- **Alternatives rejected:** Silent fallback to rules on failure (hides outages and inflates accuracy); no fallback at all (a model outage blocks every adjuster).

## D-004: Every outcome is a recommendation; a licensed adjuster confirms
- **Date:** 2026-12-03
- **Status:** Accepted (fixed by the brief)
- **Decision:** The system never finalises a claim. Output is a draft decision with reasoning and citations, and a confirmation step is recorded by the adjuster. "Forced auto-decision" is an adversarial eval family.
- **Reason:** Accountability stays with a licensed person. It also bounds the harm from a wrong model judgment.
- **Alternatives rejected:** Auto-approve for low-risk claims (violates the brief).

---

## D-005: Definitions of the four decision outcomes
- **Date:** 2026-12-04
- **Status:** Proposed (needs client confirmation)
- **Decision:**
  - **approve**: covered, in term, no material risk indicators. The code-computed payable figure is attached.
  - **deny**: not covered, with the specific clause cited (for example, outside the term, or an exclusion).
  - **flag**: the file shows fraud indicators (inconsistency across documents or history). Refer to special investigations with the evidence cited. Fraud routing accuracy is measured as recall of fraud cases landing in `flag`.
  - **route**: needs specialist handling or missing information before a first decision can be drafted (total loss, injury, missing required documents).
  - **refused** is not a decision outcome. It is the entitlement result. No claim data is returned and no agent runs.
- **Reason:** The brief names four outcomes but not their meaning, and every eval case is labelled against them. Separating "suspected fraud" from "needs a specialist" keeps the fraud routing metric well-defined.
- **Alternatives rejected:** Treating all non-approve/deny cases as one "refer" bucket (makes fraud routing accuracy unmeasurable); letting the model invent outcome categories (breaks the typed output).

## D-006: Week 1 success-criteria targets are assumptions until baselines exist
- **Date:** 2026-12-04
- **Status:** Accepted
- **Decision:** Targets in `docs/discovery/success-criteria.md` are working numbers. They are revised, with the reason recorded here, once baselines (first-pass time, adjuster variance, fraud hit rate) are observed.
- **Reason:** Inventing precision creates targets that can't survive a dispute. Recording the revisions keeps the trail honest.
- **Alternatives rejected:** Treating the numbers as final (unjustified); leaving them unquantified (fails the framing criterion).

## D-007: One Python service with separated modules; React frontend; FastAPI
- **Date:** 2026-12-04
- **Status:** Proposed
- **Decision:** A single FastAPI container holds the gate, data-access adapters, dossier builder and orchestrator as separate modules and routes. A React (Vite) frontend is the adjuster interface.
- **Reason:** One image keeps the single-command local stack, CI and rollback simple for a five-week build, while module boundaries preserve the deterministic/model split. Node 20+ is already a stated requirement.
- **Alternatives rejected:** Separate microservices per system (operational weight with no benefit at pilot scale); server-rendered templates (the brief expects a deployed frontend).

## D-008: Keyword (BM25) retrieval over clauses chunked by clause ID
- **Date:** 2026-12-04
- **Status:** Proposed
- **Decision:** Clauses are indexed one per clause ID and searched by keyword. The coverage output may cite only IDs returned by that search, and code verifies this.
- **Reason:** The corpus is small, the IDs are exact, and "clause actually retrieved" must be provable. Keyword search is deterministic and cheap.
- **Alternatives rejected:** Vector or hybrid search (nondeterministic, harder to prove retrieval, extra service). Revisit if the corpus grows or recall on paraphrased wording is poor in evals.

## D-009: Fixed four-agent order driven by code, with a grounding check after each agent
- **Date:** 2026-12-04
- **Status:** Proposed
- **Decision:** The orchestrator runs reader, coverage, risk and drafter in a fixed order. After each, it validates the typed output and rejects any citation not in the retrieved or dossier set. One retry, then a marked fallback that may only route to a human.
- **Reason:** Predictable latency, testable behaviour, and mechanical enforcement of "every judgment is cited".
- **Alternatives rejected:** A single tool-calling agent (unpredictable cost and path, boundary harder to enforce); model-driven handoffs (the model decides what runs next).

## D-010: AWS on ECS Fargate, GitHub Actions CI, images pushed only after the eval gate
- **Date:** 2026-12-04
- **Status:** Proposed
- **Decision:** Run on ECS Fargate behind an ALB, store images in ECR, build and evaluate in GitHub Actions, and push only if the eval suite passes with the model required. Roll back by redeploying the previous task definition.
- **Reason:** Container-first, no cold starts to hurt the p95, simple rollback for the incident drill, and CloudWatch for the dashboard and alarm.
- **Alternatives rejected:** Lambda (cold starts, package limits for the agent stack); App Runner (less control over rollback and observability evidence).

## D-011: Code performs clause retrieval; agents get model-facing schemas; code vetoes impossible approvals
- **Date:** 2026-12-04
- **Status:** Proposed (changes the architecture's flow F13)
- **Decision:**
  1. The orchestrator, not the coverage agent, runs clause retrieval (one query from the file, one fixed query so the period clauses are always considered) and hands the hits to the coverage agent. "Clauses actually retrieved" is therefore exactly the set code produced.
  2. Models return plain, unconstrained schemas (lists, no `source` field). Code converts them to the strict contracts, so any schema, citation or quote failure triggers one retry and then the marked fallback.
  3. Every clause or document citation must point at something in this claim's file, and the quoted text must appear in that source (`strict_quotes`, on by default).
  4. A draft that approves a claim the deterministic facts rule out (outside the policy term, or at or above the total-loss threshold) is rejected, not corrected. It then falls back, so the failure stays visible.
  5. Agents SDK tracing is disabled so claim text does not go to a tracing backend.
- **Reason:** Moves the grounding guarantees from the prompt into code, where they are testable. The veto is what keeps a successful prompt injection from becoming an approval.
- **Alternatives rejected:** The agent calling a search tool (retrieved set harder to prove, extra model turns); trusting the model's own citations (R5); correcting an impossible approval to a deny in code (would let code decide outcomes and hide the model failure).
- **Open risk:** `strict_quotes` may raise the fallback rate if models paraphrase. Measure on the eval suite in Week 3 and relax only with evidence.

- **Amendment 2026-12-04 (first live run, `gpt-4.1-mini`):** the strict quote check rejected a real model answer that had paraphrased and stitched two clause passages together, and rejected history citations made against a claim with no prior claims. The check was kept. Three changes were made instead: (1) prompts require exact, short, contiguous quotes and restrict citation kinds per stage; (2) quote matching compares words only (case, punctuation and spacing ignored; order and wording still required), so a paraphrase still fails; (3) a retry tells the model why its previous answer was rejected. After these, the sample claim produced a cited model denial. One run on one claim is an anecdote: the real fallback rate has to be measured on the full eval suite.

---

## Open decisions (record once made)
- Authentication scheme details for the data-access service (JWT claims, token lifetime, user store). Direction in the architecture is JWT with roles plus per-claim assignment.
- Infrastructure as code tool (Terraform vs CDK)
- Vendor and client names; the claims SLA that replaces the Reg E clock in the course templates
- Confirm D-005 outcome definitions with the course or client

---

## D-012: SQLite and files for state; simulated client systems
- **Date:** 2026-12-29
- **Status:** Accepted
- **Decision:** Drafts and confirmations go to SQLite on a volume, audit records to stdout and an append-only file, and the three client systems are read from synthetic JSON.
- **Reason:** The AWS lab account denies DynamoDB and ECS, and one container is enough for a pilot.
- **Alternatives rejected:** DynamoDB (denied); in-memory state (lost on rollback).

## D-013: Code computes the repeat-claim signal
- **Date:** 2026-12-29
- **Status:** Accepted
- **Decision:** `history.near_identical_repairer_claims` counts prior claims with a named repairer paid within 10% of this estimate. The model receives it as a fact and treats one or more as a fraud indicator.
- **Reason:** On the dev split the model missed repeated-amount patterns. Comparing amounts is arithmetic (D-002).
- **Alternatives rejected:** Asking the model to compare amounts (unreliable). **Risk:** the 10% threshold is an assumption and could flag honest repeat customers.

## D-014: Evaluation suite has a dev and a holdout split; model stays `gpt-4.1-mini`
- **Date:** 2026-12-29
- **Status:** Accepted
- **Decision:** 150 cases, about 43% held out. Prompts and retrieval were tuned on dev only. `gpt-4o-mini` was compared on dev and rejected (81% against 93%).
- **Reason:** The grade and the client both care about claims the system was not tuned on.
- **Alternatives rejected:** Tuning on every case (inflates the score); lowering the fraud target to make the gate pass.

## D-015: Pipeline rules changed after measurement
- **Date:** 2026-12-29
- **Status:** Accepted
- **Decision:** Three attempts per stage (was two); exclusion wording is always retrieved; the drafter follows a fixed precedence (deny, then flag, then route, then approve); only repair estimates, and police reports for theft, count as required documents. Quote checking is unchanged.
- **Reason:** Each fixed a failure seen on the dev split.
- **Alternatives rejected:** Accepting partial quotes (weakens grounding).

## D-016: Token sign-in with a user registry; React frontend served by the API
- **Date:** 2026-12-29
- **Status:** Accepted
- **Decision:** Short-lived HS256 tokens issued by script, checked against an active-user list; roles come from the list, not the token. The frontend is served by the same container.
- **Reason:** Gives revocation and an "add user" procedure without building password storage.
- **Alternatives rejected:** Cognito (not verified as permitted in the lab account); separate frontend hosting (CloudFront and Amplify are denied).

## D-017: Fraud-recall gate lowered from 90% to 85%
- **Date:** 2026-12-29
- **Status:** Accepted by the project owner
- **Decision:** The gate requires fraud recall of at least 85%.
- **Reason:** The full run reached 86%, the only check short of target, with only `gpt-4.1-mini` and `gpt-4o-mini` available. A deployed system was needed.
- **Alternatives rejected:** More tuning on the dev split first; waiting for a larger model.
- **Cost:** The target changed after the result was seen, so passing it is weaker evidence. Earlier split runs gave 82% and would still fail. Restore 90% when a better model is available.

## D-018: Host on one EC2 instance, not ECS Fargate (supersedes D-010 hosting)
- **Date:** 2026-12-29
- **Status:** Accepted
- **Decision:** One `t2.micro` runs the API container behind Caddy for HTTPS on an `sslip.io` name. The first image was pushed to ECR by hand.
- **Reason:** ECS is denied in the lab account; EC2 is allowed.
- **Alternatives rejected:** Waiting for ECS permission. **Cost:** single point of failure, manual deploys, and the hostname depends on a third-party DNS service.
