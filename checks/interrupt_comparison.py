"""Compare interrupt behavior across fresh processes with an isolated optional dependency."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


def phase(root: Path, action: str) -> None:
    def review(state: dict) -> dict:
        with (root / "entries").open("a") as audit:
            audit.write("entered\n")
        accepted = interrupt("Approve synthetic operation?")
        if accepted:
            with (root / "receipts").open("a") as audit:
                audit.write(str(state["record"]) + "\n")
        return {"approved": accepted}

    graph = StateGraph(dict)
    graph.add_node("review", review)
    graph.add_edge(START, "review")
    graph.add_edge("review", END)
    config = {"configurable": {"thread_id": "fixture"}}
    with SqliteSaver.from_conn_string(str(root / "graph.db")) as saver:
        compiled = graph.compile(checkpointer=saver)
        if action == "suspend":
            compiled.invoke({"record": 42}, config)
        elif action == "resume":
            compiled.invoke(Command(resume=True), config)
        elif compiled.get_state(config).next != ("review",):
            raise RuntimeError("missing pending operation")


def check() -> None:
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for action in ("suspend", "inspect", "resume"):
            subprocess.run([sys.executable, "-I", __file__, tmp, action], timeout=30, check=True)
            receipts = root / "receipts"
            if action != "resume" and receipts.exists():
                raise RuntimeError("unexpected write before approval")
        if receipts.read_text() != "42\n" or (root / "entries").read_text().splitlines() != [
            "entered",
            "entered",
        ]:
            raise RuntimeError("changed interrupt behavior")
        print("Restored without dispatch. Two entries, one authorized fixture effect.")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        check()
    else:
        phase(Path(sys.argv[1]), sys.argv[2])
