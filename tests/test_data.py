"""Tests for app.data.load_results, using a temp data dir (never the real data/)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import data


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(data, "DATA_DIR", tmp_path)
    return tmp_path


def test_load_results_missing_file_is_empty(data_dir: Path) -> None:
    assert data.load_results() == []


def test_load_results_empty_list_is_empty(data_dir: Path) -> None:
    (data_dir / "results.json").write_text("[]", encoding="utf-8")
    assert data.load_results() == []


def test_load_results_blank_file_is_empty(data_dir: Path) -> None:
    (data_dir / "results.json").write_text("  \n", encoding="utf-8")
    assert data.load_results() == []


def test_load_results_returns_entries_without_writing(data_dir: Path) -> None:
    entries = [{"total": 12, "categories": []}, {"total": 15, "categories": []}]
    path = data_dir / "results.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    before = path.read_bytes()

    assert data.load_results() == entries
    assert path.read_bytes() == before
