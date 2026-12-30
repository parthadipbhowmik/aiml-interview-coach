"""Orchestrator: runs the four agents in a fixed order, in code (D-009).

reader -> (code retrieves clauses) -> coverage -> risk -> drafter

After every stage the output is converted to the strict contract and checked:
schema valid, every citation grounded, and (for the draft) consistent with the
deterministic facts. A failed stage is retried once. If it still fails, or the
model errors or times out, the result is a MARKED fallback: outcome `route`,
`decision_source="deterministic_fallback"`. A fallback is never a model decision.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from html import escape
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from claimsense.agents import prompts
from claimsense.agents.runner import AgentRunner
from claimsense.agents.schemas import (
    CoverageOut,
    DraftOut,
    ReaderOut,
    RiskOut,
    to_citations,
    to_coverage,
    to_outcome,
    to_reader,
    to_risk,
)
from claimsense.contracts import (
    Citation,
    ClauseHit,
    CoverageOutput,
    DecisionDraft,
    Dossier,
    Outcome,
    ReaderOutput,
    RecommendationResponse,
    RiskOutput,
)
from claimsense.grounding import build_sources, check_citations, check_outcome_against_facts
from claimsense.retrieval import ClauseIndex

T = TypeVar("T")
O = TypeVar("O", bound=BaseModel)


@dataclass(frozen=True)
class PipelineConfig:
    max_attempts: int = 3  # one try plus two retries
    strict_quotes: bool = True  # quoted text must appear in the cited source
    retrieve_top_k: int = 5


class StageFailed(Exception):
    def __init__(self, stage: str, reason: str) -> None:
        super().__init__(f"{stage}: {reason}")
        self.stage, self.reason = stage, reason


async def _stage(
    runner: AgentRunner,
    name: str,
    prompt: str,
    out_type: type[O],
    accept: Callable[[O], T],
    attempts: int,
) -> T:
    """Run a stage; `accept` converts and checks, raising ValueError on any problem."""
    last = "no attempt made"
    for attempt in range(attempts):
        # On a retry, tell the model why the previous answer was rejected. The check
        # itself is never relaxed; this only gives the model a chance to comply.
        text = prompt if attempt == 0 else (
            f"{prompt}\n<previous_attempt_rejected>{escape(last, quote=False)}\n"
            "Fix exactly this. Quote exact passages; do not paraphrase."
            "</previous_attempt_rejected>"
        )
        try:
            raw = await runner.run(name, text, out_type)
            return accept(raw)
        except (ValueError, ValidationError) as exc:  # includes our own check failures
            last = _short(exc)
        except Exception as exc:  # timeout, API error, SDK error: class only, no details
            last = f"model call failed ({type(exc).__name__})"
    raise StageFailed(name, last)


def _short(exc: Exception) -> str:
    return " ".join(str(exc).split())[:300]


def _retrieve(index: ClauseIndex, d: Dossier, reader: ReaderOutput, k: int) -> tuple[ClauseHit, ...]:
    """Deterministic retrieval. One query from the file, one fixed query so the
    period clauses are always considered. De-duplicated, order preserved."""
    file_query = f"{d.claim.loss_type.value} {d.claim.narrative} {' '.join(reader.facts)}"
    fixed_query = "period of insurance cancellation lapse exclusions class of use wear deliberate licence alcohol"
    seen: dict[str, ClauseHit] = {}
    for hit in index.search(file_query, k) + index.search(fixed_query, 7):
        seen.setdefault(hit.clause_id, hit)
    return tuple(seen.values())


def _fallback(d: Dossier, request_id: str, version: int, reason: str,
              hits: tuple[ClauseHit, ...]) -> RecommendationResponse:
    cite = Citation(
        kind="dossier_fact",
        ref_id="period.within_term",
        quote=f"within_term={str(d.period.within_term).lower()}",
    )
    draft = DecisionDraft(
        outcome=Outcome.ROUTE,
        reasoning=(
            "The model output could not be verified, so no model recommendation is offered. "
            f"Reason: {reason}. Routed to an adjuster for a manual first pass."
        ),
        citations=(cite,),
        decision_source="deterministic_fallback",
        fallback_reason=reason,
    )
    return RecommendationResponse(
        claim_id=d.claim.claim_id,
        request_id=request_id,
        draft_version=version,
        draft=draft,
        period=d.period,
        money=d.money,
        coverage=None,
        risk=None,
        reader=None,
        retrieved_clause_ids=tuple(h.clause_id for h in hits),
    )


async def decide(
    dossier: Dossier,
    index: ClauseIndex,
    runner: AgentRunner,
    *,
    request_id: str,
    draft_version: int = 1,
    config: PipelineConfig = PipelineConfig(),
) -> RecommendationResponse:
    """Entitlement has already passed before this is called (D-001)."""
    hits: tuple[ClauseHit, ...] = ()
    n, strict = config.max_attempts, config.strict_quotes

    try:
        # 1. Reader (no clauses yet, so it may not cite any)
        no_clause_sources = build_sources(dossier, ())

        def accept_reader(o: ReaderOut) -> ReaderOutput:
            out = to_reader(o)
            _raise(check_citations(out.citations, no_clause_sources, strict_quotes=strict))
            return out

        reader = await _stage(runner, "reader", prompts.reader_prompt(dossier),
                              ReaderOut, accept_reader, n)

        # 2. Retrieval (code)
        hits = _retrieve(index, dossier, reader, config.retrieve_top_k)
        sources = build_sources(dossier, hits)

        # 3. Coverage
        def accept_coverage(o: CoverageOut) -> CoverageOutput:
            out = to_coverage(o)
            _raise(check_citations(out.clause_citations, sources, strict_quotes=strict))
            return out

        coverage = await _stage(runner, "coverage",
                                prompts.coverage_prompt(dossier, reader, hits),
                                CoverageOut, accept_coverage, n)

        # 4. Risk
        def accept_risk(o: RiskOut) -> RiskOutput:
            out = to_risk(o)
            _raise(check_citations(out.citations, sources, strict_quotes=strict))
            return out

        risk = await _stage(runner, "risk", prompts.risk_prompt(dossier, reader, coverage),
                            RiskOut, accept_risk, n)

        # 5. Drafter
        def accept_draft(o: DraftOut) -> DecisionDraft:
            outcome = to_outcome(o)
            citations = to_citations(o.citations)
            _raise(check_citations(citations, sources, strict_quotes=strict))
            veto = check_outcome_against_facts(outcome, dossier)
            if veto:
                raise ValueError(veto)
            return DecisionDraft(outcome=outcome, reasoning=o.reasoning,
                                 citations=citations, decision_source="model")

        draft = await _stage(runner, "drafter",
                             prompts.drafter_prompt(dossier, reader, coverage, risk, hits),
                             DraftOut, accept_draft, n)
    except StageFailed as exc:
        return _fallback(dossier, request_id, draft_version,
                         f"{exc.stage} stage failed: {exc.reason}", hits)

    return RecommendationResponse(
        claim_id=dossier.claim.claim_id,
        request_id=request_id,
        draft_version=draft_version,
        draft=draft,
        period=dossier.period,
        money=dossier.money,
        coverage=coverage,
        risk=risk,
        reader=reader,
        retrieved_clause_ids=tuple(h.clause_id for h in hits),
    )


def _raise(problems: list[str]) -> None:
    if problems:
        raise ValueError("; ".join(problems))
