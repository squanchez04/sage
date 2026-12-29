import os
import secrets
from typing import Literal

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import AwareDatetime, BaseModel, Field

load_dotenv()
LOGS_API_KEY = os.environ["LOGS_API_KEY"]   
router = APIRouter()

class LogEntry(BaseModel):
    ts: AwareDatetime                        # must include a time zone
    level: Literal["INFO","WARN","ERROR"]
    message: str = Field(min_length=1, max_length=2000)

class LogBatch(BaseModel):
    logs: list[LogEntry] = Field(min_length=1, max_length=100)

async def check_key(authorization: str = Header(default="")) -> str:
    expected = f"Bearer {LOGS_API_KEY}"
    # using compare digest instead of "==" to avoid timing attack
    # the "==" returns as soon as the first character fails, but the compare_digest returns at the same fixed time
    if not secrets.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(401, detail="Invalid API key")                         
    return "checkout"                        # this key belongs to checkout service

@router.post("/logs", status_code=201)
async def add_logs(batch: LogBatch, request: Request,
                   service: str = Depends(check_key)) -> dict[str, int]:
    rows = [(service, e.level, e.message, e.ts) for e in batch.logs]         # one tuple per log, in column order
    await request.app.state.db.executemany(
        "INSERT INTO logs (service, level, message, ts) VALUES ($1, $2, $3, $4)", rows)
    return {"saved": len(rows)}


