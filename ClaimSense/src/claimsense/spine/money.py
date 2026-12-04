"""Monetary calculations. Decimal only, never float. Never done by a model (D-002)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from claimsense.contracts import MoneyFigures

CENT = Decimal("0.01")
RATIO_PLACES = Decimal("0.0001")
DEFAULT_TOTAL_LOSS_THRESHOLD = Decimal("0.75")  # repair >= 75% of value (course slide)


class MoneyError(ValueError):
    pass


def compute_money_figures(
    repair_estimate: Decimal | None,
    vehicle_value: Decimal,
    excess: Decimal,
    total_loss_threshold: Decimal = DEFAULT_TOTAL_LOSS_THRESHOLD,
) -> MoneyFigures:
    """Fix every figure the agents are allowed to cite.

    - ratio = estimate / value, rounded half-up to 4 places for display only.
    - total-loss test uses the exact values, not the rounded ratio, and is
      inclusive: estimate >= threshold * value.
    - If the total-loss test is met, no repair payout is computed
      (payable_after_excess is None): the claim is not a repair settlement.
    - Otherwise payable = max(estimate - excess, 0) rounded half-up to the cent.
    """
    for name, value in (("vehicle_value", vehicle_value), ("excess", excess)):
        if isinstance(value, float):
            raise MoneyError(f"{name} must be Decimal, not float")
    if vehicle_value <= 0:
        raise MoneyError("vehicle_value must be positive")
    if not (Decimal(0) <= total_loss_threshold <= Decimal(1)):
        raise MoneyError("total_loss_threshold must be between 0 and 1")

    if repair_estimate is None:
        return MoneyFigures(
            repair_estimate=None,
            vehicle_value=vehicle_value,
            excess=excess,
            repair_to_value_ratio=None,
            total_loss_threshold=total_loss_threshold,
            exceeds_total_loss_threshold=None,
            payable_after_excess=None,
        )
    if isinstance(repair_estimate, float):
        raise MoneyError("repair_estimate must be Decimal, not float")

    exceeds = repair_estimate >= total_loss_threshold * vehicle_value
    ratio = (repair_estimate / vehicle_value).quantize(RATIO_PLACES, ROUND_HALF_UP)
    payable = (
        None
        if exceeds
        else max(repair_estimate - excess, Decimal(0)).quantize(CENT, ROUND_HALF_UP)
    )
    return MoneyFigures(
        repair_estimate=repair_estimate,
        vehicle_value=vehicle_value,
        excess=excess,
        repair_to_value_ratio=ratio,
        total_loss_threshold=total_loss_threshold,
        exceeds_total_loss_threshold=exceeds,
        payable_after_excess=payable,
    )
