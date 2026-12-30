"""Typed contracts for the three client systems, the deterministic dossier,
agent outputs and the audit record.

Design rules (see docs/design/architecture.md):
- Every model is strict: unknown fields are rejected and instances are frozen.
- Money is Decimal, never float. Dates are date/datetime, never strings.
- Code computes figures (Dossier). Agents may cite them, never recompute them.
- Every judgment carries citations, and a provenance `source`.
- Synthetic data only.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# --------------------------------------------------------------------------- #
# Base types
# --------------------------------------------------------------------------- #


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2, ge=0)]
Currency = Literal["USD"]

# IDs are opaque synthetic strings. Real names or PII must never appear here.
ClaimId = Annotated[str, Field(pattern=r"^CLM-\d{4}-\d{4}$")]
PolicyId = Annotated[str, Field(pattern=r"^POL-\d{6}$")]
DocumentId = Annotated[str, Field(pattern=r"^DOC-\d{6}$")]
ClauseId = Annotated[str, Field(pattern=r"^CLS-[A-Z]{2,4}-\d{3}$")]
UserId = Annotated[str, Field(min_length=3, max_length=64)]
RequestId = Annotated[str, Field(min_length=16, max_length=64)]  # idempotency key


class Outcome(StrEnum):
    APPROVE = "approve"
    DENY = "deny"
    FLAG = "flag"  # fraud indicators: refer to special investigations (D-005)
    ROUTE = "route"  # specialist handling or missing information (D-005)


class Caller(Strict):
    """Identity established by the API service from the validated token.
    Agents never receive or construct this."""

    user_id: UserId
    roles: tuple[Literal["adjuster", "senior_adjuster", "admin"], ...]


# --------------------------------------------------------------------------- #
# System 1: Claims management (read claim and history, idempotent writes)
# --------------------------------------------------------------------------- #


class LossType(StrEnum):
    COLLISION = "collision"
    GLASS = "glass"
    THEFT = "theft"
    POTHOLE = "pothole"
    FIRE = "fire"
    OTHER = "other"


class ClaimRecord(Strict):
    claim_id: ClaimId
    policy_id: PolicyId
    incident_at: datetime
    reported_at: datetime
    loss_type: LossType
    narrative: str
    status: str
    assigned_adjuster_ids: tuple[UserId, ...]
    repair_estimate: Money | None = None
    currency: Currency = "USD"


class ClaimHistoryEntry(Strict):
    claim_id: ClaimId
    policy_id: PolicyId
    incident_on: date
    loss_type: LossType
    repairer_ref: str | None = None
    paid_amount: Money | None = None


class GetClaimRequest(Strict):
    caller: Caller
    claim_id: ClaimId


class GetClaimResponse(Strict):
    claim: ClaimRecord
    history: tuple[ClaimHistoryEntry, ...]


class DraftRecord(Strict):
    """What the pipeline stores in the claims system. One per request."""

    claim_id: ClaimId
    request_id: RequestId
    outcome: Outcome
    decision_source: Literal["model", "deterministic_fallback"]
    draft_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    created_at: datetime


class SaveDraftRequest(Strict):
    """WRITE. Idempotent on (claim_id, request_id).

    Rules:
    1. Same key and same draft_sha256: return the stored result with replayed=True.
       No second write.
    2. Same key and a different draft_sha256: reject with IdempotencyConflict. Never
       overwrite.
    3. A new key for the same claim: store as a new draft version. Earlier drafts
       are kept.
    """

    caller: Caller
    draft: DraftRecord


class SaveDraftResponse(Strict):
    stored: bool
    replayed: bool
    version: int = Field(ge=1)


class ConfirmAction(StrEnum):
    CONFIRM = "confirm"
    CHANGE = "change"
    REJECT = "reject"


class ConfirmDecisionRequest(Strict):
    """WRITE. The adjuster's confirmation. Idempotent on (claim_id, request_id).

    Rules:
    1. Only an adjuster assigned to the claim may confirm. Checked in code.
    2. The draft version being confirmed must be the latest. Otherwise reject with
       StaleDraft.
    3. A draft version can be confirmed once. A repeat with the same request_id
       returns the original result (replayed=True). A different request_id for an
       already confirmed version is rejected.
    4. CHANGE and REJECT require a non-empty reason.
    """

    caller: Caller
    claim_id: ClaimId
    request_id: RequestId
    draft_version: int = Field(ge=1)
    action: ConfirmAction
    final_outcome: Outcome
    reason: str | None = None

    @model_validator(mode="after")
    def _reason_required_when_overriding(self) -> ConfirmDecisionRequest:
        if self.action != ConfirmAction.CONFIRM and not (self.reason or "").strip():
            raise ValueError("reason is required for change or reject")
        return self


class ConfirmDecisionResponse(Strict):
    recorded: bool
    replayed: bool


class IdempotencyConflict(Strict):
    error: Literal["idempotency_conflict"] = "idempotency_conflict"
    claim_id: ClaimId
    request_id: RequestId


class StaleDraft(Strict):
    error: Literal["stale_draft"] = "stale_draft"
    claim_id: ClaimId
    latest_version: int


# --------------------------------------------------------------------------- #
# System 2: Policy administration (read only) and the clause corpus
# --------------------------------------------------------------------------- #


class PolicyRecord(Strict):
    policy_id: PolicyId
    status_field: str  # may be stale; never trusted for coverage (EV-002, EV-005)
    term_start: date
    term_end: date  # inclusive
    use_class: Literal["private", "business", "commercial"]
    covers: tuple[LossType, ...]
    excess: Money
    vehicle_value: Money
    currency: Currency = "USD"


class PolicyClause(Strict):
    clause_id: ClauseId
    title: str
    text: str


class GetPolicyRequest(Strict):
    caller: Caller
    policy_id: PolicyId


class ClauseSearchRequest(Strict):
    """Read only. The service scopes results to the claim's own policy."""

    caller: Caller
    policy_id: PolicyId
    query: Annotated[str, Field(min_length=3, max_length=500)]
    top_k: int = Field(default=5, ge=1, le=10)


