"""Read-only stdio subset of the lab's MCP surface."""

import json
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
mapping = json.loads((ROOT / "knowledge-base/api-mapping.json").read_text())
server = FastMCP("migration-lab")


@server.tool()
def knowledge_search(query: str) -> list[str]:
    """Find operation names across the Pascal and C# mapping."""
    return [
        a["id"] for a in mapping["apis"] if query.casefold() in json.dumps(a).casefold()
    ]


@server.tool()
def knowledge_get_mapping(api_id: Literal["public.list_due", "Send"]) -> dict:
    """Read one operation contract, including shared limits."""
    return dict(mapping, apis=[a for a in mapping["apis"] if a["id"] == api_id])


@server.tool()
def lab_evidence(case: Literal["normal", "empty", "boundary", "multi"]) -> list[dict]:
    """Read the reviewed synthetic Legacy events for one case."""
    return [
        json.loads(line)
        for line in (ROOT / "fixtures" / (case + ".jsonl")).read_text().splitlines()
    ]


if __name__ == "__main__":
    server.run(transport="stdio")
