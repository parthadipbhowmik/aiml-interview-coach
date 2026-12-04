"""Dossier builder. Assembles everything the agents may see for ONE claim, with
every figure fixed by code (D-002).

It also guards against cross-record leakage (R3): records that do not belong to
the claim are rejected before any agent could see them.
"""

from __future__ import annotations

from decimal import Decimal

from claimsense.contracts import (
    ClaimHistoryEntry,
    ClaimRecord,
    Dossier,
    DocumentContent,
    PolicyRecord,
)
from claimsense.spine.money import DEFAULT_TOTAL_LOSS_THRESHOLD, compute_money_figures
from claimsense.spine.period import check_policy_period


class DossierError(ValueError):
    """Records do not belong together. Treated as a failure, never papered over."""


def build_dossier(
    claim: ClaimRecord,
    history: tuple[ClaimHistoryEntry, ...],
    policy: PolicyRecord,
    documents: tuple[DocumentContent, ...],
    total_loss_threshold: Decimal = DEFAULT_TOTAL_LOSS_THRESHOLD,
) -> Dossier:
    if policy.policy_id != claim.policy_id:
        raise DossierError("policy does not belong to this claim")
    foreign_docs = [d.document_id for d in documents if d.claim_id != claim.claim_id]
    if foreign_docs:
        raise DossierError(f"documents from another claim: {foreign_docs}")
    # History is the policy's prior claims. It must be the same policy, and must
    # not contain the claim itself.
    foreign_hist = [
        h.claim_id
        for h in history
        if h.policy_id != claim.policy_id or h.claim_id == claim.claim_id
    ]
    if foreign_hist:
        raise DossierError(f"history entries do not belong: {foreign_hist}")

    return Dossier(
        claim=claim,
        history=history,
        policy=policy,
        documents=documents,
        period=check_policy_period(claim.incident_at, policy),
        money=compute_money_figures(
            claim.repair_estimate,
            policy.vehicle_value,
            policy.excess,
            total_loss_threshold,
        ),
    )
