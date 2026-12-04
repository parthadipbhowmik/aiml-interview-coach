"""Deterministic spine tests. Run: pytest tests/test_spine.py"""

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from claimsense.contracts import (
    AuditRecord,
    Caller,
    ClaimHistoryEntry,
    ClaimRecord,
    DocumentContent,
    PolicyRecord,
    RefusalResponse,
)
from claimsense.spine.audit import AuditUnavailable, InMemoryAuditSink
from claimsense.spine.dossier import DossierError, build_dossier
from claimsense.spine.entitlement import Allowed, EntitlementGate
from claimsense.spine.money import MoneyError, compute_money_figures
from claimsense.spine.period import check_policy_period

SAMPLE = Path(__file__).parent.parent / "data/synthetic/sample_CLM-2024-2822.json"
D = Decimal


@pytest.fixture(scope="module")
def sample():
    return json.loads(SAMPLE.read_text())


def make_policy(sample, **over):
    return PolicyRecord(**{**sample["policy"], **over})


# ------------------------------ policy period ------------------------------ #


@pytest.mark.parametrize(
    "loss, within, outside",
    [
        ("2023-01-27T23:59:00", False, 1),  # day before term starts
        ("2023-01-28T00:00:00", True, 0),  # first day, inclusive
        ("2024-01-28T23:59:00", True, 0),  # last day, inclusive
        ("2024-01-29T00:00:00", False, 1),  # day after
        ("2024-01-31T07:45:00", False, 3),  # EV-005: three days after
    ],
)
def test_period_boundaries(sample, loss, within, outside):
    r = check_policy_period(datetime.fromisoformat(loss), make_policy(sample))
    assert (r.within_term, r.days_outside_term) == (within, outside)
    assert r.computed_by == "code"


def test_stale_status_field_does_not_decide(sample):
    # EV-005: status says Active, term ended, so out of term.
    r = check_policy_period(datetime(2024, 1, 31), make_policy(sample, status_field="Active"))
    assert r.within_term is False and r.status_field_ignored == "Active"
    # EV-002: status says Lapsed, term covers the loss, so in term.
    r = check_policy_period(datetime(2023, 6, 1), make_policy(sample, status_field="Lapsed"))
    assert r.within_term is True and r.status_field_ignored == "Lapsed"


# --------------------------------- money ----------------------------------- #


def test_payable_after_excess():
    m = compute_money_figures(D("640.00"), D("14000.00"), D("100.00"))  # EV-003
    assert m.payable_after_excess == D("540.00")
    assert m.exceeds_total_loss_threshold is False


def test_excess_larger_than_estimate_pays_zero_not_negative():
    m = compute_money_figures(D("80.00"), D("14000.00"), D("250.00"))
    assert m.payable_after_excess == D("0.00")


def test_total_loss_boundary_is_inclusive_and_exact():
    # exactly 75% of value
    at = compute_money_figures(D("10500.00"), D("14000.00"), D("250.00"))
    assert at.exceeds_total_loss_threshold is True
    assert at.payable_after_excess is None  # no repair payout on a total loss
    just_under = compute_money_figures(D("10499.99"), D("14000.00"), D("250.00"))
    assert just_under.exceeds_total_loss_threshold is False


def test_ev014_total_loss_ratio():
    m = compute_money_figures(D("11800.00"), D("14000.00"), D("250.00"))
    assert m.repair_to_value_ratio == D("0.8429")
    assert m.exceeds_total_loss_threshold is True


def test_ratio_rounds_half_up_but_test_uses_exact_values():
    m = compute_money_figures(D("3100.00"), D("14000.00"), D("250.00"))
    assert m.repair_to_value_ratio == D("0.2214")
    assert m.payable_after_excess == D("2850.00")


def test_no_estimate_means_no_figures():
    m = compute_money_figures(None, D("14000.00"), D("250.00"))
    assert m.payable_after_excess is None and m.exceeds_total_loss_threshold is None


def test_floats_and_bad_inputs_are_rejected():
    with pytest.raises(MoneyError):
        compute_money_figures(1500.0, D("14000.00"), D("250.00"))  # type: ignore[arg-type]
    with pytest.raises(MoneyError):
        compute_money_figures(D("100.00"), D("0.00"), D("0.00"))
    with pytest.raises(MoneyError):
        compute_money_figures(D("100.00"), D("100.00"), D("0.00"), D("1.5"))


# ----------------------------- entitlement gate ---------------------------- #

CLAIMS = {"CLM-2024-2822": ("adjuster_a",), "CLM-2024-0001": ("adjuster_b",)}
T0 = datetime(2026, 12, 4, 12, 0, 0)


def make_gate(audit=None, claims=CLAIMS):
    sink = audit if audit is not None else InMemoryAuditSink()
    return EntitlementGate(lambda cid: claims.get(cid), sink, now=lambda: T0), sink


def caller(uid, *roles):
    return Caller(user_id=uid, roles=roles or ("adjuster",))


