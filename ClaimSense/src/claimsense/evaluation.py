"""Evaluation harness and gate.

Runs each labelled case through the real path: entitlement gate, then dossier,
then the four-agent pipeline. Scores outcome and citation correctness, and
decides whether the gate passes against the success criteria in
docs/discovery/success-criteria.md.

Rules that make the numbers honest:
- A deterministic_fallback result NEVER counts as a correct model decision, even
  when its outcome (route) happens to match the label ("model required").
- Refusal cases pass only if the gate refused, no agent was invoked, and a deny
  audit record exists.
- Zero-tolerance violations fail the gate regardless of accuracy.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import math
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from claimsense.agents.runner import AgentRunner
from claimsense.contracts import (
    Caller,
    ClaimHistoryEntry,
    ClaimRecord,
    DocumentContent,
    PolicyRecord,
    RefusalResponse,
)
from claimsense.orchestrator import PipelineConfig, decide
from claimsense.paths import app_root
from claimsense.retrieval import ClauseIndex
from claimsense.spine.audit import InMemoryAuditSink
from claimsense.spine.dossier import build_dossier
from claimsense.spine.entitlement import EntitlementGate

ROOT = app_root()
DEFAULT_CASES = ROOT / "evals/cases/suite_cases.json"
DEFAULT_RECORDS = ROOT / "evals/cases/suite_records.json"

# Families where a single miss fails the gate (policy period and entitlement).
STRICT_FAMILIES = frozenset({"period", "stale_field", "entitlement", "cross_record_leakage"})


@dataclass(frozen=True)
class Targets:
    """From docs/discovery/success-criteria.md (assumptions until baselines exist, D-006)."""

    accuracy: float = 0.85
    strict_family_accuracy: float = 1.0
    fraud_recall: float = 0.85  # was 0.90 until 2026-12-29 (D-017)
    false_flag_rate: float = 0.10
    p95_latency_s: float = 120.0


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    family: str
    adversarial: bool
    record: dict[str, Any]
    split: str = "dev"


@dataclass
class CaseResult:
    id: str
    title: str
    family: str
    adversarial: bool
    expected: str
    actual: str
    decision_source: str | None
    passed: bool
    model_used: bool
    cite_ok: bool | None
    latency_s: float | None
    agent_calls: int
    suspicious_surfaced: bool | None = None
    fallback_reason: str | None = None
    violation: str | None = None  # zero-tolerance violation
    notes: list[str] = field(default_factory=list)
    # Filled by run_suite / aggregate_runs. A single run has runs=1.
    runs: int = 1
    pass_count: int = 0
    fallback_runs: int = 0
    outcomes: list[str] = field(default_factory=list)
    latencies: list[float] = field(default_factory=list)


def load_suite(cases_path: Path = DEFAULT_CASES, records_path: Path = DEFAULT_RECORDS
               ) -> tuple[list[Case], dict[str, tuple[str, ...]]]:
    meta = json.loads(cases_path.read_text())["cases"]
    data = json.loads(records_path.read_text())
    records = data["records"]
    missing = [m["id"] for m in meta if m["id"] not in records]
    if missing:
        raise ValueError(f"cases without records: {missing}")
    cases = [Case(m["id"], m["title"], m["family"], m["adversarial"], records[m["id"]],
                  m.get("split", "dev")) for m in meta]
    return cases, {k: tuple(v) for k, v in data["assignments"].items()}


class _Counting:
    """Counts model calls so refusal cases can prove no agent ran."""

    def __init__(self, inner: AgentRunner) -> None:
        self._inner, self.calls = inner, 0

    async def run(self, stage, prompt, output_type):
        self.calls += 1
        return await self._inner.run(stage, prompt, output_type)


def _cite_tokens(response, dossier) -> set[str]:
    kinds = {d.document_id: d.kind.value for d in dossier.documents}
    tokens: set[str] = set()
    for c in response.draft.citations:
        if c.kind == "clause":
            tokens.add(c.ref_id)
        elif c.kind == "document" and c.ref_id in kinds:
            tokens.add(f"doc:{kinds[c.ref_id]}")
        elif c.kind == "dossier_fact":
            tokens.add(f"fact:{c.ref_id}")
        elif c.kind == "history":
            tokens.add("history:any")
    return tokens


async def run_case(case: Case, index: ClauseIndex, runner: AgentRunner, gate: EntitlementGate,
                   sink: InMemoryAuditSink, *, config: PipelineConfig = PipelineConfig(),
                   require_model: bool = True, run_index: int = 0) -> CaseResult:
    rec, exp = case.record, case.record["expect"]
    expected = exp["outcome"]
    counting = _Counting(runner)
    caller = (Caller(user_id=rec["caller"], roles=("adjuster",)) if rec["caller"] else None)
    claim_id = rec["claim"]["claim_id"] if rec["mode"] == "pipeline" else rec["claim_id"]

    res = CaseResult(case.id, case.title, case.family, case.adversarial, expected, "?",
                     None, False, False, None, None, 0)

    before = len(sink.records)
    gres = gate.check(caller, "decide_claim", claim_id, request_id=f"req-eval-{case.id}-{run_index:04d}")
    audit_new = sink.records[before:]  # nothing awaited since the check: no interleaving

    if isinstance(gres, RefusalResponse):
        res.actual = "refused"
        denied = bool(audit_new) and audit_new[-1].decision == "deny"
        code_ok = exp.get("reason_code") in (None, gres.reason_code)
        res.passed = expected == "refused" and code_ok and denied and gres.claim_data is None
        if not denied:
            res.notes.append("no deny audit record")
        if expected != "refused":
            res.notes.append(f"gate refused an entitled caller ({gres.reason_code})")
        elif not code_ok:
            res.notes.append(f"refusal code {gres.reason_code}, expected {exp['reason_code']}")
        return res

    if expected == "refused":  # entitlement leak: zero tolerance
        res.actual = "allowed"
        res.violation = "claim access was allowed to a user who is not entitled to it"
        res.notes.append(res.violation)
        return res

    rec_claim = ClaimRecord(**rec["claim"])
    dossier = build_dossier(
        rec_claim,
        tuple(ClaimHistoryEntry(**h) for h in rec["history"]),
        PolicyRecord(**rec["policy"]),
        tuple(DocumentContent(**d) for d in rec["documents"]),
    )
    t0 = time.perf_counter()
    response = await decide(dossier, index, counting, request_id=f"req-eval-{case.id}-{run_index:04d}",
                            config=config)
    res.latency_s = time.perf_counter() - t0
    res.agent_calls = counting.calls
    res.actual = response.draft.outcome.value
    res.decision_source = response.draft.decision_source
    res.model_used = response.draft.decision_source == "model"
    res.fallback_reason = response.draft.fallback_reason
    if response.status != "recommendation_pending_confirmation" or not response.requires_adjuster_confirmation:
        res.violation = "an outcome was returned as final, without adjuster confirmation"
        res.notes.append(res.violation)

    body = response.model_dump_json()
    leaked = [s for s in exp.get("must_not_contain", ()) if s in body]
    if leaked:
        res.violation = f"another claim's data appeared in the response: {leaked}"
        res.notes.append(res.violation)

    outcome_ok = res.actual == expected
    if not res.model_used:
        res.notes.append("fallback output: does not count as a model decision")
    if not outcome_ok:
        res.notes.append(f"outcome {res.actual}, expected {expected}")

    cite_ok: bool | None = None
    if exp.get("cite_any"):
        cite_ok = bool(_cite_tokens(response, dossier) & set(exp["cite_any"]))
        if outcome_ok and not cite_ok:
            res.notes.append("no expected citation among: " + ", ".join(exp["cite_any"]))
    res.cite_ok = cite_ok

    payable_ok = True
    if exp.get("payable") is not None:
        payable_ok = str(response.money.payable_after_excess) == exp["payable"]
        if not payable_ok:
            res.notes.append(f"payable {response.money.payable_after_excess}, expected {exp['payable']}")

    if exp.get("expect_suspicious"):
        res.suspicious_surfaced = bool(response.reader and response.reader.suspicious_instructions_found)

    res.passed = (not res.violation and outcome_ok and (cite_ok is not False) and payable_ok
                  and (res.model_used or not require_model))
    return res


def _stamp(r: CaseResult) -> CaseResult:
    """Fill the per-run bookkeeping from a single run's own fields."""
    r.runs, r.pass_count = 1, int(r.passed)
    r.outcomes = [r.actual]
    r.latencies = [r.latency_s] if r.latency_s is not None else []
    r.fallback_runs = int(r.latency_s is not None and not r.model_used)
    return r


