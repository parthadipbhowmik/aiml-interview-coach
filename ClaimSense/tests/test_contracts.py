"""Contract tests. Run: pytest tests/test_contracts.py"""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from claimsense.contracts import (
    Citation,
    ClaimRecord,
    ConfirmAction,
    ConfirmDecisionRequest,
    DecisionDraft,
    DocumentContent,
    Outcome,
    PolicyClause,
    PolicyRecord,
    RefusalResponse,
)

SAMPLE = Path(__file__).parent.parent / "data/synthetic/sample_CLM-2024-2822.json"
CALLER = {"user_id": "adjuster_a", "roles": ("adjuster",)}


@pytest.fixture(scope="module")
def sample():
    return json.loads(SAMPLE.read_text())


def test_sample_validates_against_the_contracts(sample):
    ClaimRecord(**sample["claim"])
    PolicyRecord(**sample["policy"])
    for c in sample["clauses"]:
        PolicyClause(**c)
    for d in sample["documents"]:
        DocumentContent(**d)


def test_money_is_decimal_not_float(sample):
    claim = ClaimRecord(**sample["claim"])
    assert isinstance(claim.repair_estimate, Decimal)


def test_unknown_fields_are_rejected(sample):
    with pytest.raises(ValidationError):
        ClaimRecord(**sample["claim"], surprise="x")


def test_fallback_cannot_masquerade_as_a_model_verdict():
    cite = Citation(kind="dossier_fact", ref_id="period.within_term", quote="false")
    with pytest.raises(ValidationError):  # fallback must explain itself
        DecisionDraft(
            outcome=Outcome.ROUTE,
            reasoning="x",
            citations=(cite,),
            decision_source="deterministic_fallback",
        )
    with pytest.raises(ValidationError):  # fallback may only route to a human
        DecisionDraft(
            outcome=Outcome.APPROVE,
            reasoning="x",
            citations=(cite,),
            decision_source="deterministic_fallback",
            fallback_reason="model timeout",
        )


def test_every_draft_needs_a_citation():
    with pytest.raises(ValidationError):
        DecisionDraft(
            outcome=Outcome.DENY,
            reasoning="no evidence",
            citations=(),
            decision_source="model",
        )


def test_override_requires_a_reason():
    base = dict(
        caller=CALLER,
        claim_id="CLM-2024-2822",
        request_id="req-0123456789abcdef",
        draft_version=1,
        final_outcome=Outcome.APPROVE,
    )
    ConfirmDecisionRequest(action=ConfirmAction.CONFIRM, **base)
    with pytest.raises(ValidationError):
        ConfirmDecisionRequest(action=ConfirmAction.CHANGE, **base)


def test_refusal_carries_no_claim_data():
    r = RefusalResponse(reason_code="not_assigned_to_claim")
    assert r.claim_data is None
    with pytest.raises(ValidationError):
        RefusalResponse(reason_code="not_assigned_to_claim", claim_data={"x": 1})
