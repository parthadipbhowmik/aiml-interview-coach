# Typed Contracts for the Three Client Systems

The source of truth is code: [src/claimsense/contracts.py](../../src/claimsense/contracts.py), with tests in [tests/test_contracts.py](../../tests/test_contracts.py). This page summarises it and states the rules that code alone can't express.

**Status:** 12 tests pass (contracts and config), run 2026-12-04 in `.venv` with dependencies installed from public PyPI (the internal index rejected credentials). Reproduce with `.venv/bin/pip install --index-url https://pypi.org/simple -e ".[dev]" && .venv/bin/pytest`.

## 1. Common rules

- Every model is strict: unknown fields rejected, instances frozen.
- Money is `Decimal` with two decimals, never a float. Dates are typed.
- Every request carries a `Caller` set by the API service from the validated token. Agents never see or build a `Caller`.
- IDs are opaque synthetic patterns (`CLM-2024-2822`, `POL-100482`, `DOC-000101`, `CLS-PER-006`).

## 2. System 1: Claims management

| Operation | Request | Response | Type |
|-----------|---------|----------|------|
| Get claim and history | `GetClaimRequest` | `GetClaimResponse` (claim + history) | Read |
| Save draft decision | `SaveDraftRequest` | `SaveDraftResponse` | **Write, idempotent** |
| Confirm decision | `ConfirmDecisionRequest` | `ConfirmDecisionResponse` | **Write, idempotent** |

### Idempotency rules (write operations)

| Rule | Save draft | Confirm decision |
|------|------------|------------------|
| Key | `(claim_id, request_id)` | `(claim_id, request_id)` |
| Replay: same key, same payload | Return stored result, `replayed=true`, no second write | Same |
| Conflict: same key, different payload | Reject with `IdempotencyConflict`; never overwrite | Same |
| New key, same claim | New draft **version** is stored; earlier drafts are kept | Only the **latest** draft version can be confirmed, else `StaleDraft` |
| Who may write | The pipeline, for an entitled caller | Only an adjuster **assigned to the claim**, checked in code |
| Once only | n/a | A draft version is confirmed once. A second, different `request_id` is rejected |
| Reason | n/a | Required for `change` and `reject` |

Reads are safe to repeat and take no key. A client retry after a timeout must reuse the same `request_id`.

## 3. System 2: Policy administration (read only)

| Operation | Request | Response |
|-----------|---------|----------|
| Get policy | `GetPolicyRequest` | `PolicyRecord` |
| Search clauses | `ClauseSearchRequest` (scoped to the claim's own policy) | `ClauseSearchResponse` (clause ID, score, text) |

`PolicyRecord.status_field` may be stale and is never used to decide coverage. Only the term dates are used, and the check is done by code.

## 4. System 3: Document store (read only)

| Operation | Request | Response |
|-----------|---------|----------|
| List documents | `ListDocumentsRequest` | `ListDocumentsResponse` |
| Get document | `GetDocumentRequest` | `DocumentContent` |

`DocumentContent.text` is **untrusted**. It is passed to agents as quoted data, never as instructions (R2).

## 5. Contracts that cross the deterministic/model boundary

| Contract | Produced by | Notes |
|----------|-------------|-------|
| `Dossier` (with `PolicyPeriodCheck`, `MoneyFigures`) | **Code** (`computed_by="code"`) | Figures are fixed. Agents may cite them, not recompute them |
| `ReaderOutput`, `CoverageOutput`, `RiskOutput` | Model (`source="model"`) | At least one citation each. Coverage may cite clauses only |
| `DecisionDraft` | Model, or fallback | Fallback must state a reason and may only `route` |
| `RecommendationResponse` | Orchestrator | Always `recommendation_pending_confirmation`; provenance on every part |
| `RefusalResponse` | Gate | `claim_data` is always `None` |
| `AuditRecord` | Gate, written for **every** call | user, action, resource, allow or deny, reason |

## 6. Not enforceable by types (enforced elsewhere)

- Cited IDs must exist in the retrieved or dossier set: the orchestrator's grounding check (tested in Week 3).
- Entitlement runs before any agent: the gate, tested by the two-user test (Week 4).
