# Architecture

Version v0.1 draft, 2026-12-04. Status of choices: **Proposed**, recorded in `DECISIONS.md` (D-007 to D-010).

## 1. Diagram

Blue = deterministic code. Orange = model judgment. Green = human. Dashed = outside the project (client systems, here synthetic stand-ins).

```mermaid
flowchart LR
  U["Adjuster (browser)<br/>React frontend"]:::human

  subgraph DET["DETERMINISTIC CODE (never a model)"]
    direction TB
    API["API service (FastAPI)<br/>F1 authenticate token"]:::det
    ENT["Entitlement gate<br/>user, role, claim assignment"]:::det
    AUD[("Audit log<br/>every call, allow and deny")]:::det
    DAS["Data-access service<br/>typed adapters, idempotent writes"]:::det
    SPN["Dossier builder<br/>policy dates, money, ratios"]:::det
    ORC["Orchestrator<br/>runs agents in fixed order,<br/>validates typed output,<br/>fallback marker"]:::det
  end

  subgraph SYS["CLIENT SYSTEMS (synthetic stand-ins)"]
    direction TB
    CM["Claims management"]:::ext
    PA["Policy administration<br/>+ clause corpus"]:::ext
    DS["Document store"]:::ext
  end

  subgraph MOD["MODEL JUDGMENT (OpenAI Agents SDK, typed outputs, every claim cited)"]
    direction TB
    A1["1 Reader<br/>facts, timeline, contradictions"]:::model
    A2["2 Coverage<br/>retrieves clauses, cites clause IDs"]:::model
    A3["3 Risk<br/>fraud, total loss, injury"]:::model
    A4["4 Drafter<br/>outcome and reasoning"]:::model
  end

  U -- "F1 request + bearer token" --> API
  API -- "F2 identity" --> ENT
  ENT -- "F3 decision (allow or deny)" --> AUD
  ENT -- "F4 refused: no data, no agent" --> U
  ENT -- "F5 allowed claim id" --> DAS
  DAS -- "F6 read / idempotent write" --> CM
  DAS -- "F7 read" --> PA
  DAS -- "F8 read" --> DS
  DAS -- "F9 records" --> SPN
  SPN -- "F10 dossier with fixed figures" --> ORC
  ORC -- "F11 dossier" --> A1
  A1 -- "F12 typed facts" --> A2
  ORC -- "F13 clause search (read only), run by code, hits passed to agent 2" --> PA
  A2 -- "F14 typed coverage + citations" --> A3
  A3 -- "F15 typed risk + citations" --> A4
  A4 -- "F16 typed draft + citations" --> ORC
  ORC -- "F17 recommendation, source-labelled" --> API
  API -- "F18 response" --> U
  U -- "F19 confirm / change / reject" --> API
  API -- "F20 idempotent write" --> DAS
  ORC -. "F21 model calls (no claim data beyond the dossier)" .-> OAI["OpenAI API"]:::ext

  classDef det fill:#e8eef5,stroke:#2b5d8c,color:#0f2740
  classDef model fill:#fbeedd,stroke:#c4721a,color:#4a2a05
  classDef human fill:#e3f1e8,stroke:#2a7a4b,color:#0d3320
  classDef ext fill:#f7f7f7,stroke:#777,stroke-dasharray:4 3,color:#333
```

## 2. Data flows

| Flow | From, to | Payload | Boundary rule |
|------|----------|---------|---------------|
| F1 | Browser, API | Claim ID, bearer token | Token required on every route |
| F2 | API, entitlement gate | User ID, role, claim ID | Code only |
| F3 | Gate, audit log | User, action, resource, allow/deny, reason | Written for **every** call, before returning |
| F4 | Gate, browser | Refusal code, no claim data | No agent runs; no system read happens |
| F5 | Gate, data-access | Authorised claim ID plus caller identity | Only after an allow |
| F6 | Data-access, claims system | Read claim and history; write draft and confirmation | Writes carry an idempotency key |
| F7 | Data-access, policy admin | Read policy record and term | Read-only |
| F8 | Data-access, document store | Read document index and text | Read-only, claim-scoped |
| F9 | Data-access, dossier builder | Typed records | Typed contracts (`contracts.py`) |
| F10 | Dossier builder, orchestrator | Dossier: dates checked, money computed, ratios | Figures fixed; agents may cite, not recompute |
| F11-F16 | Orchestrator and agents | Typed Pydantic objects between agents | Strict schema; invalid output triggers the fallback marker |
| F13 | Orchestrator (code), clause corpus | Search query, top-k clauses with IDs. **Changed by D-011:** code runs retrieval and hands the hits to the coverage agent, so "retrieved" is exactly what code produced | Only retrieved clause IDs may be cited, and the quoted text must appear in the clause |
| F17 | Orchestrator, API | Recommendation, per-field `source` tags | Always "pending adjuster confirmation" |
| F19-F20 | Adjuster, claims system | Confirm, change or reject, with reason | Idempotent; recorded with the adjuster's identity |
| F21 | Orchestrator, OpenAI | Dossier text for one claim | Synthetic data only; no secrets in prompts |

