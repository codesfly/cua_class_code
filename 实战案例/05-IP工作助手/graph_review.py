"""W11：LangGraph 持久化审批，interrupt 节点纯净，模拟副作用只在下游。"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from project import decide, digest, read, request_review


class State(TypedDict, total=False):
    task: str
    content_hash: str
    decision: str
    result: dict


def build(workdir: Path | str, saver):
    def review(state: State) -> dict:
        value = interrupt(
            {
                "task": state["task"],
                "hash": state["content_hash"],
                "scope": "local simulation",
            }
        )
        if value not in {"approve", "reject"}:
            raise ValueError("invalid decision")
        return {"decision": value}

    def execute(state: State) -> dict:
        result = decide(
            workdir,
            state["task"],
            state["decision"],
            state["content_hash"],
            allow_replay=True,
        )
        return {"result": result}

    graph = StateGraph(State)
    graph.add_node("review", review)
    graph.add_node("execute", execute)
    graph.add_edge(START, "review")
    graph.add_edge("review", "execute")
    graph.add_edge("execute", END)
    return graph.compile(checkpointer=saver)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--decision", choices=["approve", "reject"])
    parser.add_argument("--hash")
    args = parser.parse_args()

    try:
        config = {"configurable": {"thread_id": args.task}}
        with SqliteSaver.from_conn_string(str(args.workdir / "graph.sqlite")) as saver:
            graph = build(args.workdir, saver)
            snapshot = graph.get_state(config)
            if args.decision:
                if not snapshot.values or not snapshot.next:
                    raise ValueError("unknown or already completed task")
                expected_hash = snapshot.values["content_hash"]
                if (
                    args.hash != expected_hash
                    or digest(read(args.workdir / "package.json")) != expected_hash
                ):
                    raise ValueError("stale or mismatched content")
                result = graph.invoke(Command(resume=args.decision), config)
                print(result["result"])
            else:
                if snapshot.values:
                    raise ValueError("task exists; inspect original hash and resume explicitly")
                request = request_review(args.workdir, args.task)
                graph.invoke({"task": args.task, "content_hash": request["hash"]}, config)
                print({"task": args.task, "status": "waiting", "hash": request["hash"]})
    except Exception as error:
        parser.exit(1, f"[停] {type(error).__name__}: {error}\n")


if __name__ == "__main__":
    main()
