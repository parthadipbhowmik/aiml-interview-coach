"""Runtime configuration. Standard library only.

Secrets come from the environment. Locally they may be read from a `.env` file
(gitignored). In AWS they are injected from Secrets Manager. They are never
committed, logged, or placed in a prompt.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from claimsense.paths import app_root

_PLACEHOLDERS = {"", "REPLACE_ME", "sk-your-key-here"}


class ConfigError(RuntimeError):
    """Raised with a message that never contains the secret value."""


def load_dotenv(path: Path | None = None) -> None:
    """Load KEY=VALUE lines into os.environ without overriding values that are
    already set (so real environment and CI secrets always win)."""
    path = path or app_root() / ".env"
    if not path.is_file():
        return
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


@dataclass(frozen=True)
class Settings:
    openai_api_key: str = field(repr=False)  # repr=False keeps it out of logs
    model: str
    model_timeout_s: float

    def __repr__(self) -> str:  # explicit, never includes the key
        return f"Settings(model={self.model!r}, model_timeout_s={self.model_timeout_s})"


def get_settings(*, require_api_key: bool = True) -> Settings:
    load_dotenv()
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if require_api_key and key in _PLACEHOLDERS:
        raise ConfigError(
            "OPENAI_API_KEY is not set. Put your key in ClaimSense/.env "
            "(see .env.example) or export it in the environment."
        )
    try:
        timeout = float(os.environ.get("CLAIMSENSE_MODEL_TIMEOUT_S", "30"))
    except ValueError as exc:
        raise ConfigError("CLAIMSENSE_MODEL_TIMEOUT_S must be a number") from exc
    if timeout <= 0:
        raise ConfigError("CLAIMSENSE_MODEL_TIMEOUT_S must be positive")
    return Settings(
        openai_api_key=key,
        model=os.environ.get("CLAIMSENSE_MODEL", "gpt-4.1").strip(),
        model_timeout_s=timeout,
    )
