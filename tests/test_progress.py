"""Tests for summarise_progress (pure function, no files)."""
from __future__ import annotations

from app.progress import summarise_progress


def result(total: int, **scores: int) -> dict:
    """A saved result with the given per-category scores."""
    return {
        "total": total,
        "max": 20,
        "categories": [
            {"name": name, "score": score, "max": 5, "feedback": ""}
            for name, score in scores.items()
        ],
    }


def test_empty_results() -> None:
    resp = summarise_progress([])
    assert resp.rounds_practised == 0
    assert resp.average_total is None
    assert resp.weakest_category is None
    assert resp.category_averages == []
    assert resp.focus_next is None
    assert resp.max == 20


def test_single_result() -> None:
    resp = summarise_progress([result(14, Framing=4, Metrics=2)])
    assert resp.rounds_practised == 1
    assert resp.average_total == 14.0
    assert resp.weakest_category == "Metrics"


def test_several_results_average_and_weakest() -> None:
    resp = summarise_progress(
        [result(12, Framing=4, Metrics=1), result(15, Framing=3, Metrics=4)]
    )
    assert resp.rounds_practised == 2
    assert resp.average_total == 13.5
    averages = {c.name: c.average for c in resp.category_averages}
    assert averages == {"Framing": 3.5, "Metrics": 2.5}
    assert resp.weakest_category == "Metrics"


def test_average_total_rounds_to_one_decimal() -> None:
    resp = summarise_progress([result(10, A=1), result(11, A=1), result(11, A=1)])
    assert resp.average_total == 10.7


def test_tie_goes_to_first_category_seen() -> None:
    resp = summarise_progress([result(10, Framing=2, Metrics=2, Communication=4)])
    assert resp.weakest_category == "Framing"


def test_malformed_entries_are_skipped() -> None:
    resp = summarise_progress(
        [{"oops": True}, {"total": 9}, "junk", result(16, Framing=4)]
    )
    assert resp.rounds_practised == 1
    assert resp.average_total == 16.0


def with_feedback(total: int, name: str, score: int, feedback: str) -> dict:
    return {
        "total": total,
        "max": 20,
        "categories": [{"name": name, "score": score, "max": 5, "feedback": feedback}],
    }


def test_focus_next_uses_lowest_scoring_feedback_for_weakest() -> None:
    resp = summarise_progress(
        [
            with_feedback(8, "Metrics", 3, "Name a metric."),
            with_feedback(5, "Metrics", 1, "Mention class imbalance."),
        ]
    )
    assert resp.weakest_category == "Metrics"
    assert resp.focus_next == "Focus on Metrics: Mention class imbalance."


def test_focus_next_is_deterministic() -> None:
    results = [with_feedback(8, "Metrics", 2, "Name a metric.")]
    assert summarise_progress(results).focus_next == summarise_progress(results).focus_next


def test_focus_next_without_feedback_still_names_category() -> None:
    resp = summarise_progress([with_feedback(8, "Framing", 2, "  ")])
    assert resp.focus_next == "Focus on Framing next."


def test_focus_next_is_none_when_no_results() -> None:
    assert summarise_progress([]).focus_next is None
