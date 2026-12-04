"""Policy-period check. Deterministic. Never delegated to a model (D-002)."""

from __future__ import annotations

from datetime import datetime

from claimsense.contracts import PolicyPeriodCheck, PolicyRecord


def check_policy_period(loss_at: datetime, policy: PolicyRecord) -> PolicyPeriodCheck:
    """Is the loss date inside the term? Both term dates are inclusive.

    The policy's `status_field` is recorded but never used: it can be stale
    (EV-002, EV-005). Only the dates decide.
    """
    loss_date = loss_at.date()
    if loss_date < policy.term_start:
        outside = (policy.term_start - loss_date).days
    elif loss_date > policy.term_end:
        outside = (loss_date - policy.term_end).days
    else:
        outside = 0
    return PolicyPeriodCheck(
        loss_date=loss_date,
        term_start=policy.term_start,
        term_end=policy.term_end,
        within_term=outside == 0,
        days_outside_term=outside,
        status_field_ignored=policy.status_field,
    )
