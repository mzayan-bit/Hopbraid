"""Local framework entry points. No model, tool catalog connection or execution worker."""

import asyncio
import json
from pathlib import Path
from typing import TypedDict

from agents import function_tool, set_tracing_disabled
from agents.tool_context import ToolContext
from langgraph.graph import END, START, StateGraph

from hopbraid.sdk import plan_json


class State(TypedDict, total=False):
    request: str
    plan: str


def compile_node(state: State) -> State:
    return {"plan": plan_json(state["request"].encode())}


@function_tool(failure_error_function=None)
async def plan_metadata(request_json: str) -> str:
    """Compile a serialized Hopbraid PlanRequest without dispatching any operations."""
    return plan_json(request_json.encode())


async def main():
    set_tracing_disabled(True)
    raw = Path(__file__).with_name("lookup.json").read_text()
    graph = StateGraph(State)
    graph.add_node("compile", compile_node)
    graph.add_edge(START, "compile")
    graph.add_edge("compile", END)
    result = await graph.compile().ainvoke({"request": raw})
    args = json.dumps({"request_json": raw})
    wrapped = await plan_metadata.on_invoke_tool(
        ToolContext(
            context=None, tool_name=plan_metadata.name, tool_call_id="fixture", tool_arguments=args
        ),
        args,
    )
    if result["plan"] != wrapped or wrapped != plan_json(raw.encode()):
        raise RuntimeError("framework plan mismatch")
    print("Both wrappers match the SDK", json.loads(wrapped)["operations"])


if __name__ == "__main__":
    asyncio.run(main())