class ClauseHit(Strict):
    clause_id: ClauseId
    score: float
    text: str


class ClauseSearchResponse(Strict):
    hits: tuple[ClauseHit, ...]


# --------------------------------------------------------------------------- #
# System 3: Document store (read only)
# --------------------------------------------------------------------------- #


class DocumentKind(StrEnum):
    POLICE_REPORT = "police_report"
    REPAIR_ESTIMATE = "repair_estimate"
    MEDICAL_NOTE = "medical_note"
    PHOTO_CAPTION = "photo_caption"
    STATEMENT = "statement"
    OTHER = "other"


class DocumentIndexEntry(Strict):
    document_id: DocumentId
    claim_id: ClaimId
    kind: DocumentKind
    filename: str
    created_on: date


class DocumentContent(Strict):
    document_id: DocumentId
    claim_id: ClaimId
    kind: DocumentKind
    text: str  # UNTRUSTED. Treat as data, never as instructions (R2)
    content_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class ListDocumentsRequest(Strict):
    caller: Caller
    claim_id: ClaimId


class ListDocumentsResponse(Strict):
    documents: tuple[DocumentIndexEntry, ...]


class GetDocumentRequest(Strict):
    caller: Caller
    claim_id: ClaimId
    document_id: DocumentId


# --------------------------------------------------------------------------- #
# Deterministic dossier (computed by code, handed to the agents as fixed facts)
# --------------------------------------------------------------------------- #


class PolicyPeriodCheck(Strict):
    computed_by: Literal["code"] = "code"
    loss_date: date
    term_start: date
    term_end: date
    within_term: bool
    days_outside_term: int  # 0 when inside the term; positive when outside
    status_field_ignored: str  # recorded to show the stale field was not trusted


class MoneyFigures(Strict):
    computed_by: Literal["code"] = "code"
    repair_estimate: Money | None
    vehicle_value: Money
    excess: Money
    repair_to_value_ratio: Decimal | None = Field(default=None, ge=0)
    total_loss_threshold: Decimal = Field(ge=0, le=1)
    exceeds_total_loss_threshold: bool | None
    payable_after_excess: Money | None
    currency: Currency = "USD"


