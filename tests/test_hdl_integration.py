"""Integration tests: run the real iverilog, vvp and yosys on small designs."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from hdloop.tools import run_simulation, run_synthesis

DATA = Path(__file__).parent / "data"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        any(shutil.which(tool) is None for tool in ("iverilog", "vvp", "yosys")),
        reason="iverilog, vvp and yosys must be on PATH",
    ),
]


def read(name: str) -> str:
    return (DATA / name).read_text(encoding="utf-8")


def test_correct_counter_passes_its_testbench():
    result = run_simulation(read("counter.v"), read("counter_tb.v"))

    assert result.compiled
    assert result.passed, result.log + result.errors


def test_broken_counter_fails_the_reference_testbench():
    result = run_simulation(read("counter_broken.v"), read("counter_tb.v"))

    assert result.compiled
    assert not result.passed
    assert "TEST FAILED" in result.log


def test_syntax_error_is_reported_with_a_message():
    result = run_simulation(read("counter_syntax_error.v"), read("counter_tb.v"))

    assert not result.compiled
    assert result.errors


def test_testbench_that_never_finishes_times_out():
    result = run_simulation(read("counter.v"), read("tb_never_finishes.v"), timeout_s=2)

    assert result.compiled
    assert result.timed_out
    assert not result.passed


def test_counter_synthesizes_to_four_flip_flops():
    result = run_synthesis(read("counter.v"), top="counter")

    assert result.synthesized, result.errors
    assert result.flip_flops == 4
    # Depending on the yosys version the incrementer maps to LUTs or to a carry chain.
    assert result.luts + result.cells.get("CARRY4", 0) >= 1


def test_design_with_syntax_error_does_not_synthesize():
    result = run_synthesis(read("counter_syntax_error.v"), top="counter")

    assert not result.synthesized
    assert result.errors
