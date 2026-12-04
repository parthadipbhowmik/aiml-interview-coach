"""Retrieval tests. Run: pytest tests/test_retrieval.py"""

import json
import re
from pathlib import Path

import pytest

from claimsense.contracts import Caller, Citation, ClauseSearchRequest
from claimsense.retrieval import (
    ClauseIndex,
    load_clauses,
    search_clauses,
    tokenize,
    ungrounded_clause_ids,
)

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def index():
    return ClauseIndex(load_clauses())


@pytest.mark.parametrize(
    "query, expected_top",
    [
        ("loss occurred after the end of the policy period", "CLS-PER-006"),
        ("claimant was finishing a ride-hailing fare on a private policy", "CLS-USE-003"),
        ("gradual engine wear", "CLS-EXC-007"),
        ("driver held no valid licence", "CLS-EXC-002"),
        ("repair cost exceeds value total loss", "CLS-TL-001"),
        ("passenger injured whiplash hospital", "CLS-INJ-001"),
        ("stolen vehicle no police report or crime reference", "CLS-THF-002"),
        ("windscreen replacement", "CLS-COV-004"),
        ("statements inconsistent with each other", "CLS-FRD-001"),
    ],
)
def test_the_right_clause_ranks_first(index, query, expected_top):
    hits = index.search(query)
    assert hits and hits[0].clause_id == expected_top


def test_search_is_deterministic(index):
    q = "damage caused by collision with a pothole"
    assert index.search(q) == index.search(q)


def test_no_match_returns_nothing_not_a_guess(index):
    assert index.search("xylophone quantum marmalade") == ()


def test_top_k_is_respected(index):
    assert len(index.search("policy vehicle cover", top_k=3)) <= 3


def test_stemming_matches_word_variants():
    assert tokenize("injured") == tokenize("injury") == tokenize("injuries")


def test_typed_entry_point_returns_only_corpus_clauses(index):
    req = ClauseSearchRequest(
        caller=Caller(user_id="adjuster_a", roles=("adjuster",)),
        policy_id="POL-100482",
        query="loss after term ended",
    )
    res = search_clauses(index, req)
    assert res.hits and all(index.clause(h.clause_id) for h in res.hits)


# ---- grounding (R5): cited clauses must have been retrieved ---- #


def cite(ref):
    return Citation(kind="clause", ref_id=ref, quote="q")


def test_grounded_citations_pass():
    assert ungrounded_clause_ids([cite("CLS-PER-006")], ["CLS-PER-006", "CLS-COV-001"]) == []


def test_invented_or_unretrieved_clause_is_flagged():
    bad = ungrounded_clause_ids(
        [cite("CLS-PER-006"), cite("CLS-EXC-099"), cite("CLS-COV-001")], ["CLS-PER-006"]
    )
    assert bad == ["CLS-COV-001", "CLS-EXC-099"]  # real but not retrieved, and invented


def test_non_clause_citations_are_not_checked_here():
    doc = Citation(kind="document", ref_id="DOC-000101", quote="q")
    assert ungrounded_clause_ids([doc], []) == []


# ---- corpus integrity ---- #


def test_corpus_has_unique_valid_ids():
    clauses = load_clauses()
    assert len({c.clause_id for c in clauses}) == len(clauses) >= 15


def test_every_clause_id_in_eval_cases_exists_in_the_corpus():
    ids = {c.clause_id for c in load_clauses()}
    cases = (ROOT / "evals/cases/week1_cases.json").read_text()
    referenced = set(re.findall(r"CLS-[A-Z]{2,4}-\d{3}", cases))
    assert referenced and referenced <= ids, f"missing: {sorted(referenced - ids)}"


def test_sample_fixture_clauses_match_the_corpus_text():
    sample = json.loads((ROOT / "data/synthetic/sample_CLM-2024-2822.json").read_text())
    corpus = {c.clause_id: c.text for c in load_clauses()}
    for c in sample["clauses"]:
        assert corpus[c["clause_id"]] == c["text"]
