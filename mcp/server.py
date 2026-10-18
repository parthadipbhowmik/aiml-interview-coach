"""MCP server that serves the interview study guides in resources/.

Run it (stdio transport, which is what MCP clients such as Claude Code launch):
    python mcp/server.py
"""
from __future__ import annotations

from pathlib import Path

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

RESOURCES_DIR = Path(__file__).resolve().parent.parent / "resources"

mcp = FastMCP("interview-guides")


def _guides() -> dict[str, Path]:
    """Map each guide name (file name without .md) to its path."""
    return {path.stem: path for path in sorted(RESOURCES_DIR.glob("*.md"))}


@mcp.tool
def list_guides() -> list[str]:
    """List the available study guide names."""
    return list(_guides())


@mcp.tool
def get_guide(name: str) -> str:
    """Return the full markdown of one guide, e.g. get_guide("ml-case-guide")."""
    guides = _guides()
    # Look the name up in the known guides (never build a path from it), so input
    # like "../.env" can't escape the resources/ folder.
    path = guides.get(name.removesuffix(".md"))
    if path is None:
        raise ToolError(f"No guide named '{name}'. Available guides: {', '.join(guides)}")
    return path.read_text(encoding="utf-8")


if __name__ == "__main__":
    mcp.run()
