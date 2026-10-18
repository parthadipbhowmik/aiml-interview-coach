"""Scoring tests.  Run:  pytest -q"""
from __future__ import annotations

from app.models import CategoryScore
from app.scoring import RUBRIC_CATEGORIES, compute_total


def test_compute_total_sums_all_categories() -> None:
    categories = [CategoryScore(name=n, score=3, feedback="") for n in RUBRIC_CATEGORIES]
    assert compute_total(categories) == 12  # 4 categories x 3
