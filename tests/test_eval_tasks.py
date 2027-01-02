"""The evaluation tasks must be sound before any agent is measured against them."""

from __future__ import annotations

import shutil

import pytest

from hdloop.evaluation import EvalTask, Mutant, load_tasks
from hdloop.schemas import is_identifier
from hdloop.tools import run_simulation, run_synthesis

TASKS = load_tasks()
NEEDS_TOOLS = pytest.mark.skipif(
    any(shutil.which(tool) is None for tool in ("iverilog", "vvp", "yosys")),
    reason="iverilog, vvp and yosys must be on PATH",
)


def test_there_are_at_least_twelve_tasks_with_unique_ids():
    ids = [task.id for task in TASKS]

    assert len(ids) >= 12
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("task", TASKS, ids=lambda task: task.id)
def test_task_is_well_formed(task):
    assert is_identifier(task.module_name)
    assert f"`{task.module_name}`" in task.description  # the request names the module
    assert f"module {task.module_name}" in task.golden
    assert "module tb" in task.reference_testbench
    assert len(task.mutants) >= 3
    assert len(task.mutated_designs()) == len(task.mutants)


def test_mutant_that_matches_nothing_is_rejected():
    task = EvalTask(
        id="x",
        description="d",
        module_name="m",
        golden="module m; endmodule",
        reference_testbench="module tb; endmodule",
        mutants=[Mutant(name="bad", old="nowhere", new="x")],
    )

    with pytest.raises(ValueError, match="expected 1"):
        task.mutated_designs()


@NEEDS_TOOLS
@pytest.mark.integration
@pytest.mark.parametrize("task", TASKS, ids=lambda task: task.id)
def test_reference_testbench_passes_the_golden_design(task):
    result = run_simulation(task.golden, task.reference_testbench)

    assert result.passed, result.errors + result.log
    assert run_synthesis(task.golden, top=task.module_name).synthesized


@NEEDS_TOOLS
@pytest.mark.integration
@pytest.mark.parametrize(
    ("task", "mutant"),
    [(task, mutant.name) for task in TASKS for mutant in task.mutants],
    ids=lambda value: value if isinstance(value, str) else value.id,
)
def test_reference_testbench_rejects_each_mutant(task, mutant):
    design = task.mutated_designs()[mutant]

    result = run_simulation(design, task.reference_testbench)

    assert result.compiled, result.errors
    assert not result.timed_out
    assert not result.passed
    assert "TEST FAILED" in result.log
