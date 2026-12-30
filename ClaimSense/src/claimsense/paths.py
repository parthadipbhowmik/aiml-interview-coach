"""Where data lives. Works from a source checkout and from an installed package."""

from __future__ import annotations

import os
from pathlib import Path


def app_root() -> Path:
    """CLAIMSENSE_ROOT if set; else the source checkout; else the working directory."""
    if env := os.environ.get("CLAIMSENSE_ROOT"):
        return Path(env)
    checkout = Path(__file__).resolve().parents[2]
    return checkout if (checkout / "data/synthetic").is_dir() else Path.cwd()
