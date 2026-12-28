from pydantic import BaseModel, Field, ValidationError
import os
from openai import AsyncOpenAI
from dotenv import load_dotenv
import sqlite3, asyncio
from collections.abc import AsyncIterator

load_dotenv()
class SearchDBArgs(BaseModel):
    query: str = Field(min_length=2, max_length=1000, description="A read only SQL query")

def query_db(sql: str) -> str:
    conn = sqlite3.connect("file:incidents.db?mode=ro", uri=True)
    try:
        rows = conn.execute(sql).fetchmany(50)
        return str(rows) if rows else "No rows found"
    except sqlite3.Error as e:
        return f"SQL error: {e}"
    finally:
        conn.close()

async def search_db(args: SearchDBArgs) -> str:
    return await asyncio.to_thread(query_db, args.query)

TOOLS = {
    "search_db": (SearchDBArgs, search_db),
}

async def run_tool(name: str, raw_args: str) -> str:
    # execute the db call
    if name not in TOOLS:
        return f"Unknown tool: {name}"
    schema, func = TOOLS[name]
    try:
        args = SearchDBArgs.model_validate_json(raw_args)
    except ValidationError as e:
        return f"Invalid arguments: {e}"
    return await func(args)

tools = [
    {
        "type": "function",
        "function": {
            "name": "search_db",
            "description": "Run a read-only SQLite query. Tables: logs(ts, service, level, message), deploys(ts, service, version, change)",
            "parameters": SearchDBArgs.model_json_schema()
        }
    }
]

client = AsyncOpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com")

async def run_agent(question: str, max_steps: int=8) -> str:
    messages = [
        { "role": "system", "content": "You investigate incidents. Use tools whenever needed for answers. "
            "Separate facts found by tools from assumptions. Never state an assumption as fact." },
        { "role": "user", "content": question }
    ]

    for _ in range(max_steps):
        resp = await client.chat.completions.create(
            model="deepseek-flash", messages=messages, tools=tools
        )
        msg = resp.choices[0].message
        messages.append(msg)
        if not msg.tool_calls:
            return msg.content or ""
        
        for call in msg.tool_calls:
            result = await run_tool(call.function.name, call.function.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    return f"Stopped: too many steps"        


async def stream_agent(question: str, max_steps: int=8) -> AsyncIterator[dict]:
    messages = [
        { "role": "system", "content": "You investigate incidents. Use tools whenever needed for answers. "
            "Separate facts found by tools from assumptions. Never state an assumption as fact. "
            "Don't repeat a query for data you already have" },
        { "role": "user", "content": question }
    ]

    for _ in range(max_steps):
        resp = await client.chat.completions.create(
            model="deepseek-flash", messages=messages, tools=tools
        )
        msg = resp.choices[0].message
        messages.append(msg)
        if not msg.tool_calls:
            yield {"type": "answer", "text": msg.content or ""}
            return
        
        for call in msg.tool_calls:
            yield {"type": "tool", "name": call.function.name, "args": call.function.arguments}
            result = await run_tool(call.function.name, call.function.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    yield {"type": "error", "text": "Stopped to many steps"}

