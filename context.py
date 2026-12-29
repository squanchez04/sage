from dataclasses import dataclass

import asyncpg

@dataclass
class ToolContext:
    """What the app gives every tool. The LLM never sees it."""
    db: asyncpg.Pool
