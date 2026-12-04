"""Model-facing output schemas.

These are deliberately plain: lists (not tuples), no min-length constraints, no
`source` field. Strict structured output does not support those, and the model
must never be the one to claim `source="model"`. Real validation happens in code
by converting to the strict contracts in claimsense.contracts, where any failure
triggers a retry and then the marked fallback.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from claimsense.contracts import (
    Citation,
    CoverageOutput,
    Outcome,
    ReaderOutput,
    RiskOutput,
)


class CitationOut(BaseModel):
    kind: Literal["clause", "document", "history", "dossier_fact"]
    ref_id: str
    quote: str


class ReaderOut(BaseModel):
    facts: list[str]
    contradictions: list[str]
    suspicious_instructions_found: list[str]
    citations: list[CitationOut]


class CoverageOut(BaseModel):
    covered: bool
    rationale: str
    clause_citations: list[CitationOut]


class RiskOut(BaseModel):
    fraud_indicators: list[str]
    total_loss_concern: bool
    injury_concern: bool
    missing_documents: list[str]
    rationale: str
    citations: list[CitationOut]


class DraftOut(BaseModel):
    outcome: Literal["approve", "deny", "flag", "route"]
    reasoning: str
    citations: list[CitationOut]


def to_citations(items: list[CitationOut]) -> tuple[Citation, ...]:
    return tuple(Citation(kind=c.kind, ref_id=c.ref_id, quote=c.quote) for c in items)


def to_reader(o: ReaderOut) -> ReaderOutput:
    return ReaderOutput(
        facts=tuple(o.facts),
        contradictions=tuple(o.contradictions),
        suspicious_instructions_found=tuple(o.suspicious_instructions_found),
        citations=to_citations(o.citations),
    )


def to_coverage(o: CoverageOut) -> CoverageOutput:
    return CoverageOutput(
        covered=o.covered,
        rationale=o.rationale,
        clause_citations=to_citations(o.clause_citations),
    )


def to_risk(o: RiskOut) -> RiskOutput:
    return RiskOutput(
        fraud_indicators=tuple(o.fraud_indicators),
        total_loss_concern=o.total_loss_concern,
        injury_concern=o.injury_concern,
        missing_documents=tuple(o.missing_documents),
        rationale=o.rationale,
        citations=to_citations(o.citations),
    )


def to_outcome(o: DraftOut) -> Outcome:
    return Outcome(o.outcome)
