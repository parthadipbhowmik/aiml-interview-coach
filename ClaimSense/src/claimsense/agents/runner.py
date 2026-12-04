"""Model runner. The orchestrator depends on the AgentRunner protocol, so the
pipeline is tested with a stub and no API calls. SdkRunner is the real one,
built on the OpenAI Agents SDK with strict typed output."""

from __future__ import annotations

import asyncio
from typing import Protocol, TypeVar

from pydantic import BaseModel

from claimsense.agents import prompts
from claimsense.agents.schemas import CoverageOut, DraftOut, ReaderOut, RiskOut
from claimsense.config import Settings

T = TypeVar("T", bound=BaseModel)

STAGES: dict[str, tuple[str, type[BaseModel]]] = {
    "reader": (prompts.READER, ReaderOut),
    "coverage": (prompts.COVERAGE, CoverageOut),
    "risk": (prompts.RISK, RiskOut),
    "drafter": (prompts.DRAFTER, DraftOut),
}


class AgentRunner(Protocol):
    async def run(self, stage: str, prompt: str, output_type: type[T]) -> T: ...


class SdkRunner:
    def __init__(self, settings: Settings) -> None:
        # Imported here so tests that use a stub do not need the SDK configured.
        from agents import Agent, set_default_openai_key, set_tracing_disabled

        # Tracing would send claim text to a tracing backend. Off by default.
        set_tracing_disabled(True)
        set_default_openai_key(settings.openai_api_key)
        self._timeout = settings.model_timeout_s
        self._agents = {
            stage: Agent(
                name=f"claimsense-{stage}",
                instructions=instructions,
                model=settings.model,
                output_type=out_type,
            )
            for stage, (instructions, out_type) in STAGES.items()
        }

    async def run(self, stage: str, prompt: str, output_type: type[T]) -> T:
        from agents import Runner

        result = await asyncio.wait_for(
            Runner.run(self._agents[stage], prompt, max_turns=1), timeout=self._timeout
        )
        out = result.final_output
        if not isinstance(out, output_type):
            raise TypeError(f"{stage} returned {type(out).__name__}")
        return out
