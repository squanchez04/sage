from dataclasses import dataclass

import asyncpg

@dataclass
class ToolContext:
    """What the app gives every tool. The LLM never sees it."""
    db: asyncpg.Pool
    proposed: list[dict] | None = None   # fixes proposed for this question, None when nobody can approve one
