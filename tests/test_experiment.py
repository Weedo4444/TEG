"""The experiment code, run locally with a fake Spec agent and a fake Coder (no network)."""

from __future__ import annotations

import shutil

import pytest
from langchain_core.runnables import RunnableLambda

from hdloop.evaluation import load_tasks
from hdloop.evaluation.experiment import (
    EVALUATORS,
    TaskRow,
    run_experiment,
    summarize,
    task_example,
)
from hdloop.schemas import CodeBundle, HdlSpec

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        any(shutil.which(tool) is None for tool in ("iverilog", "vvp", "yosys")),
        reason="iverilog, vvp and yosys must be on PATH",
    ),
]

TASKS = {task.id: task for task in load_tasks()}
COUNTER = TASKS["counter4"]

LENIENT_TB = """\
module tb;
  reg clk = 0;
  reg rst = 1;
  wire [3:0] count;
  counter4 dut(.clk(clk), .rst(rst), .count(count));
  initial begin
    #10;
    $display("TEST PASSED");
    $finish;
  end
  initial begin
    #100;
    $display("TEST FAILED");
    $finish;
  end
endmodule
"""


def counter4_spec() -> HdlSpec:
    return HdlSpec(
        module_name="counter4",
        summary="A 4-bit counter.",
        ports=[
            {"name": "clk", "direction": "input", "width": 1, "description": "clock"},
            {"name": "rst", "direction": "input", "width": 1, "description": "reset"},
            {"name": "count", "direction": "output", "width": 4, "description": "count"},
        ],
        behavior="count goes up by one per clock and wraps; rst clears it.",
        test_scenarios=["count wraps from 15 to 0"],
    )


def run(design: str, testbench: str, *, rounds: int = 1) -> TaskRow:
    spec_agent = RunnableLambda(lambda _: counter4_spec())
    coder = RunnableLambda(lambda _: CodeBundle(design=design, testbench=testbench))
    rows = run_experiment([COUNTER], spec_agent, coder, max_rounds=rounds, prefix="test")
    assert len(rows) == 1
    return rows[0]


def test_correct_design_scores_full_marks():
    row = run(COUNTER.golden, COUNTER.reference_testbench)

    assert row.scores["passes_reference_tb"] == 1
    assert row.scores["own_testbench_passed"] == 1
    assert row.scores["synthesizes"] == 1
    assert row.scores["false_positive"] == 0
    assert row.scores["rounds_used"] == 1


def test_wrong_design_with_a_lenient_testbench_is_a_false_positive():
    broken = COUNTER.mutated_designs()["step_by_two"]

    row = run(broken, LENIENT_TB)

    assert row.scores["own_testbench_passed"] == 1  # the pipeline believes it is done
    assert row.scores["passes_reference_tb"] == 0  # the reference disagrees
    assert row.scores["false_positive"] == 1


def test_wrong_design_that_the_loop_rejects_is_not_a_false_positive():
    broken = COUNTER.mutated_designs()["step_by_two"]

    row = run(broken, COUNTER.reference_testbench, rounds=2)

    assert row.scores["own_testbench_passed"] == 0
    assert row.scores["passes_reference_tb"] == 0
    assert row.scores["false_positive"] == 0
    assert row.scores["rounds_used"] == 2
    assert row.round_summaries == ["testbench failed", "testbench failed"]


def test_a_failing_pipeline_scores_zero_and_keeps_the_error():
    def explode(_):
        raise RuntimeError("model unavailable")

    rows = run_experiment(
        [COUNTER],
        RunnableLambda(explode),
        RunnableLambda(explode),
        max_rounds=1,
        prefix="test",
    )

    assert "model unavailable" in rows[0].error
    assert rows[0].scores["passes_reference_tb"] == 0


def test_summary_averages_the_scores():
    rows = [
        TaskRow(task_id="a", scores={"passes_reference_tb": 1, "rounds_used": 1}),
        TaskRow(task_id="b", scores={"passes_reference_tb": 0, "rounds_used": 3}),
    ]

    summary = summarize(rows)

    assert summary["passes_reference_tb"] == 0.5
    assert summary["mean_rounds"] == 2.0


def test_examples_carry_the_reference_testbench_out_of_the_model_input():
    example = task_example(COUNTER)

    assert "reference_testbench" not in example["inputs"]
    assert "module tb" in example["outputs"]["reference_testbench"]
    assert len(EVALUATORS) == 7


ALWAYS_FAILS_TB = """\
module tb;
  reg clk = 0;
  reg rst = 1;
  wire [3:0] count;
  counter4 dut(.clk(clk), .rst(rst), .count(count));
  initial begin
    if (0) $display("TEST PASSED");
    $display("TEST FAILED: this testbench is wrong");
    $finish;
  end
endmodule
"""


def test_correct_design_rejected_by_a_wrong_testbench_is_a_false_alarm():
    row = run(COUNTER.golden, ALWAYS_FAILS_TB)

    assert row.scores["own_testbench_passed"] == 0
    assert row.scores["passes_reference_tb"] == 1
    assert row.scores["false_alarm"] == 1
    assert row.scores["false_positive"] == 0
    assert "this testbench is wrong" in row.round_feedback[0]


def test_wrong_design_rejected_by_the_loop_is_not_a_false_alarm():
    broken = COUNTER.mutated_designs()["step_by_two"]

    row = run(broken, COUNTER.reference_testbench)

    assert row.scores["false_alarm"] == 0


def test_repetitions_run_each_task_several_times_and_number_them():
    spec_agent = RunnableLambda(lambda _: counter4_spec())
    coder = RunnableLambda(
        lambda _: CodeBundle(design=COUNTER.golden, testbench=COUNTER.reference_testbench)
    )

    rows = run_experiment(
        [COUNTER], spec_agent, coder, max_rounds=1, prefix="t", repetitions=3, concurrency=3
    )

    assert [row.repetition for row in rows] == [0, 1, 2]
    assert all(row.scores["passes_reference_tb"] == 1 for row in rows)