## 3. The boundary (explicit)

| Deterministic code | Model judgment |
|--------------------|----------------|
| Authentication, entitlement, refusal | Reading narrative and documents for facts and contradictions |
| Policy-period check (loss date vs term) | Deciding which clause applies and whether it is met |
| Money: excess, payable, repair-to-value ratio, total-loss threshold test | Judging fraud indicators and cross-document consistency |
| Idempotency, audit, routing of requests | Judging whether injury or specialist handling is needed |
| Schema validation, citation grounding check (cited IDs must exist in retrieved set) | Drafting the outcome and the explanation |
| Fallback selection | n/a |

**Why this line:** everything on the left is exact and testable, and a model only adds nondeterminism and attack surface. Everything on the right depends on wording and on the consistency of a narrative across documents, which a rule table can't read.

**Mechanical enforcement of "every judgment cited":** after each agent returns, the orchestrator rejects any citation whose clause or document ID was not in the retrieved set or dossier. A rejected output is retried once. If it fails again, a `deterministic_fallback` draft is produced (outcome `route`, "model output could not be verified"). That draft is labelled as such and never scored as a model decision.

## 4. Provenance in every response

Each response field carries `source`: `code` (computed), `model` (agent judgment with citations), or `deterministic_fallback`. The adjuster UI shows this beside each item.

## 5. Components and AWS mapping (proposed)

| Component | Implementation | AWS |
|-----------|----------------|-----|
| API, gate, orchestrator, data-access | One Python container (FastAPI), separate modules and separate routes | ECS Fargate behind an ALB |
| Frontend | React (Vite) static build | S3 + CloudFront (or served by the API container if simpler) |
| Client systems (stand-ins) | Synthetic JSON/SQLite behind adapters with the same typed contracts | Bundled in the container image for the pilot, S3 for documents |
| Clause corpus and retrieval | Clauses chunked by clause ID, keyword (BM25) retrieval | In the container image, rebuilt on corpus update |
| Audit log | Append-only table plus structured logs | DynamoDB table + CloudWatch Logs |
| Secrets | OpenAI key, JWT signing key | Secrets Manager |
| Images | Container registry | ECR, pushed only after the eval gate passes |
| Observability | Error rate, call volume, p95 latency, one alarm | CloudWatch metrics, dashboard, alarm |
| CI | Build, unit tests, eval suite with the model required, then push | GitHub Actions |

## 6. Alternatives considered and discarded

| Decision | Chosen | Discarded | Reason |
|----------|--------|-----------|--------|
| Access control | Code gate before any agent | Prompt instruction; filtering model output afterwards | A model can be talked out of an instruction, and filtered output has already reached the model |
| Retrieval | Keyword (BM25) by clause ID | Vector search, or hybrid | The corpus is small and IDs are exact. Vector search adds nondeterminism and makes "clause actually retrieved" harder to prove. Revisit if the corpus grows |
| Orchestration | Code-driven fixed order of four agents | One agent calling tools freely; model-driven handoffs | Fixed order makes latency and evaluation predictable and keeps the boundary enforceable |
| Compute | ECS Fargate | Lambda; App Runner | Container-first requirement; no cold starts hurting the p95; simple ALB health checks and rollback by task definition |
| Failure behavior | Marked fallback | Silent rule fallback; no fallback | Silent fallback inflates accuracy and hides outages, and no fallback blocks every adjuster |
| Client system access | One authenticated data-access service | Agents calling systems directly | A single choke point is where entitlement and audit are enforced |
| Auth | JWT with roles, and claim assignment checked server-side | Role only | The two-user test is on the **same claim**, so per-claim assignment is required |
