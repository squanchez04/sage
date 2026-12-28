import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal
from agent import run_agent, stream_agent
import json
from fastapi.responses import StreamingResponse

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"))

@app.get("/")
async def index() -> FileResponse:
    return FileResponse("static/index.html")

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    services: Literal["checkout","payments"] | None = None

class AskResponse(BaseModel):
    answer: str

@app.get("/health")
async def health() -> dict[str, str]:
    return {"status":"ok"}

@app.post("/ask")
async def ask(req: AskRequest) -> AskResponse:
    try:
        async with asyncio.timeout(60):
            res = await run_agent(req.question)
    except TimeoutError:
        raise HTTPException(504)
    return AskResponse(answer=res)

@app.post("/ask/stream")
async def ask_stream(req: AskRequest) -> StreamingResponse:
    async def events():
        async for event in stream_agent(req.question):
            yield f"data: {json.dumps(event)}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream")

