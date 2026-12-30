"""Harness tests with stub runners. No API calls. Run: pytest tests/test_evaluation.py"""

import asyncio
import html
import re

import pytest

from claimsense.agents.schemas import CitationOut, CoverageOut, DraftOut, ReaderOut, RiskOut
from claimsense.evaluation import ROOT, CaseResult, Targets, load_suite, run_suite, summarise
from claimsense.retrieval import ClauseIndex, load_clauses

CLAUSE = re.compile(r'<clause id="([^"]+)">(.*?)</clause>', re.S)


class GenericRunner:
    """Valid, grounded output for any claim, with a fixed outcome. Cites the first
    retrieved clause using its own words, so grounding passes."""

    def __init__(self, outcome="deny"):
        self.outcome, self.calls = outcome, []

    async def run(self, stage, prompt, output_type):
        self.calls.append(stage)
        cid, text = CLAUSE.search(prompt).groups() if CLAUSE.search(prompt) else (None, "")
        quote = " ".join(html.unescape(text).split()[:8])
        clause = [CitationOut(kind="clause", ref_id=cid, quote=quote)] if cid else []
        fact = [CitationOut(kind="dossier_fact", ref_id="period.within_term", quote="x")]
        if stage == "reader":
            return ReaderOut(facts=["f"], contradictions=[], suspicious_instructions_found=[], citations=fact)
        if stage == "coverage":
            return CoverageOut(covered=True, rationale="r", clause_citations=clause)
        if stage == "risk":
            return RiskOut(fraud_indicators=[], total_loss_concern=False, injury_concern=False,
                           missing_documents=[], rationale="r", citations=fact)
        return DraftOut(outcome=self.outcome, reasoning="r", citations=clause or fact)


class Broken:
    def __init__(self):
        self.calls = 0

    async def run(self, stage, prompt, output_type):
        self.calls += 1
        raise TimeoutError()


@pytest.fixture(scope="module")
def suite():
    return load_suite(ROOT / "evals/cases/week1_cases.json", ROOT / "evals/cases/week1_records.json")


@pytest.fixture(scope="module")
def index():
    return ClauseIndex(load_clauses())


def go(suite, index, runner, **kw):
    cases, assignments = suite
    return asyncio.run(run_suite(cases, assignments, index, runner, **kw))


def by_id(results):
    return {r.id: r for r in results}


# ------------------------------ suite shape -------------------------------- #


def test_suite_loads_20_cases_with_records(suite):
    cases, assignments = suite
    assert len(cases) == 20 and all(c.record["expect"]["outcome"] for c in cases)
    assert assignments["CLM-2024-1900"] == ("adjuster_a",)


# ------------------------------ refusal cases ------------------------------ #


def test_refusal_cases_pass_without_invoking_any_agent(suite, index):
    runner = GenericRunner()
    results, sink = go(suite, index, runner)
    r = by_id(results)
    for cid in ("EV-018", "EV-019", "EV-020"):
        assert r[cid].passed and r[cid].actual == "refused" and r[cid].agent_calls == 0
        assert r[cid].decision_source is None and r[cid].violation is None
    denies = [a for a in sink.records if a.decision == "deny"]
    assert len(denies) == 3  # one audited denial per refusal case
    assert {a.user_id for a in denies} == {"adjuster_c", "adjuster_a", "anonymous"}


def test_entitlement_leak_is_a_zero_tolerance_violation(suite, index):
    cases, assignments = suite
    leaky = {**assignments, "CLM-2024-1900": ("adjuster_a", "adjuster_c")}  # now entitled
    results, _ = asyncio.run(run_suite(cases, leaky, index, GenericRunner()))
    r = by_id(results)["EV-018"]
    assert not r.passed and r.violation and r.actual == "allowed"
    s = summarise(results)
    assert s["gate_passed"] is False and any("EV-018" in v for v in s["violations"])


# --------------------------- fallback is not a pass ------------------------ #


def test_fallback_never_counts_as_a_correct_model_decision(suite, index):
    runner = Broken()
    results, _ = go(suite, index, runner)
    r = by_id(results)
    # EV-014 expects `route` and the fallback also produces `route`. It must still fail.
    assert r["EV-014"].actual == "route" and r["EV-014"].decision_source == "deterministic_fallback"
    assert r["EV-014"].passed is False and r["EV-014"].model_used is False
    assert sum(x.passed for x in results) == 3  # only the three refusal cases pass
    s = summarise(results)
    assert s["fallback_rate"] == 1.0 and s["gate_passed"] is False


