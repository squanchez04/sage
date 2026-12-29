from pydantic import BaseModel, Field, ValidationError
from openai import AsyncOpenAI
from dotenv import load_dotenv
from collections.abc import AsyncIterator
import sqlite3, asyncio, os
from runbooks import search

load_dotenv()

MODEL = "deepseek-flash"
SYSTEM_PROMPT = (
    "You investigate incidents. Use tools whenever needed for answers. "
    "Only help with incidents, services, logs, deploys and runbooks. "
    "For anything else, say in one sentence that you can't help with it. Don't answer the question. "
    "Separate facts found by tools from assumptions. Never state an assumption as fact. "
    "Intent and causes the data doesn't show, such as whether a change was a mistake, are assumptions. "
    "Before recommending a fix, search the runbooks once per problem. "
    "If none matches the problem, say so. "
    "Don't repeat a query or search for data you already have. "
    "Keep your tone very natural, like day to day human conversation."
)

class SearchDBArgs(BaseModel):
    sql: str = Field(min_length=2, max_length=1000, description="A read-only SQLite query")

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
    return await asyncio.to_thread(query_db, args.sql)

class SearchRunbooksArgs(BaseModel):
    query: str = Field(min_length=2, max_length=500, description="The symptom or error message, e.g. 'connection pool exhausted'")

async def search_runbooks(args: SearchRunbooksArgs) -> str:
    results = await asyncio.to_thread(search, args.query)
    if not results:
        return "No matching runbook found"
    return "\n\n---\n\n".join(doc for _, doc in results)

TOOL_HANDLERS = {
    "search_db": (SearchDBArgs, search_db),
    "search_runbooks": (SearchRunbooksArgs, search_runbooks)
}

async def run_tool(name: str, raw_args: str) -> str:
    # execute the db call
    if name not in TOOL_HANDLERS:
        return f"Unknown tool: {name}"
    schema, func = TOOL_HANDLERS[name]
    try:
        args = schema.model_validate_json(raw_args)
    except ValidationError as e:
        return f"Invalid arguments: {e}"
    return await func(args)

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_db",
            "description": "Run a read-only SQLite query. Tables: logs(ts, service, level, message), deploys(ts, service, version, change)",
            "parameters": SearchDBArgs.model_json_schema()
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_runbooks",
            "description": "Search the runbooks for the documented fix for a problem. Returns the matching runbooks, or says that none matched.",
            "parameters": SearchRunbooksArgs.model_json_schema()
        }
    }
]

client = AsyncOpenAI(api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com")

# can be removed later as we are streaming the llm responses now using /ask/stream endpoint
async def run_agent(question: str, max_steps: int = 8) -> str:
    messages = [
        { "role": "system", "content": SYSTEM_PROMPT },
        { "role": "user", "content": question }
    ]

    for _ in range(max_steps):
        resp = await client.chat.completions.create(
            model=MODEL, messages=messages, tools=TOOL_SCHEMAS
        )
        msg = resp.choices[0].message
        messages.append(msg)
        if not msg.tool_calls:
            return msg.content or ""
        
        for call in msg.tool_calls:
            result = await run_tool(call.function.name, call.function.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    return f"Stopped: too many steps"        


async def stream_agent(question: str, max_steps: int = 8) -> AsyncIterator[dict]:
    messages = [
        { 
            "role": "system", 
            "content": SYSTEM_PROMPT
        },
        { 
            "role": "user", 
            "content": question 
        }
    ]

    for _ in range(max_steps):
        resp = await client.chat.completions.create(
            model=MODEL, messages=messages, tools=TOOL_SCHEMAS
        )
        
        msg = resp.choices[0].message
        messages.append(msg)
        if not msg.tool_calls:
            yield {"type": "answer", "text": msg.content or ""}
            return

        # only reached when the LLM wants a tool
        thinking = getattr(msg, "reasoning_content", None) or msg.content
        if thinking:
            yield {"type": "thinking", "text": thinking}
        
        # get the result for all the tool calls and append into the message which would be sent back to the model
        # but here as we are calling the tools we are streaming the tool call and it's response to the client
        for call in msg.tool_calls:
            yield {"type": "tool", "name": call.function.name, "args": call.function.arguments}
            result = await run_tool(call.function.name, call.function.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    yield {"type": "error", "text": "Stopped to many steps"}

