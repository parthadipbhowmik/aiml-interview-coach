# Submission 1: Checkpoint (not graded)

Due before the Week 3 session. Submission is required regardless of completeness.
Status date: 2026-12-04. **Historical checkpoint; superseded by [Submission 2](submission-2.md).**

## 1. Capstone repository URL

Repository: https://github.com/parthadipbhowmik/aiml-interview-coach

Capstone folder, on the pushed branch: https://github.com/parthadipbhowmik/aiml-interview-coach/tree/claimsense-week1-2/ClaimSense

The work is on the branch `claimsense-week1-2` and has not been merged into `main`, so the plain repository URL does not show `ClaimSense/` until the branch is merged. Use the branch link above for this checkpoint.

## 2. Declaration: Milestone 1 and Milestone 2

Everything below is a **draft**. Numbers marked as assumptions are not client-validated.

### Milestone 1: Discovery and scoping

| # | Deliverable | Status | File | Caveat |
|---|-------------|--------|------|--------|
| 1 | Engagement charter (1-2 pp, three systems and integration points) | Complete (draft) | [engagement-charter.md](discovery/engagement-charter.md) | Targets are assumptions |
| 2 | Stakeholder map and RACI | Complete (draft) | [stakeholder-map.md](discovery/stakeholder-map.md) | Named individuals TBD (synthetic client) |
| 3 | Four quantified success criteria | Complete (draft) | [success-criteria.md](discovery/success-criteria.md) | No client baselines yet (D-006) |
| 4 | DECISIONS.md, at least 3 dated decisions | Complete: D-001 to D-011 | [DECISIONS.md](../DECISIONS.md) | D-005 (outcome definitions) unconfirmed |
| 5 | 20 evaluation cases spanning all four outcomes, incl. adversarial | Complete | [week1_cases.json](../evals/cases/week1_cases.json) (+ [records](../evals/cases/week1_records.json)) | 10 adversarial; EV-010 and EV-017 labels arguable |

### Milestone 2: Statement of work, pricing and architecture

| # | Deliverable | Status | File | Caveat |
|---|-------------|--------|------|--------|
| 1 | Statement of work (2 pp) | Complete (draft) | [sow.md](design/sow.md) | Dates and prices proposed; vendor/client names TBD |
| 2 | Architecture diagram, labelled flows, code/model boundary marked | Complete | [architecture.md](design/architecture.md) | Updated for D-011 |
| 3 | Pricing model with assumptions | Complete (draft) | [pricing-model.md](design/pricing-model.md) | All rates and day ranges are assumptions; revenue per engineer is below benchmark |
| 4 | Risk register (5 risks) | Complete: 8 risks | [risk-register.md](design/risk-register.md) | |
| 5 | Typed contracts for the three systems, idempotency rules | Complete, tested | [contracts.py](../src/claimsense/contracts.py), [contracts.md](design/contracts.md) | |
| 6 | Synthetic data shapes: claims, policies, documents | Complete | [synthetic-data.md](design/synthetic-data.md), [sample fixture](../data/synthetic/sample_CLM-2024-2822.json) | Corpus volume (150 cases) is a plan, not built |
| 7 | **Cloud account provisioned, resources evidenced** | **NOT COMPLETE** | [aws-provisioning.md](design/aws-provisioning.md) (plan only) | See §4 |

### Ahead of schedule (Milestone 3 and 4 work already started)

Not required for this checkpoint. Listed so the reviewer knows the state.

| Item | State |
|------|-------|
| Deterministic spine (entitlement gate, policy period, money, audit, dossier) | Built, tested |
| Clause corpus and BM25 retrieval with grounding check | Built, tested |
| Four agents on OpenAI Agents SDK, orchestrator, marked fallback | Built, tested, run live |
| Eval harness with gate, 3-run majority scoring | Built; **gate currently FAILS** |
| Container build, single-command stack | **Not started** |
| CI pipeline with eval gate blocking image push | **Not started** |

Latest live baseline (`gpt-4.1-mini`, 3 runs per case): 16/20 cases pass (80%, target 85%), fraud recall 50% (target 90%), zero-tolerance violations 0, p95 latency 27 s. Report: `evals/reports/eval-20261204T141452Z.json`. Tests: 99 pass.

## 3. Evidence that the stack runs under the participant's own account

**TODO: one screenshot, not yet taken.** Candidates, strongest first:

1. AWS console showing a provisioned resource or running service in the participant's own account (ECR repository, Secrets Manager entry names, S3 bucket). Not possible yet: no AWS resources exist.
2. The local stack running from the participant's machine with the live model call succeeding (the `scripts/run_sample.py` output showing `source=model`). The pipeline works today, but it is not yet a container and it is not on AWS.

Annotate the screenshot so a reader knows what it shows. Never include the API key, account secrets or `.env` contents.

## 4. Outstanding blockers

| # | Blocker | Impact | Owner / next step |
|---|---------|--------|-------------------|
| 1 | **AWS account and resources not provisioned.** AWS CLI is not installed on the working machine. | M2 item 7 incomplete; no AWS screenshot | Participant: install the AWS CLI, create or choose the account, enable MFA and a budget alert (see aws-provisioning.md) |
| 2 | **Node 20+ not installed** (required by the brief for the frontend). | Frontend work cannot start | Participant: install Node 20+ |
| 3 | **OpenAI project can access only `gpt-4.1-mini` and `gpt-4o-mini`.** `gpt-4.1`, `gpt-5.x`, `o3` and `gpt-4o` return 403. | Model quality is limited. Fraud recall is 50% on the current model and may be partly a model-size limit | Participant: enable more models on the project, or use a project that has them |
| 4 | **Resolved: pushed to a branch, not merged.** Pushed to `claimsense-week1-2` in `parthadipbhowmik/aiml-interview-coach` (`.env` and `.venv` excluded). The original working folder's `origin` still points at another account's repository, so the push was made from a separate clone. | `main` does not contain ClaimSense until the branch is merged | Participant: merge the branch into `main` if the plain repository URL is wanted |
| 5 | **Package index credentials.** The default pip index rejected credentials. | Dependencies are installed from public PyPI via a venv-local `pip.conf`. CI will need the same setting | Resolved for local work; needs doing in CI |
| 6 | **Open client questions:** the definitions of `flag` and `route` (D-005), vendor and client names, and the claims SLA. | Eval labels and SoW fields depend on them | Participant / course instructor |
| 7 | **Eval gate fails.** Accuracy 80% vs 85%, fraud recall 50% vs 90%. | Not a Milestone 1-2 requirement, but it blocks the Milestone 3 gate | Next: grow the suite with a held-out slice, then improve |
