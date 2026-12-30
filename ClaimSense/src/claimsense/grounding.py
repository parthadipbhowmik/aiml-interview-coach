"""Grounding: mechanical enforcement of "every judgment is cited" (R5, D-009).

An agent output is accepted only if every citation points at something that
exists for THIS claim and, for clauses and documents, the quoted text really
appears in the source. Anything else is rejected, retried once, then falls back.

Also holds the fact-consistency guard: a model cannot approve a claim that the
deterministic facts say cannot be approved. It can only be rejected, never
silently corrected, so the failure stays visible.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from claimsense.contracts import Citation, ClauseHit, Dossier, Outcome

# Dossier fields an agent may cite as facts. Values are fixed by code.
DOSSIER_FACTS = frozenset(
    {
        "history.near_identical_repairer_claims",
        "period.within_term",
        "period.days_outside_term",
        "period.loss_date",
        "period.term_start",
        "period.term_end",
        "money.repair_estimate",
        "money.vehicle_value",
        "money.excess",
        "money.repair_to_value_ratio",
        "money.exceeds_total_loss_threshold",
        "money.payable_after_excess",
        "claim.narrative",
        "claim.incident_at",
        "policy.use_class",
        "policy.covers",
        "claim.loss_type",
    }
)


_WORDS = re.compile(r"[a-z0-9]+")


def normalise(text: str) -> str:
    """Compare on words only: case, punctuation and spacing are not evidence, but the
    words must still appear contiguously and in the same order. A paraphrase fails."""
    return " ".join(_WORDS.findall(text.lower()))


@dataclass(frozen=True)
class Sources:
    clause_text: dict[str, str]
    document_text: dict[str, str]
    history_claim_ids: frozenset[str]
    narrative: str


def build_sources(dossier: Dossier, hits: Iterable[ClauseHit]) -> Sources:
    return Sources(
        clause_text={h.clause_id: h.text for h in hits},
        document_text={d.document_id: d.text for d in dossier.documents},
        history_claim_ids=frozenset(h.claim_id for h in dossier.history),
        narrative=dossier.claim.narrative,
    )


def check_citations(
    citations: Iterable[Citation], sources: Sources, *, strict_quotes: bool = True
) -> list[str]:
    """Return a list of problems. Empty means every citation is grounded."""
    problems: list[str] = []
    for c in citations:
        if c.kind == "clause":
            text = sources.clause_text.get(c.ref_id)
            if text is None:
                problems.append(f"clause {c.ref_id} was not retrieved")
                continue
        elif c.kind == "document":
            text = sources.document_text.get(c.ref_id)
            if text is None:
                problems.append(f"document {c.ref_id} is not in this claim's file")
                continue
        elif c.kind == "history":
            if c.ref_id not in sources.history_claim_ids:
                problems.append(f"history entry {c.ref_id} is not in this claim's history")
            continue
        else:  # dossier_fact
            if c.ref_id not in DOSSIER_FACTS:
                problems.append(f"unknown dossier fact {c.ref_id}")
                continue
            text = sources.narrative if c.ref_id == "claim.narrative" else None
            if text is None:
                continue
        if strict_quotes and normalise(c.quote) not in normalise(text):
            problems.append(f"quote for {c.ref_id} does not appear in the source")
    return problems


def check_outcome_against_facts(outcome: Outcome, dossier: Dossier) -> str | None:
    """Reject outcomes the deterministic facts rule out. Returns a problem or None.

    This is not a rule table deciding the claim. It only vetoes impossible
    approvals so that a model cannot be talked into one.
    """
    if outcome == Outcome.APPROVE and not dossier.period.within_term:
        return "approve is not possible: the loss is outside the policy term (computed by code)"
    if outcome == Outcome.APPROVE and dossier.money.exceeds_total_loss_threshold:
        return "approve is not possible: repair cost meets the total-loss threshold (computed by code)"
    return None
