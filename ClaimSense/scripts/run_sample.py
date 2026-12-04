"""Run the real four-agent pipeline on the sample claim (needs OPENAI_API_KEY in .env).

    .venv/bin/python scripts/run_sample.py

Makes four model calls on synthetic data. Prints the recommendation, never the key.
"""

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from claimsense.agents.runner import SdkRunner  # noqa: E402
from claimsense.config import ConfigError, get_settings  # noqa: E402
from claimsense.contracts import ClaimRecord, DocumentContent, PolicyRecord  # noqa: E402
from claimsense.orchestrator import decide  # noqa: E402
from claimsense.retrieval import ClauseIndex, load_clauses  # noqa: E402
from claimsense.spine.dossier import build_dossier  # noqa: E402


async def main() -> int:
    try:
        settings = get_settings()
    except ConfigError as exc:
        print(f"config error: {exc}")
        return 2
    sample = json.loads((ROOT / "data/synthetic/sample_CLM-2024-2822.json").read_text())
    dossier = build_dossier(
        ClaimRecord(**sample["claim"]),
        (),
        PolicyRecord(**sample["policy"]),
        tuple(DocumentContent(**d) for d in sample["documents"]),
    )
    result = await decide(
        dossier,
        ClauseIndex(load_clauses()),
        SdkRunner(settings),
        request_id="req-sample-0000000001",
    )
    print(result.model_dump_json(indent=2))
    print(f"\nsource={result.draft.decision_source} outcome={result.draft.outcome.value}")
    return 0 if result.draft.decision_source == "model" else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