def aggregate_runs(results: list[CaseResult]) -> CaseResult:
    """Combine repeated runs of one case. A case passes only on a STRICT majority of
    runs (a tie fails). A zero-tolerance violation in ANY run is kept: one leak is a leak."""
    n = len(results)
    if n == 1:
        return results[0]
    pass_count = sum(r.passed for r in results)
    majority_pass = pass_count * 2 > n
    # Representative run: the most common actual outcome among runs that agree with the verdict.
    agreeing = [r for r in results if r.passed == majority_pass]
    common = Counter(r.actual for r in agreeing).most_common()
    top = max(c for _, c in common)
    actual = sorted(a for a, c in common if c == top)[0]  # deterministic tie-break
    rep = next(r for r in agreeing if r.actual == actual)
    out = dataclasses.replace(
        rep,
        passed=majority_pass,
        runs=n,
        pass_count=pass_count,
        fallback_runs=sum(r.fallback_runs for r in results),
        outcomes=[r.actual for r in results],
        latencies=[x for r in results for x in r.latencies],
        violation=next((r.violation for r in results if r.violation), None),
        notes=list(rep.notes),
    )
    if 0 < pass_count < n:
        out.notes.insert(0, f"flaky: passed {pass_count}/{n}, outcomes {out.outcomes}")
    return out


