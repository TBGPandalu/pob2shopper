from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from .pipeline import ShoppingPipeline
from .pob import PobInputError

mcp = FastMCP(
    "pob2shopper",
    instructions=(
        "Analyze a Path of Building 2 share URL, POB code, XML file, or XML text. "
        "Return deterministic build and shopping data. Treat fallback results as low confidence "
        "and never invent listings or prices."
    ),
)


@mcp.tool()
def pob2shopper_analyze(source: str, use_cache: bool = True) -> dict[str, Any]:
    """Analyze one PoB2 build and return a deterministic procurement report."""
    try:
        result = ShoppingPipeline().analyze(source, use_cache=use_cache)
        return {"ok": True, **result}
    except PobInputError as exc:
        return {
            "ok": False,
            "error_type": type(exc).__name__,
            "error": str(exc),
        }


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
