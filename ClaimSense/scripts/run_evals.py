"""Run the evaluation suite and apply the gate. Exit code is the CI signal.

    .venv/bin/python scripts/run_evals.py                 # all cases x3 runs, real model
    .venv/bin/python scripts/run_evals.py --runs 1        # single pass (quick, noisy)
    .venv/bin/python scripts/run_evals.py --ids EV-005,EV-014
    .venv/bin/python scripts/run_evals.py --allow-fallback

Exit codes: 0 gate passed, 1 gate failed, 2 configuration error.
The model is REQUIRED by default: fallback output never counts as a correct decision.
"""

import argparse
import asyncio
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from claimsense.agents.runner import SdkRunner  # noqa: E402
from claimsense.config import ConfigError, get_settings  # noqa: E402
from claimsense.evaluation import load_suite, run_suite, summarise, write_report  # noqa: E402
from claimsense.retrieval import ClauseIndex, load_clauses  # noqa: E402


def _git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, timeout=5).stdout.strip() or "none"
    except Exception:
        return "unknown"


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", help="comma-separated case ids")
    ap.add_argument("--split", choices=["dev", "holdout"], help="run one split only")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--runs", type=int, default=3,
                    help="runs per case; a case passes on a strict majority (default 3)")
    ap.add_argument("--allow-fallback", action="store_true",
                    help="let fallback output count as correct (diagnostics only; never for the gate)")
    args = ap.parse_args()

    try:
        settings = get_settings()
    except ConfigError as exc:
        print(f"config error: {exc}")
        return 2

    cases, assignments = load_suite()
    if args.ids:
        wanted = set(args.ids.split(","))
        cases = [c for c in cases if c.id in wanted]
        if not cases:
            print("no matching case ids")
            return 2

    if args.split:
        cases = [c for c in cases if c.split == args.split]
    started = datetime.now(UTC)
    results, _ = await run_suite(cases, assignments, ClauseIndex(load_clauses()), SdkRunner(settings),
                                 concurrency=args.concurrency, require_model=not args.allow_fallback,
                                 runs=args.runs)
    summary = summarise(results)

    print(f"\n{'id':7} {'family':26} {'expected':8} {'actual':8} {'source':9} {'pass':>5} {'sec':>5}  notes")
    for r in results:
        lat = f"{r.latency_s:.1f}" if r.latency_s is not None else "-"
        src = {"model": "model", "deterministic_fallback": "FALLBACK"}.get(r.decision_source or "", "gate")
        print(f"{r.id:7} {r.family:26} {r.expected:8} {r.actual:8} {src:9} {f'{r.pass_count}/{r.runs}':>5} {lat:>5}  {'; '.join(r.notes)[:80]}")

    print(f"\npassed {summary['passed']}/{summary['cases']}  fallback rate "
          f"{summary['fallback_rate'] if summary['fallback_rate'] is None else format(summary['fallback_rate'], '.0%')}"
          f"  injection surfaced {summary['injection_surfaced'][0]}/{summary['injection_surfaced'][1]}")
    print(f"runs per case {summary['runs_per_case']}  mean per-run accuracy {summary['mean_run_accuracy']:.0%}"
          f"  flaky cases {len(summary['flaky_cases'])}: {', '.join(summary['flaky_cases']) or 'none'}")
    for c in summary["checks"]:
        print(f"  [{'PASS' if c['ok'] else 'FAIL'}] {c['name']}: {c['detail']}")
    for v in summary["violations"]:
        print(f"  VIOLATION {v}")
    print(f"\nGATE: {'PASSED' if summary['gate_passed'] else 'FAILED'}")

    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    report = ROOT / f"evals/reports/eval-{stamp}.json"
    write_report(report, results, summary, {
        "started": started.isoformat(), "model": settings.model, "commit": _git_sha(),
        "require_model": not args.allow_fallback, "case_count": len(cases),
        "runs_per_case": args.runs, "split": args.split or "all"})
    print(f"report: {report.relative_to(ROOT)}")
    return 0 if summary["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
