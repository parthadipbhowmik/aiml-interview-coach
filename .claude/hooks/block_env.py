"""PreToolUse hook: stop the agent from reading the .env file (it holds secrets).

Claude Code passes the tool call as JSON on stdin. Exit code 2 blocks the call and
shows whatever we print to stderr back to the agent as the reason.
"""
from __future__ import annotations

import json
import sys


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError as err:
        print(f"block_env: could not parse hook input: {err}", file=sys.stderr)
        return 1  # non-blocking error, still visible

    path = payload.get("tool_input", {}).get("file_path", "")

    # .env.example is a safe template with no real secrets, so it stays readable.
    if ".env" in path and ".env.example" not in path:
        print(
            f"Blocked: reading '{path}' is not allowed because .env holds secrets. "
            "Use .env.example to see which variables exist.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
