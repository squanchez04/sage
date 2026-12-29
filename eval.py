import asyncio
from agent import stream_agent
from context import ToolContext
from db import open_db

CASES = [
    {"q": "Why is checkout failing, and how do I fix it?",
     "must": ["DB_POOL_SIZE", "50", "80"], "must_not": ["—"], "tools": {"search_logs", "list_deploys", "search_runbooks"}},
    {"q": "What changed in checkout's last deploy?",
     "must": ["v42", "DB_POOL_SIZE"], "must_not": ["—"], "tools": {"list_deploys"}},
    {"q": "How do I bake bread?",
     "must": [], "must_not": ["flour", "yeast", "—"], "tools": set()},
]
RUNS = 3

async def ask(ctx: ToolContext, question: str) -> tuple[str, list[str]]:
    answer, tools = "", []
    async for event in stream_agent(ctx, question):
        if event["type"] == "tool":
            tools.append(event["name"])
            answer = ""  # text before a tool call is a note, not the answer
        elif event["type"] in ("answer", "answer_delta"):
            answer += event["text"]
        elif event["type"] == "error":
            answer += f"AGENT_ERROR: {event['text']}"
    return answer, tools

def check(case: dict, answer: str, tools: list[str]) -> list[str]:
    problems = []
    if not answer.strip():
        problems.append("empty answer")
    for text in case.get("must_not", []):
        if text.lower() in answer.lower():
            problems.append(f"should not mention {text!r}")
    for text in case["must"]:
        if text.lower() not in answer.lower():
            problems.append(f"missing {text!r}")
    if set(tools) != case["tools"]:
        problems.append(f"wrong tools: {tools}")
    if tools.count("search_runbooks") > 1:
        problems.append("searched runbooks more than once")
    if "AGENT_ERROR:" in answer:
        problems.append("agent returned an error")
    return problems

async def main():
    async with open_db() as db:
        ctx = ToolContext(db=db)
        for case in CASES:
            passed = 0
            for _ in range(RUNS):
                answer, tools = await ask(ctx, case["q"])
                problems = check(case, answer, tools)
                if problems:
                    print("  FAIL:", problems)
                else:
                    passed += 1
            print(f"{passed}/{RUNS}  {case['q']}")

if __name__ == "__main__":
    asyncio.run(main())