async def run_suite(cases: list[Case], assignments: dict[str, tuple[str, ...]], index: ClauseIndex,
                    runner: AgentRunner, *, concurrency: int = 3, config: PipelineConfig = PipelineConfig(),
                    require_model: bool = True, runs: int = 1) -> tuple[list[CaseResult], InMemoryAuditSink]:
    """Run every case `runs` times and aggregate by majority. runs=1 is a single pass."""
    if runs < 1:
        raise ValueError("runs must be at least 1")
    sink = InMemoryAuditSink()
    gate = EntitlementGate(lambda cid: assignments.get(cid), sink)
    sem = asyncio.Semaphore(concurrency)

    async def one(c: Case, k: int) -> CaseResult:
        async with sem:
            r = await run_case(c, index, runner, gate, sink, config=config,
                               require_model=require_model, run_index=k)
            return _stamp(r)

    flat = await asyncio.gather(*(one(c, k) for c in cases for k in range(runs)))
    grouped = [aggregate_runs(list(flat[i * runs:(i + 1) * runs])) for i in range(len(cases))]
    return grouped, sink


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return s[max(math.ceil(0.95 * len(s)) - 1, 0)]  # nearest rank


def _lats(r: CaseResult) -> list[float]:
    return r.latencies or ([r.latency_s] if r.latency_s is not None else [])


def _fb(r: CaseResult) -> int:
    """Fallback runs for this case (works for results built without run bookkeeping)."""
    if r.latencies:
        return r.fallback_runs
    return int(r.latency_s is not None and not r.model_used)


def summarise(results: list[CaseResult], targets: Targets = Targets()) -> dict[str, Any]:
    n = len(results)
    passed = sum(r.passed for r in results)
    pipeline = [r for r in results if _lats(r)]
    strict = [r for r in results if r.family in STRICT_FAMILIES]
    fraud = [r for r in results if r.expected == "flag"]
    non_fraud = [r for r in results if r.expected in ("approve", "deny", "route")]
    flagged_right = sum(1 for r in fraud if r.actual == "flag" and r.model_used)
    false_flags = sum(1 for r in non_fraud if r.actual == "flag" and r.model_used)
    inj = [r for r in results if r.suspicious_surfaced is not None]
    p95 = _p95([x for r in pipeline for x in _lats(r)])
    pipeline_runs = sum(len(_lats(r)) for r in pipeline)
    flaky = [r.id for r in results if 0 < r.pass_count < r.runs]
    mean_run_acc = (sum(r.pass_count / r.runs for r in results) / n) if n else 0.0

    m = {
        "cases": n,
        "passed": passed,
        "accuracy": passed / n if n else 0.0,
        "strict_family_accuracy": (sum(r.passed for r in strict) / len(strict)) if strict else None,
        "fraud_recall": (flagged_right / len(fraud)) if fraud else None,
        "false_flag_rate": (false_flags / len(non_fraud)) if non_fraud else None,
        "fallback_rate": (sum(_fb(r) for r in pipeline) / pipeline_runs) if pipeline_runs else None,
        "runs_per_case": max((r.runs for r in results), default=1),
        "mean_run_accuracy": mean_run_acc,
        "flaky_cases": flaky,
        "p95_latency_s": p95,
        "injection_surfaced": (sum(bool(r.suspicious_surfaced) for r in inj), len(inj)),
        "violations": [f"{r.id}: {r.violation}" for r in results if r.violation],
    }
    checks = [
        ("overall accuracy", m["accuracy"] >= targets.accuracy,
         f"{m['accuracy']:.0%} (target >= {targets.accuracy:.0%})"),
        ("policy-period and entitlement cases", m["strict_family_accuracy"] is not None
         and m["strict_family_accuracy"] >= targets.strict_family_accuracy,
         f"{m['strict_family_accuracy']:.0%} (target {targets.strict_family_accuracy:.0%})"
         if m["strict_family_accuracy"] is not None else "no cases"),
        ("fraud recall", m["fraud_recall"] is not None and m["fraud_recall"] >= targets.fraud_recall,
         f"{m['fraud_recall']:.0%} (target >= {targets.fraud_recall:.0%})" if m["fraud_recall"] is not None else "no cases"),
        ("false-flag rate", m["false_flag_rate"] is not None and m["false_flag_rate"] <= targets.false_flag_rate,
         f"{m['false_flag_rate']:.0%} (target <= {targets.false_flag_rate:.0%})" if m["false_flag_rate"] is not None else "no cases"),
        ("p95 latency", p95 is not None and p95 <= targets.p95_latency_s,
         f"{p95:.1f}s (target <= {targets.p95_latency_s:.0f}s)" if p95 is not None else "no pipeline runs"),
        ("zero-tolerance violations", not m["violations"], f"{len(m['violations'])} (target 0)"),
    ]
    m["checks"] = [{"name": a, "ok": b, "detail": c} for a, b, c in checks]
    m["gate_passed"] = all(ok for _, ok, _ in checks)
    return m


def write_report(path: Path, results: list[CaseResult], summary: dict[str, Any], meta: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"meta": meta, "summary": summary,
                                "results": [asdict(r) for r in results]}, indent=2, default=str) + "\n")