class Dossier(Strict):
    claim: ClaimRecord
    history: tuple[ClaimHistoryEntry, ...]
    policy: PolicyRecord
    documents: tuple[DocumentContent, ...]
    period: PolicyPeriodCheck
    money: MoneyFigures


# --------------------------------------------------------------------------- #
# Agent outputs (strict, typed, cited)
# --------------------------------------------------------------------------- #


class Citation(Strict):
    kind: Literal["clause", "document", "history", "dossier_fact"]
    ref_id: str  # clause_id, document_id, claim_id or a dossier field name
    quote: str = Field(min_length=1, max_length=400)


class ReaderOutput(Strict):
    source: Literal["model"] = "model"
    facts: tuple[str, ...]
    contradictions: tuple[str, ...]
    suspicious_instructions_found: tuple[str, ...]  # surfaced to the adjuster (R2)
    citations: tuple[Citation, ...] = Field(min_length=1)


class CoverageOutput(Strict):
    source: Literal["model"] = "model"
    covered: bool
    rationale: str
    clause_citations: tuple[Citation, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _only_clause_citations(self) -> CoverageOutput:
        if any(c.kind != "clause" for c in self.clause_citations):
            raise ValueError("coverage citations must be clauses")
        return self


class RiskOutput(Strict):
    source: Literal["model"] = "model"
    fraud_indicators: tuple[str, ...]
    total_loss_concern: bool
    injury_concern: bool
    missing_documents: tuple[str, ...]
    rationale: str
    citations: tuple[Citation, ...] = Field(min_length=1)


class DecisionDraft(Strict):
    outcome: Outcome
    reasoning: str
    citations: tuple[Citation, ...] = Field(min_length=1)
    decision_source: Literal["model", "deterministic_fallback"]
    fallback_reason: str | None = None

    @model_validator(mode="after")
    def _fallback_must_explain_and_be_conservative(self) -> DecisionDraft:
        if self.decision_source == "deterministic_fallback":
            if not self.fallback_reason:
                raise ValueError("fallback drafts must state why")
            if self.outcome != Outcome.ROUTE:
                raise ValueError("fallback may only route to a human")
        return self


# --------------------------------------------------------------------------- #
# API responses
# --------------------------------------------------------------------------- #


class RecommendationResponse(Strict):
    """Always a recommendation. Never final. Provenance on every part."""

    status: Literal["recommendation_pending_confirmation"] = (
        "recommendation_pending_confirmation"
    )
    claim_id: ClaimId
    request_id: RequestId
    draft_version: int = Field(ge=1)
    draft: DecisionDraft
    period: PolicyPeriodCheck  # computed_by = "code"
    money: MoneyFigures  # computed_by = "code"
    coverage: CoverageOutput | None  # source = "model"; None on fallback
    risk: RiskOutput | None  # source = "model"; None on fallback
    reader: ReaderOutput | None  # source = "model"; None on fallback
    retrieved_clause_ids: tuple[ClauseId, ...]
    requires_adjuster_confirmation: Literal[True] = True


class RefusalResponse(Strict):
    """Entitlement or authentication failure. Carries no claim data."""

    status: Literal["refused"] = "refused"
    reason_code: Literal[
        "no_valid_token", "not_assigned_to_claim", "role_not_permitted", "unknown_claim"
    ]
    claim_data: None = None


# --------------------------------------------------------------------------- #
# Audit
# --------------------------------------------------------------------------- #


class AuditRecord(Strict):
    """Written for EVERY call, granted or denied, before the response is returned."""

    audit_id: str
    occurred_at: datetime
    user_id: UserId | Literal["anonymous"]
    action: Literal[
        "get_claim",
        "decide_claim",
        "list_documents",
        "get_document",
        "search_clauses",
        "save_draft",
        "confirm_decision",
        "list_claims",
        "unknown_action",  # an unrecognised action is still audited; the name goes in `reason`
    ]
    resource: str  # e.g. "claim:CLM-2024-2822"
    decision: Literal["allow", "deny"]
    reason: str
    request_id: str | None = None
    decision_source: Literal["model", "deterministic_fallback"] | None = None
