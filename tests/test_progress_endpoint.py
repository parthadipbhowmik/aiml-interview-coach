"""Tests for GET /progress, using a temp data dir (never the real data/)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import data
from app.main import app

client = TestClient(app)


@pytest.fixture
def results_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(data, "DATA_DIR", tmp_path)
    return tmp_path / "results.json"


def saved(total: int, score: int, feedback: str) -> dict:
    return {
        "total": total,
        "max": 20,
        "categories": [
            {"name": "Metrics", "score": score, "max": 5, "feedback": feedback}
        ],
    }


def test_progress_empty_results(results_file: Path) -> None:
    results_file.write_text("[]", encoding="utf-8")
    resp = client.get("/progress")
    assert resp.status_code == 200
    assert resp.json() == {
        "rounds_practised": 0,
        "average_total": None,
        "max": 20,
        "weakest_category": None,
        "category_averages": [],
        "focus_next": None,
    }


def test_progress_missing_file_is_empty(results_file: Path) -> None:
    resp = client.get("/progress")
    assert resp.status_code == 200
    assert resp.json()["rounds_practised"] == 0


def test_progress_with_results_and_read_only(results_file: Path) -> None:
    results_file.write_text(
        json.dumps([saved(10, 2, "Name a metric."), saved(14, 4, "Good.")]),
        encoding="utf-8",
    )
    before = results_file.read_bytes()

    first = client.get("/progress")
    second = client.get("/progress")

    body = first.json()
    assert body["rounds_practised"] == 2
    assert body["average_total"] == 12.0
    assert body["weakest_category"] == "Metrics"
    assert body["category_averages"] == [{"name": "Metrics", "average": 3.0}]
    assert body["focus_next"] == "Focus on Metrics: Name a metric."
    assert second.json() == body
    assert results_file.read_bytes() == before
