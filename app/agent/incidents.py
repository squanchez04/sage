import asyncio
from typing import Literal

import asyncpg
from pydantic import AwareDatetime, BaseModel, Field

from app.agent.context import ToolContext
from app.db import open_db

class SearchLogsArgs(BaseModel):
    service: str | None = Field(default=None, description="Exact service name, e.g. 'checkout'. Leave out for all services.")
    level: Literal["INFO", "WARN", "ERROR"] | None = Field(default=None, description="Leave out for all levels.")
    since: AwareDatetime | None = Field(default=None, description="Only logs from this time on, e.g. '2026-12-28T10:00:00Z'. Leave out unless the question gives a time.")
    limit: int = Field(default=100, ge=1, le=300)      # one error can fill dozens of lines, and Sage needs the lines before it

class ListDeploysArgs(BaseModel):
    service: str | None = Field(default=None, description="Exact service name, e.g. 'checkout'. Leave out for all services.")
    limit: int = Field(default=10, ge=1, le=50)                                       

def format_rows(rows: list[asyncpg.Record]) -> str:
    if not rows:
        return "No rows found"
    return "\n".join(" | ".join(str(v) for v in row.values()) for row in rows)

async def search_logs(ctx: ToolContext, args: SearchLogsArgs) -> str:
    rows = await ctx.db.fetch(
        """
        SELECT to_char(ts AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS "UTC"') AS time, service, level, message FROM logs
        WHERE ($1::text IS NULL OR service = $1)
          AND ($2::text IS NULL OR level = $2)            
          AND ($3::timestamptz IS NULL OR ts >= $3)
        ORDER BY ts DESC
        LIMIT $4
        """,
        args.service, args.level, args.since, args.limit)
    return format_rows(rows)

async def list_deploys(ctx: ToolContext, args: ListDeploysArgs) -> str:
    rows = await ctx.db.fetch(
        """
        SELECT to_char(ts AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS "UTC"') AS time, service, version, change FROM deploys
        WHERE ($1::text IS NULL OR service = $1)
        ORDER BY ts DESC
        LIMIT $2
        """,
        args.service, args.limit)
    return format_rows(rows)

async def main() -> None:
    async with open_db() as db:
        ctx = ToolContext(db=db)
        print(await search_logs(ctx, SearchLogsArgs(service="checkout", level="ERROR")))
        print("---")
        print(await search_logs(ctx, SearchLogsArgs(service="' OR 1=1 --")))
        print("---")
        print(await list_deploys(ctx, ListDeploysArgs(service="checkout")))

if __name__ == "__main__":
    asyncio.run(main())