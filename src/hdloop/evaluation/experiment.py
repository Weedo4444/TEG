"""Experiment: run the whole pipeline on every task and grade the result with the reference.

The grading never uses the testbench that the Coder wrote. A design is correct only if it
passes the hand-written reference testbench of its task. The gap between "passed its own
testbench" and "passed the reference testbench" is the main thing this experiment measures.

The same code runs locally (no network) or as a LangSmith experiment with traces.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any

from langsmith import Client, evaluate
from pydantic import BaseModel

from hdloop.agents.spec import write_spec
from hdloop.evaluation.tasks import EvalTask
from hdloop.graph import Verifier, run_loop
from hdloop.tools import run_simulation, run_synthesis
from hdloop.verify import verify_bundle

if TYPE_CHECKING:
    from langchain_core.runnables import Runnable

    from hdloop.schemas import CodeBundle, HdlSpec

DEFAULT_DATASET = "hdloop-eval-v1"


def task_example(task: EvalTask) -> dict[str, Any]:
    """The dataset example for a task: the request in, the ground truth out."""
    return {
        "inputs": {"task_id": task.id, "description": task.description},
        "outputs": {
            "module_name": task.module_name,
            "reference_testbench": task.reference_testbench,
        },
        "metadata": {"task_id": task.id},
    }


def ensure_dataset(client: Client, tasks: list[EvalTask], name: str = DEFAULT_DATASET) -> str:
    """Create the LangSmith dataset from the tasks if it does not exist yet."""
    if not client.has_dataset(dataset_name=name):
        client.create_dataset(name, description="HDLoop tasks with reference testbenches")
        client.create_examples(dataset_name=name, examples=[task_example(task) for task in tasks])
    return name


def build_target(
    spec_agent: Runnable[dict[str, str], HdlSpec],
    coder: Runnable[dict[str, str], CodeBundle],
    *,
    max_rounds: int,
    verifier: Verifier = verify_bundle,
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """The function under test: request in, final design and loop statistics out."""

    def target(inputs: dict[str, Any]) -> dict[str, Any]:
        try:
            spec = write_spec(inputs["description"], spec_agent)
            result = run_loop(spec, coder, max_rounds=max_rounds, verifier=verifier)
        except Exception as error:  # noqa: BLE001 - one failed task must not stop the experiment
            return {"design": "", "error": f"{type(error).__name__}: {error}", "rounds": 0}
        return {
            "design": result.bundle.design,
            "testbench": result.bundle.testbench,
            "module_name": spec.module_name,
            "rounds": result.rounds,
            "own_testbench_verified": result.verified,
            "round_summaries": [attempt.report.summary() for attempt in result.attempts],
            "round_feedback": [attempt.report.feedback()[:1500] for attempt in result.attempts],
        }

    return target


def _score(key: str, value: bool | float) -> dict[str, Any]:
    return {"key": key, "score": float(value)}


def passes_reference_tb(outputs: dict, reference_outputs: dict) -> dict:
    """1 if the design passes the hand-written reference testbench."""
    design = outputs.get("design", "")
    if not design:
        return _score("passes_reference_tb", False)
    result = run_simulation(design, reference_outputs["reference_testbench"])
    return _score("passes_reference_tb", result.passed)


def compiles_with_reference_tb(outputs: dict, reference_outputs: dict) -> dict:
    """1 if the design at least compiles together with the reference testbench."""
    design = outputs.get("design", "")
    if not design:
        return _score("compiles_with_reference_tb", False)
    result = run_simulation(design, reference_outputs["reference_testbench"])
    return _score("compiles_with_reference_tb", result.compiled)


def synthesizes(outputs: dict, reference_outputs: dict) -> dict:
    """1 if yosys synthesizes the design under the module name the request asked for."""
    design = outputs.get("design", "")
    if not design:
        return _score("synthesizes", False)
    return _score(
        "synthesizes", run_synthesis(design, top=reference_outputs["module_name"]).synthesized
    )


def own_testbench_passed(outputs: dict, reference_outputs: dict | None = None) -> dict:
    """1 if the verifier accepted the design against the Coder's own testbench."""
    return _score("own_testbench_passed", outputs.get("own_testbench_verified", False))


def false_positive(outputs: dict, reference_outputs: dict) -> dict:
    """1 if the pipeline called the design verified but the reference testbench rejects it."""
    if not outputs.get("own_testbench_verified", False):
        return _score("false_positive", False)
    return _score("false_positive", passes_reference_tb(outputs, reference_outputs)["score"] == 0)


