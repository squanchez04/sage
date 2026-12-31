import json, asyncio
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app.agent.agent import run_agent, stream_agent
from fastapi.responses import StreamingResponse
from app.limits import UsageLimiter
from typing import Literal
from contextlib import asynccontextmanager
from app.api.logs import router as logs_router
from app.api.deploys import router as deploys_router
from app.api.demo import router as demo_router
from app.api.fixes import FIXES_ON, router as fixes_router
from app.agent.context import ToolContext
from app.db import open_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with open_db() as pool:
        app.state.db = pool
        app.state.ctx = ToolContext(db=pool)
        yield

app = FastAPI(lifespan=lifespan)
app.include_router(logs_router)
app.include_router(deploys_router)
app.include_router(demo_router)
app.include_router(fixes_router)
limiter = UsageLimiter()

app.mount("/static", StaticFiles(directory="static"))

@app.get("/")
async def index() -> FileResponse:
    return FileResponse("static/index.html")

class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    history: list[Message] = Field(default_factory=list, max_length=10)

async def check_limit(req: AskRequest, request: Request) -> None:
    visitor = request.headers.get("cf-connecting-ip")
    if visitor is None:
        visitor = request.client.host if request.client else "unknown"
    problem = limiter.use(visitor)
    if problem:
        raise HTTPException(429, detail=problem)

# can be removed later as we are streaming the llm responses now using /ask/stream endpoint
class AskResponse(BaseModel):
    answer: str

@app.get("/health")
async def health() -> dict[str, str]:
    return {"status":"ok"}

# can be removed later as we are streaming the llm responses now using /ask/stream endpoint
@app.post("/ask", dependencies=[Depends(check_limit)])
async def ask(req: AskRequest, request: Request) -> AskResponse:
    try:
        async with asyncio.timeout(60):
            history = [m.model_dump() for m in req.history]
            res = await run_agent(request.app.state.ctx, req.question, history)
    except TimeoutError:
        raise HTTPException(504)
    return AskResponse(answer=res)

@app.post("/ask/stream", dependencies=[Depends(check_limit)])
async def ask_stream(req: AskRequest, request: Request) -> StreamingResponse:
    async def events():
        try:
            async with asyncio.timeout(60):
                history = [m.model_dump() for m in req.history]
                # a new context for each question, because the fixes it proposes belong to this visitor
                ctx = ToolContext(db=request.app.state.db, proposed=[] if FIXES_ON else None)
                async for event in stream_agent(ctx, req.question, history):
                    yield f"data: {json.dumps(event)}\n\n"
        except TimeoutError:
            error = {"type": "error", "text": "Sage ran out of time."}
            yield f"data: {json.dumps(error)}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream")

