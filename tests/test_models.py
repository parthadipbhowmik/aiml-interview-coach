"""Tests for the /progress response models."""
from __future__ import annotations

from app.models import CategoryAverage, ProgressResponse


def test_progress_response_empty_case() -> None:
    resp = ProgressResponse(
        rounds_practised=0,
        average_total=None,
        max=20,
        weakest_category=None,
        category_averages=[],
        focus_next=None,
    )
    assert resp.model_dump() == {
        "rounds_practised": 0,
        "average_total": None,
        "max": 20,
        "weakest_category": None,
        "category_averages": [],
        "focus_next": None,
    }


def test_progress_response_full_example() -> None:
    resp = ProgressResponse(
        rounds_practised=2,
        average_total=13.5,
        max=20,
        weakest_category="Metrics & evaluation",
        category_averages=[CategoryAverage(name="Metrics & evaluation", average=2.5)],
        focus_next="Work on metrics.",
    )
    assert resp.category_averages[0].average == 2.5
    assert resp.weakest_category == "Metrics & evaluation"