def false_alarm(outputs: dict, reference_outputs: dict) -> dict:
    """1 if the pipeline rejected a design that the reference testbench accepts.

    This is the opposite error to a false positive: the design is right and the Coder's own
    testbench is wrong, so the loop spends rounds (or gives up) on a good design.
    """
    if not outputs.get("design") or outputs.get("own_testbench_verified", False):
        return _score("false_alarm", False)
    return _score("false_alarm", passes_reference_tb(outputs, reference_outputs)["score"] == 1)


def rounds_used(outputs: dict, reference_outputs: dict | None = None) -> dict:
    return _score("rounds_used", outputs.get("rounds", 0))


EVALUATORS = [
    passes_reference_tb,
    compiles_with_reference_tb,
    synthesizes,
    own_testbench_passed,
    false_positive,
    false_alarm,
    rounds_used,
]


class TaskRow(BaseModel):
    """Scores of one task, for the table and the JSON file."""

    task_id: str
    repetition: int = 0
    scores: dict[str, float]
    error: str = ""
    round_summaries: list[str] = []
    round_feedback: list[str] = []


def run_experiment(
    tasks: list[EvalTask],
    spec_agent: Runnable[dict[str, str], HdlSpec],
    coder: Runnable[dict[str, str], CodeBundle],
    *,
    max_rounds: int,
    prefix: str,
    langsmith: bool = False,
    dataset_name: str = DEFAULT_DATASET,
    concurrency: int = 1,
    repetitions: int = 1,
    verifier: Verifier = verify_bundle,
    metadata: dict[str, Any] | None = None,
) -> list[TaskRow]:
    """Run the experiment. With `langsmith=True` it is uploaded as a LangSmith experiment."""
    target = build_target(spec_agent, coder, max_rounds=max_rounds, verifier=verifier)
    if langsmith:
        return _run_on_langsmith(
            tasks, target, max_rounds, prefix, dataset_name, concurrency, repetitions, metadata
        )
    jobs = [task for task in tasks for _ in range(repetitions)]
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        rows = list(pool.map(lambda task: _run_locally(task, target), jobs))
    seen: dict[str, int] = {}
    for row in rows:
        row.repetition = seen.get(row.task_id, 0)
        seen[row.task_id] = row.repetition + 1
    return rows


def _run_locally(task: EvalTask, target: Callable[[dict[str, Any]], dict[str, Any]]) -> TaskRow:
    """Run one task without any network access other than the model's."""
    example = task_example(task)
    outputs = target(example["inputs"])
    scores = {}
    for evaluator in EVALUATORS:
        result = evaluator(outputs, example["outputs"])
        scores[result["key"]] = result["score"]
    return TaskRow(
        task_id=task.id,
        scores=scores,
        error=outputs.get("error", ""),
        round_summaries=outputs.get("round_summaries", []),
        round_feedback=outputs.get("round_feedback", []),
    )


def _run_on_langsmith(
    tasks: list[EvalTask],
    target: Callable[[dict[str, Any]], dict[str, Any]],
    max_rounds: int,
    prefix: str,
    dataset_name: str,
    concurrency: int,
    repetitions: int,
    metadata: dict[str, Any] | None,
) -> list[TaskRow]:
    """Run as a LangSmith experiment: traces, per-task scores and a comparable experiment."""
    results = evaluate(
        target,
        data=ensure_dataset(Client(), tasks, dataset_name),
        evaluators=EVALUATORS,
        experiment_prefix=prefix,
        max_concurrency=concurrency,
        num_repetitions=repetitions,
        metadata={"max_rounds": max_rounds, **(metadata or {})},
    )
    rows = []
    for row in results:
        outputs = row["run"].outputs or {}
        rows.append(
            TaskRow(
                task_id=row["example"].inputs["task_id"],
                scores={
                    item.key: float(item.score) for item in row["evaluation_results"]["results"]
                },
                error=outputs.get("error", ""),
                round_summaries=outputs.get("round_summaries", []),
                round_feedback=outputs.get("round_feedback", []),
            )
        )
    return sorted(rows, key=lambda r: r.task_id)


def summarize(rows: list[TaskRow]) -> dict[str, float]:
    """Aggregate numbers for a report: rates over all tasks and the mean number of rounds."""
    count = len(rows) or 1

    def rate(key: str) -> float:
        return sum(row.scores.get(key, 0.0) for row in rows) / count

    return {
        "tasks": float(len(rows)),
        "passes_reference_tb": rate("passes_reference_tb"),
        "own_testbench_passed": rate("own_testbench_passed"),
        "false_positive": rate("false_positive"),
        "false_alarm": rate("false_alarm"),
        "synthesizes": rate("synthesizes"),
        "mean_rounds": rate("rounds_used"),
    }