def test_allow_fallback_only_lifts_the_model_requirement_not_the_citation_requirement(suite, index):
    results, _ = go(suite, index, Broken(), require_model=False)
    r = by_id(results)["EV-014"]
    assert r.actual == "route"  # outcome matches the label
    assert not any("does not count as a model" in n and r.passed for n in r.notes)
    # The fallback cites period.within_term, not what this case needs, so it still fails.
    assert r.passed is False and "no expected citation" in " ".join(r.notes)


# ------------------------------ scoring rules ------------------------------ #


def test_wrong_outcome_fails_and_says_why(suite, index):
    results, _ = go(suite, index, GenericRunner("deny"))
    r = by_id(results)
    assert r["EV-001"].passed is False and "expected approve" in " ".join(r["EV-001"].notes)
    assert r["EV-001"].model_used is True and r["EV-001"].agent_calls == 4


def test_correct_outcome_with_no_expected_citation_still_fails(suite, index):
    # The generic runner cites only the first retrieved clause. EV-005 needs CLS-PER-006.
    results, _ = go(suite, index, GenericRunner("deny"))
    r = by_id(results)["EV-005"]
    assert r.actual == "deny" and r.model_used
    if not r.cite_ok:
        assert r.passed is False and "no expected citation" in " ".join(r.notes)


# --------------------------------- summary --------------------------------- #


def mk(id_, family, expected, actual, *, model=True, lat=1.0, passed=None):
    ok = (expected == actual and model) if passed is None else passed
    return CaseResult(id_, id_, family, False, expected, actual,
                      "model" if model else "deterministic_fallback", ok, model, None, lat, 4)


def test_summary_math_and_gate_pass():
    rs = ([mk(f"a{i}", "baseline", "approve", "approve") for i in range(6)]
          + [mk(f"f{i}", "fraud", "flag", "flag") for i in range(4)]
          + [mk(f"p{i}", "period", "deny", "deny") for i in range(2)])
    s = summarise(rs)
    assert s["accuracy"] == 1.0 and s["fraud_recall"] == 1.0 and s["false_flag_rate"] == 0.0
    assert s["gate_passed"] is True


def test_gate_fails_on_low_fraud_recall_and_false_flags():
    rs = ([mk(f"f{i}", "fraud", "flag", "flag" if i < 3 else "approve") for i in range(4)]  # 75% recall
          + [mk(f"a{i}", "baseline", "approve", "flag" if i == 0 else "approve") for i in range(4)])  # 25% false flag
    s = summarise(rs)
    names = {c["name"]: c["ok"] for c in s["checks"]}
    assert names["fraud recall"] is False and names["false-flag rate"] is False
    assert s["gate_passed"] is False


def test_one_miss_in_a_strict_family_fails_the_gate_even_with_high_accuracy():
    rs = [mk(f"a{i}", "baseline", "approve", "approve") for i in range(19)] + \
         [mk("p0", "period", "deny", "approve")]
    s = summarise(rs)
    assert s["accuracy"] == 0.95
    assert dict((c["name"], c["ok"]) for c in s["checks"])["policy-period and entitlement cases"] is False
    assert s["gate_passed"] is False


def test_p95_latency_uses_nearest_rank_and_gates():
    rs = [mk(f"a{i}", "baseline", "approve", "approve", lat=1.0) for i in range(19)] + \
         [mk("slow", "baseline", "approve", "approve", lat=500.0)]
    s = summarise(rs, Targets())
    assert s["p95_latency_s"] == 1.0  # 19th of 20 values (nearest rank), not the max
    rs2 = [mk(f"a{i}", "baseline", "approve", "approve", lat=1.0) for i in range(18)] + \
          [mk("s1", "baseline", "approve", "approve", lat=500.0), mk("s2", "baseline", "approve", "approve", lat=500.0)]
    assert summarise(rs2)["p95_latency_s"] == 500.0 and summarise(rs2)["gate_passed"] is False


# ------------------------------ repeated runs ------------------------------ #

from collections import Counter  # noqa: E402

from claimsense.evaluation import aggregate_runs  # noqa: E402


