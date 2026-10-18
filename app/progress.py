"""Summarise saved results into a ProgressResponse.

Pure functions: no file access and no FastAPI, so they are easy to test.
"""
from __future__ import annotations

from .models import CategoryAverage, ProgressResponse

DEFAULT_MAX_TOTAL = 20


def is_valid_result(entry: object) -> bool:
    """True if the entry has a numeric total and a list of categories."""
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("total"), (int, float))
        and isinstance(entry.get("categories"), list)
    )


def average_by_category(results: list[dict]) -> list[CategoryAverage]:
    """Mean score per category name, in the order names are first seen."""
    scores: dict[str, list[float]] = {}
    for result in results:
        for category in result["categories"]:
            if isinstance(category, dict) and isinstance(category.get("score"), (int, float)):
                scores.setdefault(str(category.get("name")), []).append(category["score"])
    return [
        CategoryAverage(name=name, average=round(sum(values) / len(values), 2))
        for name, values in scores.items()
    ]


def focus_sentence(results: list[dict], weakest: str) -> str:
    """One sentence on what to practise, from the weakest category's lowest-scoring feedback."""
    scored = [
        category
        for result in results
        for category in result["categories"]
        if isinstance(category, dict)
        and str(category.get("name")) == weakest
        and isinstance(category.get("score"), (int, float))
    ]
    # min() returns the first lowest, so the earliest result wins a tie.
    feedback = str(min(scored, key=lambda c: c["score"]).get("feedback", "")).strip()
    if not feedback:
        return f"Focus on {weakest} next."
    return f"Focus on {weakest}: {feedback}"


def summarise_progress(results: list[dict]) -> ProgressResponse:
    """Build the /progress summary; malformed entries are skipped."""
    valid = [r for r in results if is_valid_result(r)]
    if not valid:
        return ProgressResponse(
            rounds_practised=0,
            average_total=None,
            max=DEFAULT_MAX_TOTAL,
            weakest_category=None,
            category_averages=[],
            focus_next=None,
        )

    averages = average_by_category(valid)
    # min() returns the first lowest, so ties go to the first category seen.
    weakest = min(averages, key=lambda c: c.average).name if averages else None
    max_total = max(
        (r["max"] for r in valid if isinstance(r.get("max"), int)),
        default=DEFAULT_MAX_TOTAL,
    )
    return ProgressResponse(
        rounds_practised=len(valid),
        average_total=round(sum(r["total"] for r in valid) / len(valid), 1),
        max=max_total,
        weakest_category=weakest,
        category_averages=averages,
        focus_next=focus_sentence(valid, weakest) if weakest else None,
    )
