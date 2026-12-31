"""Fixes that the LLM suggests and a person approves. The LLM can only save a suggestion:
nothing here changes checkout until someone clicks Approve."""
import os
from datetime import datetime
from typing import Literal
from uuid import UUID

import asyncpg
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.agent.context import ToolContext
from app.api.demo import CHECKOUT_URL, call_checkout

load_dotenv()
CONFIG_API_KEY = os.getenv("CONFIG_API_KEY", "")           # the same key as in checkout, empty turns fixes off
FIXES_ON = bool(CHECKOUT_URL and CONFIG_API_KEY)
router = APIRouter(prefix="/fixes")

class ProposeFixArgs(BaseModel):
    # the full list of what may ever be changed, whatever the LLM asks for
    service: Literal["checkout"]
    setting: Literal["DB_POOL_SIZE"]
    failing_value: int = Field(description="The setting's value during the newest errors")
    value: int = Field(ge=1, le=80, description="The new value, e.g. its last good value")
    reason: str = Field(min_length=5, max_length=200, description="One short sentence on why this fixes the problem")

class Fix(BaseModel):
    id: UUID                                               # random, so only the visitor who got it can approve it
    service: str
    setting: str
    old_value: int
    new_value: int
    reason: str
    status: Literal["pending", "expired", "rejected", "out_of_date", "approved", "applied", "failed"]
    outcome: Literal["errors_stopped", "still_failing", "no_logs"] | None

COLUMNS = """id, service, setting, old_value, new_value, reason, outcome,
    CASE WHEN status = 'pending' AND expires_at <= now() THEN 'expired' ELSE status END AS status"""

async def propose_fix(ctx: ToolContext, args: ProposeFixArgs) -> str:
    if ctx.proposed is None:
        return "Fixes can't be proposed here."
    if ctx.proposed:
        return "You already proposed a fix for this question."
    try:
        old_value = await current_value(seconds=5)
    except HTTPException as e:
        return f"Not saved, because the current value couldn't be read: {e.detail}"
    # the logs can be older than the last change, so check that they still describe the running service
    if old_value != args.failing_value:
        return f"Not saved, because {args.setting} was changed after these logs: it is {old_value} now, not {args.failing_value}."
    if old_value == args.value:
        return f"Not saved, because {args.setting} is already {old_value}."
    row = await ctx.db.fetchrow(
        f"""
        INSERT INTO fixes (service, setting, old_value, new_value, reason, expires_at)
        VALUES ($1, $2, $3, $4, $5, now() + interval '10 minutes')
        RETURNING {COLUMNS}
        """,
        args.service, args.setting, old_value, args.value, args.reason)
    ctx.proposed.append(Fix(**row).model_dump(mode="json"))
    return (f"Saved: {args.setting} on {args.service} from {old_value} to {args.value}. Nothing has changed yet. "
            "The page shows it with Approve and Reject.")

async def current_value(seconds: float) -> int:
    return (await call_checkout("GET", "/status", seconds)).size

async def apply_fix(fix: Fix) -> None:
    """The only place that changes a service."""
    await call_checkout("PUT", "/config", 20, json={fix.setting: fix.new_value},
                        headers={"Authorization": f"Bearer {CONFIG_API_KEY}"})

async def get_fix(db: asyncpg.Pool, fix_id: UUID) -> Fix:
    row = await db.fetchrow(f"SELECT {COLUMNS} FROM fixes WHERE id = $1", fix_id)
    if row is None:
        raise HTTPException(404, detail="There's no such fix.")
    return Fix(**row)

@router.post("/{fix_id}/approve")
async def approve(fix_id: UUID, request: Request) -> Fix:
    db = request.app.state.db
    fix = await get_fix(db, fix_id)
    if fix.status != "pending":
        return fix
    current = await current_value(seconds=10)              # if this fails, the fix stays pending and can be tried again

    # Of two clicks at the same time, only one gets the row back, so a fix is applied once.
    # If someone else changed the value after the proposal, the fix no longer fits.
    row = await db.fetchrow(
        f"""
        UPDATE fixes SET status = CASE WHEN old_value = $2 THEN 'approved' ELSE 'out_of_date' END,
                         decided_by = 'visitor', decided_at = now()
        WHERE id = $1 AND status = 'pending' AND expires_at > now()
        RETURNING {COLUMNS}
        """,
        fix_id, current)
    if row is None or row["status"] == "out_of_date":
        return await get_fix(db, fix_id)

    try:
        await apply_fix(Fix(**row))
        status = "applied"
    except HTTPException:
        status = "failed"
    await db.execute(
        "UPDATE fixes SET status = $2, applied_at = CASE WHEN $2 = 'applied' THEN now() END WHERE id = $1", fix_id, status)
    return await get_fix(db, fix_id)

@router.post("/{fix_id}/reject")
async def reject(fix_id: UUID, request: Request) -> Fix:
    db = request.app.state.db
    await db.execute(
        """
        UPDATE fixes SET status = 'rejected', decided_by = 'visitor', decided_at = now()
        WHERE id = $1 AND status = 'pending' AND expires_at > now()
        """,
        fix_id)
    return await get_fix(db, fix_id)

@router.get("/{fix_id}")
async def show(fix_id: UUID, request: Request) -> Fix:
    """The page asks for this after a fix was applied, until the logs show whether it worked."""
    db = request.app.state.db
    applied_at: datetime | None = await db.fetchval(
        """
        SELECT applied_at FROM fixes
        WHERE id = $1 AND status = 'applied' AND outcome IS NULL AND applied_at < now() - interval '35 seconds'
        """,
        fix_id)
    if applied_at:
        # Each log line sums up the 5 seconds before it, so the first 10 seconds can still hold old errors.
        await db.execute(
            """
            UPDATE fixes SET outcome = (
                SELECT CASE WHEN count(*) = 0 THEN 'no_logs'
                            WHEN bool_or(level = 'ERROR') THEN 'still_failing'
                            ELSE 'errors_stopped' END
                FROM logs
                WHERE logs.service = fixes.service
                  AND ts BETWEEN $2::timestamptz + interval '10 seconds' AND $2::timestamptz + interval '35 seconds'
            )
            WHERE id = $1
            """,
            fix_id, applied_at)
    return await get_fix(db, fix_id)
