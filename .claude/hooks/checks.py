"""PostToolUse hook: lint and type-check after every file edit.

Runs `ruff check app tests` and `mypy app` from the project root. If either fails,
the combined output goes to stderr and we exit 2, which Claude Code feeds back to
the agent so it can fix the problem.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

CHECKS = [
    ["-m", "ruff", "check", "app", "tests"],
    ["-m", "mypy", "app"],
]


def project_python() -> str:
    """Prefer the project's venv (where ruff and mypy are installed)."""
    for candidate in (ROOT / ".venv" / "bin" / "python", ROOT / ".venv" / "Scripts" / "python.exe"):
        if candidate.exists():
            return str(candidate)
    return sys.executable


def main() -> int:
    python = project_python()
    failures: list[str] = []
    for args in CHECKS:
        result = subprocess.run(
            [python, *args], cwd=ROOT, capture_output=True, text=True, check=False
        )
        if result.returncode != 0:
            command = " ".join(args[1:]) if args[0] == "-m" else " ".join(args)
            failures.append(f"$ {command}\n{result.stdout}{result.stderr}".rstrip())

    if failures:
        print("Checks failed after your edit:\n\n" + "\n\n".join(failures), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
