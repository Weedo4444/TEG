"""LangGraph loop: the Coder writes, the verifier checks, and failures go back to the Coder.

START -> code -> verify -> END            (verified, or max_rounds reached)
                    |
                    +----> code           (failed and rounds remain)
"""

from __future__ import annotations

import operator
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from hdloop.agents.coder import write_code
from hdloop.schemas import CodeBundle, HdlSpec
from hdloop.verify import VerificationReport, verify_bundle

if TYPE_CHECKING:
    from langchain_core.runnables import Runnable, RunnableConfig

Verifier = Callable[[HdlSpec, CodeBundle], VerificationReport]


class Attempt(BaseModel):
    """One round of the loop: what the Coder wrote and what the verifier said."""

    round: int
    bundle: CodeBundle
    report: VerificationReport


class LoopState(TypedDict, total=False):
    spec: HdlSpec
    max_rounds: int
    rounds: int
    bundle: CodeBundle
    report: VerificationReport
    feedback: str
    attempts: Annotated[list[Attempt], operator.add]


class LoopResult(BaseModel):
    """Final outcome of a run. `bundle` is the last attempt, verified or not."""

    spec: HdlSpec
    bundle: CodeBundle
    report: VerificationReport
    rounds: int
    attempts: list[Attempt]

    @property
    def verified(self) -> bool:
        return self.report.verified


def build_graph(coder: Runnable[dict[str, str], CodeBundle], verifier: Verifier = verify_bundle):
    """Compile the Coder <-> verifier loop. `coder` and `verifier` are injected for testing."""

    def code_node(state: LoopState) -> dict[str, Any]:
        bundle = write_code(
            state["spec"],
            coder,
            previous=state.get("bundle"),
            feedback=state.get("feedback", ""),
        )
        return {"bundle": bundle, "rounds": state["rounds"] + 1}

    def verify_node(state: LoopState) -> dict[str, Any]:
        report = verifier(state["spec"], state["bundle"])
        attempt = Attempt(round=state["rounds"], bundle=state["bundle"], report=report)
        return {
            "report": report,
            "feedback": "" if report.verified else report.feedback(),
            "attempts": [attempt],
        }

    def route(state: LoopState) -> str:
        if state["report"].verified or state["rounds"] >= state["max_rounds"]:
            return END
        return "code"

    graph = StateGraph(LoopState)
    graph.add_node("code", code_node)
    graph.add_node("verify", verify_node)
    graph.add_edge(START, "code")
    graph.add_edge("code", "verify")
    graph.add_conditional_edges("verify", route, {"code": "code", END: END})
    return graph.compile()


def run_loop(
    spec: HdlSpec,
    coder: Runnable[dict[str, str], CodeBundle],
    *,
    max_rounds: int,
    verifier: Verifier = verify_bundle,
    config: RunnableConfig | None = None,
) -> LoopResult:
    """Run the loop for at most `max_rounds` Coder attempts."""
    if max_rounds < 1:
        raise ValueError("max_rounds must be at least 1")
    graph = build_graph(coder, verifier)
    final = graph.invoke(
        {"spec": spec, "max_rounds": max_rounds, "rounds": 0, "feedback": "", "attempts": []},
        config={"recursion_limit": 2 * max_rounds + 5, **(config or {})},
    )
    return LoopResult(
        spec=spec,
        bundle=final["bundle"],
        report=final["report"],
        rounds=final["rounds"],
        attempts=final["attempts"],
    )