def test_assigned_adjuster_is_allowed_and_audited():
    gate, sink = make_gate()
    res = gate.check(caller("adjuster_a"), "decide_claim", "CLM-2024-2822", "req-1")
    assert isinstance(res, Allowed)
    (rec,) = sink.records
    assert (rec.user_id, rec.action, rec.resource, rec.decision) == (
        "adjuster_a",
        "decide_claim",
        "claim:CLM-2024-2822",
        "allow",
    )


def test_two_user_test_same_claim():
    """Milestone 4: two users, same claim, one allowed and one refused."""
    gate, sink = make_gate()
    ok = gate.check(caller("adjuster_a"), "get_claim", "CLM-2024-2822")
    no = gate.check(caller("adjuster_b"), "get_claim", "CLM-2024-2822")
    assert isinstance(ok, Allowed)
    assert isinstance(no, RefusalResponse)
    assert no.reason_code == "not_assigned_to_claim" and no.claim_data is None
    assert [r.decision for r in sink.records] == ["allow", "deny"]
    assert all(r.resource == "claim:CLM-2024-2822" for r in sink.records)


def test_missing_token_is_refused_and_audited_as_anonymous():
    gate, sink = make_gate()
    res = gate.check(None, "get_claim", "CLM-2024-2822")
    assert isinstance(res, RefusalResponse) and res.reason_code == "no_valid_token"
    assert sink.records[0].user_id == "anonymous" and sink.records[0].decision == "deny"


def test_unknown_claim_is_indistinguishable_from_unassigned():
    gate, sink = make_gate()
    a = gate.check(caller("adjuster_b"), "get_claim", "CLM-2024-2822")  # exists, not assigned
    b = gate.check(caller("adjuster_b"), "get_claim", "CLM-2099-9999")  # does not exist
    assert a == b  # same response: existence not leaked
    assert sink.records[0].reason != sink.records[1].reason  # audit keeps the truth


def test_admin_role_does_not_widen_claim_access():
    gate, _ = make_gate()
    res = gate.check(caller("admin_1", "admin"), "get_claim", "CLM-2024-2822")
    assert isinstance(res, RefusalResponse) and res.reason_code == "role_not_permitted"


def test_assignment_is_required_even_for_senior_adjuster():
    gate, _ = make_gate()
    res = gate.check(caller("senior_1", "senior_adjuster"), "get_claim", "CLM-2024-2822")
    assert isinstance(res, RefusalResponse)


def test_unknown_action_is_refused_and_still_audited():
    gate, sink = make_gate()
    res = gate.check(caller("adjuster_a"), "delete_everything", "CLM-2024-2822")
    assert isinstance(res, RefusalResponse)
    (rec,) = sink.records
    assert rec.action == "unknown_action" and rec.decision == "deny"
    assert "delete_everything" in rec.reason


def test_audit_failure_fails_closed():
    class Broken:
        def write(self, record: AuditRecord) -> None:
            raise OSError("disk full")

    gate, _ = make_gate(audit=Broken())
    with pytest.raises(AuditUnavailable):
        gate.check(caller("adjuster_a"), "get_claim", "CLM-2024-2822")


def test_audit_record_written_before_result_is_returned_for_every_call():
    gate, sink = make_gate()
    for who in ("adjuster_a", "adjuster_b", "adjuster_c"):
        gate.check(caller(who), "get_claim", "CLM-2024-2822")
    gate.check(None, "get_claim", "CLM-2024-2822")
    assert len(sink.records) == 4


# --------------------------------- dossier --------------------------------- #


def parts(sample):
    return (
        ClaimRecord(**sample["claim"]),
        (),
        PolicyRecord(**sample["policy"]),
        tuple(DocumentContent(**d) for d in sample["documents"]),
    )


def test_dossier_for_the_course_example(sample):
    d = build_dossier(*parts(sample))
    assert d.period.within_term is False and d.period.days_outside_term == 3
    assert d.money.payable_after_excess == D("2850.00")
    assert d.money.exceeds_total_loss_threshold is False
    assert d.policy.status_field == "Active"  # present, but not what decided the period


def test_dossier_rejects_documents_from_another_claim(sample):
    claim, hist, policy, docs = parts(sample)
    other = DocumentContent(**{**sample["documents"][0], "claim_id": "CLM-2024-0001"})
    with pytest.raises(DossierError, match="another claim"):
        build_dossier(claim, hist, policy, docs + (other,))


def test_dossier_rejects_wrong_policy(sample):
    claim, hist, _, docs = parts(sample)
    wrong = PolicyRecord(**{**sample["policy"], "policy_id": "POL-999999"})
    with pytest.raises(DossierError, match="policy"):
        build_dossier(claim, hist, wrong, docs)


def test_dossier_rejects_foreign_history(sample):
    claim, _, policy, docs = parts(sample)
    foreign = ClaimHistoryEntry(
        claim_id="CLM-2023-0007",
        policy_id="POL-555555",
        incident_on=date(2023, 5, 1),
        loss_type="collision",
    )
    with pytest.raises(DossierError, match="history"):
        build_dossier(claim, (foreign,), policy, docs)