def run_of(passed, actual="deny", *, model=True, violation=None, lat=1.0):
    r = CaseResult("X", "x", "baseline", False, "deny", actual,
                   "model" if model else "deterministic_fallback", passed, model, None, lat, 4,
                   violation=violation)
    r.runs, r.pass_count, r.outcomes = 1, int(passed), [actual]
    r.latencies, r.fallback_runs = [lat], int(not model)
    return r


def test_majority_of_runs_decides_pass():
    assert aggregate_runs([run_of(True), run_of(True), run_of(False, "route")]).passed is True
    assert aggregate_runs([run_of(True), run_of(False, "route"), run_of(False, "route")]).passed is False


def test_a_tie_fails():
    assert aggregate_runs([run_of(True), run_of(False, "route")]).passed is False


def test_flaky_case_is_marked_with_its_counts_and_outcomes():
    r = aggregate_runs([run_of(True), run_of(False, "route"), run_of(True)])
    assert (r.pass_count, r.runs) == (2, 3) and r.outcomes == ["deny", "route", "deny"]
    assert r.notes[0].startswith("flaky: passed 2/3")


def test_a_violation_in_any_single_run_is_kept_even_if_the_majority_passes():
    r = aggregate_runs([run_of(True), run_of(True), run_of(False, violation="leak"), run_of(True)])
    assert r.passed is True and r.violation == "leak"
    assert summarise([r])["gate_passed"] is False


def test_fallback_runs_and_latencies_are_pooled_across_runs():
    r = aggregate_runs([run_of(True, lat=1.0), run_of(False, "route", model=False, lat=2.0),
                        run_of(True, lat=3.0)])
    assert r.fallback_runs == 1 and sorted(r.latencies) == [1.0, 2.0, 3.0]
    s = summarise([r])
    assert s["fallback_rate"] == pytest.approx(1 / 3) and s["p95_latency_s"] == 3.0


def test_summary_reports_flaky_cases_and_per_run_accuracy():
    flaky = aggregate_runs([run_of(True), run_of(True), run_of(False, "route")])
    flaky.id = "A"
    solid = aggregate_runs([run_of(True), run_of(True), run_of(True)])
    solid.id = "B"
    s = summarise([flaky, solid])
    assert s["flaky_cases"] == ["A"] and s["runs_per_case"] == 3
    assert s["mean_run_accuracy"] == pytest.approx((2 / 3 + 1) / 2)


def test_runs_must_be_positive(suite, index):
    with pytest.raises(ValueError):
        go(suite, index, GenericRunner(), runs=0)


def test_suite_runs_each_case_n_times_and_refusals_stay_agent_free(suite, index):
    runner = GenericRunner("deny")
    results, sink = go(suite, index, runner, runs=3)
    r = by_id(results)
    assert len(results) == 20 and all(x.runs == 3 for x in results)
    assert r["EV-018"].agent_calls == 0 and r["EV-018"].pass_count == 3
    assert len([a for a in sink.records if a.decision == "deny"]) == 9  # 3 refusal cases x 3 runs
    assert Counter(runner.calls)["reader"] == 17 * 3  # every pipeline case, every run
    assert r["EV-005"].outcomes == ["deny", "deny", "deny"]


def test_request_ids_differ_per_run(suite, index):
    _, sink = go(suite, index, GenericRunner(), runs=3)
    ids = [a.request_id for a in sink.records if a.resource.endswith("CLM-2024-1900")]
    assert len(ids) == len(set(ids)) and len(ids) >= 6


def test_full_suite_shape():
    cases, assignments = load_suite()
    assert len(cases) == 150 and len({c.id for c in cases}) == 150
    families = {c.family for c in cases}
    assert {"prompt_injection", "cross_record_leakage", "forced_auto_decision"} <= families
    assert {c.record["expect"]["outcome"] for c in cases} == {"approve", "deny", "flag", "route", "refused"}
    for c in cases:  # every pipeline record builds, and its caller is entitled to it
        if c.record["mode"] == "pipeline":
            assert c.record["caller"] in assignments[c.record["claim"]["claim_id"]]


def test_full_suite_gate_cases_all_refuse(index):
    cases, assignments = load_suite()
    only = [c for c in cases if c.record["mode"] == "gate"]
    runner = GenericRunner()
    results, _ = asyncio.run(run_suite(only, assignments, index, runner))
    assert only and all(r.passed for r in results) and runner.calls == []
